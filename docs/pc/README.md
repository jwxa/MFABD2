# PC 端适配总览

目标：在 **不修改安卓/模拟器既有流程** 的前提下，为 `PC客户端`（Win32 控制器）补齐可维护的兼容层。

## 当前基线（2026-03-22）

- 当前开发分支：`feature/pc_bd2`
- 分支基线：`v4.2.7`（commit `fbd4fb9091304805c8e75f38c917ac1784cabe2d`，提交日期 2026-03-19）
- 本地生产目录：`D:\Downloads\Compressed\MFABD2-v4.0.5-win-x86_64`
- 版本核验结果：虽然目录名仍是 `v4.0.5`，但该目录 `interface.json` 内实际 `version` 为 **`v4.2.7`**；后续请以文件内版本为准，不以目录名为准。

## 最新同步结论（已合并 Claude 侧 P0/P1 离线分析）

- `P0 基线与文档`：已完成
- `P1 启动/登录冒烟`：已从“离线前置项齐备”推进到 **实机正样本已拿到、待正式任务闭环阶段**
- 已确认的 **ADB 专属节点覆盖率为 6/6（100%）**
  - `StartGame.json` 侧：`StartGame_Start`、`StartGame_Check_App_Alive`、`StartGame_RunApp`、`StartGame_Update*`
  - `Close.json` 侧：`Close_HomePage`
- 已新增离线分析文档：
  - `docs/pc/pipeline_diff_analysis.md`
  - `docs/pc/supervision_log.md`
- 已补齐 `PCLoginTouchTest.json` 的统一落点判定：
  - 直接识别主页（左下“抽抽乐” + 高亮色）
  - 若检测到右上 Home 按钮，则先点回主页再复检
- 已确认 1 组关键 P1 链路正样本：
  - `login_touch + PostMessageWithCursorPos`：可从 `TOUCH TO START` 进入地图
  - `home_button + PostMessageWithCursorPos`：可从地图回到主页/弹窗栈
  - `x=58,y=32 + SendMessageWithCursorPos`：可继续清理弹窗栈
- 2026-03-30 最新补记：
  - `StartGame_Start` 已补“故事地图 HUD + Home”异常起点吸收，`debug_pyapi/startgame_start_20260330-030604` 已 live 命中 `Global_BackToQC1_Fin`
  - 先前失败现场里 OCR 看到的 `立刻前往探索告示板` 并非独立弹窗，而是地图内任务提示文案；后续不要再按弹窗页处理
  - `Collect_StartGame_HomePage` 的 PC collection 入口层已完成第一轮 live 收口：
    - `Collect_PC_ToCollectionHub_Ready` / `Collect_PC_ToCollectionHub_Menu` 已拆分，避免主页缩略图 ROI 在地图 HUD 上误命中
    - `Collect_QuickCart_Menu` 已改为“标题 OCR + 可见分组行”双重 gate
    - `Collect_PC_CollectionMenuNormalizeAfterEntry` 已改为仅在 `剧情游戏卡` 行缺失时才触发归位滑动
    - `PatchByRegex` 的 pipeline cache 已改为先加载 `resource/pipeline`，再加载 `resource/PC/pipeline`，同名节点由 PC override 覆盖，避免批量 patch 时把 `Collect_Pack_Character_5` 回退成安卓 `Q_cp5.png`
  - `Collect_Pack_Character_5` 已补 PC 专用卡面模板 `Character5RouLabyrinthCardPC.png`
    - 根因是安卓 `Q_cp5.png` 在 PC `游戏卡珍藏集` 页面会稳定误命中多个 `23x58` 小框，不能继续复用
    - 进一步复核发现当前 PC 模板本身并没有失效；真正导致 live 低分错位的是 `Collect_Pack_Character_5` 的 Template ROI 起点过低，裁掉了卡面顶部。现已把 ROI 从 `[60,280,1180,170]` 上移为 `[60,220,1180,180]`
  - `Collect` 当前新的 formal blocker 已前移到 `Story_09_铁假面` 剧情后的教程战斗部署页：
    - `debug_pyapi/collect_startgame_homepage_20260330-071734` 已命中 `Collect_Pack_Story_9 -> Global_WaitingForLoading -> Collect_OperationsMain_Sandplay`
    - `debug_pyapi/collect_pc_dialogueskipconfirm_20260330-133258` 已证明 `Collect_PC_DialogueSkipConfirm` 的真实确认按钮落点修正有效，剧情确认框可被真实关闭
    - `debug_pyapi/pc_fullscreenocr_probe_20260330-133846` 与 `debug_pyapi/collect_pc_story09tutorialbattle_pc_20260330-134014` 已证明关闭确认后现场会落到 `TIP ... / 更换顺序 / 推荐部署 / TURN.1 / BATTLE` 的教程战斗部署页，现已显式建模为 `Collect_PC_Story09TutorialBattle_PC`
    - `debug_pyapi/pc_fullscreenocr_probe_20260330-135007` 与 `debug_pyapi/pc_fullscreenocr_probe_20260330-135037` 进一步证明右下 `BATTLE` 不是一键自动过场；真实点击后会进入持续存在的回合战斗/教程战斗 UI
    - 因此 `Collect_OperationsMain_ToAreaMap / Collect_FindTeleporCircle* / Collect_Tab3` 退为次级待验证项，不再是当前第一 blocker
  - `Collect_PC_DialogueOverlaySkip` 已补 2026-03-30 二次修正：
    - `debug_pyapi/collect_pc_mainquestbannerautomove_pc_20260330-121258` 证明主线条点击后会真实落到剧情层
    - 同一 run 也证明旧版 `PressKey(F2)` 只会推进对白，不会真正触发 PC 剧情页的跳过语义
    - intrusive 手工探针已确认点击屏幕右上角 `F2` 按钮即可直接退出对话层并回到地图 HUD
    - 现已新增 `CollectDialogueSkipF2ButtonPC.png`，并把 `Collect_PC_DialogueOverlaySkip` 改成 `TemplateMatch(F2按钮) -> SmartClick(reco_box_center) -> 严格验证后继`
  - `Collect_PC_DialogueSkipConfirm` 已补 2026-03-30 三次修正：
    - 旧版 `[697,520]` 实际偏到确认框下方
    - 现已改为 `[697,407]`，并要求点后必须转入 `Global_WaitingForLoading / Collect_PC_Story09TutorialBattle_PC / Collect_PC_DialogueOverlaySkip / Collect_OperationsMain_Sandplay`
    - 这让 `Collect` 当前的 live 卡点从“剧情确认框可能没点到”收敛成“教程战斗部署页尚未适配”
- P2 首页公共节点首轮实测已拿到：
  - `BackButGe*` / `MailAtMainRedGe`：以**模板差异**为主
  - `MissionsGE` / `MainBotmUnion*`：已出现**ROI 偏移**，不能只靠换模板解决
- 用户已人工确认以下 PC 图标标注均正确：
  - 返回按钮
  - 工会按钮
  - 邮件红点
  - 任务按钮
  - 地图/箱庭页 Home 按钮
- 用户补充说明：
  - `Home` / `工会` / `任务` / `邮箱` 右上角均带红点
  - 上述红点是 **安卓/PC 共通 UI 语义**，表示“有新内容待查看”，不是 PC 独有特征
- 已落地首批 P2 资源草案：
  - `assets/resource/PC/image/BackButGe*.png`
  - `assets/resource/PC/image/MainHome*.png`
  - `assets/resource/PC/image/MainBotmUnion*.png`
  - `assets/resource/PC/image/MailAtMainRedGe.png`
  - `assets/resource/PC/image/MissionsGE.png`
  - `assets/resource/PC/image/ActiveGe.png`
  - `assets/resource/PC/pipeline/Daily_PC.json`
  - `assets/resource/PC/pipeline/Mail_PC.json`
  - `assets/resource/PC/pipeline/Activities_PC.json`
  - `assets/resource/PC/pipeline/QuestList_PC.json`
- 已落地第二批首页入口覆盖：
  - `assets/resource/PC/image/MainBotmBusinGE.png`
  - `assets/resource/PC/image/MainBotmBusin_F_GE.png`
  - `assets/resource/PC/pipeline/Weekly_PC.json`
  - `assets/resource/PC/pipeline/Daily_PC.json` 中新增 `Daily_Busin_Claim`
- P1 日志侧阻塞原因已初步定位：
  - `install/interface.json` 中 `option["5星料理开关"]` 使用 `checkbox`
  - 当前本地 `MaaPiCli/Parser` 版本大概率尚不兼容该 option 类型
- 2026-03-22 复核修正：
  - `p2_continue_20260322_20260322-023547*` 所在当前页 **并没有** 右上 Home 按钮
  - 因此前一轮把该页 top-right 区域当成 Home 正样本的说法无效，后续仅保留地图/箱庭页 Home 样本作为有效证据
- 2026-03-22 无弹窗主页复核：
  - `Daily_Busin_Claim` 安卓 ROI 在 PC 首页会落到计时/互动区域，已补 PC 专用 ROI + 模板
  - `Weekly_Arcade_GoIn` 安卓 ROI 在 PC 首页会切掉“街机游戏”左侧文本，已补 PC 专用 ROI
  - `Weekly_VisitCabin_GoIn` 当前安卓大 ROI 仍能覆盖“我的小屋”，因此暂不急于改动 `VisitCabin` 链
- 2026-03-22 VisitCabin 实机修正：
  - 安卓 `Weekly_VisitCabin_TabChg.target = [136,200]` 在 PC 小屋页无效，已改为 `[114,167]`
  - 安卓 `Weekly_VisitCabin_ModChg.target = [212,175]` 在 PC 参观页会偏到“好友”，已改为 `[176,145]`
  - `Weekly_PC.json` 已补这两个固定 target 的 PC override
- 2026-03-22 VisitCabin 点赞链实机修正：
  - 安卓 `Weekly_VisitCabin_Like1/Like2/Like3/Like4.target = [1144,94]` 在 PC 参观页仍然有效
  - 安卓 `Weekly_VisitCabin_Like1Chg / Like2Chg / Like3Chg.target = [850,658]` 在 PC 上无效
  - 已统一改为 `target = [1115,666]`
  - 这说明 `VisitCabin` 的 PC 差异主要集中在**底部“再次探查”按钮位置**，而不是顶部点赞点
- 工程化补记：
  - `pc_capture.py` 当前仍基于桌面抓屏；窗口被覆盖时会截到遮挡窗口内容
  - “后台截图 / 无抢前台探针”仍作为后续优化项保留
- 注意：`p1_user_confirmed_ingame*` 这一组截图已被用户判定为**错误证据**，后续分析中不再引用

## 已确认的现状

### 1) 控制器层

文件：`assets/interface.json`

- 已存在 `PC客户端` 控制器，类型为 `Win32`
- 已配置 `display_short_side: 720`
- 当前策略是让 PC 截图先归一到 720p 坐标系，尽量复用安卓侧 ROI/点击点

建议运行条件：

- 游戏窗口尽量使用 **16:9 client 区域**
- 推荐分辨率示例：`1280x720`、`1600x900`、`1920x1080`
- Win32 点击需要窗口焦点与权限稳定，运行时建议统一管理员权限

### 2) 资源层

目录：`assets/resource/PC`

当前已存在/已草拟的 PC 资源包括：

- `assets/resource/PC/pipeline/Fishing.json`：已跟踪的 PC 专用钓鱼覆盖
- `assets/resource/PC/pipeline/StartGame_PC.json`：PC 启动/登录覆盖草案
- `assets/resource/PC/pipeline/PCLoginTouchTest.json`：PC 登录页冒烟验证草案
- `assets/resource/PC/pipeline/Close_PC.json`：PC 结束任务覆盖草案
- `assets/resource/PC/image/*`：PC 专用模板图区

另外，`assets/interface.json` 已补充测试任务：

- `[测试-PC]登录页TOUCH进入广场` -> `PCLoginTouchTest_Start`

### 3) 工具与文档

- `scripts/pc_capture.py`：用于抓取 PC 客户端窗口、缩放到 720p、裁剪 ROI
- `scripts/pc_click.py`：用于在 1280x720 坐标系下对 PC 客户端做点击探针
- `docs/pc/任务清单与进度.md`：PC 适配任务清单、状态、验证记录主文档
- `docs/pc/pc_collection_migration_todo.md`：卡带入口统一迁移与剩余 blocker 跟踪
- `docs/pc/pipeline_diff_analysis.md`：全量 pipeline 差异分析
- `docs/pc/supervision_log.md`：阶段监督与决策记录

当前截图脚本已支持：

- 自动列出候选窗口：`--list-windows`
- 若游戏窗口最小化，自动恢复再截图
- 生成原图、720p 缩放图、ROI 裁剪图
- 按预设 ROI 批量导出常用区域
- 输出 `manifest.json`，记录窗口、尺寸、截图与模板对照信息
- 生成 PC crop 与手机端模板的对照图：`--compare-templates`
- 强制把游戏 client 区域校准到 `1280x720`：`--force-720p`
- 截图前主动激活目标窗口，降低被其他窗口遮挡时的误判风险
- 进程启动后主动启用 `PerMonitorV2` DPI awareness，避免 Windows 缩放导致的坐标虚拟化

当前点击探针脚本已支持：

- 基于 `--pid` 直接锁定目标进程
- 点击前强制校准 `1280x720`：`--force-720p`
- 复用与截图脚本一致的 ROI 预设：`--preset`
- 五种点击实现：`--mode post|send|post_cursor|send_cursor|real`
- 点击前主动激活目标窗口，减少 Win32 后台点击与遮挡干扰
- 进程启动后主动启用 `PerMonitorV2` DPI awareness，避免点击坐标与屏幕物理像素不一致

当前正式执行口径（2026-03-30 更新）：

- 用户当前正在使用的游戏窗体视为**标准基线窗体**
- `scripts/pc_run_task.py` 不再默认强制 `1280x720 client`
- agent 侧 `SmartClick` / `SmartScroll` / `PatchAndClick` 也不再默认隐式做 `1280x720 client guard`
- 只有在用户明确要求，或已确认当前窗体尺寸偏离基线并阻塞识别/点击时，才显式使用 `--force-720p` / `--force-client-size`
- 禁止并行运行多个会操作游戏窗体的任务；否则多个进程各自 `resize/restore` 会污染验证结论

## 设计原则

### KISS

- 不重写整套任务，只做 **PC 差异节点覆盖**
- 先打通“启动/登录/主页/通用弹窗”，再逐模块推进

### YAGNI

- 不提前抽象“全平台通用大框架”
- 当前只解决真实遇到的 PC 差异：分辨率、图标、快捷键字母、ADB 专属动作替换

### DRY

- 相同的 PC 差异统一沉淀到 `assets/resource/PC/image` 与 `assets/resource/PC/pipeline`
- 优先复用已有 720p 坐标、公共模板、通用节点命名

### SOLID

- **单一职责**：控制器配置、PC 资源覆盖、任务规划文档分离维护
- **开放封闭**：通过 `resource/PC` 覆盖扩展，不直接污染安卓资源
- **依赖倒置**：任务层依赖统一入口节点，平台差异下沉到资源层

## PC 与安卓的核心差异

1. **ADB 专属动作不可直接照搬**
   - PC 不适合沿用 `StartApp`、商店更新等安卓专属流程
   - 处理方式：仅在 PC 覆盖层替换为 `DoNothing`、手动更新提示或新的落点判定
   - 当前离线结论：已知 ADB 专属节点已完成覆盖，但仍需实机确认流程落点正确

2. **PC UI 常带快捷键字母**
   - 同一图标旁可能出现 `H`、`B` 等快捷键提示，模板匹配容易失效
   - 处理方式：优先裁剪不含字母的 ROI；必要时补 PC 专用模板

3. **窗口分辨率与点击点偏移**
   - PC 窗口大小不固定，raw 坐标很难直接复用
   - 处理方式：统一缩放到 `short_side = 720`，仅在 PC 覆盖层微调 `roi/target/target_offset`

4. **验证证据要更完整**
   - 每次改动至少保留一组截图和一段命中日志
   - 这样方便回归，也方便后续并行拆分不同模块

## 当前风险分层

### 低风险（大概率直接复用）

- OCR 文字识别（例如“抽抽乐”“确认”等）
- ColorMatch 颜色匹配
- 返回按钮、加载转圈等通用 UI

### 中风险（需要截图对比）

- 主页右上角 Home 图标
- 邮件红点
- 任务页/底部栏图标

### 高风险（大概率要做 PC 专用模板）

- 带快捷键字母叠加的图标
- 底部导航栏布局差异
- 长路径导航任务中的局部按钮/状态图标

## 推荐工作流

1. 先在 `docs/pc/任务清单与进度.md` 领取/登记一个模块
2. 阅读 `docs/pc/pipeline_diff_analysis.md`，确认当前模块的差异风险
3. 使用 `scripts/pc_capture.py` 抓取 PC 客户端窗口与 ROI
4. 对比安卓节点，判断属于：
   - 模板差异
   - 坐标差异
   - 流程差异
5. 仅在 `assets/resource/PC` 下新增/覆盖对应内容
6. 回填验证证据到文档：
   - 截图路径
   - 日志路径
   - 生产目录同步结果

## 后续优化（非最高优先级）

- 后台截图优化：当前正式 `Win32` 控制器已配置 `FramePool`，理论上支持后台截图；但临时验证脚本 `scripts/pc_capture.py` 仍使用 `ImageGrab.grab(...)`，为避免截到前台遮挡内容，现阶段会主动激活窗口。
- 优先级判断：该项属于 **体验/工程化优化**，不是当前 P1 的最高优先级，不阻塞继续适配活动任务。
- 建议落地方向：
  1. 为 `pc_capture.py` 增加后台截图后端（优先尝试 `FramePool` / `PrintWindow`）
  2. 增加 `--no-activate` 模式，减少验证时对前台窗口的打扰
  3. 与输入模式分离评估：截图后台化后，再单独验证是否仍需要 `WithCursorPos` 类输入

## P1 当前执行口径

P1 的离线前置项已经齐备，且已拿到关键实机正样本；当前处于 **“正式任务闭环 / 补日志证据”** 阶段。建议按以下顺序继续：

1. 打开棕色尘埃2 PC 客户端，并停留在登录页或进入后的首个可见界面
2. 运行：

```powershell
python scripts/pc_capture.py
```

3. 在 GUI 中选择 `PC客户端`
4. 执行任务：
   - `[测试-PC]登录页TOUCH进入广场`
5. 若通过，再执行：
   - `[全局]启动脚本(置顶)`
6. 将截图、日志、窗口尺寸回填到 `docs/pc/任务清单与进度.md`

## 截图脚本示例

采集窗口 client 区域，并生成缩放到 `short_side=720` 的图片：

```powershell
python scripts/pc_capture.py
```

列出当前可截图的窗口：

```powershell
python scripts/pc_capture.py --list-windows
```

在 720 缩放图上裁剪 ROI 并输出模板图：

```powershell
python scripts/pc_capture.py --crop 1132 4 122 77 --crop-out assets/resource/PC/image/Home_PC.png
```

一键导出 P1/P2 常用 ROI，并生成与手机端模板的对照图：

```powershell
python scripts/pc_capture.py --tag p1_probe --preset all --compare-templates
```

对当前已打开的游戏进程强制校准到 720p，再截图：

```powershell
python scripts/pc_capture.py --pid 54776 --force-720p --tag p1_force720 --preset all --compare-templates
```

## P1 首次实机截图结果（2026-03-21）

- 目标窗口：
  - 标题：`BrownDust II`
  - 类名：`UnityWndClass`
  - 进程：`D:\Neowiz\Browndust2\Browndust2_10000001\BrownDust II.exe`
- 截图脚本已成功自动恢复最小化窗口并完成截图
- 本次 client 区域尺寸：
  - raw：`1204 x 676`
  - scaled：`1282 x 720`
- 产物：
  - `docs/pc/screenshots/p1_probe_20260321-155827_raw.png`
  - `docs/pc/screenshots/p1_probe_20260321-155827_scaled_720.png`
  - `docs/pc/screenshots/p1_probe_20260321-155827_manifest.json`
  - 以及 `home_button` / `mail_red` / `mission_button` / `union_button` / `run_icon` / `pin_icon` / `back_button` / `login_touch` 的裁剪图与模板对照图

当前观察结论：

- 已具备继续推进 P1 的基础截图证据
- 但当前窗口 client 宽高比不是严格 `16:9`，缩放后宽度为 `1282` 而非 `1280`
- 后续若点击或 ROI 出现轻微偏移，优先考虑：
  1. 调整游戏窗口到更标准的 16:9
  2. 或仅在 `assets/resource/PC/pipeline/*.json` 中微调目标节点

## P1 强制 720p 截图结果（2026-03-21）

- 执行命令：

```powershell
python scripts/pc_capture.py --pid 54776 --force-720p --tag p1_force720_exact --preset home_button --preset home_state_gacha --preset login_touch --compare-templates
```

- 校准结果：
  - 调整前 client：`1282 x 721`
  - 目标 client：`1280 x 720`
  - 调整后 client：`1280 x 720`
- 产物：
  - `docs/pc/screenshots/p1_force720_exact_20260321-160808_raw.png`
  - `docs/pc/screenshots/p1_force720_exact_20260321-160808_scaled_720.png`
  - `docs/pc/screenshots/p1_force720_exact_20260321-160808_manifest.json`

这意味着：

- 现在可以用 **严格 1280x720** 的 client 区域继续 P1/P2
- 截图脚本已经从“后处理缩放”升级为“**先校准窗口，再截图**”
- 这能显著减少 PC 端与手机端资源对比时的坐标误差

## P1 点击探针结论（2026-03-21）

- 已新增 `scripts/pc_click.py`，用于对 `login_touch` / `home_button` / `back_button` 等预设落点做快速点击实验。
- 在旧的登录落点样本上：
  - `login_touch + post`：有变化，但较弱（`diff mean ≈ 3.34`，`changed ≈ 36,754 / 921,600`）
  - `login_touch + real`：变化明显更强（`diff mean ≈ 7.11`，`changed ≈ 317,221 / 921,600`）
- 在主页态样本上：
  - `back_button + send/real`：均无明显变化
  - `home_button + send/real`：均无明显变化，符合“已在主页/当前界面无返回价值”的现象
- 本轮补充实验中，启动器 `Browndust2Starter.exe` 弹出信息框 **`No execution information available.`**，无法直接用于拉起客户端；改为直接启动 `D:\Neowiz\Browndust2\Browndust2_10000001\BrownDust II.exe` 后，P1 截图与点击实验可继续进行。
- 直接重启后的早期界面上，`login_touch + post` 再次触发了较大画面变化（`diff mean ≈ 57.67`，`changed ≈ 390,777 / 921,600`），说明点击探针已能介入更早的启动阶段；但由于仍缺正式任务日志，尚不能把该变化直接判定为“成功进入主页”。
- 后续继续排查又发现：脚本进程最初没有启用 DPI awareness，导致 Win32 取到的是**逻辑坐标**，而截图/鼠标使用的是**物理像素坐标**。这会让“看似 1280x720 的窗口”在截图中实际只占一部分区域，ROI 与点击点一起失真。
- 修复后：
  - `scripts/pc_capture.py` / `scripts/pc_click.py` 已在启动时启用 `PerMonitorV2`
  - 修复后重新读取到的实际 client 一度为 `2241 x 1263`
  - 再执行 `--force-720p` 后，截图终于与真实游戏画面一一对应
- 在 **DPI 修正后** 的有效实验里：
  - 地图界面 `home_button + post`：未观察到有效切页
  - 地图界面 `home_button + send`：未观察到有效切页
  - 地图界面 `home_button + post_cursor`：**成功回到主页，并弹出“登录1000Days通行证”弹窗**
    - 证据：`docs/pc/screenshots/p1_home_post_cursor_after_20260321-220507_raw.png`
    - 差分：`diff mean ≈ 76.47`，`changed ≈ 921,550 / 921,600`
  - 弹窗栈界面上，手动左上返回坐标 `x=58,y=32` 使用 `send_cursor` 也已确认有效：
    - 可把“1000Days”弹窗切到“公告列表”：
      - `diff mean ≈ 61.42`，`changed ≈ 921,547 / 921,600`
      - 证据：`docs/pc/screenshots/p1_popup_send_cursor_manual_after_20260321-223415_raw.png`
    - 再次点击可继续切到下一张活动广告弹窗：
      - `diff mean ≈ 44.30`，`changed ≈ 920,022 / 921,600`
      - 证据：`docs/pc/screenshots/p1_send_cursor_cycle2_20260321-223720_raw.png`

当前 P1 的核心风险仍然是：

- 历史样本表明 `PostMessageWithCursorPos` / `SendMessageWithCursorPos` 在部分页面确实更容易命中，但它们会带来肉眼可见的鼠标瞬移
- 当前分支已把 `assets/interface.json` 中 `PC客户端.win32.mouse` 回退为 **后台安全默认值** `PostMessage`
- `scripts/pc_run_task.py` / `scripts/pc_click.py` 现已默认拒绝 `*_cursor` / `seize` / `real` 这类会抢光标或焦点的模式，除非显式传入允许参数
- `scripts/pc_run_task.py` 现默认会在执行前记录原始窗体 placement，并在任务结束后自动恢复；当前默认**不再**强制改到 `1280x720`，如确需校准可显式传 `--force-720p`，如需保留临时改动后的窗体大小可显式传 `--no-restore-window`
- `scripts/pc_capture.py` 现也默认只允许 MAA 后台截图；若要退回桌面前台截图，必须显式允许
- 后续仍需继续验证：
  - 纯后台 `PostMessage` 在登录早期界面的稳定性
  - 若某些极早期界面确实只能靠 `*_cursor` 命中，是否值得只做“显式调试兜底”而不是恢复为默认行为
- 下一步优先候选应为：
  - 对正式任务入口 `PCLoginTouchTest_Start` 做日志级闭环验证
  - 继续补 Activities / Daily / Weekly 的纯后台链路验证

## 约束

- **默认不改** `assets/resource/pipeline/*`
- 只有当某段逻辑对所有平台都应修复时，才考虑回写公共资源
- 当前优先级是“能稳定跑通 PC 端日常/活动任务”，不是一次性覆盖全部实验任务

## 关联文档

- 任务看板：`docs/pc/任务清单与进度.md`
- 差异分析：`docs/pc/pipeline_diff_analysis.md`
- 监督日志：`docs/pc/supervision_log.md`
