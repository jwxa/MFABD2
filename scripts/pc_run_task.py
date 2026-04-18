from __future__ import annotations

import argparse
import ctypes
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, is_dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from maa.agent_client import AgentClient
from maa.controller import Win32Controller
from maa.define import (
    LoggingLevelEnum,
    MaaBool,
    MaaGlobalOption,
    MaaGlobalOptionEnum,
    MaaOptionValueSize,
    MaaWin32InputMethodEnum,
    MaaWin32ScreencapMethodEnum,
)
from maa.library import Library
from maa.resource import Resource
from maa.tasker import Tasker
from maa.toolkit import Toolkit

from pc_capture import (
    _enable_dpi_awareness,
    _get_client_size,
    _get_window_placement,
    _is_window_minimized,
    _resize_window_client,
    _restore_window_placement,
    _restore_window,
    warn_if_competing_automation_processes,
)


REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INSTALL_DIR = REPO_ROOT / "install"
DEFAULT_AGENT_CONNECT_TIMEOUT = 15.0
AGENT_ALLOW_INTRUSIVE_ENV = "MFABD2_PC_ALLOW_INTRUSIVE_INPUT"
AGENT_PREFER_INTRUSIVE_ENV = "MFABD2_PC_PREFER_INTRUSIVE_INPUT"
AGENT_LENIENT_VERIFY_ENV = "MFABD2_PC_LENIENT_VERIFY"
AGENT_GUARD_CLIENT_SIZE_ENV = "MFABD2_PC_GUARD_CLIENT_SIZE"
AGENT_GUARD_CLIENT_WIDTH_ENV = "MFABD2_PC_GUARD_CLIENT_WIDTH"
AGENT_GUARD_CLIENT_HEIGHT_ENV = "MFABD2_PC_GUARD_CLIENT_HEIGHT"


SCREENCAP_METHODS = {
    "framepool": MaaWin32ScreencapMethodEnum.FramePool,
    "gdi": MaaWin32ScreencapMethodEnum.GDI,
    "printwindow": MaaWin32ScreencapMethodEnum.PrintWindow,
    "screendc": MaaWin32ScreencapMethodEnum.ScreenDC,
}

INPUT_METHODS = {
    "seize": MaaWin32InputMethodEnum.Seize,
    "send": MaaWin32InputMethodEnum.SendMessage,
    "post": MaaWin32InputMethodEnum.PostMessage,
    "send_cursor": MaaWin32InputMethodEnum.SendMessageWithCursorPos,
    "post_cursor": MaaWin32InputMethodEnum.PostMessageWithCursorPos,
}

INTRUSIVE_INPUT_METHODS = {"seize"}
INPUT_PROFILE_DEFAULTS = {
    "safe": {
        "mouse": "post_cursor",
        "keyboard": "post",
        "allow_intrusive": False,
        "prefer_intrusive": False,
        "lenient_verify": False,
    },
    "debug": {
        "mouse": "post_cursor",
        "keyboard": "post",
        "allow_intrusive": True,
        "prefer_intrusive": True,
        "lenient_verify": True,
    },
}

ENTRY_TIMEOUT_DEFAULTS = {
    # Live 720p gacha special pools can chain many daily free draws in one run.
    # Keep the CLI default short for ordinary tasks, but give Gacha enough budget
    # unless the caller explicitly overrides --timeout.
    "Gacha_HomePage": 900,
    # Daily can legitimately spend a few minutes in the diner pickup loop before
    # reaching the square/collection tail. Avoid cutting the run right when the
    # final square handoff is starting.
    "Daily_HomePage": 360,
}


def _timeout_arg_explicit(argv: list[str]) -> bool:
    return any(arg == "--timeout" or arg.startswith("--timeout=") for arg in argv)


def resolve_entry_timeout(entry: str, cli_timeout: int, timeout_explicit: bool) -> int:
    if timeout_explicit:
        return cli_timeout
    entry_timeout = ENTRY_TIMEOUT_DEFAULTS.get(entry)
    if entry_timeout is None:
        return cli_timeout
    return max(cli_timeout, entry_timeout)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a BrownDust2 PC task through MaaFramework Python API."
    )
    parser.add_argument("entry", help="Pipeline entry node, e.g. Weekly_Start")
    parser.add_argument(
        "--install-dir",
        type=Path,
        default=DEFAULT_INSTALL_DIR,
        help="Install directory that contains interface.json/resource/agent",
    )
    parser.add_argument(
        "--title-regex",
        default=r"BrownDust II",
        help="Regex used to select the game window title",
    )
    parser.add_argument(
        "--class-regex",
        default=r"UnityWndClass",
        help="Regex used to select the game window class",
    )
    parser.add_argument(
        "--screencap",
        choices=sorted(SCREENCAP_METHODS),
        default="framepool",
        help="Win32 screencap backend",
    )
    parser.add_argument(
        "--input-profile",
        choices=sorted(INPUT_PROFILE_DEFAULTS),
        default="safe",
        help="PC input profile: safe uses background cursor-position delivery without moving the hardware pointer; debug additionally enables intrusive fallbacks.",
    )
    parser.add_argument(
        "--mouse",
        choices=sorted(INPUT_METHODS),
        help="Win32 mouse input backend override (defaults: safe=post_cursor, debug=post_cursor)",
    )
    parser.add_argument(
        "--keyboard",
        choices=sorted(INPUT_METHODS),
        help="Win32 keyboard input backend override (defaults: safe=post, debug=post)",
    )
    parser.add_argument(
        "--short-side",
        type=int,
        default=720,
        help="Scaled screenshot short side",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=120,
        help="Task timeout in seconds",
    )
    parser.add_argument(
        "--log-root",
        type=Path,
        default=REPO_ROOT / "debug_pyapi",
        help="Parent directory for per-run logs",
    )
    parser.add_argument(
        "--stdout-level",
        choices=["error", "warn", "info", "debug", "trace"],
        default="info",
        help="Framework stdout log level",
    )
    parser.add_argument(
        "--save-on-error",
        action="store_true",
        default=True,
        help="Save error screenshots into the run directory",
    )
    parser.add_argument(
        "--save-draw",
        action="store_true",
        help="Dump hit-draw images for debug",
    )
    parser.add_argument(
        "--list-windows",
        action="store_true",
        help="List candidate windows and exit",
    )
    parser.add_argument(
        "--allow-intrusive-input",
        action="store_true",
        help="Allow cursor-moving / focus-grabbing input methods such as seize/*_cursor.",
    )
    parser.add_argument(
        "--force-720p",
        dest="force_720p",
        action="store_true",
        default=True,
        help="Resize the game client area to 1280x720 before task execution (default: enabled).",
    )
    parser.add_argument(
        "--no-force-720p",
        dest="force_720p",
        action="store_false",
        help="Keep the current game client size before task execution.",
    )
    parser.add_argument(
        "--force-client-size",
        nargs=2,
        type=int,
        metavar=("WIDTH", "HEIGHT"),
        help="Resize the game client area to an explicit size before task execution.",
    )
    parser.add_argument(
        "--restore-window",
        dest="restore_window",
        action="store_true",
        default=True,
        help="Restore the original window placement after the task exits (default: enabled).",
    )
    parser.add_argument(
        "--no-restore-window",
        dest="restore_window",
        action="store_false",
        help="Keep the resized task window placement after execution.",
    )
    args = parser.parse_args()
    setattr(args, "_timeout_explicit", _timeout_arg_explicit(sys.argv[1:]))
    return args


def slugify(text: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]+", "_", text).strip("_").lower() or "task"


def make_run_dir(log_root: Path, entry: str) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = log_root / f"{slugify(entry)}_{stamp}"
    run_dir.mkdir(parents=True, exist_ok=False)
    return run_dir


def resolve_input_config(args: argparse.Namespace) -> dict[str, Any]:
    profile_defaults = INPUT_PROFILE_DEFAULTS[args.input_profile]
    mouse = args.mouse or profile_defaults["mouse"]
    keyboard = args.keyboard or profile_defaults["keyboard"]
    allow_intrusive = bool(
        args.allow_intrusive_input or profile_defaults["allow_intrusive"]
    )
    prefer_intrusive = bool(profile_defaults["prefer_intrusive"] and allow_intrusive)
    lenient_verify = bool(profile_defaults["lenient_verify"])
    return {
        "profile": args.input_profile,
        "mouse": mouse,
        "keyboard": keyboard,
        "allow_intrusive_input": allow_intrusive,
        "prefer_intrusive_input": prefer_intrusive,
        "lenient_verify": lenient_verify,
    }


def set_global_option_api() -> None:
    framework = Library.framework()
    framework.MaaGlobalSetOption.restype = MaaBool
    framework.MaaGlobalSetOption.argtypes = [
        MaaGlobalOption,
        ctypes.c_void_p,
        MaaOptionValueSize,
    ]


def set_global_str(option: MaaGlobalOptionEnum, value: str) -> None:
    buf = ctypes.create_string_buffer(value.encode("utf-8"))
    ok = Library.framework().MaaGlobalSetOption(
        MaaGlobalOption(option),
        ctypes.cast(buf, ctypes.c_void_p),
        len(value.encode("utf-8")),
    )
    if not ok:
        raise RuntimeError(f"Failed to set global string option {option}")


def set_global_bool(option: MaaGlobalOptionEnum, value: bool) -> None:
    c_value = MaaBool(1 if value else 0)
    ok = Library.framework().MaaGlobalSetOption(
        MaaGlobalOption(option),
        ctypes.cast(ctypes.pointer(c_value), ctypes.c_void_p),
        ctypes.sizeof(MaaBool),
    )
    if not ok:
        raise RuntimeError(f"Failed to set global bool option {option}")


def set_global_int(option: MaaGlobalOptionEnum, value: int) -> None:
    c_value = ctypes.c_int32(value)
    ok = Library.framework().MaaGlobalSetOption(
        MaaGlobalOption(option),
        ctypes.cast(ctypes.pointer(c_value), ctypes.c_void_p),
        ctypes.sizeof(ctypes.c_int32),
    )
    if not ok:
        raise RuntimeError(f"Failed to set global int option {option}")


def configure_logging(run_dir: Path, stdout_level: str, save_draw: bool, save_on_error: bool) -> None:
    level_map = {
        "error": LoggingLevelEnum.Error,
        "warn": LoggingLevelEnum.Warn,
        "info": LoggingLevelEnum.Info,
        "debug": LoggingLevelEnum.Debug,
        "trace": LoggingLevelEnum.Trace,
    }
    set_global_option_api()
    set_global_str(MaaGlobalOptionEnum.LogDir, str(run_dir))
    set_global_bool(MaaGlobalOptionEnum.SaveDraw, save_draw)
    set_global_bool(MaaGlobalOptionEnum.SaveOnError, save_on_error)
    set_global_int(MaaGlobalOptionEnum.StdoutLevel, int(level_map[stdout_level]))


def find_target_window(title_regex: str, class_regex: str, list_only: bool) -> Any:
    windows = Toolkit.find_desktop_windows()
    if list_only:
        for window in windows:
            print(
                json.dumps(
                    {
                        "hwnd": int(window.hwnd),
                        "class_name": window.class_name,
                        "window_name": window.window_name,
                    },
                    ensure_ascii=False,
                )
            )
        raise SystemExit(0)

    title_re = re.compile(title_regex)
    class_re = re.compile(class_regex)
    matches = [
        window
        for window in windows
        if title_re.search(window.window_name) and class_re.search(window.class_name)
    ]
    if not matches:
        raise RuntimeError(
            f"No window matched title={title_regex!r}, class={class_regex!r}"
        )
    return matches[0]


def wait_job(job: Any, timeout_seconds: int) -> bool:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if job.done:
            return True
        time.sleep(0.5)
    return job.done


def to_jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if is_dataclass(value):
        return {key: to_jsonable(val) for key, val in asdict(value).items()}
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, (list, tuple)):
        return [to_jsonable(item) for item in value]
    if isinstance(value, dict):
        return {str(key): to_jsonable(val) for key, val in value.items()}
    if hasattr(value, "__dict__"):
        return {
            key: to_jsonable(val)
            for key, val in vars(value).items()
            if not key.startswith("_")
        }
    return repr(value)


def dump_summary(
    run_dir: Path,
    entry: str,
    window: Any,
    input_config: dict[str, Any],
    task_detail: Any,
    wait_timeout: bool,
    timed_out: bool,
) -> None:
    latest_node = task_detail.nodes[-1] if task_detail and task_detail.nodes else None
    summary = {
        "entry": entry,
        "wait_timeout": wait_timeout,
        "timed_out": timed_out,
        "window": {
            "hwnd": int(window.hwnd),
            "class_name": window.class_name,
            "window_name": window.window_name,
        },
        "input_config": input_config,
        "task_detail": to_jsonable(task_detail),
        "latest_node": to_jsonable(latest_node),
    }
    (run_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_interface_agent_config(install_dir: Path) -> dict[str, Any]:
    interface_path = install_dir / "interface.json"
    if not interface_path.exists():
        return {}
    try:
        data = json.loads(interface_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    agent = data.get("agent")
    return agent if isinstance(agent, dict) else {}


def resolve_project_token(value: str, install_dir: Path) -> str:
    return value.replace("{PROJECT_DIR}", str(install_dir))


def normalize_exec_path(value: str, install_dir: Path) -> str:
    resolved = Path(resolve_project_token(value, install_dir))
    if resolved.is_absolute():
        return str(resolved)
    return str((install_dir / resolved).resolve())


def resolve_child_exec_path(value: str, install_dir: Path) -> str:
    exec_path = normalize_exec_path(value, install_dir)
    if Path(exec_path).exists():
        return exec_path

    raw_value = resolve_project_token(value, install_dir)
    which_path = shutil.which(raw_value)
    if which_path:
        return which_path

    configured_name = Path(raw_value).name.lower()
    if configured_name.startswith("python"):
        print(
            "agent child_exec not found; "
            f"fallback to current interpreter: configured={exec_path} current={sys.executable}"
        )
        return sys.executable

    raise FileNotFoundError(f"Configured agent child_exec does not exist: {exec_path}")


def spawn_agent_process(
    install_dir: Path,
    run_dir: Path,
    identifier: str,
    env_overrides: dict[str, str] | None = None,
) -> tuple[subprocess.Popen[str], Path, Path]:
    agent_config = load_interface_agent_config(install_dir)
    child_exec = agent_config.get("child_exec")
    child_args = agent_config.get("child_args")
    if not child_exec or not isinstance(child_args, list):
        raise RuntimeError("interface.json is missing agent.child_exec or agent.child_args")

    exec_path = resolve_child_exec_path(str(child_exec), install_dir)
    args = [resolve_project_token(str(item), install_dir) for item in child_args]
    cmd = [exec_path, *args, identifier]

    stdout_path = run_dir / "agent_stdout.log"
    stderr_path = run_dir / "agent_stderr.log"
    stdout_handle = stdout_path.open("w", encoding="utf-8", errors="replace")
    stderr_handle = stderr_path.open("w", encoding="utf-8", errors="replace")
    env = os.environ.copy()
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    if env_overrides:
        env.update(env_overrides)
    try:
        process = subprocess.Popen(
            cmd,
            cwd=str(install_dir),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=stdout_handle,
            stderr=stderr_handle,
            text=True,
        )
    except Exception:
        stdout_handle.close()
        stderr_handle.close()
        raise
    stdout_handle.close()
    stderr_handle.close()
    return process, stdout_path, stderr_path


def wait_agent_connected(client: AgentClient, process: subprocess.Popen[str], timeout_seconds: float) -> None:
    deadline = time.monotonic() + timeout_seconds
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Agent process exited early with code {process.returncode}")
        try:
            if client.connect():
                return
        except Exception as exc:
            last_error = exc
        time.sleep(0.3)
    if last_error is not None:
        raise RuntimeError(f"Timed out waiting for agent connection: {last_error}") from last_error
    raise RuntimeError("Timed out waiting for agent connection")


def stop_agent_process(process: subprocess.Popen[str] | None, timeout_seconds: float = 5.0) -> None:
    if process is None or process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=timeout_seconds)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=timeout_seconds)


def main() -> int:
    args = parse_args()
    effective_timeout = resolve_entry_timeout(
        args.entry,
        args.timeout,
        bool(getattr(args, "_timeout_explicit", False)),
    )
    if effective_timeout != args.timeout:
        print(
            "task timeout override: "
            f"entry={args.entry} cli_default={args.timeout}s effective={effective_timeout}s"
        )
        args.timeout = effective_timeout

    dpi_mode = _enable_dpi_awareness()
    install_dir = args.install_dir.resolve()
    if not install_dir.exists():
        raise FileNotFoundError(f"Install dir does not exist: {install_dir}")

    input_config = resolve_input_config(args)
    resolved_mouse = str(input_config["mouse"])
    resolved_keyboard = str(input_config["keyboard"])
    allow_intrusive_input = bool(input_config["allow_intrusive_input"])
    prefer_intrusive_input = bool(input_config["prefer_intrusive_input"])

    intrusive_choices = [
        name
        for name in (resolved_mouse, resolved_keyboard)
        if name in INTRUSIVE_INPUT_METHODS
    ]
    if intrusive_choices and not allow_intrusive_input:
        joined = ", ".join(intrusive_choices)
        raise SystemExit(
            "Refusing intrusive input methods "
            f"({joined}) because they may move the cursor or seize the window. "
            "Use background-safe --mouse post/--keyboard post, or pass "
            "--allow-intrusive-input if you explicitly want that behavior."
        )

    Toolkit.init_option(str(install_dir))
    target_window = find_target_window(args.title_regex, args.class_regex, args.list_windows)
    warn_if_competing_automation_processes(current_pid=os.getpid())

    run_dir = make_run_dir(args.log_root.resolve(), args.entry)
    configure_logging(run_dir, args.stdout_level, args.save_draw, args.save_on_error)

    hwnd = int(target_window.hwnd)
    original_window_placement = _get_window_placement(hwnd) if args.restore_window else None
    original_client_size = _get_client_size(hwnd) if args.restore_window else None
    if original_window_placement is not None and original_client_size is not None:
        print(
            "window snapshot: "
            f"show_cmd={original_window_placement.show_cmd} "
            f"normal_rect={original_window_placement.normal_rect} "
            f"client={original_client_size[0]}x{original_client_size[1]}"
        )

    if _is_window_minimized(hwnd):
        print("window is minimized; restoring it before task run...")
        _restore_window(hwnd, activate=False)

    requested_client_size: tuple[int, int] | None = None
    if args.force_client_size:
        requested_client_size = (args.force_client_size[0], args.force_client_size[1])
    elif args.force_720p:
        requested_client_size = (1280, 720)

    if requested_client_size is not None:
        before_size = _get_client_size(hwnd)
        after_size = _resize_window_client(
            hwnd,
            requested_client_size[0],
            requested_client_size[1],
            activate_on_restore=False,
        )
        print(
            "client resize: "
            f"before={before_size[0]}x{before_size[1]} "
            f"requested={requested_client_size[0]}x{requested_client_size[1]} "
            f"after={after_size[0]}x{after_size[1]} "
            f"dpi_awareness={dpi_mode}"
        )
    else:
        current_size = _get_client_size(hwnd)
        print(
            "client resize: skipped "
            f"using_current={current_size[0]}x{current_size[1]} "
            f"dpi_awareness={dpi_mode}"
        )
    guard_client_size = _get_client_size(hwnd)
    if guard_client_size is not None:
        print(
            "client guard baseline: "
            f"{guard_client_size[0]}x{guard_client_size[1]}"
        )

    controller = Win32Controller(
        hwnd,
        int(SCREENCAP_METHODS[args.screencap]),
        int(INPUT_METHODS[resolved_mouse]),
        int(INPUT_METHODS[resolved_keyboard]),
    )
    controller.set_screenshot_target_short_side(args.short_side)
    connect_job = controller.post_connection()
    connect_job.wait()
    if not connect_job.succeeded:
        raise RuntimeError("Controller connection failed")

    resource = Resource()
    base_job = resource.post_bundle(install_dir / "resource")
    base_job.wait()
    if not base_job.succeeded:
        raise RuntimeError("Base resource bundle load failed")

    pc_job = resource.post_bundle(install_dir / "resource" / "PC")
    pc_job.wait()
    if not pc_job.succeeded:
        raise RuntimeError("PC resource bundle load failed")

    tasker = Tasker()
    if not tasker.bind(resource, controller):
        raise RuntimeError("Failed to bind tasker to resource/controller")

    agent_client: AgentClient | None = None
    agent_process: subprocess.Popen[str] | None = None
    agent_stdout_path: Path | None = None
    agent_stderr_path: Path | None = None
    try:
        agent_client = AgentClient()
        identifier = agent_client.identifier
        if not identifier:
            raise RuntimeError("AgentClient did not return an identifier")
        agent_process, agent_stdout_path, agent_stderr_path = spawn_agent_process(
            install_dir=install_dir,
            run_dir=run_dir,
            identifier=identifier,
            env_overrides={
                AGENT_ALLOW_INTRUSIVE_ENV: "1" if allow_intrusive_input else "0",
                AGENT_PREFER_INTRUSIVE_ENV: "1" if prefer_intrusive_input else "0",
                AGENT_LENIENT_VERIFY_ENV: "1" if input_config["lenient_verify"] else "0",
                AGENT_GUARD_CLIENT_SIZE_ENV: "1",
                AGENT_GUARD_CLIENT_WIDTH_ENV: str(guard_client_size[0]) if guard_client_size else "",
                AGENT_GUARD_CLIENT_HEIGHT_ENV: str(guard_client_size[1]) if guard_client_size else "",
            },
        )
        if not agent_client.bind(resource):
            raise RuntimeError("Failed to bind AgentClient to resource")
        if not agent_client.register_sink(resource, controller, tasker):
            raise RuntimeError("Failed to register AgentClient sinks")
        wait_agent_connected(agent_client, agent_process, DEFAULT_AGENT_CONNECT_TIMEOUT)
    except Exception:
        stop_agent_process(agent_process)
        raise

    try:
        job = tasker.post_task(args.entry)
        finished = wait_job(job, args.timeout)
        wait_timeout = not finished
        if wait_timeout:
            tasker.post_stop().wait()
            finished = wait_job(job, 10)
        timed_out = not finished

        task_detail = job.get()
        dump_summary(
            run_dir,
            args.entry,
            target_window,
            input_config,
            task_detail,
            wait_timeout,
            timed_out,
        )

        latest_node = task_detail.nodes[-1] if task_detail and task_detail.nodes else None
        print(
            json.dumps(
                {
                    "run_dir": str(run_dir),
                    "entry": args.entry,
                    "wait_timeout": wait_timeout,
                    "timed_out": timed_out,
                    "job_status": {
                        "done": job.done,
                        "succeeded": job.succeeded,
                        "failed": job.failed,
                    },
                    "input_config": input_config,
                    "latest_node": {
                        "name": getattr(latest_node, "name", None),
                        "completed": getattr(latest_node, "completed", None),
                    },
                    "agent": {
                        "connected": bool(agent_client and agent_client.connected),
                        "stdout_log": str(agent_stdout_path) if agent_stdout_path else None,
                        "stderr_log": str(agent_stderr_path) if agent_stderr_path else None,
                    },
                },
                ensure_ascii=False,
            )
        )
        return 0 if job.succeeded and not timed_out else 1
    finally:
        if agent_client is not None:
            try:
                if agent_client.connected:
                    agent_client.disconnect()
            except Exception:
                pass
        stop_agent_process(agent_process)
        if original_window_placement is not None:
            try:
                _restore_window_placement(hwnd, original_window_placement)
                restored_client_size = _get_client_size(hwnd)
                if restored_client_size is not None:
                    print(
                        "window restore: "
                        f"show_cmd={original_window_placement.show_cmd} "
                        f"client={restored_client_size[0]}x{restored_client_size[1]}"
                    )
                else:
                    print(
                        "window restore: "
                        f"show_cmd={original_window_placement.show_cmd} "
                        "client=unknown"
                    )
            except Exception as exc:
                print(f"window restore failed: {exc}", file=sys.stderr)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"pc_run_task failed: {exc}", file=sys.stderr)
        raise
