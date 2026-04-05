# MFABD2 Repo Notes

最后更新：2026-04-06
维护分支：`feature/pc_bd2`
当前重点：PC 端适配、Win32 自动化稳定性、文档化交接

## 沟通与输出

- 默认使用简体中文沟通、文档和进度维护。
- 代码标识、CLI 命令、日志、报错保留原文，必要时补简短中文说明。
- 回答和汇报保持直接、可执行，避免空泛描述。
- 新开会话接力时，先读本文件，再读 `docs/pc` 的主文档，不要先凭记忆下结论。

## 工程原则

- `KISS`：优先简单直接的实现，避免引入不必要的分支、状态和抽象。
- `YAGNI`：只实现当前明确需要的能力，不为未经验证的场景预埋复杂设计。
- `DRY`：识别并合并重复的图片识别、跳转、回流和文档维护逻辑。
- `SOLID`：保持单一职责，优先扩展现有抽象，不在已有链路里堆叠特例。

## 工作方式

- 先理解现有安卓链路，再决定 PC override 的最小改造点。
- 优先做“可验证的小闭环”，再逐步扩展到完整任务链。
- 每次迭代都要同时更新代码、任务文档和进度状态，保证可追踪。
- 发现假阳性、坐标漂移、窗体依赖时，先修正根因，再继续堆功能。
- 负路径/回收链闭环，不等于正向主流程闭环；写文档时必须明确区分。

## 仓库热点路径

### 代码与运行链

- `assets/resource/PC/pipeline/`
  - 开发态 PC pipeline override
- `install/resource/PC/pipeline/`
  - 运行态实际生效的 PC pipeline override
- `assets/resource/PC/image/`
  - 开发态 PC 模板资源
- `install/resource/PC/image/`
  - 运行态实际生效的 PC 模板资源
- `agent/action/smart_scroller.py`
  - `SmartClick / SmartSwipe / SmartScroll` 的核心实现
- `install/agent/action/smart_scroller.py`
  - 运行态 agent 副本，改动后必须同步
- `agent/utils/pc_window.py`
  - Win32 client size 计算与 resize guard
- `scripts/pc_run_task.py`
  - 正式任务执行入口
- `scripts/pc_capture.py`
  - 截图、ROI、模板比对工具
- `scripts/pc_click.py`
  - 点击探针工具
- `config/instances/default.json`
  - 生产勾选任务映射，决定优先级时要参考

### 文档目录

- `docs/pc/README.md`
  - PC 总览、阶段结论、跨专题收敛记录
- `docs/pc/任务清单与进度.md`
  - 当前最重要的任务状态主账本
- `docs/pc/pc_collection_migration_todo.md`
  - 卡带入口统一迁移与 collection 相关 blocker
- `docs/pc/supervision_log.md`
  - 早期分析与阶段性监督日志
- `docs/pc/pipeline_diff_analysis.md`
  - 安卓/PC pipeline 差异分析
- `docs/pc/screenshots/`
  - 长期保存的截图与 ROI 对照
- `docs/legal/`
  - 法务/贡献者相关资料，通常与 PC 适配无直接关系
- `docs/zh_cn/`
  - 中文通用项目文档

### 调试输出目录

- `debug_pyapi/`
  - 每次 `pc_run_task.py` 的主要日志目录
  - 重点看 `summary.json`、`agent_stdout.log`、`on_error/`
- 近期关键目录：
  - `debug_pyapi/redemption_homepage_20260404-024919`
  - `debug_pyapi/redemption_evil_redemption_sellv-1_20260404-031719`
  - `debug_pyapi/daily_homepage_20260404-004757`
  - `debug_pyapi/daily_square_hub_20260404-040257`
  - `debug_pyapi/gacha_homepage_20260403-201246`
  - `debug_pyapi/equip_homepage_20260403-154826`
  - `debug_pyapi/pvp_taskstart_20260404-015813`

## 新会话接力建议顺序

1. 读取本文件。
2. 读取：
   - `docs/pc/任务清单与进度.md`
   - `docs/pc/README.md`
   - `docs/pc/pc_collection_migration_todo.md`
3. 查看 `debug_pyapi/` 最近 10 到 20 个目录，不要只看目录名，要结合 `summary.json`。
4. 确认当前用户游戏窗体就是标准基线，不要默认缩放。
5. 再决定是继续某条主线、补样本，还是先修共享问题。

## PC 窗体基线与窗口保护

- 当前用户正在使用的游戏窗体视为标准基线窗体。
- 未经用户明确要求，不要在任务开始时默认强制 `--force-720p`，不要主动改动游戏窗体大小。
- 只有在以下场景才允许临时调整窗体：
  - 用户明确要求校准或缩放。
  - 当前窗体尺寸已明显偏离既定标准，且已经确认阻塞识别或点击。
- 如果确实做了临时缩放，必须在执行前说明原因，并在文档中记录影响和结论。

### 2026-04-04 后的窗口 guard 现状

- `scripts/pc_run_task.py`
  - 启动前会：
    - 检查并提示残留的 `pc_run_task.py / pc_click.py / pc_capture.py`
    - 记录当前窗体 `snapshot`
    - 记录本次起跑的实际 `client size`
  - 运行中会把这个实际 `client size` 通过环境变量传给 agent
  - `SmartClick / SmartSwipe / SmartScroll` 发现窗体被外部改尺寸时，会优先拉回这次起跑的实际尺寸，而不是默认强拉 `1280x720`
- `scripts/pc_capture.py`
  - 启动前会提示残留自动化进程
  - 默认会在退出时恢复窗体 `snapshot/restore`
- `scripts/pc_click.py`
  - 启动前会提示残留自动化进程
  - 默认会在退出时恢复窗体 `snapshot/restore`

## 自动化安全

- 禁止并行运行多个会操作 `BrownDust II` 游戏窗体的任务、脚本或探针。
- 若发现残留的 `pc_run_task.py`、`pc_click.py`、`pc_capture.py` 或其他自动化进程，先核对再处理，避免多个进程交替改窗体、抢输入、污染结论。
- 优先使用 OCR、模板、`SmartClick`、`SmartSwipe`；死坐标只作兜底，而且必须建立在当前标准窗体基线上。
- 能复用安卓链路时优先复用；PC 仅覆盖入口、回流、控件差异和识别资源。
- 不要把外层 CLI timeout 误记为 pipeline 新 blocker；先看 `summary.json`、最后节点、`on_error` 截图和 agent 日志。

## PC 适配规则

- `Home` 是统一入口；只有卡带内任务才走 `Home -> 游戏卡珍藏集 -> 目标卡带`。
- 优先保持与安卓链路语义一致，只在 `assets/resource/PC` 和 `install/resource/PC` 做 PC override。
- 实际运行链路以 `install/...` 为准；开发态改动需要同步到生产态目录。
- 图片识别可通过自主截图或用户截图补齐，但进入正式链路前要完成人工确认。
- 进入卡带后若落在剧情对话、剧情概要或类似过场页，优先复用现有 `跳过/F2/确认` 语义把页面推进到地图或主页；不要让卡面模板在非卡面场景里反复重试。
- 若只是识别到了新的 PC 地图 HUD，但后续地图/召回链仍沿用安卓资源而未验证，不要把入口命中误记为“已闭环”；先在文档中登记 blocker，再继续补后续节点。
- 每次推进都要同步维护：
  - `docs/pc/README.md`
  - `docs/pc/任务清单与进度.md`
  - `docs/pc/pc_collection_migration_todo.md`
  - 必要时更新专题 follow-up 文档

## 常用开发与验证方式

### 常用命令

- 运行正式任务：
  - `python scripts/pc_run_task.py <Entry> --input-profile safe --timeout 120`
- 截图：
  - `python scripts/pc_capture.py --backend maa --preset all`
- 点击探针：
  - `python scripts/pc_click.py --preset home_button --backend maa --mode post`
- 静态校验：
  - `python -m py_compile scripts/pc_run_task.py scripts/pc_capture.py scripts/pc_click.py agent/action/smart_scroller.py install/agent/action/smart_scroller.py`
- 查看最近调试目录：
  - `Get-ChildItem debug_pyapi | Sort-Object LastWriteTime -Descending | Select-Object -First 20 Name,LastWriteTime`
- 搜索节点/模板引用：
  - `rg -n "NodeName|TemplateName" assets install docs`

### 运行前检查

- 确认游戏已启动，且当前窗体就是用户想要保留的标准基线。
- 确认没有残留的自动化脚本在跑。
- 若要做正式判断，优先用 `pc_run_task.py`，不要只靠 `pc_click.py`/`pc_capture.py`。

### 改代码后最少动作

- 同步 `assets/...` 与 `install/...`
- 跑 `py_compile`
- 至少核对一条相关日志或 targeted run
- 更新三份 PC 主文档

## 当前任务状态快照（2026-04-06）

### 已正式收口

- `StartGame_Start`
- `PVP_TaskStart`
- `Event_HomePage`
- `RewardsDaily_Start`
- `Activities_Start`
- `Pass_HomePage`
- `Mail_HomePage`

### 仍在推进

- `QuickHunt_Start`
  - 正式链已回到 `Global_Hub_End`
  - 剩非阻塞优化项
- `Weekly_Start`
  - 首页入口已校正
  - `LastNight` 长链按用户要求暂挂

### 需要严格区分“负路径已通”与“正向主流程未通”

- `Equip_HomePage`
  - 当前只确认“普通 HUD/异常起点 -> 装备制作后半链 -> 分解筛选 -> 空结果回地图 HUD”这条负路径/回收链
  - 正向制作/精炼主流程仍未 formal 闭环
  - 需要真实“可制作 / 可精炼”现场
- `Gacha_HomePage`
  - 当前只确认“无免费池 -> 返回首页”负路径
  - 免费抽主流程仍未 formal 闭环
  - 需要真实免费抽现场
- `Redemption_HomePage`
  - 当前只确认 `QuickBattUnable -> 返回首页` 负路径
  - `JustFree / QuickBattNoAP / MAX / On / Result` 正向 QuickBattle 链仍缺样本
  - 需要真实可 QuickBattle 现场
- `Daily_HomePage`
  - 当前只确认“`DecorCoin` 无白气泡 -> 正确回收 + 广场入口/回流”
  - 正向收币与 `Daily_Pray / Daily_DailyIco_*` 未完成态仍未 formal 闭环
  - 需要真实白气泡或未完成态现场

### 挂起

- `Collect_StartGame_HomePage_OnlyOnce`
- `Collect_StartGame_HomePage`
  - 告示牌专题按用户要求 `HOLD`
  - 原因不是纯输入失败，而是业务语义存在：
    - 前置条件未满足
    - 已接未完成
    - 已完成不可再接
  - 没有“应当可接”的正样本前，不要继续硬推

## 当前优先级建议

1. `Redemption_HomePage`
   - 补正向 QuickBattle 样本
2. `Daily_HomePage`
   - 补 `DecorCoin` 白气泡正样本
   - 补 `Daily_Pray / Daily_DailyIco_*` 未完成态
3. `Gacha_HomePage`
   - 补免费抽正样本
4. `Equip_HomePage`
   - 补正向制作/精炼现场
5. `Weekly_Start`
   - 仅在用户解除暂挂或上面几项收敛后继续
6. `Collect_*`
   - 继续保持 `HOLD`，等待业务正样本

## 常见误区

- 不要把“入口命中”写成“主链已通”。
- 不要把“负路径回主页”写成“正向主流程已闭环”。
- 不要把外层 timeout 直接记成新 blocker。
- 不要默认缩放到 `1280x720` 再去把结果当成用户当前基线。
- 不要只改 `assets/...` 不改 `install/...`。
- 不要在有残留自动化进程时继续跑新任务。
- 不要让调试探针结果覆盖正式任务结论。

## 文档维护要求

- 修改或新增代码文件时统一保存为 UTF-8，无 BOM。
- 优先做最小范围修改，减少与历史脏改动的交叉。
- 提交前至少完成针对当前改动的静态检查、链路验证或日志核对；无法验证时要明确写进文档。
- 对会影响现网运行的 pipeline 变更，优先保证可回滚和可定位。
- 每次推进后，至少同步：
  - `docs/pc/任务清单与进度.md`
  - `docs/pc/README.md`
  - `docs/pc/pc_collection_migration_todo.md`

## Git 注意事项

- 工作区可能长期脏，不要顺手清理无关改动。
- 提交时只纳入当前任务直接相关文件，保证回滚点清晰。
- 提交信息要反映真实改动范围，避免把多条任务线混进同一个提交。

## 给接力 AI 的一句话

先读三份 PC 主文档，再看最近 `debug_pyapi` 证据；把“当前账号现场能证明什么”和“仓库理论上已经具备什么”分开写，优先修根因，不要抢进度口径。
