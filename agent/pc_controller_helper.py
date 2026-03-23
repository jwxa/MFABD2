from __future__ import annotations

import argparse
import sys

from maa.controller import Win32Controller
from maa.define import MaaWin32InputMethodEnum, MaaWin32ScreencapMethodEnum
from maa.toolkit import Toolkit


INPUT_METHODS = {
    "post": MaaWin32InputMethodEnum.PostMessage,
    "send": MaaWin32InputMethodEnum.SendMessage,
    "post_cursor": MaaWin32InputMethodEnum.PostMessageWithCursorPos,
    "send_cursor": MaaWin32InputMethodEnum.SendMessageWithCursorPos,
    "postthread": MaaWin32InputMethodEnum.PostThreadMessage,
}


def _resolve_hwnd() -> int:
    for window in Toolkit.find_desktop_windows():
        class_name = getattr(window, "class_name", "")
        window_name = getattr(window, "window_name", "")
        if class_name == "UnityWndClass" and "BrownDust II" in window_name:
            return int(window.hwnd)
    raise RuntimeError("BrownDust II window not found")


def _connect(short_side: int, mode: str) -> Win32Controller:
    controller = Win32Controller(
        _resolve_hwnd(),
        int(MaaWin32ScreencapMethodEnum.FramePool),
        int(INPUT_METHODS[mode]),
        int(MaaWin32InputMethodEnum.PostMessage),
    )
    controller.set_screenshot_target_short_side(short_side)
    connect_job = controller.post_connection()
    connect_job.wait()
    if not connect_job.succeeded:
        raise RuntimeError(f"controller connection failed: mode={mode}")
    return controller


def _run_click(args: argparse.Namespace) -> int:
    controller = _connect(args.short_side, args.mode)
    job = controller.post_click(int(args.x), int(args.y))
    job.wait()
    if not job.succeeded:
        raise RuntimeError(f"controller click failed: x={args.x} y={args.y} mode={args.mode}")
    return 0


def _run_swipe(args: argparse.Namespace) -> int:
    controller = _connect(args.short_side, args.mode)
    job = controller.post_swipe(
        int(args.x1),
        int(args.y1),
        int(args.x2),
        int(args.y2),
        int(args.duration),
    )
    job.wait()
    if not job.succeeded:
        raise RuntimeError(
            "controller swipe failed: "
            f"x1={args.x1} y1={args.y1} x2={args.x2} y2={args.y2} "
            f"duration={args.duration} mode={args.mode}"
        )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="External BrownDust II Win32 input helper.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    click = subparsers.add_parser("click")
    click.add_argument("--x", type=int, required=True)
    click.add_argument("--y", type=int, required=True)
    click.add_argument("--short-side", type=int, default=720)
    click.add_argument("--mode", choices=sorted(INPUT_METHODS), default="post")

    swipe = subparsers.add_parser("swipe")
    swipe.add_argument("--x1", type=int, required=True)
    swipe.add_argument("--y1", type=int, required=True)
    swipe.add_argument("--x2", type=int, required=True)
    swipe.add_argument("--y2", type=int, required=True)
    swipe.add_argument("--duration", type=int, default=600)
    swipe.add_argument("--short-side", type=int, default=720)
    swipe.add_argument("--mode", choices=sorted(INPUT_METHODS), default="post_cursor")

    args = parser.parse_args()
    if args.command == "click":
        return _run_click(args)
    if args.command == "swipe":
        return _run_swipe(args)
    raise RuntimeError(f"unknown command: {args.command}")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
