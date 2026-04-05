import ctypes
import json
import os
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path
import numpy as np
from maa.agent.agent_server import AgentServer
from maa.controller import Win32Controller
from maa.custom_action import CustomAction
from maa.context import Context
from maa.define import MaaWin32InputMethodEnum, MaaWin32ScreencapMethodEnum
import utils
from utils import pc_window


_CLICK_INPUT_METHODS = {
    "controller_post": MaaWin32InputMethodEnum.PostMessage,
    "controller_send": MaaWin32InputMethodEnum.SendMessage,
    "controller_post_cursor": MaaWin32InputMethodEnum.PostMessageWithCursorPos,
    "controller_send_cursor": MaaWin32InputMethodEnum.SendMessageWithCursorPos,
    "controller_postthread": MaaWin32InputMethodEnum.PostThreadMessage,
}

# ==============================================================================
# 📜 智能滑动控制器 (SmartScroller - 代理节点模式)
# ==============================================================================
# [功能概述]
# 执行单次列表滑动，并通过前后 ROI区域的 视觉比对判断列表是否触底。
#
# [核心机制: 代理执行]
# 本动作不直接操作底层控制器，而是动态覆写并调用一个 MFA 原生 Swipe 节点。
# 优势：完美继承 MFA 底层的拟人化曲线、惯性保持 (end_hold) 及防封特性。
#
# [返回值逻辑]
# True  : 画面发生变化 (滑动成功) -> 列表未到底 -> Pipeline 应流转回本节点继续执行
# False : 画面静止 (确认触底)     -> 列表已到底 -> Pipeline 应触发 on_error 跳出循环
# ==============================================================================
# JSON 参数 
# "action": "Custom",
# "custom_action": "SmartSwipe",
# "custom_action_param": 
# {
#     "proxy_node": "Custom_Proxy_Swipe", // [必填] 工具人节点的名称"Custom_Proxy_Swipe"
#     "action": "Swipe",            // [必填] 预节点里或者这里写一下，别忘了。
#     "begin": [x, y, w, h],        // [必填] 滑动起点区域(需在 JSON 中预定义一个空的 Swipe 节点) //（原生）
#     "end": [x, y, w, h],          // [必填] 滑动终点区域                                   //（原生）
#     "detect_roi": [x, y, w, h],   // [必填] 视觉检测区域(用于判断画面变化)                  //（custom核心）

#     "duration": 500,              // [选填] 滑动耗时                                       //（原生）
#     "end_hold": 1000,             // [选填] 保持时间(消除滑动惯性，防止列表飞得太远)          //（原生）
#     "settle_delay": 500,          // [选填] 松手后再截图前的额外等待 (UI回弹)                //（custom）

#     "retry_times": 1,             // [选填] 确认重试次数。发现画面没动时，额外重试 N 次以排除卡顿 //（custom）
#     "threshold": 3.0              // [选填] D差异阈值 (0~255)。越小越严格，默认 3.0 过滤渲染噪点  //（custom）
# }
# ==============================================================================
# 参数详解:
# 1. detect_roi: [x, y, w, h]
#    x, y: 左上角坐标
#    w, h: 区域的【宽度】和【高度】 (不是右下角坐标！)
#    例如: [100, 100, 50, 50] 代表从 (100,100) 到 (150,150) 的区域
#
# 2. threshold: 差异阈值 (0~255)
#    算法计算的是“平均像素差异”(Mean Absolute Difference)，范围 0.0 ~ 255.0。
#    - 0.0 : 绝对静止 (两张图二进制级一致)
#    - 1.0~3.0 : 视觉静止 (允许渲染噪点、光影微变) -> 推荐默认值 3.0
#    - > 5.0 : 画面发生位移
#    注意：这与 TemplateMatch(0~1) 的逻辑完全相反！这里是越小越相似。
#
# 3. 循环次数说明
#    总执行次数 = 1 (初始滑动) + retry_times (确认重试)
#    例：设置 retry_times=2，若一直滑不动，脚本会总共执行 3 次动作后才返回 False。
# ==============================================================================

class _VisualDiffMixin:
    _HELPER_TIMEOUT_SECONDS = 15
    _ALLOW_INTRUSIVE_ENV = "MFABD2_PC_ALLOW_INTRUSIVE_INPUT"
    _PREFER_INTRUSIVE_ENV = "MFABD2_PC_PREFER_INTRUSIVE_INPUT"
    _LENIENT_VERIFY_ENV = "MFABD2_PC_LENIENT_VERIFY"
    _CLIENT_GUARD_ENV = "MFABD2_PC_GUARD_CLIENT_SIZE"
    _CLIENT_GUARD_WIDTH_ENV = "MFABD2_PC_GUARD_CLIENT_WIDTH"
    _CLIENT_GUARD_HEIGHT_ENV = "MFABD2_PC_GUARD_CLIENT_HEIGHT"

    def _load_params(self, argv: CustomAction.RunArg, action_name: str) -> dict:
        if not argv.custom_action_param:
            utils.mfaalog.error(f"[Py] {action_name} 缺少参数")
            return {}

        if isinstance(argv.custom_action_param, dict):
            return argv.custom_action_param

        return json.loads(str(argv.custom_action_param).strip())

    def _resolve_click_target(
        self,
        argv: CustomAction.RunArg,
        params: dict,
        action_name: str,
    ) -> list[int] | None:
        target_mode = str(params.get("target_mode", "")).strip().lower()
        target = params.get("target")
        target_offset = params.get("target_offset", [0, 0])

        if not isinstance(target_offset, (list, tuple)) or len(target_offset) < 2:
            target_offset = [0, 0]

        offset_x = int(target_offset[0])
        offset_y = int(target_offset[1])

        use_reco_box = target_mode == "reco_box_center" or (
            target is None and argv.box and getattr(argv.box, "w", 0) > 0
        )
        if use_reco_box:
            box = argv.box
            if not box:
                utils.mfaalog.error(f"[Py] {action_name} target_mode=reco_box_center 但没有识别框")
                return None

            width = int(getattr(box, "w", getattr(box, "width", 0)))
            height = int(getattr(box, "h", getattr(box, "height", 0)))
            if width <= 0 or height <= 0:
                utils.mfaalog.error(f"[Py] {action_name} target_mode=reco_box_center 但识别框无效")
                return None

            center_x = int(box.x + width / 2) + offset_x
            center_y = int(box.y + height / 2) + offset_y
            return [center_x, center_y]

        if isinstance(target, (list, tuple)) and len(target) >= 2:
            return [int(target[0]) + offset_x, int(target[1]) + offset_y]

        utils.mfaalog.error(f"[Py] {action_name} missing target")
        return None

    def _resolve_swipe_areas(
        self,
        argv: CustomAction.RunArg,
        params: dict,
        action_name: str,
    ) -> tuple[list[int] | None, list[int] | None]:
        begin_area = params.get("begin")
        end_area = params.get("end")

        align_x = self._coerce_bool(params.get("align_x_to_reco_box"), default=False)
        align_y = self._coerce_bool(params.get("align_y_to_reco_box"), default=False)
        if not (align_x or align_y):
            return begin_area, end_area

        box = argv.box
        if not box:
            utils.mfaalog.error(f"[Py] {action_name} requires reco box alignment but no reco box is available")
            return None, None

        width = int(getattr(box, "w", getattr(box, "width", 0)))
        height = int(getattr(box, "h", getattr(box, "height", 0)))
        if width <= 0 or height <= 0:
            utils.mfaalog.error(f"[Py] {action_name} requires reco box alignment but reco box is invalid")
            return None, None

        target_offset = params.get("target_offset", [0, 0])
        if not isinstance(target_offset, (list, tuple)) or len(target_offset) < 2:
            target_offset = [0, 0]

        anchor_x = int(box.x + width / 2) + int(target_offset[0])
        anchor_y = int(box.y + height / 2) + int(target_offset[1])

        def _apply(area):
            if not isinstance(area, (list, tuple)) or len(area) < 2:
                return None
            resolved = [int(v) for v in area]
            if align_x:
                resolved[0] = anchor_x
            if align_y:
                resolved[1] = anchor_y
            return resolved

        resolved_begin = _apply(begin_area)
        resolved_end = _apply(end_area)
        if resolved_begin is None or resolved_end is None:
            utils.mfaalog.error(f"[Py] {action_name} missing begin/end while resolving reco-box-aligned swipe")
            return None, None

        return resolved_begin, resolved_end

    def _capture_frame(self, context: Context):
        job = context.tasker.controller.post_screencap()
        job.wait()
        if not job.succeeded:
            utils.mfaalog.error("[Py] 截图作业失败")
            return None
        return job.get()

    def _coerce_bool(self, value, default: bool = False) -> bool:
        if value is None:
            return default
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return value != 0
        text = str(value).strip().lower()
        if text in {"1", "true", "yes", "y", "on"}:
            return True
        if text in {"0", "false", "no", "n", "off", ""}:
            return False
        return default

    def _resolve_allow_intrusive(self, params: dict | None = None) -> bool:
        if isinstance(params, dict) and "allow_intrusive" in params:
            return self._coerce_bool(params.get("allow_intrusive"), default=False)
        return self._coerce_bool(os.getenv(self._ALLOW_INTRUSIVE_ENV), default=False)

    def _resolve_prefer_intrusive(self, params: dict | None = None) -> bool:
        if isinstance(params, dict) and "prefer_intrusive" in params:
            return self._coerce_bool(params.get("prefer_intrusive"), default=False)
        return self._coerce_bool(os.getenv(self._PREFER_INTRUSIVE_ENV), default=False)

    def _resolve_lenient_verify(self, params: dict | None = None) -> bool:
        if isinstance(params, dict) and "lenient_verify" in params:
            return self._coerce_bool(params.get("lenient_verify"), default=False)
        return self._coerce_bool(os.getenv(self._LENIENT_VERIFY_ENV), default=False)

    def _resolve_guard_client_size(self, params: dict | None = None) -> bool:
        if isinstance(params, dict) and "guard_client_size" in params:
            return self._coerce_bool(params.get("guard_client_size"), default=False)
        return self._coerce_bool(os.getenv(self._CLIENT_GUARD_ENV), default=False)

    def _resolve_guard_client_dimensions(self, short_side: int) -> tuple[int, int]:
        width = os.getenv(self._CLIENT_GUARD_WIDTH_ENV)
        height = os.getenv(self._CLIENT_GUARD_HEIGHT_ENV)
        if width and height:
            try:
                resolved_width = int(width)
                resolved_height = int(height)
            except ValueError:
                resolved_width = 0
                resolved_height = 0
            if resolved_width > 0 and resolved_height > 0:
                return resolved_width, resolved_height
        return pc_window.expected_client_size(short_side)

    def _is_intrusive_click_strategy(self, strategy: str) -> bool:
        # MAA controller *_cursor modes carry cursor coordinates without moving the
        # hardware pointer. Keep only legacy cursor injection / real pointer paths
        # behind the intrusive gate.
        return strategy in {"cursor_post", "cursor_send", "real", "seize"}

    def _is_intrusive_controller_mode(self, mode: str) -> bool:
        # MAA post_cursor/send_cursor swipe modes do not physically move the mouse.
        return mode == "seize"

    def _resolve_click_strategies(
        self,
        params: dict,
        allow_intrusive: bool,
        prefer_intrusive: bool,
    ) -> list[str]:
        strategies = params.get(
            "strategies",
            [
                "message_post",
                "controller_postthread",
                "controller_post",
                "controller_post_cursor",
            ],
        )
        if not isinstance(strategies, (list, tuple)) or not strategies:
            return []

        resolved = [str(strategy) for strategy in strategies]
        if not (allow_intrusive and prefer_intrusive):
            return resolved

        for strategy in [
            "controller_post_cursor",
            "controller_send_cursor",
            "cursor_post",
            "cursor_send",
            "real",
        ]:
            if strategy not in resolved:
                resolved.append(strategy)

        intrusive = [
            strategy for strategy in resolved if self._is_intrusive_click_strategy(strategy)
        ]
        safe = [
            strategy for strategy in resolved if not self._is_intrusive_click_strategy(strategy)
        ]
        if intrusive and safe:
            utils.mfaalog.info(
                "[Py] SmartClick prefer_intrusive enabled; promoting intrusive strategies to the front"
            )
        return intrusive + safe

    def _resolve_scroll_controller_mode(
        self,
        params: dict,
        allow_intrusive: bool,
        prefer_intrusive: bool,
    ) -> str:
        controller_mode = str(params.get("controller_mode", "post_cursor"))
        if not (allow_intrusive and prefer_intrusive):
            return controller_mode

        intrusive_mode = str(params.get("intrusive_controller_mode", "post_cursor"))
        if not self._is_intrusive_controller_mode(controller_mode):
            utils.mfaalog.info(
                "[Py] SmartScroll prefer_intrusive enabled; overriding controller_mode "
                f"{controller_mode} -> {intrusive_mode}"
            )
            return intrusive_mode
        return controller_mode

    def _recognition_hit(self, context: Context, node_name: str, screenshot) -> bool:
        try:
            result = context.run_recognition(node_name, screenshot)
        except Exception as exc:
            utils.mfaalog.warning(f"[Py] recognition check failed for {node_name}: {exc}")
            return False
        return bool(getattr(result, "hit", False))

    def _verify_after_action(
        self,
        context: Context,
        screenshot,
        verify_hit_any,
        verify_hit_all,
        verify_miss_all,
    ) -> bool | None:
        has_rules = bool(verify_hit_any or verify_hit_all or verify_miss_all)
        if not has_rules:
            return None

        any_ok = True
        if verify_hit_any:
            any_ok = any(
                self._recognition_hit(context, node_name, screenshot)
                for node_name in verify_hit_any
            )

        all_ok = all(
            self._recognition_hit(context, node_name, screenshot)
            for node_name in verify_hit_all
        )
        miss_ok = all(
            not self._recognition_hit(context, node_name, screenshot)
            for node_name in verify_miss_all
        )
        return any_ok and all_ok and miss_ok

    def _resolve_pc_hwnd(self) -> int | None:
        hwnd = pc_window.find_bd2_hwnd()
        if hwnd is None:
            utils.mfaalog.error("[Py] 未找到 BrownDust II 窗口句柄")
            return None
        return hwnd

    def _run_cursor_pos_swipe(
        self,
        begin_area,
        end_area,
        duration: int,
        short_side: int,
    ) -> bool:
        hwnd = self._resolve_pc_hwnd()
        if hwnd is None:
            return False

        controller = Win32Controller(
            hwnd,
            int(MaaWin32ScreencapMethodEnum.FramePool),
            int(MaaWin32InputMethodEnum.PostMessageWithCursorPos),
            int(MaaWin32InputMethodEnum.PostMessage),
        )
        controller.set_screenshot_target_short_side(short_side)

        connect_job = controller.post_connection()
        connect_job.wait()
        if not connect_job.succeeded:
            utils.mfaalog.error("[Py] SmartScroll 临时控制器连接失败")
            return False

        x1, y1 = int(begin_area[0]), int(begin_area[1])
        x2, y2 = int(end_area[0]), int(end_area[1])
        swipe_job = controller.post_swipe(x1, y1, x2, y2, duration)
        swipe_job.wait()
        if not swipe_job.succeeded:
            utils.mfaalog.warning(
                f"[Py] SmartScroll 游标定位滑动失败: begin=({x1},{y1}) end=({x2},{y2}) duration={duration}"
            )
            return False
        return True

    def _get_client_size(self, hwnd: int) -> tuple[int, int] | None:
        size = pc_window.get_client_size(hwnd)
        if size is None:
            utils.mfaalog.warning("[Py] SmartClick failed to query client size")
            return None
        return size

    def _ensure_pc_client_size(
        self,
        short_side: int,
        params: dict | None = None,
        action_name: str = "PC action",
    ) -> bool:
        if not self._resolve_guard_client_size(params):
            return True

        hwnd = self._resolve_pc_hwnd()
        if hwnd is None:
            return False

        expected_width, expected_height = self._resolve_guard_client_dimensions(short_side)
        resized = pc_window.ensure_client_size(
            hwnd,
            expected_width,
            expected_height,
            activate_on_restore=False,
            reason=f" ({action_name})",
        )
        if resized is None:
            utils.mfaalog.warning(
                f"[Py] {action_name} client-size guard failed: "
                f"expected={expected_width}x{expected_height}"
            )
            return False
        return True

    def _scaled_to_client_point(
        self,
        target,
        short_side: int,
    ) -> tuple[int, int] | None:
        hwnd = self._resolve_pc_hwnd()
        if hwnd is None:
            return None

        client_size = self._get_client_size(hwnd)
        if client_size is None:
            return None

        client_width, client_height = client_size
        baseline_height = max(1, int(short_side))
        baseline_width = max(1, int(round(baseline_height * 16 / 9)))
        x = round(int(target[0]) * client_width / baseline_width)
        y = round(int(target[1]) * client_height / baseline_height)
        return x, y

    def _run_message_click(
        self,
        target,
        short_side: int,
        use_send: bool,
    ) -> bool:
        hwnd = self._resolve_pc_hwnd()
        if hwnd is None:
            return False

        client_point = self._scaled_to_client_point(target, short_side)
        if client_point is None:
            return False

        x, y = client_point
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        fn = user32.SendMessageW if use_send else user32.PostMessageW
        fn.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        fn.restype = wintypes.LPARAM if use_send else wintypes.BOOL

        wm_mousemove = 0x0200
        wm_lbuttondown = 0x0201
        wm_lbuttonup = 0x0202
        mk_lbutton = 0x0001
        lparam = (y << 16) | (x & 0xFFFF)

        try:
            if use_send:
                fn(hwnd, wm_mousemove, 0, lparam)
                fn(hwnd, wm_lbuttondown, mk_lbutton, lparam)
                fn(hwnd, wm_lbuttonup, 0, lparam)
            else:
                if not fn(hwnd, wm_mousemove, 0, lparam):
                    raise ctypes.WinError(ctypes.get_last_error())
                if not fn(hwnd, wm_lbuttondown, mk_lbutton, lparam):
                    raise ctypes.WinError(ctypes.get_last_error())
                if not fn(hwnd, wm_lbuttonup, 0, lparam):
                    raise ctypes.WinError(ctypes.get_last_error())
        except Exception as exc:
            mode = "SendMessage" if use_send else "PostMessage"
            utils.mfaalog.warning(f"[Py] SmartClick {mode} failed: {exc}")
            return False

        return True

    def _client_to_screen(
        self,
        hwnd: int,
        x: int,
        y: int,
    ) -> tuple[int, int] | None:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        client_to_screen = user32.ClientToScreen
        client_to_screen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
        client_to_screen.restype = wintypes.BOOL

        point = wintypes.POINT(x, y)
        if not client_to_screen(hwnd, ctypes.byref(point)):
            utils.mfaalog.warning("[Py] SmartClick failed to convert client coords to screen coords")
            return None

        return int(point.x), int(point.y)

    def _dispatch_left_click(
        self,
        press_ms: int,
    ) -> None:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        mouse_event = user32.mouse_event
        mouse_event.argtypes = [
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.DWORD,
            ctypes.c_size_t,
        ]
        mouse_event.restype = None

        mouseeventf_leftdown = 0x0002
        mouseeventf_leftup = 0x0004

        mouse_event(mouseeventf_leftdown, 0, 0, 0, 0)
        time.sleep(max(0, int(press_ms)) / 1000.0)
        mouse_event(mouseeventf_leftup, 0, 0, 0, 0)

    def _activate_window(
        self,
        hwnd: int,
        delay_ms: int = 300,
    ) -> None:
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

        if delay_ms > 0:
            time.sleep(delay_ms / 1000.0)

    def _run_cursor_message_click(
        self,
        target,
        short_side: int,
        use_send: bool,
    ) -> bool:
        hwnd = self._resolve_pc_hwnd()
        if hwnd is None:
            return False

        client_point = self._scaled_to_client_point(target, short_side)
        if client_point is None:
            return False

        screen_point = self._client_to_screen(hwnd, client_point[0], client_point[1])
        if screen_point is None:
            return False

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        set_cursor_pos = user32.SetCursorPos
        set_cursor_pos.argtypes = [ctypes.c_int, ctypes.c_int]
        set_cursor_pos.restype = wintypes.BOOL
        get_cursor_pos = user32.GetCursorPos
        get_cursor_pos.argtypes = [ctypes.POINTER(wintypes.POINT)]
        get_cursor_pos.restype = wintypes.BOOL

        previous = wintypes.POINT()
        if not get_cursor_pos(ctypes.byref(previous)):
            utils.mfaalog.warning("[Py] SmartClick failed to read current cursor position")
            return False

        if not set_cursor_pos(screen_point[0], screen_point[1]):
            utils.mfaalog.warning("[Py] SmartClick failed to move cursor for fallback click")
            return False

        try:
            time.sleep(0.015)
            return self._run_message_click(target=target, short_side=short_side, use_send=use_send)
        finally:
            time.sleep(0.015)
            set_cursor_pos(previous.x, previous.y)

    def _run_real_click(
        self,
        target,
        short_side: int,
        *,
        activate_wait_ms: int = 80,
        hover_ms: int = 0,
        press_ms: int = 30,
        post_click_wait_ms: int = 50,
        restore_cursor: bool = True,
    ) -> bool:
        hwnd = self._resolve_pc_hwnd()
        if hwnd is None:
            return False

        client_point = self._scaled_to_client_point(target, short_side)
        if client_point is None:
            return False

        screen_point = self._client_to_screen(hwnd, client_point[0], client_point[1])
        if screen_point is None:
            return False

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        set_foreground_window = user32.SetForegroundWindow
        set_foreground_window.argtypes = [wintypes.HWND]
        set_foreground_window.restype = wintypes.BOOL
        set_cursor_pos = user32.SetCursorPos
        set_cursor_pos.argtypes = [ctypes.c_int, ctypes.c_int]
        set_cursor_pos.restype = wintypes.BOOL
        get_cursor_pos = user32.GetCursorPos
        get_cursor_pos.argtypes = [ctypes.POINTER(wintypes.POINT)]
        get_cursor_pos.restype = wintypes.BOOL

        previous = wintypes.POINT()
        if not get_cursor_pos(ctypes.byref(previous)):
            utils.mfaalog.warning("[Py] SmartClick failed to read current cursor position")
            return False

        self._activate_window(hwnd, delay_ms=activate_wait_ms)
        if not set_cursor_pos(screen_point[0], screen_point[1]):
            utils.mfaalog.warning("[Py] SmartClick failed to move cursor for real click")
            return False

        try:
            if hover_ms > 0:
                time.sleep(hover_ms / 1000.0)
            self._dispatch_left_click(press_ms=press_ms)
            if post_click_wait_ms > 0:
                time.sleep(post_click_wait_ms / 1000.0)
            return True
        except Exception as exc:
            utils.mfaalog.warning(f"[Py] SmartClick real click failed: {exc}")
            return False
        finally:
            if restore_cursor:
                set_cursor_pos(previous.x, previous.y)

    def _run_controller_click(
        self,
        target,
        short_side: int,
        mode: str,
    ) -> bool:
        helper_path = Path(__file__).resolve().parents[1] / "pc_controller_helper.py"
        if not helper_path.exists():
            utils.mfaalog.warning(f"[Py] SmartClick helper not found: {helper_path}")
            return False

        cmd = [
            sys.executable,
            str(helper_path),
            "click",
            "--x",
            str(int(target[0])),
            "--y",
            str(int(target[1])),
            "--short-side",
            str(int(short_side)),
            "--mode",
            mode,
        ]

        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=self._HELPER_TIMEOUT_SECONDS,
                check=False,
            )
        except Exception as exc:
            utils.mfaalog.warning(f"[Py] SmartClick helper process failed: {exc}")
            return False

        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or f"exit={proc.returncode}").strip()
            utils.mfaalog.warning(f"[Py] SmartClick helper click failed: {detail}")
            return False

        return True

    def _run_controller_swipe(
        self,
        begin_area,
        end_area,
        duration: int,
        short_side: int,
        mode: str,
    ) -> bool:
        helper_path = Path(__file__).resolve().parents[1] / "pc_controller_helper.py"
        if not helper_path.exists():
            utils.mfaalog.warning(f"[Py] SmartScroll helper not found: {helper_path}")
            return False

        cmd = [
            sys.executable,
            str(helper_path),
            "swipe",
            "--x1",
            str(int(begin_area[0])),
            "--y1",
            str(int(begin_area[1])),
            "--x2",
            str(int(end_area[0])),
            "--y2",
            str(int(end_area[1])),
            "--duration",
            str(int(duration)),
            "--short-side",
            str(int(short_side)),
            "--mode",
            mode,
        ]

        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=self._HELPER_TIMEOUT_SECONDS,
                check=False,
            )
        except Exception as exc:
            utils.mfaalog.warning(f"[Py] SmartScroll helper process failed: {exc}")
            return False

        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or f"exit={proc.returncode}").strip()
            utils.mfaalog.warning(f"[Py] SmartScroll helper swipe failed: {detail}")
            return False

        return True

    def _run_click_strategy(
        self,
        strategy: str,
        target,
        short_side: int,
        allow_intrusive: bool,
        real_click_options: dict | None = None,
    ) -> bool:
        if self._is_intrusive_click_strategy(strategy) and not allow_intrusive:
            utils.mfaalog.warning(
                f"[Py] SmartClick skipping intrusive strategy {strategy}; "
                f"set {self._ALLOW_INTRUSIVE_ENV}=1 or allow_intrusive=true to enable it"
            )
            return False
        if strategy == "message_post":
            return self._run_message_click(target=target, short_side=short_side, use_send=False)
        if strategy == "message_send":
            return self._run_message_click(target=target, short_side=short_side, use_send=True)
        if strategy == "cursor_post":
            return self._run_cursor_message_click(target=target, short_side=short_side, use_send=False)
        if strategy == "cursor_send":
            return self._run_cursor_message_click(target=target, short_side=short_side, use_send=True)
        if strategy == "controller_post":
            return self._run_controller_click(target=target, short_side=short_side, mode="post")
        if strategy == "controller_send":
            return self._run_controller_click(target=target, short_side=short_side, mode="send")
        if strategy == "controller_postthread":
            return self._run_controller_click(target=target, short_side=short_side, mode="postthread")
        if strategy == "controller_post_cursor":
            return self._run_controller_click(target=target, short_side=short_side, mode="post_cursor")
        if strategy == "controller_send_cursor":
            return self._run_controller_click(target=target, short_side=short_side, mode="send_cursor")
        if strategy == "seize":
            return self._run_controller_click(target=target, short_side=short_side, mode="seize")
        if strategy == "real":
            options = dict(real_click_options or {})
            return self._run_real_click(
                target=target,
                short_side=short_side,
                activate_wait_ms=int(options.get("activate_wait_ms", 80)),
                hover_ms=int(options.get("hover_ms", 0)),
                press_ms=int(options.get("press_ms", 30)),
                post_click_wait_ms=int(options.get("post_click_wait_ms", 50)),
                restore_cursor=bool(options.get("restore_cursor", True)),
            )

        utils.mfaalog.error(f"[Py] SmartClick unknown strategy: {strategy}")
        return False

    def _run_click_until_changed(
        self,
        context: Context,
        target,
        detect_roi,
        settle_delay: float,
        retry_times: int,
        threshold: float,
        short_side: int,
        strategies,
        action_name: str,
        assume_success_after_cursor: bool = False,
        verify_hit_any=None,
        verify_hit_all=None,
        verify_miss_all=None,
        require_verify: bool = False,
        allow_intrusive: bool = False,
        lenient_verify: bool = False,
        real_click_options: dict | None = None,
    ) -> bool:
        total_attempts = 1 + max(0, retry_times)
        last_dispatched_strategy = None
        verify_hit_any = list(verify_hit_any or [])
        verify_hit_all = list(verify_hit_all or [])
        verify_miss_all = list(verify_miss_all or [])

        for attempt in range(total_attempts):
            for strategy in strategies:
                img_before = self._capture_frame(context)
                if img_before is None:
                    return False

                roi_before = self._crop_image(img_before, detect_roi)
                if not self._run_click_strategy(
                    strategy,
                    target=target,
                    short_side=short_side,
                    allow_intrusive=allow_intrusive,
                    real_click_options=real_click_options,
                ):
                    utils.mfaalog.warning(
                        f"[Py] {action_name} strategy failed: {strategy} ({attempt + 1}/{total_attempts})"
                    )
                    continue

                last_dispatched_strategy = strategy

                if settle_delay > 0:
                    time.sleep(settle_delay)

                img_after = self._capture_frame(context)
                if img_after is None:
                    return False

                verify_result = self._verify_after_action(
                    context=context,
                    screenshot=img_after,
                    verify_hit_any=verify_hit_any,
                    verify_hit_all=verify_hit_all,
                    verify_miss_all=verify_miss_all,
                )
                if verify_result is True:
                    utils.mfaalog.info(f"[Py] {action_name} verified via {strategy}")
                    return True
                if require_verify and verify_result is False:
                    if not lenient_verify:
                        utils.mfaalog.warning(f"[Py] {action_name} verify failed via {strategy}")
                        continue
                    utils.mfaalog.warning(
                        f"[Py] {action_name} verify failed via {strategy}; "
                        "lenient_verify enabled, falling back to visual diff"
                    )

                roi_after = self._crop_image(img_after, detect_roi)
                diff = self._calc_diff_numpy(roi_before, roi_after)
                if diff >= threshold:
                    utils.mfaalog.info(
                        f"[Py] {action_name} succeeded via {strategy} (Diff: {diff:.2f} > {threshold})"
                    )
                    return True

                utils.mfaalog.warning(
                    f"[Py] {action_name} no visual change via {strategy} (Diff: {diff:.2f})"
                )

        if assume_success_after_cursor and last_dispatched_strategy and "cursor" in last_dispatched_strategy:
            utils.mfaalog.warning(
                f"[Py] {action_name} falling back to cursor-based success assumption after {last_dispatched_strategy}"
            )
            return True

        utils.mfaalog.info(f"[Py] {action_name} exhausted all click strategies without page change")
        return False

    def _run_until_changed(
        self,
        context: Context,
        detect_roi,
        settle_delay: float,
        retry_times: int,
        threshold: float,
        action_name: str,
        action_runner,
    ) -> bool:
        total_attempts = 1 + max(0, retry_times)

        for i in range(total_attempts):
            img_before = self._capture_frame(context)
            if img_before is None:
                return False

            roi_before = self._crop_image(img_before, detect_roi)
            if not action_runner():
                utils.mfaalog.warning(f"[Py] {action_name} 动作执行失败 ({i + 1}/{total_attempts})")
                continue

            if settle_delay > 0:
                time.sleep(settle_delay)

            img_after = self._capture_frame(context)
            if img_after is None:
                return False

            roi_after = self._crop_image(img_after, detect_roi)
            diff = self._calc_diff_numpy(roi_before, roi_after)

            if diff >= threshold:
                utils.mfaalog.info(f"[Py] ✅ {action_name} 成功 (Diff: {diff:.2f} > {threshold})")
                return True

            utils.mfaalog.warning(
                f"[Py] ⚠️ {action_name} 画面静止 (Diff: {diff:.2f}) - 确认中({i + 1}/{total_attempts})..."
            )

        utils.mfaalog.info(f"[Py] 🛑 {action_name} 确认无变化，触发 Jump Out")
        return False

    def _parse_area(self, area, img_shape):
        """核心：按照框架 v5.6 规则将 ROI 坐标转换为 NumPy 支持的绝对坐标"""
        x, y, w, h = area
        h_img, w_img = img_shape[:2]

        # 1. x/y 负数表示从右/下边缘计算
        if x < 0: x += w_img
        if y < 0: y += h_img

        # 2. w/h 为负数时取绝对值，并将 (x,y) 视为右下角
        if w < 0:
            w = abs(w)
            x -= w
        if h < 0:
            h = abs(h)
            y -= h

        # 3. w/h 为 0 表示延伸至边缘
        if w == 0: w = w_img - x
        if h == 0: h = h_img - y

        # 4. 边界安全限制（防止溢出导致报错）
        x = max(0, min(int(x), w_img))
        y = max(0, min(int(y), h_img))
        w = max(1, min(int(w), w_img - x))
        h = max(1, min(int(h), h_img - y))

        return x, y, w, h

    def _crop_image(self, img, roi):
        if img is None: return None
        # 如果填写的不是 4位数组 (例如填了 string 导致异常)，做个容错防御
        if not isinstance(roi, (list, tuple)) or len(roi) != 4:
            utils.mfaalog.warning(f"[Py] detect_roi 格式错误: {roi}，退回全屏比对")
            return img 
            
        x, y, w, h = self._parse_area(roi, img.shape)
        return img[y:y+h, x:x+w]

    def _calc_diff_numpy(self, img1, img2):
        """
        纯 Numpy 实现的图像差异计算 (替代 OpenCV)
        逻辑：转灰度(可选) -> 绝对差 -> 均值
        """
        if img1 is None or img2 is None: return 0.0
        try:
            # 确保两张图尺寸一致，防报错
            if img1.shape != img2.shape:
                utils.mfaalog.warning(f"[Py] ⚠️ 图像尺寸不匹配: {img1.shape} vs {img2.shape}，强行视为画面静止以防死循环")
                return 0.0  # 如果图像大小不一致，返回报错，并且返回‘完全一致’欺骗,跳出滑动。数学上撒谎，但业务上安全。
                
            # 1. 确保是浮点数，防止 uint8 减法溢出 (2 - 5 变成 253)
            # img1 是 (H, W, 3) 的 BGR 数组
            arr1 = img1.astype(float)
            arr2 = img2.astype(float)

            # 2. 计算绝对差 |A - B|
            diff_arr = np.abs(arr1 - arr2)

            # 3. 直接求所有像素所有通道的平均值
            # (OpenCV 转灰度其实是加权平均，这里直接平均效果一样好，甚至更灵敏)
            return np.mean(diff_arr)
        except Exception as e:
            utils.mfaalog.error(f"[Py] Diff计算错误: {e}")
            return 0.0


@AgentServer.custom_action("SmartSwipe")
class SmartSwipe(_VisualDiffMixin, CustomAction):
    def run(self, context: Context, argv: CustomAction.RunArg) -> bool:
        try:
            params = self._load_params(argv, "SmartSwipe")
            if not params:
                return False

            proxy_node = params.get("proxy_node")
            begin_area = params.get("begin")
            end_area = params.get("end")
            detect_roi = params.get("detect_roi")

            duration = int(params.get("duration", 500))
            end_hold = int(params.get("end_hold", 1000))
            short_side = int(params.get("short_side", 720))
            settle_delay = int(params.get("settle_delay", 500)) / 1000.0
            retry_times = int(params.get("retry_times", 1))
            threshold = float(params.get("threshold", 3.0))
            direct_controller_swipe = self._coerce_bool(
                params.get("direct_controller_swipe"),
                default=False,
            )

            resolved_begin, resolved_end = self._resolve_swipe_areas(
                argv=argv,
                params=params,
                action_name="SmartSwipe",
            )
            if resolved_begin is not None and resolved_end is not None:
                begin_area = resolved_begin
                end_area = resolved_end

            if not (proxy_node and begin_area and end_area and detect_roi):
                utils.mfaalog.error("[Py] SmartSwipe 缺少关键参数")
                return False
            if not self._ensure_pc_client_size(short_side, params, action_name="SmartSwipe"):
                return False

            utils.mfaalog.info(
                f"[Py] SmartSwipe resolved begin={begin_area} end={end_area} "
                f"direct_controller_swipe={direct_controller_swipe}"
            )

            if direct_controller_swipe:
                allow_intrusive = self._resolve_allow_intrusive(params)
                prefer_intrusive = self._resolve_prefer_intrusive(params)
                controller_mode = self._resolve_scroll_controller_mode(
                    params=params,
                    allow_intrusive=allow_intrusive,
                    prefer_intrusive=prefer_intrusive,
                )
                if self._is_intrusive_controller_mode(controller_mode) and not allow_intrusive:
                    utils.mfaalog.warning(
                        f"[Py] SmartSwipe skipping intrusive controller_mode={controller_mode}; "
                        f"set {self._ALLOW_INTRUSIVE_ENV}=1 or allow_intrusive=true to enable it"
                    )
                    return False

                def action_runner() -> bool:
                    return self._run_controller_swipe(
                        begin_area=begin_area,
                        end_area=end_area,
                        duration=duration,
                        short_side=short_side,
                        mode=controller_mode,
                    )
            else:
                def action_runner() -> bool:
                    swipe_override = {
                        proxy_node: {
                            "action": "Swipe",
                            "begin": begin_area,
                            "end": end_area,
                            "duration": duration,
                            "end_hold": end_hold,
                        }
                    }
                    return bool(context.run_task(proxy_node, swipe_override))

            return self._run_until_changed(
                context=context,
                detect_roi=detect_roi,
                settle_delay=settle_delay,
                retry_times=retry_times,
                threshold=threshold,
                action_name="SmartSwipe",
                action_runner=action_runner,
            )

        except Exception as e:
            utils.mfaalog.error(f"[Py] SmartSwipe 异常: {e}")
            return False


@AgentServer.custom_action("SmartClick")
class SmartClick(_VisualDiffMixin, CustomAction):
    def run(self, context: Context, argv: CustomAction.RunArg) -> bool:
        try:
            params = self._load_params(argv, "SmartClick")
            if not params:
                return False

            target = self._resolve_click_target(argv, params, "SmartClick")
            detect_roi = params.get("detect_roi", [0, 0, 0, 0])
            short_side = int(params.get("short_side", 720))
            settle_delay = int(params.get("settle_delay", 800)) / 1000.0
            retry_times = int(params.get("retry_times", 0))
            threshold = float(params.get("threshold", 6.0))
            verify_hit_any = params.get("verify_hit_any", [])
            verify_hit_all = params.get("verify_hit_all", [])
            verify_miss_all = params.get("verify_miss_all", [])
            require_verify = bool(params.get("require_verify", False))
            allow_intrusive = self._resolve_allow_intrusive(params)
            prefer_intrusive = self._resolve_prefer_intrusive(params)
            lenient_verify = self._resolve_lenient_verify(params)
            real_click_options = {
                "activate_wait_ms": int(params.get("foreground_activate_ms", 80)),
                "hover_ms": int(params.get("foreground_hover_ms", 0)),
                "press_ms": int(params.get("press_ms", 30)),
                "post_click_wait_ms": int(params.get("post_click_wait_ms", 50)),
                "restore_cursor": self._coerce_bool(params.get("restore_cursor"), default=True),
            }
            strategies = self._resolve_click_strategies(
                params=params,
                allow_intrusive=allow_intrusive,
                prefer_intrusive=prefer_intrusive,
            )
            assume_success_after_cursor = bool(params.get("assume_success_after_cursor", False))

            if not isinstance(target, (list, tuple)) or len(target) < 2:
                return False
            if not isinstance(strategies, (list, tuple)) or not strategies:
                utils.mfaalog.error("[Py] SmartClick missing strategies")
                return False
            if not self._ensure_pc_client_size(short_side, params, action_name="SmartClick"):
                return False

            return self._run_click_until_changed(
                context=context,
                target=target,
                detect_roi=detect_roi,
                settle_delay=settle_delay,
                retry_times=retry_times,
                threshold=threshold,
                short_side=short_side,
                strategies=list(strategies),
                action_name="SmartClick",
                assume_success_after_cursor=assume_success_after_cursor,
                verify_hit_any=verify_hit_any,
                verify_hit_all=verify_hit_all,
                verify_miss_all=verify_miss_all,
                require_verify=require_verify,
                allow_intrusive=allow_intrusive,
                lenient_verify=lenient_verify,
                real_click_options=real_click_options,
            )

        except Exception as e:
            utils.mfaalog.error(f"[Py] SmartClick exception: {e}")
            return False


@AgentServer.custom_action("SmartScroll")
class SmartScroll(_VisualDiffMixin, CustomAction):
    def run(self, context: Context, argv: CustomAction.RunArg) -> bool:
        try:
            params = self._load_params(argv, "SmartScroll")
            if not params:
                return False

            detect_roi = params.get("detect_roi")
            begin_area = params.get("begin")
            end_area = params.get("end")
            dx = int(params.get("dx", 0))
            dy = int(params.get("dy", 0))
            duration = int(params.get("duration", 600))
            short_side = int(params.get("short_side", 720))
            settle_delay = int(params.get("settle_delay", 500)) / 1000.0
            retry_times = int(params.get("retry_times", 1))
            threshold = float(params.get("threshold", 3.0))

            if not detect_roi:
                utils.mfaalog.error("[Py] SmartScroll 缺少 detect_roi")
                return False
            if not self._ensure_pc_client_size(short_side, params, action_name="SmartScroll"):
                return False

            if begin_area and end_area:
                allow_intrusive = self._resolve_allow_intrusive(params)
                prefer_intrusive = self._resolve_prefer_intrusive(params)
                controller_mode = self._resolve_scroll_controller_mode(
                    params=params,
                    allow_intrusive=allow_intrusive,
                    prefer_intrusive=prefer_intrusive,
                )

                if self._is_intrusive_controller_mode(controller_mode) and not allow_intrusive:
                    utils.mfaalog.warning(
                        f"[Py] SmartScroll skipping intrusive controller_mode={controller_mode}; "
                        f"set {self._ALLOW_INTRUSIVE_ENV}=1 or allow_intrusive=true to enable it"
                    )
                    return False

                def action_runner() -> bool:
                    return self._run_controller_swipe(
                        begin_area=begin_area,
                        end_area=end_area,
                        duration=duration,
                        short_side=short_side,
                        mode=controller_mode,
                    )
            else:
                if dx == 0 and dy == 0:
                    utils.mfaalog.error("[Py] SmartScroll 缺少有效滚动位移")
                    return False

                def action_runner() -> bool:
                    job = context.tasker.controller.post_scroll(dx, dy)
                    job.wait()
                    if not job.succeeded:
                        utils.mfaalog.warning(f"[Py] SmartScroll 作业失败: dx={dx}, dy={dy}")
                        return False
                    return True

            return self._run_until_changed(
                context=context,
                detect_roi=detect_roi,
                settle_delay=settle_delay,
                retry_times=retry_times,
                threshold=threshold,
                action_name="SmartScroll",
                action_runner=action_runner,
            )

        except Exception as e:
            utils.mfaalog.error(f"[Py] SmartScroll 异常: {e}")
            return False
