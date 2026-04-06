import argparse
import os
import time
import ctypes
from ctypes import wintypes

from maa.controller import Win32Controller
from maa.define import MaaWin32InputMethodEnum, MaaWin32ScreencapMethodEnum
from pc_capture import (
    PRESETS,
    _activate_window,
    _enable_dpi_awareness,
    _find_window,
    _get_client_size,
    _get_window_placement,
    _is_window_minimized,
    _resize_window_client,
    _restore_window_placement,
    _restore_window,
    warn_if_competing_automation_processes,
)


MAA_CLICK_METHODS = {
    "post": MaaWin32InputMethodEnum.PostMessage,
    "send": MaaWin32InputMethodEnum.SendMessage,
    "post_cursor": MaaWin32InputMethodEnum.PostMessageWithCursorPos,
    "send_cursor": MaaWin32InputMethodEnum.SendMessageWithCursorPos,
}

LEGACY_INTRUSIVE_CLICK_MODES = {"post", "send", "post_cursor", "send_cursor", "real", "real_sendinput"}


def _message_click(hwnd: int, x: int, y: int, use_send: bool) -> None:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    fn = user32.SendMessageW if use_send else user32.PostMessageW
    fn.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    fn.restype = wintypes.LPARAM if use_send else wintypes.BOOL

    WM_MOUSEMOVE = 0x0200
    WM_LBUTTONDOWN = 0x0201
    WM_LBUTTONUP = 0x0202
    MK_LBUTTON = 0x0001
    lparam = (y << 16) | (x & 0xFFFF)

    if use_send:
        fn(hwnd, WM_MOUSEMOVE, 0, lparam)
        fn(hwnd, WM_LBUTTONDOWN, MK_LBUTTON, lparam)
        fn(hwnd, WM_LBUTTONUP, 0, lparam)
    else:
        if not fn(hwnd, WM_MOUSEMOVE, 0, lparam):
            raise ctypes.WinError(ctypes.get_last_error())
        if not fn(hwnd, WM_LBUTTONDOWN, MK_LBUTTON, lparam):
            raise ctypes.WinError(ctypes.get_last_error())
        if not fn(hwnd, WM_LBUTTONUP, 0, lparam):
            raise ctypes.WinError(ctypes.get_last_error())


def _client_to_screen(hwnd: int, x: int, y: int) -> tuple[int, int]:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    ClientToScreen = user32.ClientToScreen
    ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    ClientToScreen.restype = wintypes.BOOL
    pt = wintypes.POINT(x, y)
    if not ClientToScreen(hwnd, ctypes.byref(pt)):
        raise ctypes.WinError(ctypes.get_last_error())
    return int(pt.x), int(pt.y)


def _send_left_click(press_ms: int) -> None:
    _send_left_click_with_api(press_ms=press_ms, api="mouse_event")


def _send_left_click_with_api(press_ms: int, api: str) -> None:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    MOUSEEVENTF_LEFTDOWN = 0x0002
    MOUSEEVENTF_LEFTUP = 0x0004

    if api == "sendinput":
        INPUT_MOUSE = 0

        class MOUSEINPUT(ctypes.Structure):
            _fields_ = [
                ("dx", wintypes.LONG),
                ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_size_t),
            ]

        class INPUT_UNION(ctypes.Union):
            _fields_ = [("mi", MOUSEINPUT)]

        class INPUT(ctypes.Structure):
            _anonymous_ = ("u",)
            _fields_ = [("type", wintypes.DWORD), ("u", INPUT_UNION)]

        SendInput = user32.SendInput
        SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
        SendInput.restype = wintypes.UINT

        def dispatch(flags: int) -> None:
            payload = INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(0, 0, 0, flags, 0, 0))
            sent = SendInput(1, ctypes.byref(payload), ctypes.sizeof(INPUT))
            if sent != 1:
                raise ctypes.WinError(ctypes.get_last_error())

        dispatch(MOUSEEVENTF_LEFTDOWN)
        time.sleep(max(0, press_ms) / 1000.0)
        dispatch(MOUSEEVENTF_LEFTUP)
        return

    mouse_event = user32.mouse_event
    mouse_event.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t]
    mouse_event.restype = None
    mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    time.sleep(max(0, press_ms) / 1000.0)
    mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)


def _sendinput_move(screen_x: int, screen_y: int) -> None:
    user32 = ctypes.WinDLL("user32", use_last_error=True)

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t),
        ]

    class INPUT_UNION(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT)]

    class INPUT(ctypes.Structure):
        _anonymous_ = ("u",)
        _fields_ = [("type", wintypes.DWORD), ("u", INPUT_UNION)]

    SendInput = user32.SendInput
    SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
    SendInput.restype = wintypes.UINT
    GetSystemMetrics = user32.GetSystemMetrics
    GetSystemMetrics.argtypes = [ctypes.c_int]
    GetSystemMetrics.restype = ctypes.c_int

    INPUT_MOUSE = 0
    MOUSEEVENTF_MOVE = 0x0001
    MOUSEEVENTF_ABSOLUTE = 0x8000
    MOUSEEVENTF_VIRTUALDESK = 0x4000
    SM_XVIRTUALSCREEN = 76
    SM_YVIRTUALSCREEN = 77
    SM_CXVIRTUALSCREEN = 78
    SM_CYVIRTUALSCREEN = 79

    vx = GetSystemMetrics(SM_XVIRTUALSCREEN)
    vy = GetSystemMetrics(SM_YVIRTUALSCREEN)
    vw = max(1, GetSystemMetrics(SM_CXVIRTUALSCREEN))
    vh = max(1, GetSystemMetrics(SM_CYVIRTUALSCREEN))
    abs_x = round((screen_x - vx) * 65535 / max(vw - 1, 1))
    abs_y = round((screen_y - vy) * 65535 / max(vh - 1, 1))

    payload = INPUT(
        type=INPUT_MOUSE,
        mi=MOUSEINPUT(
            abs_x,
            abs_y,
            0,
            MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK,
            0,
            0,
        ),
    )
    sent = SendInput(1, ctypes.byref(payload), ctypes.sizeof(INPUT))
    if sent != 1:
        raise ctypes.WinError(ctypes.get_last_error())


def _real_click(
    hwnd: int,
    x: int,
    y: int,
    *,
    activate_wait_ms: int = 100,
    hover_ms: int = 0,
    press_ms: int = 30,
    post_click_wait_ms: int = 50,
    restore_cursor: bool = True,
    move_only: bool = False,
    pointer_api: str = "setcursor",
) -> None:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    SetForegroundWindow = user32.SetForegroundWindow
    SetForegroundWindow.argtypes = [wintypes.HWND]
    SetForegroundWindow.restype = wintypes.BOOL
    SetCursorPos = user32.SetCursorPos
    SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
    SetCursorPos.restype = wintypes.BOOL
    GetCursorPos = user32.GetCursorPos
    GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
    GetCursorPos.restype = wintypes.BOOL

    prev = wintypes.POINT()
    if not GetCursorPos(ctypes.byref(prev)):
        raise ctypes.WinError(ctypes.get_last_error())

    screen_x, screen_y = _client_to_screen(hwnd, x, y)
    SetForegroundWindow(hwnd)
    time.sleep(max(0, activate_wait_ms) / 1000.0)
    if pointer_api == "sendinput":
        _sendinput_move(screen_x, screen_y)
    elif not SetCursorPos(screen_x, screen_y):
        raise ctypes.WinError(ctypes.get_last_error())
    if hover_ms > 0:
        time.sleep(hover_ms / 1000.0)

    try:
        if not move_only:
            _send_left_click_with_api(
                press_ms=press_ms,
                api="sendinput" if pointer_api == "sendinput" else "mouse_event",
            )
            if post_click_wait_ms > 0:
                time.sleep(post_click_wait_ms / 1000.0)
    finally:
        if restore_cursor:
            SetCursorPos(prev.x, prev.y)


def _cursor_message_click(hwnd: int, x: int, y: int, use_send: bool) -> None:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    SetCursorPos = user32.SetCursorPos
    SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
    SetCursorPos.restype = wintypes.BOOL
    GetCursorPos = user32.GetCursorPos
    GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
    GetCursorPos.restype = wintypes.BOOL

    prev = wintypes.POINT()
    if not GetCursorPos(ctypes.byref(prev)):
        raise ctypes.WinError(ctypes.get_last_error())

    screen_x, screen_y = _client_to_screen(hwnd, x, y)
    if not SetCursorPos(screen_x, screen_y):
        raise ctypes.WinError(ctypes.get_last_error())

    try:
        time.sleep(0.03)
        _message_click(hwnd, x, y, use_send=use_send)
        time.sleep(0.03)
    finally:
        SetCursorPos(prev.x, prev.y)


def _scaled_to_client(x: int, y: int, client_width: int, client_height: int) -> tuple[int, int]:
    client_x = round(x * client_width / 1280)
    client_y = round(y * client_height / 720)
    return client_x, client_y


def _maa_click(hwnd: int, x: int, y: int, mode: str, repeat: int, interval: float) -> None:
    controller = Win32Controller(
        hwnd,
        int(MaaWin32ScreencapMethodEnum.FramePool),
        int(MAA_CLICK_METHODS[mode]),
        int(MaaWin32InputMethodEnum.PostMessage),
    )
    controller.set_screenshot_target_short_side(720)
    connect_job = controller.post_connection()
    connect_job.wait()
    if not connect_job.succeeded:
        raise RuntimeError("MAA controller connection failed")

    for i in range(repeat):
        click_job = controller.post_click(x, y)
        click_job.wait()
        if not click_job.succeeded:
            raise RuntimeError(f"MAA click failed at {i + 1}/{repeat}")
        print(f"clicked {i + 1}/{repeat}")
        if i + 1 < repeat:
            time.sleep(interval)


def main() -> None:
    dpi_mode = _enable_dpi_awareness()

    ap = argparse.ArgumentParser(description="Click BrownDust II PC window in 1280x720 coordinate space.")
    ap.add_argument("--class", dest="class_name", default="UnityWndClass")
    ap.add_argument("--title", dest="window_title", default="BrownDust II")
    ap.add_argument("--title-contains", default="")
    ap.add_argument("--pid", type=int, default=None)
    ap.add_argument(
        "--force-720p",
        dest="force_720p",
        action="store_true",
        default=True,
        help="Resize the game window client area to 1280x720 before clicking (default: enabled).",
    )
    ap.add_argument(
        "--no-force-720p",
        dest="force_720p",
        action="store_false",
        help="Keep the current game client size before clicking.",
    )
    ap.add_argument("--force-client-size", nargs=2, type=int, metavar=("WIDTH", "HEIGHT"))
    ap.add_argument("--preset", choices=list(PRESETS.keys()))
    ap.add_argument("--x", type=int)
    ap.add_argument("--y", type=int)
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--interval", type=float, default=0.2, help="Seconds between repeated clicks.")
    ap.add_argument("--wait-after", type=float, default=0.0, help="Seconds to wait after the last click.")
    ap.add_argument(
        "--backend",
        choices=["auto", "maa", "legacy"],
        default="auto",
        help="Click backend: auto prefers Maa Win32 background input; legacy uses the original foreground debug implementation.",
    )
    ap.add_argument(
        "--mode",
        choices=["post", "send", "post_cursor", "send_cursor", "real", "real_sendinput"],
        default="post",
        help="Click implementation.",
    )
    ap.add_argument(
        "--allow-intrusive-input",
        action="store_true",
        help="Allow cursor-moving / foreground click implementations.",
    )
    ap.add_argument("--foreground-activate-ms", type=int, default=100, help="Wait after foreground activation in real mode.")
    ap.add_argument("--real-hover-ms", type=int, default=0, help="Hover at the target before clicking in real mode.")
    ap.add_argument("--press-ms", type=int, default=30, help="Left-button hold duration in real mode.")
    ap.add_argument("--post-click-wait-ms", type=int, default=50, help="Wait after click before optional cursor restore in real mode.")
    ap.add_argument("--keep-cursor", action="store_true", help="Do not restore the previous cursor position after a real-mode move/click.")
    ap.add_argument("--move-only", action="store_true", help="Only move the cursor to the real-mode target without clicking.")
    ap.add_argument(
        "--restore-window",
        dest="restore_window",
        action="store_true",
        default=True,
        help="Restore the original window placement after the click probe exits (default: enabled).",
    )
    ap.add_argument(
        "--no-restore-window",
        dest="restore_window",
        action="store_false",
        help="Keep any temporary restore/resize changes after the click probe.",
    )
    args = ap.parse_args()

    if args.preset is None and (args.x is None or args.y is None):
        raise SystemExit("Either --preset or both --x/--y must be provided.")

    window = _find_window(
        class_name=args.class_name,
        window_title=args.window_title,
        title_contains=args.title_contains,
        pid=args.pid,
    )
    warn_if_competing_automation_processes(current_pid=os.getpid())

    original_window_placement = (
        _get_window_placement(window.hwnd) if args.restore_window else None
    )
    original_client_size = _get_client_size(window.hwnd) if args.restore_window else None
    if original_window_placement is not None and original_client_size is not None:
        print(
            "window snapshot: "
            f"show_cmd={original_window_placement.show_cmd} "
            f"normal_rect={original_window_placement.normal_rect} "
            f"client={original_client_size[0]}x{original_client_size[1]}"
        )

    requested_client_size: tuple[int, int] | None = None
    if args.force_client_size:
        requested_client_size = (args.force_client_size[0], args.force_client_size[1])
    elif args.force_720p:
        requested_client_size = (1280, 720)

    backend = args.backend
    if backend == "auto":
        backend = "legacy" if args.mode == "real" else "maa"

    if args.mode in {"real", "real_sendinput"} and backend == "maa":
        raise SystemExit("real foreground modes are only supported with --backend legacy")
    if args.move_only and args.mode not in {"real", "real_sendinput"}:
        raise SystemExit("--move-only is only supported with real foreground modes")
    requires_intrusive_opt_in = backend == "legacy" and args.mode in LEGACY_INTRUSIVE_CLICK_MODES
    if requires_intrusive_opt_in and not args.allow_intrusive_input:
        raise SystemExit(
            "Refusing intrusive click mode because it may activate the window or move the cursor. "
            "Use the background MAA backend, or pass --allow-intrusive-input if you explicitly want that behavior."
        )

    try:
        if _is_window_minimized(window.hwnd):
            print("window is minimized; restoring it before click...")
            _restore_window(window.hwnd, activate=backend == "legacy")

        if requested_client_size is not None:
            before_size = _get_client_size(window.hwnd)
            after_size = _resize_window_client(
                window.hwnd,
                requested_client_size[0],
                requested_client_size[1],
                activate_on_restore=backend == "legacy",
            )
            print(
                "client resize: "
                f"before={before_size[0]}x{before_size[1]} "
                f"requested={requested_client_size[0]}x{requested_client_size[1]} "
                f"after={after_size[0]}x{after_size[1]}"
            )

        client_width, client_height = _get_client_size(window.hwnd)
        if args.preset:
            preset = PRESETS[args.preset]
            scaled_x = preset.roi[0] + preset.roi[2] // 2
            scaled_y = preset.roi[1] + preset.roi[3] // 2
            source = f"preset={args.preset}"
        else:
            scaled_x = args.x
            scaled_y = args.y
            source = "manual"

        client_x, client_y = _scaled_to_client(scaled_x, scaled_y, client_width, client_height)
        print(
            f"window hwnd={window.hwnd} pid={window.pid} title={window.title!r} "
            f"client={client_width}x{client_height} dpi_awareness={dpi_mode} backend={backend}"
        )
        print(
            f"click source={source} scaled=({scaled_x},{scaled_y}) "
            f"client=({client_x},{client_y}) repeat={args.repeat} mode={args.mode}"
        )

        if backend == "maa":
            _maa_click(window.hwnd, scaled_x, scaled_y, args.mode, args.repeat, args.interval)
        else:
            _activate_window(window.hwnd)
            for i in range(args.repeat):
                if args.mode in {"real", "real_sendinput"}:
                    _real_click(
                        window.hwnd,
                        client_x,
                        client_y,
                        activate_wait_ms=args.foreground_activate_ms,
                        hover_ms=args.real_hover_ms,
                        press_ms=args.press_ms,
                        post_click_wait_ms=args.post_click_wait_ms,
                        restore_cursor=not args.keep_cursor,
                        move_only=args.move_only,
                        pointer_api="sendinput" if args.mode == "real_sendinput" else "setcursor",
                    )
                elif args.mode == "send_cursor":
                    _cursor_message_click(window.hwnd, client_x, client_y, use_send=True)
                elif args.mode == "post_cursor":
                    _cursor_message_click(window.hwnd, client_x, client_y, use_send=False)
                else:
                    _message_click(window.hwnd, client_x, client_y, use_send=args.mode == "send")
                print(f"clicked {i + 1}/{args.repeat}")
                if i + 1 < args.repeat:
                    time.sleep(args.interval)

        if args.wait_after > 0:
            print(f"waiting {args.wait_after:.1f}s after click...")
            time.sleep(args.wait_after)
    finally:
        if original_window_placement is not None:
            _restore_window_placement(window.hwnd, original_window_placement)
            restored_client_size = _get_client_size(window.hwnd)
            if restored_client_size is not None:
                print(
                    "window restore: "
                    f"show_cmd={original_window_placement.show_cmd} "
                    f"client={restored_client_size[0]}x{restored_client_size[1]}"
                )
            else:
                print(
                    "window restore: "
                    f"show_cmd={original_window_placement.show_cmd} client=<unknown>"
                )


if __name__ == "__main__":
    main()
