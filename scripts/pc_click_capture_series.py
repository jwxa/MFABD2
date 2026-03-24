from __future__ import annotations

import argparse
import time
from datetime import datetime
from pathlib import Path

from PIL import Image
from maa.controller import Win32Controller
from maa.define import MaaWin32InputMethodEnum

from pc_capture import (
    MAA_SCREENCAP_METHODS,
    PRESETS,
    _default_prefix,
    _enable_dpi_awareness,
    _find_window,
    _get_client_size,
    _is_window_minimized,
    _resize_window_client,
    _restore_window,
    _save_manifest,
    _scale_to_short_side,
)
from pc_click import MAA_CLICK_METHODS


def _capture_image(controller: Win32Controller) -> Image.Image:
    shot_job = controller.post_screencap()
    shot_job.wait()
    if not shot_job.succeeded:
        raise RuntimeError("MAA background screencap failed")
    return Image.fromarray(shot_job.get())


def _resolve_target(args: argparse.Namespace) -> tuple[str, int, int]:
    if args.preset:
        preset = PRESETS[args.preset]
        scaled_x = preset.roi[0] + preset.roi[2] // 2
        scaled_y = preset.roi[1] + preset.roi[3] // 2
        return f"preset={args.preset}", scaled_x, scaled_y
    if args.x is None or args.y is None:
        raise SystemExit("Either --preset or both --x/--y must be provided.")
    return "manual", args.x, args.y


def _save_frame(
    img: Image.Image,
    *,
    out_dir: Path,
    prefix: str,
    label: str,
    short_side: int,
) -> tuple[str, str]:
    raw_path = out_dir / f"{prefix}_{label}_raw.png"
    scaled_path = out_dir / f"{prefix}_{label}_scaled_{short_side}.png"
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(raw_path)
    _scale_to_short_side(img, short_side).save(scaled_path)
    return raw_path.as_posix(), scaled_path.as_posix()


def main() -> None:
    dpi_mode = _enable_dpi_awareness()

    ap = argparse.ArgumentParser(
        description="Click BrownDust II once with Maa Win32 background input, then capture a timed screenshot series."
    )
    ap.add_argument("--class", dest="class_name", default="UnityWndClass")
    ap.add_argument("--title", dest="window_title", default="BrownDust II")
    ap.add_argument("--title-contains", default="")
    ap.add_argument("--pid", type=int, default=None)
    ap.add_argument("--out-dir", default=str(Path("docs/pc/screenshots")))
    ap.add_argument("--tag", default="click_capture_series")
    ap.add_argument("--scale-short-side", type=int, default=720)
    ap.add_argument("--maa-screencap", choices=sorted(MAA_SCREENCAP_METHODS), default="framepool")
    ap.add_argument("--force-720p", action="store_true", default=True)
    ap.add_argument("--no-force-720p", dest="force_720p", action="store_false")
    ap.add_argument("--force-client-size", nargs=2, type=int, metavar=("WIDTH", "HEIGHT"))
    ap.add_argument("--preset", choices=sorted(PRESETS))
    ap.add_argument("--x", type=int)
    ap.add_argument("--y", type=int)
    ap.add_argument("--mode", choices=sorted(MAA_CLICK_METHODS), default="post_cursor")
    ap.add_argument(
        "--delays-ms",
        nargs="+",
        type=int,
        default=[0, 100, 300, 800],
        help="Capture delays, in milliseconds after click completion.",
    )
    args = ap.parse_args()

    window = _find_window(
        class_name=args.class_name,
        window_title=args.window_title,
        title_contains=args.title_contains,
        pid=args.pid,
    )

    if _is_window_minimized(window.hwnd):
        print("window is minimized; restoring it before click/capture...")
        _restore_window(window.hwnd, activate=False)

    requested_client_size: tuple[int, int] | None = None
    if args.force_client_size:
        requested_client_size = (args.force_client_size[0], args.force_client_size[1])
    elif args.force_720p:
        requested_client_size = (1280, 720)

    if requested_client_size is not None:
        before_size = _get_client_size(window.hwnd)
        after_size = _resize_window_client(
            window.hwnd,
            requested_client_size[0],
            requested_client_size[1],
            activate_on_restore=False,
        )
        print(
            "client resize: "
            f"before={before_size[0]}x{before_size[1]} "
            f"requested={requested_client_size[0]}x{requested_client_size[1]} "
            f"after={after_size[0]}x{after_size[1]}"
        )

    source, scaled_x, scaled_y = _resolve_target(args)
    short_side = args.scale_short_side
    out_dir = Path(args.out_dir)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    prefix = _default_prefix(args.tag, stamp)

    controller = Win32Controller(
        window.hwnd,
        int(MAA_SCREENCAP_METHODS[args.maa_screencap]),
        int(MAA_CLICK_METHODS[args.mode]),
        int(MaaWin32InputMethodEnum.PostMessage),
    )
    controller.set_screenshot_target_short_side(short_side)
    connect_job = controller.post_connection()
    connect_job.wait()
    if not connect_job.succeeded:
        raise RuntimeError("MAA controller connection failed")

    frames: list[dict[str, object]] = []

    before_img = _capture_image(controller)
    before_raw, before_scaled = _save_frame(
        before_img,
        out_dir=out_dir,
        prefix=prefix,
        label="before",
        short_side=short_side,
    )
    frames.append(
        {
            "label": "before",
            "delay_ms": None,
            "capture_start_after_ms": None,
            "capture_end_after_ms": None,
            "raw_path": before_raw,
            "scaled_path": before_scaled,
        }
    )

    click_job = controller.post_click(scaled_x, scaled_y)
    click_job.wait()
    if not click_job.succeeded:
        raise RuntimeError("MAA click failed")
    click_done = time.perf_counter()

    delays_ms: list[int] = []
    for item in args.delays_ms:
        if item not in delays_ms:
            delays_ms.append(item)

    for delay_ms in delays_ms:
        target_at = click_done + max(0, delay_ms) / 1000.0
        remaining = target_at - time.perf_counter()
        if remaining > 0:
            time.sleep(remaining)

        capture_start = time.perf_counter()
        img = _capture_image(controller)
        capture_end = time.perf_counter()
        label = f"t{max(0, delay_ms):04d}ms"
        raw_path, scaled_path = _save_frame(
            img,
            out_dir=out_dir,
            prefix=prefix,
            label=label,
            short_side=short_side,
        )
        frames.append(
            {
                "label": label,
                "delay_ms": int(delay_ms),
                "capture_start_after_ms": round((capture_start - click_done) * 1000, 1),
                "capture_end_after_ms": round((capture_end - click_done) * 1000, 1),
                "raw_path": raw_path,
                "scaled_path": scaled_path,
            }
        )
        print(
            f"saved {label}: requested={delay_ms}ms "
            f"actual_start={frames[-1]['capture_start_after_ms']}ms "
            f"actual_end={frames[-1]['capture_end_after_ms']}ms"
        )

    manifest_path = out_dir / f"{prefix}_manifest.json"
    _save_manifest(
        manifest_path,
        {
            "timestamp": stamp,
            "tag": args.tag,
            "window": {
                "hwnd": window.hwnd,
                "pid": window.pid,
                "class_name": window.class_name,
                "title": window.title,
                "process_path": window.process_path,
            },
            "dpi_awareness": dpi_mode,
            "click": {
                "mode": args.mode,
                "source": source,
                "scaled_target": [scaled_x, scaled_y],
            },
            "capture": {
                "short_side": short_side,
                "maa_screencap": args.maa_screencap,
                "manifest_path": manifest_path.as_posix(),
            },
            "frames": frames,
        },
    )

    print(
        f"window hwnd={window.hwnd} pid={window.pid} title={window.title!r} "
        f"dpi_awareness={dpi_mode} source={source} mode={args.mode}"
    )
    print(f"saved manifest: {manifest_path.as_posix()}")


if __name__ == "__main__":
    main()
