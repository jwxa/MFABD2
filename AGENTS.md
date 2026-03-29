# MFABD2 Repo Notes

## Communication

- 默认使用简体中文沟通、文档和进度维护。
- 代码标识、命令、日志、报错保留原文，必要时补简短中文说明。

## PC Window Baseline

- 当前用户正在使用的游戏窗体视为**标准基线窗体**。
- 未经用户明确要求，不要在任务开始时默认强制 `--force-720p`、不要主动改动游戏窗体大小。
- 只有在以下场景才允许临时改窗体：
  - 用户明确要求校准/缩放。
  - 当前窗体尺寸已明显偏离既定标准，且已经确认阻塞识别或点击。
- 如果确实做了临时缩放，必须：
  - 在执行前说明原因。
  - 在文档中记录影响和结论。
  - 尽量在任务结束后恢复原窗体。

## Game Automation Safety

- 禁止并行运行多个会操作 `BrownDust II` 游戏窗体的任务、脚本或探针。
- 若发现残留的 `pc_run_task.py` / `pc_click.py` / 其他自动化进程，先核对再处理，避免多个进程交替改窗体、抢输入、污染结论。
- 优先使用 OCR、模板、`SmartClick`、`SmartSwipe`；坐标仅作兜底，并且要建立在当前标准窗体基线上。

## PC Adaptation Rules

- 优先保持和安卓链路语义一致，只在 `assets/resource/PC` / `install/resource/PC` 做 PC override。
- `Home` 仍是统一入口；只有卡带内任务才走 `Home -> 游戏卡珍藏集 -> 目标卡带`。
- 每次推进都要同步维护：
  - `docs/pc/README.md`
  - `docs/pc/任务清单与进度.md`
  - 必要时更新专题 TODO 文档

## Git Hygiene

- 工作区可能长期脏，不要顺手清理无关改动。
- 提交时只纳入当前任务直接相关文件，保证可回滚点清晰。
