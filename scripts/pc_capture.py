import argparse
import ctypes
import datetime as dt
import json
import os
import subprocess
import sys
import time
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageGrab
from maa.controller import Win32Controller
from maa.define import MaaWin32InputMethodEnum, MaaWin32ScreencapMethodEnum


def _enable_dpi_awareness() -> str:
    user32 = ctypes.WinDLL("user32", use_last_error=True)

    try:
        SetProcessDpiAwarenessContext = user32.SetProcessDpiAwarenessContext
        SetProcessDpiAwarenessContext.argtypes = [wintypes.HANDLE]
        SetProcessDpiAwarenessContext.restype = wintypes.BOOL
        if SetProcessDpiAwarenessContext(wintypes.HANDLE(-4)):
            return "PerMonitorV2"
    except AttributeError:
        pass

    try:
        shcore = ctypes.WinDLL("shcore", use_last_error=True)
        SetProcessDpiAwareness = shcore.SetProcessDpiAwareness
        SetProcessDpiAwareness.argtypes = [ctypes.c_int]
        SetProcessDpiAwareness.restype = ctypes.HRESULT
        hr = SetProcessDpiAwareness(2)
        if hr in (0, 0x00000001):
            return "PerMonitor"
    except AttributeError:
        pass

    try:
        SetProcessDPIAware = user32.SetProcessDPIAware
        SetProcessDPIAware.argtypes = []
        SetProcessDPIAware.restype = wintypes.BOOL
        if SetProcessDPIAware():
            return "SystemAware"
    except AttributeError:
        pass

    return "Unchanged"


@dataclass(frozen=True)
class WindowInfo:
    hwnd: int
    pid: int
    class_name: str
    title: str
    process_path: str


@dataclass(frozen=True)
class WindowPlacementSnapshot:
    flags: int
    show_cmd: int
    min_position: tuple[int, int]
    max_position: tuple[int, int]
    normal_rect: tuple[int, int, int, int]


class _WINDOWPLACEMENT(ctypes.Structure):
    _fields_ = [
        ("length", wintypes.UINT),
        ("flags", wintypes.UINT),
        ("showCmd", wintypes.UINT),
        ("ptMinPosition", wintypes.POINT),
        ("ptMaxPosition", wintypes.POINT),
        ("rcNormalPosition", wintypes.RECT),
    ]


@dataclass(frozen=True)
class CropPreset:
    name: str
    roi: tuple[int, int, int, int]
    templates: tuple[str, ...] = ()
    note: str = ""


PRESETS: dict[str, CropPreset] = {
    "home_button": CropPreset(
        name="home_button",
        roi=(1132, 4, 122, 77),
        templates=("MainHomeIceGE.png", "MainHomeRIceGE.png"),
        note="地图/箱庭页右上 Home 图标区域；仅用于非主页态复位，不应用于主页/弹窗页判断。",
    ),
    "home_state_gacha": CropPreset(
        name="home_state_gacha",
        roi=(98, 656, 66, 32),
        note="左下“抽抽乐”主页文字区域，用于主页落点判定。",
    ),
    "mail_red": CropPreset(
        name="mail_red",
        roi=(1003, 14, 64, 58),
        templates=("MailAtMainRedGe.png",),
        note="主页右上邮件红点区域。",
    ),
    "mission_button": CropPreset(
        name="mission_button",
        roi=(522, 610, 57, 84),
        templates=("MissionsGE.png", "ActiveGe.png"),
        note="底部任务按钮区域。",
    ),
    "union_button": CropPreset(
        name="union_button",
        roi=(256, 84, 100, 111),
        templates=("MainBotmUnionGE.png", "MainBotmUnionAcGE.png"),
        note="主页工会按钮区域。",
    ),
    "busin_button": CropPreset(
        name="busin_button",
        roi=(32, 136, 108, 86),
        templates=("MainBotmBusinGE.png", "MainBotmBusin_F_GE.png"),
        note="主页经营管理图标/文本区域，用于 Daily_Busin_Claim 的 PC 截图核对。",
    ),
    "arcade_button": CropPreset(
        name="arcade_button",
        roi=(198, 160, 142, 56),
        note="主页街机游戏文本区域，用于 Weekly_Arcade_GoIn 的 PC ROI 核对。",
    ),
    "run_icon": CropPreset(
        name="run_icon",
        roi=(1047, 516, 107, 110),
        templates=("Run.png",),
        note="箱庭右下奔跑图标区域。",
    ),
    "pin_icon": CropPreset(
        name="pin_icon",
        roi=(1122, 646, 40, 38),
        templates=("pin.png",),
        note="箱庭地图图钉按钮区域。",
    ),
    "back_button": CropPreset(
        name="back_button",
        roi=(1, 1, 231, 124),
        templates=("BackButGe.png", "BackButGe2.png"),
        note="通用返回按钮区域。",
    ),
    "login_touch": CropPreset(
        name="login_touch",
        roi=(782, 397, 394, 179),
        note="登录页 TOUCH TO START 识别区域。",
    ),
}

_AUTOMATION_SCRIPT_NAMES = (
    "scripts\\pc_run_task.py",
    "scripts\\pc_click.py",
    "scripts\\pc_capture.py",
)


MAA_SCREENCAP_METHODS = {
    "framepool": MaaWin32ScreencapMethodEnum.FramePool,
    "gdi": MaaWin32ScreencapMethodEnum.GDI,
    "printwindow": MaaWin32ScreencapMethodEnum.PrintWindow,
    "screendc": MaaWin32ScreencapMethodEnum.ScreenDC,
}


def _query_process_path(pid: int) -> str:
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    OpenProcess = kernel32.OpenProcess
    OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    OpenProcess.restype = wintypes.HANDLE

    QueryFullProcessImageNameW = kernel32.QueryFullProcessImageNameW
    QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    QueryFullProcessImageNameW.restype = wintypes.BOOL

    CloseHandle = kernel32.CloseHandle
    CloseHandle.argtypes = [wintypes.HANDLE]
    CloseHandle.restype = wintypes.BOOL

    handle = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return ""

    try:
        size = wintypes.DWORD(32768)
        buf = ctypes.create_unicode_buffer(size.value)
        if QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return buf.value
        return ""
    finally:
        CloseHandle(handle)


def _enum_windows() -> list[WindowInfo]:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    EnumWindows = user32.EnumWindows
    EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    GetWindowTextLengthW = user32.GetWindowTextLengthW
    GetWindowTextW = user32.GetWindowTextW
    GetClassNameW = user32.GetClassNameW
    IsWindowVisible = user32.IsWindowVisible
    GetWindowThreadProcessId = user32.GetWindowThreadProcessId

    windows: list[WindowInfo] = []

    def callback(hwnd: int, lparam: int) -> bool:
        if not IsWindowVisible(hwnd):
            return True

        title_len = GetWindowTextLengthW(hwnd)
        title_buf = ctypes.create_unicode_buffer(title_len + 1)
        GetWindowTextW(hwnd, title_buf, title_len + 1)

        class_buf = ctypes.create_unicode_buffer(256)
        GetClassNameW(hwnd, class_buf, 256)

        pid = wintypes.DWORD()
        GetWindowThreadProcessId(hwnd, ctypes.byref(pid))

        windows.append(
            WindowInfo(
                hwnd=int(hwnd),
                pid=int(pid.value),
                class_name=class_buf.value,
                title=title_buf.value,
                process_path=_query_process_path(int(pid.value)),
            )
        )
        return True

    EnumWindows(EnumWindowsProc(callback), 0)
    return windows


def _find_window(
    class_name: str,
    window_title: str,
    title_contains: str = "",
    pid: int | None = None,
) -> WindowInfo:
    candidates = _enum_windows()

    def match(item: WindowInfo) -> bool:
        if pid is not None and item.pid != pid:
            return False
        if class_name and item.class_name != class_name:
            return False
        if window_title and item.title == window_title:
            return True
        if title_contains and title_contains.lower() in item.title.lower():
            return True
        if not window_title and not title_contains:
            return True
        return False

    matched = [item for item in candidates if match(item)]
    if not matched and window_title:
        matched = [
            item
            for item in candidates
            if (pid is None or item.pid == pid)
            and (not class_name or item.class_name == class_name)
            and window_title.lower() in item.title.lower()
        ]

    if not matched:
        raise SystemExit(
            f"Window not found. class={class_name!r} title={window_title!r} "
            f"title_contains={title_contains!r} pid={pid!r}"
        )

    return matched[0]


def _get_client_bbox(hwnd: int) -> tuple[int, int, int, int]:
    user32 = ctypes.WinDLL("user32", use_last_error=True)

    GetClientRect = user32.GetClientRect
    GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    GetClientRect.restype = wintypes.BOOL

    ClientToScreen = user32.ClientToScreen
    ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    ClientToScreen.restype = wintypes.BOOL

    rect = wintypes.RECT()
    if not GetClientRect(hwnd, ctypes.byref(rect)):
        raise ctypes.WinError(ctypes.get_last_error())

    pt = wintypes.POINT(rect.left, rect.top)
    if not ClientToScreen(hwnd, ctypes.byref(pt)):
        raise ctypes.WinError(ctypes.get_last_error())
    left, top = int(pt.x), int(pt.y)

    pt = wintypes.POINT(rect.right, rect.bottom)
    if not ClientToScreen(hwnd, ctypes.byref(pt)):
        raise ctypes.WinError(ctypes.get_last_error())
    right, bottom = int(pt.x), int(pt.y)

    return left, top, right, bottom


def _get_client_size(hwnd: int) -> tuple[int, int]:
    left, top, right, bottom = _get_client_bbox(hwnd)
    return right - left, bottom - top


def _get_window_rect(hwnd: int) -> tuple[int, int, int, int]:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    GetWindowRect = user32.GetWindowRect
    GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    GetWindowRect.restype = wintypes.BOOL

    rect = wintypes.RECT()
    if not GetWindowRect(hwnd, ctypes.byref(rect)):
        raise ctypes.WinError(ctypes.get_last_error())
    return rect.left, rect.top, rect.right, rect.bottom


def _get_window_placement(hwnd: int) -> WindowPlacementSnapshot:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    GetWindowPlacement = user32.GetWindowPlacement
    GetWindowPlacement.argtypes = [wintypes.HWND, ctypes.POINTER(_WINDOWPLACEMENT)]
    GetWindowPlacement.restype = wintypes.BOOL

    placement = _WINDOWPLACEMENT()
    placement.length = ctypes.sizeof(_WINDOWPLACEMENT)
    if not GetWindowPlacement(hwnd, ctypes.byref(placement)):
        raise ctypes.WinError(ctypes.get_last_error())

    return WindowPlacementSnapshot(
        flags=int(placement.flags),
        show_cmd=int(placement.showCmd),
        min_position=(int(placement.ptMinPosition.x), int(placement.ptMinPosition.y)),
        max_position=(int(placement.ptMaxPosition.x), int(placement.ptMaxPosition.y)),
        normal_rect=(
            int(placement.rcNormalPosition.left),
            int(placement.rcNormalPosition.top),
            int(placement.rcNormalPosition.right),
            int(placement.rcNormalPosition.bottom),
        ),
    )


def _restore_window_placement(hwnd: int, snapshot: WindowPlacementSnapshot) -> None:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    SetWindowPlacement = user32.SetWindowPlacement
    SetWindowPlacement.argtypes = [wintypes.HWND, ctypes.POINTER(_WINDOWPLACEMENT)]
    SetWindowPlacement.restype = wintypes.BOOL

    placement = _WINDOWPLACEMENT()
    placement.length = ctypes.sizeof(_WINDOWPLACEMENT)
    placement.flags = int(snapshot.flags)
    placement.showCmd = int(snapshot.show_cmd)
    placement.ptMinPosition = wintypes.POINT(*snapshot.min_position)
    placement.ptMaxPosition = wintypes.POINT(*snapshot.max_position)
    placement.rcNormalPosition = wintypes.RECT(*snapshot.normal_rect)

    if not SetWindowPlacement(hwnd, ctypes.byref(placement)):
        raise ctypes.WinError(ctypes.get_last_error())

    time.sleep(0.5)


def _is_window_minimized(hwnd: int) -> bool:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    IsIconic = user32.IsIconic
    IsIconic.argtypes = [wintypes.HWND]
    IsIconic.restype = wintypes.BOOL
    return bool(IsIconic(hwnd))


def _is_window_maximized(hwnd: int) -> bool:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    IsZoomed = user32.IsZoomed
    IsZoomed.argtypes = [wintypes.HWND]
    IsZoomed.restype = wintypes.BOOL
    return bool(IsZoomed(hwnd))


def _restore_window(hwnd: int, activate: bool = True) -> None:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    ShowWindow = user32.ShowWindow
    ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    ShowWindow.restype = wintypes.BOOL

    SW_RESTORE = 9
    ShowWindow(hwnd, SW_RESTORE)
    if activate:
        _activate_window(hwnd, delay=0.8)
    else:
        time.sleep(0.8)


def _activate_window(hwnd: int, delay: float = 0.3) -> None:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    SetForegroundWindow = user32.SetForegroundWindow
    SetForegroundWindow.argtypes = [wintypes.HWND]
    SetForegroundWindow.restype = wintypes.BOOL

    BringWindowToTop = user32.BringWindowToTop
    BringWindowToTop.argtypes = [wintypes.HWND]
    BringWindowToTop.restype = wintypes.BOOL

    SetActiveWindow = user32.SetActiveWindow
    SetActiveWindow.argtypes = [wintypes.HWND]
    SetActiveWindow.restype = wintypes.HWND

    GetForegroundWindow = user32.GetForegroundWindow
    GetForegroundWindow.argtypes = []
    GetForegroundWindow.restype = wintypes.HWND

    GetWindowThreadProcessId = user32.GetWindowThreadProcessId
    GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    GetWindowThreadProcessId.restype = wintypes.DWORD

    AttachThreadInput = user32.AttachThreadInput
    AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
    AttachThreadInput.restype = wintypes.BOOL

    SetWindowPos = user32.SetWindowPos
    SetWindowPos.argtypes = [
        wintypes.HWND,
        wintypes.HWND,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
    ]
    SetWindowPos.restype = wintypes.BOOL

    GetCurrentThreadId = kernel32.GetCurrentThreadId
    GetCurrentThreadId.argtypes = []
    GetCurrentThreadId.restype = wintypes.DWORD

    SWP_NOMOVE = 0x0002
    SWP_NOSIZE = 0x0001
    HWND_TOPMOST = -1
    HWND_NOTOPMOST = -2

    foreground = GetForegroundWindow()
    current_thread = GetCurrentThreadId()
    target_thread = GetWindowThreadProcessId(hwnd, None)
    foreground_thread = GetWindowThreadProcessId(foreground, None) if foreground else 0

    attached = False
    if foreground_thread and foreground_thread != current_thread:
        attached = bool(AttachThreadInput(current_thread, foreground_thread, True))

    try:
        BringWindowToTop(hwnd)
        SetActiveWindow(hwnd)
        SetForegroundWindow(hwnd)
        SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE)
        SetWindowPos(hwnd, HWND_NOTOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE)
        BringWindowToTop(hwnd)
        SetForegroundWindow(hwnd)
    finally:
        if attached:
            AttachThreadInput(current_thread, foreground_thread, False)

    time.sleep(delay)


def _resize_window_client(
    hwnd: int,
    client_width: int,
    client_height: int,
    activate_on_restore: bool = True,
) -> tuple[int, int]:
    user32 = ctypes.WinDLL("user32", use_last_error=True)

    GetWindowLongW = user32.GetWindowLongW
    GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    GetWindowLongW.restype = ctypes.c_long

    AdjustWindowRectEx = user32.AdjustWindowRectEx
    AdjustWindowRectEx.argtypes = [
        ctypes.POINTER(wintypes.RECT),
        wintypes.DWORD,
        wintypes.BOOL,
        wintypes.DWORD,
    ]
    AdjustWindowRectEx.restype = wintypes.BOOL

    SetWindowPos = user32.SetWindowPos
    SetWindowPos.argtypes = [
        wintypes.HWND,
        wintypes.HWND,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
    ]
    SetWindowPos.restype = wintypes.BOOL

    if _is_window_minimized(hwnd) or _is_window_maximized(hwnd):
        _restore_window(hwnd, activate=activate_on_restore)

    left, top, right, bottom = _get_window_rect(hwnd)
    style = GetWindowLongW(hwnd, -16)  # GWL_STYLE
    exstyle = GetWindowLongW(hwnd, -20)  # GWL_EXSTYLE

    target = wintypes.RECT(0, 0, client_width, client_height)
    if not AdjustWindowRectEx(ctypes.byref(target), style, False, exstyle):
        raise ctypes.WinError(ctypes.get_last_error())

    SWP_NOZORDER = 0x0004
    SWP_NOACTIVATE = 0x0010
    outer_width = target.right - target.left
    outer_height = target.bottom - target.top

    for _ in range(4):
        if not SetWindowPos(hwnd, None, left, top, outer_width, outer_height, SWP_NOZORDER | SWP_NOACTIVATE):
            raise ctypes.WinError(ctypes.get_last_error())
        time.sleep(0.5)

        actual_width, actual_height = _get_client_size(hwnd)
        delta_width = client_width - actual_width
        delta_height = client_height - actual_height
        if delta_width == 0 and delta_height == 0:
            return actual_width, actual_height

        outer_width += delta_width
        outer_height += delta_height

    return _get_client_size(hwnd)


def _capture_with_desktop(hwnd: int) -> Image.Image:
    _activate_window(hwnd)
    bbox = _get_client_bbox(hwnd)
    img = ImageGrab.grab(bbox=bbox)
    if img.width <= 0 or img.height <= 0:
        raise RuntimeError(
            f"Capture failed: client area is empty. bbox={bbox}. "
            "Please ensure the game window is visible and not minimized."
        )
    return img


def _capture_with_maa(hwnd: int, short_side: int, screencap_method: str) -> Image.Image:
    controller = Win32Controller(
        hwnd,
        int(MAA_SCREENCAP_METHODS[screencap_method]),
        int(MaaWin32InputMethodEnum.PostMessage),
        int(MaaWin32InputMethodEnum.PostMessage),
    )
    controller.set_screenshot_target_short_side(short_side)
    connect_job = controller.post_connection()
    connect_job.wait()
    if not connect_job.succeeded:
        raise RuntimeError("MAA controller connection failed")

    shot_job = controller.post_screencap()
    shot_job.wait()
    if not shot_job.succeeded:
        raise RuntimeError("MAA background screencap failed")

    return Image.fromarray(shot_job.get())


def _scale_to_short_side(img: Image.Image, short_side: int) -> Image.Image:
    w, h = img.size
    cur_short = min(w, h)
    if cur_short == short_side:
        return img
    scale = short_side / float(cur_short)
    nw, nh = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
    return img.resize((nw, nh), Image.BILINEAR)


def _resolve_presets(preset_args: list[str]) -> list[CropPreset]:
    if not preset_args:
        return []

    names: list[str] = []
    for name in preset_args:
        if name == "all":
            names.extend(PRESETS.keys())
        else:
            names.append(name)

    ordered_unique: list[str] = []
    for name in names:
        if name not in ordered_unique:
            ordered_unique.append(name)

    return [PRESETS[name] for name in ordered_unique]


def _crop_scaled_image(
    scaled_img: Image.Image,
    roi: tuple[int, int, int, int],
) -> Image.Image:
    x, y, w, h = roi
    return scaled_img.crop((x, y, x + w, y + h))


def _fit_image(img: Image.Image, box: tuple[int, int]) -> Image.Image:
    canvas = Image.new("RGB", box, color=(30, 30, 30))
    fitted = img.copy()
    fitted.thumbnail(box, Image.BILINEAR)
    paste_x = (box[0] - fitted.width) // 2
    paste_y = (box[1] - fitted.height) // 2
    canvas.paste(fitted, (paste_x, paste_y))
    return canvas


def _build_compare_sheet(
    crop_img: Image.Image,
    preset: CropPreset,
    template_dir: Path,
    out_path: Path,
) -> list[str]:
    template_paths = [template_dir / name for name in preset.templates if (template_dir / name).exists()]
    if not template_paths:
        return []

    thumb_size = (220, 160)
    margin = 16
    header_h = 32
    columns = 1 + len(template_paths)
    canvas_w = columns * thumb_size[0] + (columns + 1) * margin
    canvas_h = thumb_size[1] + margin * 2 + header_h
    canvas = Image.new("RGB", (canvas_w, canvas_h), color=(18, 18, 18))
    draw = ImageDraw.Draw(canvas)

    draw.text((margin, 8), f"{preset.name}: crop vs mobile templates", fill=(235, 235, 235))
    x = margin
    y = margin + header_h

    crop_thumb = _fit_image(crop_img, thumb_size)
    canvas.paste(crop_thumb, (x, y))
    draw.text((x, y + thumb_size[1] + 2), "PC crop", fill=(210, 210, 210))
    x += thumb_size[0] + margin

    used_templates: list[str] = []
    for template_path in template_paths:
        tpl_img = Image.open(template_path).convert("RGB")
        tpl_thumb = _fit_image(tpl_img, thumb_size)
        canvas.paste(tpl_thumb, (x, y))
        draw.text((x, y + thumb_size[1] + 2), template_path.name, fill=(210, 210, 210))
        used_templates.append(str(template_path.as_posix()))
        x += thumb_size[0] + margin

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    return used_templates


def _save_manifest(out_path: Path, payload: dict) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _default_prefix(tag: str, ts: str) -> str:
    return f"{tag}_{ts}" if tag else ts


def _list_python_processes() -> list[dict]:
    command = [
        "powershell",
        "-NoProfile",
        "-Command",
        (
            "Get-CimInstance Win32_Process "
            "| Where-Object { $_.Name -match '^(python|pythonw)(\\.exe)?$' } "
            "| Select-Object ProcessId, Name, CommandLine "
            "| ConvertTo-Json -Compress"
        ),
    ]
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode != 0:
        return []

    payload = (result.stdout or "").strip()
    if not payload:
        return []

    parsed = json.loads(payload)
    if isinstance(parsed, dict):
        return [parsed]
    if isinstance(parsed, list):
        return [item for item in parsed if isinstance(item, dict)]
    return []


def find_competing_automation_processes(
    current_pid: int | None = None,
    script_paths: tuple[str, ...] = _AUTOMATION_SCRIPT_NAMES,
) -> list[dict]:
    normalized_targets = tuple(path.replace("/", "\\").lower() for path in script_paths)
    competitors: list[dict] = []
    for item in _list_python_processes():
        pid = int(item.get("ProcessId") or 0)
        if pid <= 0 or (current_pid is not None and pid == current_pid):
            continue

        command_line = str(item.get("CommandLine") or "")
        normalized_command = command_line.replace("/", "\\").lower()
        matched_script = next(
            (script for script in normalized_targets if script in normalized_command),
            "",
        )
        if not matched_script:
            continue

        competitors.append(
            {
                "pid": pid,
                "name": str(item.get("Name") or ""),
                "script": Path(matched_script).name,
                "command_line": command_line.strip(),
            }
        )
    return competitors


def warn_if_competing_automation_processes(current_pid: int | None = None) -> None:
    try:
        competitors = find_competing_automation_processes(current_pid=current_pid)
    except Exception as exc:
        print(f"automation preflight: failed to inspect competing processes: {exc}")
        return

    if not competitors:
        return

    print(
        "automation preflight: detected other MFABD2 PC automation processes; "
        "they may resize the BD2 window or steal input during this run."
    )
    for item in competitors:
        summary = f"pid={item['pid']} script={item['script']}"
        command_line = item.get("command_line") or ""
        if command_line:
            summary += f" cmd={command_line}"
        print(summary)


def main() -> None:
    dpi_mode = _enable_dpi_awareness()

    ap = argparse.ArgumentParser(description="Capture BrownDust II PC window (client area).")
    ap.add_argument("--class", dest="class_name", default="UnityWndClass")
    ap.add_argument("--title", dest="window_title", default="BrownDust II")
    ap.add_argument("--title-contains", default="")
    ap.add_argument("--pid", type=int, default=None)
    ap.add_argument("--list-windows", action="store_true")
    ap.add_argument("--out-dir", default=str(Path("docs/pc/screenshots")))
    ap.add_argument("--scale-short-side", type=int, default=720)
    ap.add_argument(
        "--backend",
        choices=["auto", "maa", "desktop"],
        default="auto",
        help="Capture backend: auto prefers Maa Win32 background screencap; desktop / desktop fallback require --allow-foreground.",
    )
    ap.add_argument(
        "--maa-screencap",
        choices=sorted(MAA_SCREENCAP_METHODS),
        default="framepool",
        help="Win32 screencap backend used when --backend is auto/maa.",
    )
    ap.add_argument(
        "--force-720p",
        dest="force_720p",
        action="store_true",
        default=True,
        help="Resize the game window client area to 1280x720 before capture (default: enabled).",
    )
    ap.add_argument(
        "--no-force-720p",
        dest="force_720p",
        action="store_false",
        help="Keep the current game client size before capture.",
    )
    ap.add_argument("--force-client-size", nargs=2, type=int, metavar=("WIDTH", "HEIGHT"))
    ap.add_argument("--tag", default="")
    ap.add_argument("--crop", nargs=4, type=int, metavar=("X", "Y", "W", "H"))
    ap.add_argument("--crop-out", default="")
    ap.add_argument("--preset", action="append", choices=["all", *PRESETS.keys()])
    ap.add_argument("--template-dir", default=str(Path("assets/resource/image")))
    ap.add_argument("--compare-templates", action="store_true")
    ap.add_argument(
        "--allow-foreground",
        action="store_true",
        help="Allow foreground activation / desktop fallback. By default, only background MAA capture is permitted.",
    )
    ap.add_argument(
        "--restore-window",
        dest="restore_window",
        action="store_true",
        default=True,
        help="Restore the original window placement after capture exits (default: enabled).",
    )
    ap.add_argument(
        "--no-restore-window",
        dest="restore_window",
        action="store_false",
        help="Keep any temporary window restoration/resize changes after capture.",
    )
    args = ap.parse_args()

    if args.list_windows:
        for item in _enum_windows():
            if item.title or item.class_name == "UnityWndClass":
                print(
                    f"hwnd={item.hwnd} pid={item.pid} class={item.class_name!r} "
                    f"title={item.title!r} path={item.process_path!r}"
                )
        return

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

    effective_backend = args.backend
    if effective_backend == "auto":
        effective_backend = "maa"
    if effective_backend == "desktop" and not args.allow_foreground:
        raise SystemExit(
            "Desktop capture activates the game window. "
            "Use the default background MAA backend, or pass --allow-foreground if you explicitly want desktop capture."
        )

    try:
        if _is_window_minimized(window.hwnd):
            print("window is minimized; restoring it before capture...")
            _restore_window(window.hwnd, activate=effective_backend == "desktop")

        if requested_client_size is not None:
            before_size = _get_client_size(window.hwnd)
            after_size = _resize_window_client(
                window.hwnd,
                requested_client_size[0],
                requested_client_size[1],
                activate_on_restore=effective_backend == "desktop",
            )
            print(
                "client resize: "
                f"before={before_size[0]}x{before_size[1]} "
                f"requested={requested_client_size[0]}x{requested_client_size[1]} "
                f"after={after_size[0]}x{after_size[1]}"
            )

        capture_backend = effective_backend
        try:
            if effective_backend == "maa":
                img = _capture_with_maa(window.hwnd, args.scale_short_side, args.maa_screencap)
            else:
                img = _capture_with_desktop(window.hwnd)
        except Exception as exc:
            if args.backend != "auto":
                raise
            if not args.allow_foreground:
                raise RuntimeError(
                    "MAA background capture unavailable and desktop fallback is disabled "
                    "to avoid foreground activation."
                ) from exc
            print(f"maa backend unavailable, fallback to desktop capture: {exc}")
            capture_backend = "desktop"
            img = _capture_with_desktop(window.hwnd)

        out_dir = Path(args.out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        ts = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        prefix = _default_prefix(args.tag, ts)

        raw_path = out_dir / f"{prefix}_raw.png"
        img.save(raw_path)

        scaled = img if capture_backend == "maa" else _scale_to_short_side(img, args.scale_short_side)
        scaled_path = out_dir / f"{prefix}_scaled_{args.scale_short_side}.png"
        scaled.save(scaled_path)

        print(f"window hwnd={window.hwnd} pid={window.pid} class={window.class_name!r} title={window.title!r}")
        if window.process_path:
            print(f"process path: {window.process_path}")
        print(f"dpi awareness: {dpi_mode}")
        print(f"saved raw: {raw_path} size={img.size}")
        print(f"saved scaled: {scaled_path} size={scaled.size}")

        manifest: dict = {
            "timestamp": ts,
            "tag": args.tag,
            "window": {
                "hwnd": window.hwnd,
                "pid": window.pid,
                "class_name": window.class_name,
                "title": window.title,
                "process_path": window.process_path,
            },
            "capture": {
                "backend": capture_backend,
                "maa_screencap": args.maa_screencap if capture_backend == "maa" else "",
                "dpi_awareness": dpi_mode,
                "bbox": list(_get_client_bbox(window.hwnd)),
                "raw_size": list(img.size),
                "scaled_size": list(scaled.size),
                "scale_short_side": args.scale_short_side,
                "requested_client_size": list(requested_client_size) if requested_client_size else None,
                "raw_path": raw_path.as_posix(),
                "scaled_path": scaled_path.as_posix(),
            },
            "crops": [],
        }

        if args.crop:
            x, y, w, h = args.crop
            crop_img = _crop_scaled_image(scaled, (x, y, w, h))
            crop_out = Path(args.crop_out) if args.crop_out else (out_dir / f"{prefix}_crop_{x}_{y}_{w}_{h}.png")
            crop_out.parent.mkdir(parents=True, exist_ok=True)
            crop_img.save(crop_out)
            manifest["crops"].append(
                {
                    "name": "manual_crop",
                    "roi": [x, y, w, h],
                    "crop_path": crop_out.as_posix(),
                }
            )
            print(f"saved crop: {crop_out} size={crop_img.size}")

        for preset in _resolve_presets(args.preset or []):
            crop_img = _crop_scaled_image(scaled, preset.roi)
            crop_path = out_dir / f"{prefix}_{preset.name}.png"
            crop_path.parent.mkdir(parents=True, exist_ok=True)
            crop_img.save(crop_path)

            crop_record = {
                "name": preset.name,
                "roi": list(preset.roi),
                "note": preset.note,
                "crop_path": crop_path.as_posix(),
                "templates": list(preset.templates),
                "compare_sheet_path": "",
                "templates_found": [],
            }

            print(f"saved preset crop: {crop_path} roi={preset.roi}")

            if args.compare_templates and preset.templates:
                compare_path = out_dir / f"{prefix}_{preset.name}_compare.png"
                found_templates = _build_compare_sheet(
                    crop_img=crop_img,
                    preset=preset,
                    template_dir=Path(args.template_dir),
                    out_path=compare_path,
                )
                if found_templates:
                    crop_record["compare_sheet_path"] = compare_path.as_posix()
                    crop_record["templates_found"] = found_templates
                    print(f"saved compare sheet: {compare_path}")

            manifest["crops"].append(crop_record)

        manifest_path = out_dir / f"{prefix}_manifest.json"
        _save_manifest(manifest_path, manifest)
        print(f"saved manifest: {manifest_path}")
    finally:
        if original_window_placement is not None:
            try:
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
            except Exception as exc:
                print(f"window restore failed: {exc}", file=sys.stderr)


if __name__ == "__main__":
    main()
