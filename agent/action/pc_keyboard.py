from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import utils
from maa.agent.agent_server import AgentServer
from maa.context import Context
from maa.custom_action import CustomAction


@AgentServer.custom_action("PressKey")
class PressKey(CustomAction):
    _HELPER_TIMEOUT_SECONDS = 15

    def _load_params(self, argv: CustomAction.RunArg) -> dict:
        try:
            if hasattr(argv, "custom_action_param"):
                raw = getattr(argv, "custom_action_param", "{}")
                if isinstance(raw, dict):
                    return raw
                if isinstance(raw, str) and raw.strip():
                    return json.loads(raw)
            if isinstance(argv, dict):
                return argv
        except Exception as exc:
            utils.mfaalog.error(f"[Py] PressKey 参数解析失败: {exc}")
        return {}

    def run(self, context: Context, argv: CustomAction.RunArg) -> bool:
        params = self._load_params(argv)
        key = params.get("key")
        if not key:
            utils.mfaalog.error("[Py] PressKey 缺少必填参数 key")
            return False

        mode = str(params.get("mode", "post"))
        short_side = int(params.get("short_side", 720))
        repeat = max(1, int(params.get("repeat", 1)))
        interval = max(0.0, float(params.get("interval", 0.2)))
        hold_ms = max(0, int(params.get("hold_ms", 0)))

        helper_path = Path(__file__).resolve().parents[1] / "pc_controller_helper.py"
        if not helper_path.exists():
            utils.mfaalog.error(f"[Py] PressKey helper not found: {helper_path}")
            return False

        cmd = [
            sys.executable,
            str(helper_path),
            "key",
            "--key",
            str(key),
            "--mode",
            mode,
            "--short-side",
            str(short_side),
            "--repeat",
            str(repeat),
            "--interval",
            str(interval),
            "--hold-ms",
            str(hold_ms),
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
            utils.mfaalog.error(f"[Py] PressKey helper process failed: {exc}")
            return False

        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or f"exit={proc.returncode}").strip()
            utils.mfaalog.error(f"[Py] PressKey helper failed: {detail}")
            return False

        utils.mfaalog.info(
            f"[Py] PressKey succeeded: key={key} mode={mode} repeat={repeat} hold_ms={hold_ms}"
        )
        return True
