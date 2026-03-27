from __future__ import annotations

import ctypes
import time
from ctypes import wintypes

from maa.toolkit import Toolkit

from . import mfaalog


def enable_dpi_awareness() -> str:
    user32 = ctypes.WinDLL("user32", use_last_error=True)

    try:
        set_process_dpi_awareness_context = user32.SetProcessDpiAwarenessContext
        set_process_dpi_awareness_context.argtypes = [wintypes.HANDLE]
        set_process_dpi_awareness_context.restype = wintypes.BOOL
        if set_process_dpi_awareness_context(wintypes.HANDLE(-4)):
            return "PerMonitorV2"
    except AttributeError:
        pass

    try:
        shcore = ctypes.WinDLL("shcore", use_last_error=True)
        set_process_dpi_awareness = shcore.SetProcessDpiAwareness
        set_process_dpi_awareness.argtypes = [ctypes.c_int]
        set_process_dpi_awareness.restype = ctypes.HRESULT
        hr = set_process_dpi_awareness(2)
        if hr in (0, 0x00000001):
            return "PerMonitor"
    except AttributeError:
        pass

    try:
        set_process_dpi_aware = user32.SetProcessDPIAware
        set_process_dpi_aware.argtypes = []
        set_process_dpi_aware.restype = wintypes.BOOL
        if set_process_dpi_aware():
            return "SystemAware"
    except AttributeError:
        pass

    return "Unchanged"


def find_bd2_hwnd() -> int | None:
    try:
        windows = Toolkit.find_desktop_windows()
    except Exception as exc:
        mfaalog.error(f"[Py] 查询 BrownDust II 窗口失败: {exc}")
        return None

    for window in windows:
        class_name = getattr(window, "class_name", "")
        window_name = getattr(window, "window_name", "")
        if class_name == "UnityWndClass" and "BrownDust II" in window_name:
            return int(window.hwnd)

    return None


def expected_client_size(short_side: int) -> tuple[int, int]:
    height = max(1, int(short_side))
    width = max(1, int(round(height * 16 / 9)))
    return width, height


def get_client_size(hwnd: int) -> tuple[int, int] | None:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    get_client_rect = user32.GetClientRect
    get_client_rect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    get_client_rect.restype = wintypes.BOOL

    rect = wintypes.RECT()
    if not get_client_rect(hwnd, ctypes.byref(rect)):
        return None
    return rect.right - rect.left, rect.bottom - rect.top


def _get_window_rect(hwnd: int) -> tuple[int, int, int, int]:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    get_window_rect = user32.GetWindowRect
    get_window_rect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    get_window_rect.restype = wintypes.BOOL

    rect = wintypes.RECT()
    if not get_window_rect(hwnd, ctypes.byref(rect)):
        raise ctypes.WinError(ctypes.get_last_error())
    return rect.left, rect.top, rect.right, rect.bottom


def _is_window_minimized(hwnd: int) -> bool:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    is_iconic = user32.IsIconic
    is_iconic.argtypes = [wintypes.HWND]
    is_iconic.restype = wintypes.BOOL
    return bool(is_iconic(hwnd))


def _is_window_maximized(hwnd: int) -> bool:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    is_zoomed = user32.IsZoomed
    is_zoomed.argtypes = [wintypes.HWND]
    is_zoomed.restype = wintypes.BOOL
    return bool(is_zoomed(hwnd))


def _activate_window(hwnd: int, delay: float = 0.3) -> None:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    set_foreground_window = user32.SetForegroundWindow
    set_foreground_window.argtypes = [wintypes.HWND]
    set_foreground_window.restype = wintypes.BOOL

    bring_window_to_top = user32.BringWindowToTop
    bring_window_to_top.argtypes = [wintypes.HWND]
    bring_window_to_top.restype = wintypes.BOOL

    set_active_window = user32.SetActiveWindow
    set_active_window.argtypes = [wintypes.HWND]
    set_active_window.restype = wintypes.HWND

    get_foreground_window = user32.GetForegroundWindow
    get_foreground_window.argtypes = []
    get_foreground_window.restype = wintypes.HWND

    get_window_thread_process_id = user32.GetWindowThreadProcessId
    get_window_thread_process_id.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    get_window_thread_process_id.restype = wintypes.DWORD

    attach_thread_input = user32.AttachThreadInput
    attach_thread_input.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
    attach_thread_input.restype = wintypes.BOOL

    set_window_pos = user32.SetWindowPos
    set_window_pos.argtypes = [
        wintypes.HWND,
        wintypes.HWND,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
    ]
    set_window_pos.restype = wintypes.BOOL

    get_current_thread_id = kernel32.GetCurrentThreadId
    get_current_thread_id.argtypes = []
    get_current_thread_id.restype = wintypes.DWORD

    swp_nomove = 0x0002
    swp_nosize = 0x0001
    hwnd_topmost = -1
    hwnd_notopmost = -2

    foreground = get_foreground_window()
    current_thread = get_current_thread_id()
    foreground_thread = get_window_thread_process_id(foreground, None) if foreground else 0

    attached = False
    if foreground_thread and foreground_thread != current_thread:
        attached = bool(attach_thread_input(current_thread, foreground_thread, True))

    try:
        bring_window_to_top(hwnd)
        set_active_window(hwnd)
        set_foreground_window(hwnd)
        set_window_pos(hwnd, hwnd_topmost, 0, 0, 0, 0, swp_nomove | swp_nosize)
        set_window_pos(hwnd, hwnd_notopmost, 0, 0, 0, 0, swp_nomove | swp_nosize)
        bring_window_to_top(hwnd)
        set_foreground_window(hwnd)
    finally:
        if attached:
            attach_thread_input(current_thread, foreground_thread, False)

    if delay > 0:
        time.sleep(delay)


def _restore_window(hwnd: int, activate: bool = False) -> None:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    show_window = user32.ShowWindow
    show_window.argtypes = [wintypes.HWND, ctypes.c_int]
    show_window.restype = wintypes.BOOL

    sw_restore = 9
    show_window(hwnd, sw_restore)
    if activate:
        _activate_window(hwnd, delay=0.8)
    else:
        time.sleep(0.8)


def resize_window_client(
    hwnd: int,
    client_width: int,
    client_height: int,
    activate_on_restore: bool = False,
) -> tuple[int, int]:
    user32 = ctypes.WinDLL("user32", use_last_error=True)

    get_window_long_w = user32.GetWindowLongW
    get_window_long_w.argtypes = [wintypes.HWND, ctypes.c_int]
    get_window_long_w.restype = ctypes.c_long

    adjust_window_rect_ex = user32.AdjustWindowRectEx
    adjust_window_rect_ex.argtypes = [
        ctypes.POINTER(wintypes.RECT),
        wintypes.DWORD,
        wintypes.BOOL,
        wintypes.DWORD,
    ]
    adjust_window_rect_ex.restype = wintypes.BOOL

    set_window_pos = user32.SetWindowPos
    set_window_pos.argtypes = [
        wintypes.HWND,
        wintypes.HWND,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
    ]
    set_window_pos.restype = wintypes.BOOL

    if _is_window_minimized(hwnd) or _is_window_maximized(hwnd):
        _restore_window(hwnd, activate=activate_on_restore)

    left, top, _, _ = _get_window_rect(hwnd)
    style = get_window_long_w(hwnd, -16)
    exstyle = get_window_long_w(hwnd, -20)

    target = wintypes.RECT(0, 0, client_width, client_height)
    if not adjust_window_rect_ex(ctypes.byref(target), style, False, exstyle):
        raise ctypes.WinError(ctypes.get_last_error())

    swp_nozorder = 0x0004
    swp_noactivate = 0x0010
    outer_width = target.right - target.left
    outer_height = target.bottom - target.top

    for _ in range(4):
        if not set_window_pos(hwnd, None, left, top, outer_width, outer_height, swp_nozorder | swp_noactivate):
            raise ctypes.WinError(ctypes.get_last_error())
        time.sleep(0.5)

        actual = get_client_size(hwnd)
        if actual is None:
            break
        actual_width, actual_height = actual
        delta_width = client_width - actual_width
        delta_height = client_height - actual_height
        if delta_width == 0 and delta_height == 0:
            return actual_width, actual_height

        outer_width += delta_width
        outer_height += delta_height

    actual = get_client_size(hwnd)
    if actual is None:
        raise RuntimeError("failed to query client size after resize")
    return actual


def ensure_client_size(
    hwnd: int,
    client_width: int,
    client_height: int,
    *,
    activate_on_restore: bool = False,
    tolerance: int = 0,
    reason: str = "",
) -> tuple[int, int] | None:
    expected = (int(client_width), int(client_height))
    current = get_client_size(hwnd)
    if current is None:
        mfaalog.warning(f"[Py] PC client guard failed to query current size{reason}")
        return None

    if abs(current[0] - expected[0]) <= tolerance and abs(current[1] - expected[1]) <= tolerance:
        return current

    try:
        resized = resize_window_client(
            hwnd,
            expected[0],
            expected[1],
            activate_on_restore=activate_on_restore,
        )
    except Exception as exc:
        mfaalog.warning(
            f"[Py] PC client guard resize failed{reason}: "
            f"before={current[0]}x{current[1]} expected={expected[0]}x{expected[1]} exc={exc}"
        )
        return None

    mfaalog.info(
        f"[Py] PC client guard applied{reason}: "
        f"before={current[0]}x{current[1]} expected={expected[0]}x{expected[1]} after={resized[0]}x{resized[1]}"
    )
    return resized
