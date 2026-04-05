from __future__ import annotations

import argparse
import time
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
    "seize": MaaWin32InputMethodEnum.Seize,
}

SPECIAL_KEYS = {
    "ALT": 0x12,
    "BACKSPACE": 0x08,
    "CTRL": 0x11,
    "DELETE": 0x2E,
    "DOWN": 0x28,
    "END": 0x23,
    "ENTER": 0x0D,
    "ESC": 0x1B,
    "ESCAPE": 0x1B,
    "HOME": 0x24,
    "INSERT": 0x2D,
    "LEFT": 0x25,
    "PAGEDOWN": 0x22,
    "PAGEUP": 0x21,
    "PGDN": 0x22,
    "PGUP": 0x21,
    "RIGHT": 0x27,
    "SHIFT": 0x10,
    "SPACE": 0x20,
    "TAB": 0x09,
    "UP": 0x26,
}


def _resolve_hwnd() -> int:
    for window in Toolkit.find_desktop_windows():
        class_name = getattr(window, "class_name", "")
        window_name = getattr(window, "window_name", "")
        if class_name == "UnityWndClass" and "BrownDust II" in window_name:
            return int(window.hwnd)
    raise RuntimeError("BrownDust II window not found")


def _parse_key_code(key: str) -> int:
    value = str(key).strip().upper()
    if not value:
        raise ValueError("key is required")

    if value.startswith("0X"):
        return int(value, 16)
    if value.isdigit():
        return int(value, 10)
    if len(value) == 1:
        return ord(value)
    if value in SPECIAL_KEYS:
        return SPECIAL_KEYS[value]
    if value.startswith("F") and value[1:].isdigit():
        fn_index = int(value[1:])
        if 1 <= fn_index <= 24:
            return 0x70 + fn_index - 1

    raise ValueError(f"unsupported key name: {key}")


def _connect(short_side: int, mouse_mode: str, keyboard_mode: str | None = None) -> Win32Controller:
    keyboard_mode = keyboard_mode or mouse_mode
    controller = Win32Controller(
        _resolve_hwnd(),
        int(MaaWin32ScreencapMethodEnum.FramePool),
        int(INPUT_METHODS[mouse_mode]),
        int(INPUT_METHODS[keyboard_mode]),
    )
    controller.set_screenshot_target_short_side(short_side)
    connect_job = controller.post_connection()
    connect_job.wait()
    if not connect_job.succeeded:
        raise RuntimeError(
            f"controller connection failed: mouse_mode={mouse_mode} keyboard_mode={keyboard_mode}"
        )
    return controller


def _run_click(args: argparse.Namespace) -> int:
    controller = _connect(args.short_side, mouse_mode=args.mode)
    job = controller.post_click(int(args.x), int(args.y))
    job.wait()
    if not job.succeeded:
        raise RuntimeError(f"controller click failed: x={args.x} y={args.y} mode={args.mode}")
    return 0


def _run_swipe(args: argparse.Namespace) -> int:
    controller = _connect(args.short_side, mouse_mode=args.mode)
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


def _run_key(args: argparse.Namespace) -> int:
    key_code = _parse_key_code(args.key)
    controller = _connect(
        args.short_side,
        mouse_mode="post",
        keyboard_mode=args.mode,
    )

    for index in range(int(args.repeat)):
        if int(args.hold_ms) > 0:
            down_job = controller.post_key_down(key_code)
            down_job.wait()
            if not down_job.succeeded:
                raise RuntimeError(
                    f"controller key down failed: key={args.key} code={key_code} mode={args.mode}"
                )
            time.sleep(int(args.hold_ms) / 1000.0)
            up_job = controller.post_key_up(key_code)
            up_job.wait()
            if not up_job.succeeded:
                raise RuntimeError(
                    f"controller key up failed: key={args.key} code={key_code} mode={args.mode}"
                )
        else:
            press_job = controller.post_press_key(key_code)
            press_job.wait()
            if not press_job.succeeded:
                raise RuntimeError(
                    f"controller key press failed: key={args.key} code={key_code} mode={args.mode}"
                )

        if index + 1 < int(args.repeat):
            time.sleep(float(args.interval))

    return 0


def main(argv: list[str] | None = None) -> int:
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

    key = subparsers.add_parser("key")
    key.add_argument("--key", required=True, help="Virtual key name/code, e.g. F, ENTER, ESC, F5, 0x46.")
    key.add_argument("--short-side", type=int, default=720)
    key.add_argument("--mode", choices=sorted(INPUT_METHODS), default="post")
    key.add_argument("--repeat", type=int, default=1)
    key.add_argument("--interval", type=float, default=0.2)
    key.add_argument("--hold-ms", type=int, default=0)

    args = parser.parse_args(argv)
    if args.command == "click":
        return _run_click(args)
    if args.command == "swipe":
        return _run_swipe(args)
    if args.command == "key":
        return _run_key(args)
    raise RuntimeError(f"unknown command: {args.command}")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
