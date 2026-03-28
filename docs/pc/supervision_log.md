# PC 适配监督日志

> 由 Claude Code 自动监督记录，供用户醒后 review

## 背景

用户于 2026-03-21 晚间发起 Codex 任务：为 MFABD2（棕色尘埃2自动化助手）进行 PC 端适配。
Codex 已完成 P0 阶段（基线建立），创建了分支 `feature/pc_bd2`，建立了文档框架和任务清单。
用户随后委托 Claude Code 持续监督推进。

## Codex P0 完成状态（已确认）

- 分支：`feature/pc_bd2` 已创建
- 文档：`docs/pc/README.md` + `docs/pc/任务清单与进度.md` 已建立
- PC 覆盖资源：
  - `assets/resource/PC/pipeline/StartGame_PC.json` — 启动/登录覆盖
  - `assets/resource/PC/pipeline/PCLoginTouchTest.json` — 登录冒烟测试
- 工具：`scripts/pc_capture.py` — PC 截图工具
- `assets/interface.json` 已修改，新增测试任务入口
- 以上文件均未 commit

## 监督决策记录

### 决策 2H：`Event_GoinEvent` 已在 PC `safe/post_cursor` 下完成正式链闭环

- **时间**：2026-03-27
- **现象**：
  - 在 Battle 子链已能正确停回活动主页之后，`Event_HomePage` 剩余风险集中在两处：
    - `Even_MamonoFollowUp_*` 仍可能掉回安卓色核分支，无法从当前账号的 `LV.1 + 阶段最高伤害量 0` 页面稳定跳过
    - `Event_MiniGame_JumpBackTOHome` 还会把活动页误当成可直接使用右上 Home 的普通页面
  - 用户同时明确要求：正式脚本优先 OCR / 模板特征点击，坐标只保留为受窗体尺寸守护约束的白名单兜底
- **分析**：
  - `Mamono` 当前 live 页面的核心语义已经稳定出现在 OCR 上，继续依赖整块模板或安卓色核没有必要
  - `MiniGame` 收尾后的真实落点仍是活动主页，因此最稳的回收方式是复用已经验证过的活动主页左上返回链，而不是继续跳 `Global_ToHomePage_HomeButton`
  - 只要把 Battle / Mamono / MiniGame 三段都接回正确父链或首页，`Event_GoinEvent` 就可以直接闭环，不需要再拆新的 PC 专用大分支
- **决策**：
  - `assets/resource/PC/pipeline/EventBattle_PC.json`
    - `Even_MamonoFollowUp_SkipUnconfigured_PC`
      - 改为 `OCR(阶段最高伤害量) + OCR(LV.1)` 组合门
    - 新增 `Even_MamonoFollowUp_UnconfiguredAfterLvck_PC`
      - 在 `Even_MamonoFollowUp_lvck` 命中 `LV.1` 后优先短路未配置页
    - 新增 `Even_MamonoFollowUp_BackInner_PC`
      - `TemplateMatch(EventBattleStageBackButtonPC.png)`
      - `SmartClick(target_mode=reco_box_center, target_offset=[17,3])`
    - `Event_MiniGame_JumpBackTOHome.next`
      - 改为 `Event_FastNormalBattleUnavailable_LeaveEvent_PC`
      - 复用活动主页左上圆形返回按钮链
- **验证结果**：
  - `debug_pyapi/event_mamono_hub_20260327-223103`
    - `Tasker.Task.Succeeded`
    - `latest_node = Global_Hub_End`
  - `debug_pyapi/event_goinevent_20260327-223521`
    - `Tasker.Task.Succeeded`
    - 关键节点顺序已覆盖：
      - `Event_FastNormalBattleUnavailable_BackFromBattle_PC`
      - `Even_MamonoFollowUp_BackInner_PC`
      - `Event_MiniGame_JumpBackTOHome`
      - `Event_FastNormalBattleUnavailable_LeaveEvent_BackButton_PC`
      - `Global_ToHomePage_Enter`
- **影响**：
  - `Event_HomePage` 已从“进行中 blocker”降为“当前活动已通模块”
  - 后续如再遇活动链问题，优先按“语义识别页 -> 专用返回按钮模板 -> 父链收口”思路扩展，不回退到热区硬编码

### 决策 2G：`Event_HomePage` 活动相关返回正式改为模板框点击，绝对坐标退回历史探针

- **时间**：2026-03-27
- **现象**：
  - 用户明确补充新的正式实现原则：
    - 尽量使用 OCR / 模板特征来点击
    - 绝对坐标不靠谱
    - 如果一定要坐标，必须实时监控窗体长宽，或者任务开始后固定窗口尺寸直到脚本结束
  - 之前 `EventBattle_PC.json` 里活动相关返回仍保留了三个硬编码热点：
    - `Event_FastNormalBattleUnavailable_PC` 用 `82,33`
    - `Event_FastNormalBattleUnavailable_LeaveEvent_PC` 用 `112,33`
    - `Even_MamonoFollowUp_SkipUnconfigured_PC` 用 `112,33`
  - 同期 live 证据已证明：
    - 活动主页左上是白色圆形返回按钮，和普通小箭头页不是同一种按钮
    - 当前 PC live 会出现运行期 `client size` 漂移，继续依赖热点坐标会放大尺寸抖动风险
- **分析**：
  - 现有 `SmartClick` 已支持 `target_mode=reco_box_center`，无需再改动作层；最小修复应集中在 pipeline 结构上，把“页面识别”和“返回按钮点击”拆成两个节点
  - 对 Battle 页 / 魔兽内页，live 左上返回实际是胶囊形返回按钮，应该直接使用对应 live 模板，而不是继续借用通用小箭头
  - 对活动主页，左上返回应使用 live 截图裁剪得到的新模板 `EventHubBackButtonPC.png`
  - 这样既符合用户“特征优先”要求，也能直接复用已提交的运行期窗口尺寸守护
- **决策**：
  - `assets/resource/PC/pipeline/EventBattle_PC.json`
    - `Event_FastNormalBattleUnavailable_PC`
      - 改为纯 OCR 识别页语义
      - `next -> Event_FastNormalBattleUnavailable_BackFromBattle_PC`
    - 新增 `Event_FastNormalBattleUnavailable_BackFromBattle_PC`
      - `TemplateMatch(EventBattleStageBackButtonPC.png)`
      - `SmartClick(target_mode=reco_box_center, target_offset=[17,3])`
      - `verify_hit_any = [Event_Event_Main_Return, Global_WaitingForLoading]`
    - `Event_FastNormalBattleUnavailable_LeaveEvent_PC`
      - 改为纯活动主页语义识别
      - `next -> Event_FastNormalBattleUnavailable_LeaveEvent_BackButton_PC`
    - 新增 `Event_FastNormalBattleUnavailable_LeaveEvent_BackButton_PC`
      - `TemplateMatch(EventHubBackButtonPC.png)`
      - `SmartClick(target_mode=reco_box_center)`
      - `verify_hit_any = [Global_ToHomePage_Enter, Global_WaitingForLoading]`
    - `Even_MamonoFollowUp_SkipUnconfigured_PC`
      - 改为纯未配置魔兽页识别
      - `next -> Even_MamonoFollowUp_BackInner_PC`
    - 新增 `Even_MamonoFollowUp_BackInner_PC`
      - `TemplateMatch(EventBattleStageBackButtonPC.png)`
      - `SmartClick(target_mode=reco_box_center, target_offset=[17,3])`
      - `verify_hit_any = [Event_Event_Main_Return, Global_WaitingForLoading]`
  - 新增点击策略顺序优先包含：
    - `controller_post_cursor`
    - `controller_send_cursor`
    - 再回退到其它后台策略和最终 `real`
- **验证结果**：
  - `debug_pyapi/event_fastnormalbattleunavailable_backfrombattle_pc_20260327-221752`
    - `Tasker.Task.Succeeded`
    - `latest_node = Global_Hub_End`
  - `debug_pyapi/event_fastnormalbattleunavailable_leaveevent_pc_20260327-221828`
    - `Tasker.Task.Succeeded`
    - `latest_node = Global_ToHomePage_Enter`
- **影响**：
  - `Event_HomePage` 当前已从“依赖人工热区修正”推进到“页面语义 + 返回按钮模板”的正式实现形态
  - 后续若再发现活动页左上返回失效，应优先从模板/ROI/阈值入手，而不是继续加新的固定坐标

### 决策 2F：`Event_HomePage` 先把 `战斗1` skip 接回 `Event_Event_Main` 父链，不提前跳首页

- **时间**：2026-03-27
- **现象**：
  - live run `debug_pyapi/event_battle_hub_20260327-193219` 证明：
    - `Event_Battle_IsMenu` 已能命中 `在战斗中获胜`
    - `Event_FastNormalBattleUnavailable_PC` 已能命中底部 `战斗1`
    - 第一次左上返回也确实生效
  - 但失败截图显示第一次返回后的页面不是首页，而是季节活动主页面 `The EROSION`
  - 旧实现把这个状态继续喂给 `Global_ToHomePage_Enter / Reset`，导致 `Event_Battle_Hub` 子链超时
  - 随后完整回归 `debug_pyapi/event_homepage_20260327-194021` 暴露出更关键的语义问题：
    - `Event_Event_Main` 是父节点，会顺序跑 `Battle -> 魔兽追踪者 -> 小活动`
    - 如果 Battle 子链把页面提前带回首页，父节点接下来的 `Event_Mamono_Hub / Event_MiniGame_Hub` 就会在错误页面上继续执行，污染整个 `Event_HomePage`
- **分析**：
  - 当前 live 账号的 Battle 分支真实语义不是“战斗1 -> 回首页”，而是“战斗1 -> 返回活动主页面 -> 结束 Battle 子链”
  - 因此更符合安卓父链 contract 的修法是：
    - `Event_FastNormalBattleUnavailable_PC` 第一次返回后显式识别活动主页面
    - 命中活动主页面后直接 `Global_Hub_End` 结束当前 `[JumpBack]Event_Battle_Hub` 子链
    - 把是否继续 `魔兽追踪者 / 小活动` 的决定权交还给父节点 `Event_Event_Main`
  - 为调试活动主页面自身的返回热区，仍保留了 `Event_FastNormalBattleUnavailable_LeaveEvent_PC` 辅助节点；实测 `debug_pyapi/event_fastnormalbattleunavailable_leaveevent_pc_20260327-193939` 已证明活动主页面左上白色圆形返回按钮中心应为 `112,33`，而不是通用 `82,33`
- **决策**：
  - `assets/resource/PC/pipeline/EventBattle_PC.json`
    - `Event_FastNormalBattleUnavailable_PC.verify_hit_any` 去掉首页验证，只保留 `Event_Event_Main_Return / Global_WaitingForLoading`
    - `Event_FastNormalBattleUnavailable_PC.next` 改为优先落到新节点 `Event_FastNormalBattleUnavailable_EventMain_PC`
    - 新增 `Event_FastNormalBattleUnavailable_EventMain_PC -> Global_Hub_End`
    - `Event_FastNormalBattleUnavailable_LeaveEvent_PC` 仅保留为活动主页面独立返回探针/辅助节点，不再作为 Battle 子链主路径
- **验证结果**：
  - `debug_pyapi/event_homepage_20260327-194509`
    - Battle 分支执行顺序已变为：
      - `Event_FastNormalBattleUnavailable_PC`
      - `Event_FastNormalBattleUnavailable_EventMain_PC`
      - `Global_Hub_End`
    - 说明 Battle skip 已正确回到活动主页面并结束子链，不再提前跳首页
- **影响**：
  - `Event_HomePage` 当前主 blocker 已从 `普通战斗1 / 战斗1` 收口问题，前移到：
    - `Even_MamonoFollowUp_*` 的 PC 页面识别/skip 语义
    - `Event_MiniGame_Hub` 的正式适配
  - 同时进一步确认：**本轮失败不是起跑时窗口没有强制到 720p 导致**；各次回归起跑前均已 `1280x720`

### 决策 2C：`StartGame_Start` 先按“主页态 safe 收口”最小修复闭环，再继续后续生产任务

- **时间**：2026-03-27
- **现象**：
  - 历史运行 `debug_pyapi/startgame_start_20260326-175226` 已证明 PC 启动链能够回到主页
  - 真实失败点在于到主页后仍继续进入 `StartGame_MainMsgBox_Remove -> StartGame_BackMapPage2`，最终把空白点击循环耗尽
  - 本轮从当前主页态复跑 `StartGame_Start` 时，又额外暴露出 `StartGame_Check_App_Alive` 对“客户端已在游戏内”缺少收口分支
- **分析**：
  - Android 语义里的 `StartGame_MainMsgBox_Remove` 是“主页弹窗清理入口”，但 PC 当前场景里更需要一个“主页已就绪即可停止”的落点
  - 直接大改整条启动链风险过高，最小修复应该集中在：
    - 主页清理尾部增加 PC 成功落点
    - `Check_App_Alive` 增加主页/箱庭短路入口
- **决策**：
  - 新增 `StartGame_HomeReady_PC`
  - 以左侧 `经营管理` 图标模板作为 safe 模式主页锚点，不再继续误走 `StartGame_BackMapPage2`
  - `StartGame_Check_App_Alive.next` 增补 `StartGame_MainMsgBox_Remove` / `StartGame_SandPlayPage`
- **验证结果**：
  - `debug_pyapi/startgame_mainmsgbox_remove_20260327-044353`
    - `StartGame_HomeReady_PC` 命中成功
  - `debug_pyapi/startgame_start_20260327-044456`
    - `StartGame_Start` 在 `safe` 模式下直接成功结束
    - `latest_node = StartGame_HomeReady_PC`
- **影响**：
  - `StartGame_Start` 已从“主页尾差 blocker”推进到“主页态可正式成功”
  - 后续优先级可以按生产顺序继续切到 `Daily_HomePage`
  - 冷启动标题页/登录页的整链回归仍可后补，但不再阻塞当前顺序推进

### 决策 2D：`Global_ToHomePage_LastNightStoryControls_PC` 的对白跳过应改用 `F2`，不再继续走 `F3`

- **时间**：2026-03-27
- **现象**：
  - 用户 live 观察确认：右上 `F2` 是“快速跳过对白”，而 `F3` 只是“加速对白”
  - 旧实现 `Global_ToHomePage_LastNightStoryControls_PC` 使用 `F3` 热点 `1193,42`
  - 这虽然偶尔也能把对白推进掉，但效率明显更差，并不符合真实 UI 语义
- **分析**：
  - `docs/pc/screenshots/live_dialogue_for_template_20260324-204319_manifest.json` 记录了对白图标裁剪 ROI 为 `[980,0,250,95]`
  - 结合 `assets/resource/PC/image/LastNightDialogueOverlayIconsPC.png` 中 `F1/F2/F3` 的相对位置，可把 `F2` 中心近似反推到 `1097,42`
  - 因为当前目标是“尽快脱离对白态”，使用 `F2` 比继续复用 `F3` 更符合 KISS 和真实行为
- **决策**：
  - 将 `assets/resource/PC/pipeline/Global_PC.json` 以及运行副本中的 `Global_ToHomePage_LastNightStoryControls_PC.target` 从 `1193,42` 改为 `1097,42`
  - 节点说明同步改为“`F2` 快速跳过对白”，并把 `F3` 保留为历史探索结论
- **影响**：
  - 后续再回到 `拉德尔` 等对白页时，PC 恢复链会优先执行真正的快速跳过
  - 2026-03-26 关于 `F3` 的历史实验记录仍保留，但不再代表当前实现

### 决策 2E：`QuickHunt_Start` 先按最小 PC override 打通正式链路，`Global_ToSandBox_Reset` 留作非阻塞优化

- **时间**：2026-03-27
- **现象**：
  - 用户确认 PC 顶部免费次数显示与安卓一致，真实文本同样是 `0/60`
  - 旧的 `QuickHunt_NoRiceAP_Skip` / `QuickHunt_NoTorchesAP_Skip` 在 PC 上经常只识别到单个 `0`
  - `QuickHunt_CrystalCave` 在 PC 720p 现场里还可能直接落在“快速狩猎数量弹窗”，导致安卓旧入口识别先超时
- **分析**：
  - 当前 blocker 不是正则，而是 ROI 过窄，导致 OCR 只截到了 `0/60` 的左半边
  - 若直接改安卓共享链，会把已稳定的移动端逻辑一起带动，风险高于收益
  - 更符合 KISS/YAGNI 的方案是只在 `Battle_PC.json` 里做最小 override：
    - 统一修正 PC 720p 头部 ROI
    - 给 `CrystalCave` 增加“已在数量弹窗”分支
    - 保持安卓原始 `CollectMapCrystalCave` 作为最终回退
- **决策**：
  - `QuickHunt_NoRiceAP_Skip` 与 `QuickHunt_NoTorchesAP_Skip` 统一改为 `roi = [1048,24,84,34]`
  - `QuickHunt_NoRiceAP_Skip` 继续保留 `expected = ^0/\\d+$`，并在命中后通过 `PatchBatch` 将运行时 `QuickHunt_Hub.next` 改为：
    - `[JumpBack]QuickHunt_AdventureRoute`
    - `[JumpBack]QuickHunt_CrystalCave`
    - `Global_Hub_End`
  - `QuickHunt_CrystalCave.next` 改为：
    - `QuickHunt_NoTorchesAP_Skip`
    - `QuickHunt_FastBattleMAXTouchCrystalCave`
    - `QuickHunt_CollectMapCrystalCave`
  - 新增 `QuickHunt_FastBattleMAXTouchCrystalCave`
    - `roi = [650,372,190,60]`
    - `target = [782,389]`
- **验证结果**：
  - `debug_pyapi/quickhunt_crystalcave_20260327-133252`
    - 已能命中 `QuickHunt_FastBattleMAXTouchCrystalCave`
  - `debug_pyapi/quickhunt_crystalcave_20260327-133706`
    - `QuickHunt_NoTorchesAP_Skip` 已识别完整 `0/60`
    - `succeeded = true`
  - `debug_pyapi/quickhunt_start_20260327-133839`
    - `QuickHunt_Start` 最终成功收口到 `Global_Hub_End`
    - `job_status.succeeded = true`
- **影响**：
  - `QuickHunt_Start` 已从“主链 blocker”下降为“已通待优化”
  - 剩余问题收敛为 `Global_ToSandBox_Reset` 在少数实景页的 false-negative / timeout，不再阻塞正式任务完成
  - 后续优先级可以转向 `Event_HomePage` / `Redemption_HomePage`

### 决策 1：Codex 任务已完成，无法非交互式 resume

- **时间**：2026-03-21
- **现象**：Codex 会话日志最后事件为 `task_complete`，表示任务已结束
- **分析**：`codex resume` 是交互式 TUI 工具，无法通过管道/脚本自动驱动
- **决策**：由 Claude Code 直接接管后续推进工作，不再尝试与 Codex 对话
- **影响**：后续 P1-P6 的实际代码/配置工作由 Claude Code 完成

### 决策 2：P1 验证阶段的处理策略

- **问题**：P1 需要 PC 客户端实际运行冒烟验证，但用户已入睡，无法手动启动游戏
- **分析**：
  - PC 冒烟验证需要游戏客户端实际运行，需要截图/日志证据
  - 当前环境下无法确认游戏是否在运行
  - 即使游戏在运行，也需要 Win32 截图权限
- **决策**：跳过 P1 的实机验证部分，先推进 P2（通用 UI 差异层）的代码准备工作
- **原因**：P2 的代码/配置工作可以离线完成，不需要游戏运行

### 决策 2A：`LastNight` 的 PC 正式回收 blocker 已从 `Global_BackToQC1` 后移到 `Global_ToHomePage`

- **时间**：2026-03-25
- **现象**：
  - `Weekly_LastNight_End` 进入恢复链后，失败现场并不落在 `Global_BackToQC1`
  - 单独运行 `Global_ToHomePage` 时，失败截图固定在 `LastNight RESULT` 页：
    - `debug_pyapi/global_tohomepage_20260325-013751/on_error/Global_ToHomePage_2026.03.25-01.38.14.527.png`
  - 从正式链 `Weekly_LastNight_LeavButt` 继续往后跑时，失败截图固定在 `成长` 页：
    - `debug_pyapi/weekly_lastnight_leavbutt_20260325-014116/on_error/Global_ToHomePage_Reset_2026.03.25-01.43.14.678.png`
- **分析**：
  - `Weekly_LastNight_End` 的 PC override 已经把 `next` 改成 `[JumpBack]Global_ToHomePage`
  - `debug_pyapi/weekly_lastnight_leavbutt_20260325-014116/summary.json` 显示 `Global_ToHomePage_Reset` 在 `成长` 页能识别左上返回箭头，但背景安全点击会出现假成功后持续失败，说明问题不在“认不到返回箭头”，而在“该页需要专门的恢复语义”
  - 因此继续投入 `Global_BackToQC1` 没有收益，应该把精力集中到 `Global_ToHomePage` 对 PC 专有结果页/成长页的恢复
- **决策**：
  - 在 `assets/resource/PC/pipeline/Global_PC.json` 增加两个专用恢复节点：
    - `Global_ToHomePage_LastNightResult_PC`
    - `Global_ToHomePage_Growth_PC`
    - `Global_ToHomePage_GrowthVerify_PC`
  - 两者都放在 generic `Global_ToHomePage_Reset` 之前，避免继续依赖背景安全点击在该类页面上假收口
- **影响**：
  - P1 剩余工作从“是否要做 `Global_BackToQC1` 的 PC override”收敛为“验证 `Global_ToHomePage` 新增恢复点是否打通正式链”
  - 后续 live 回归应优先验证：
    - `Global_ToHomePage_LastNightResult_PC`
    - `Global_ToHomePage_GrowthVerify_PC`
    - `Weekly_LastNight_LeavButt -> Weekly_LastNight_End -> Global_ToHomePage`

### 决策 2B：`GrowthVerify` 必须显式校验 `成长` 标题消失，不能再依赖按钮闪烁 diff

- **时间**：2026-03-25
- **现象**：
  - `debug_pyapi/weekly_lastnight_leavbutt_20260325-014116/summary.json` 与对应 on_error 截图表明：旧的 `Global_ToHomePage_Growth_PC` 虽然能命中左上返回箭头，但 `SmartClick` 的小 ROI 会把按钮高亮当成“页面已退出”。
- **分析**：
  - 问题不只是“成长页需要 real click”，而是“旧成功判定把局部 hover/press 闪烁误判成整页退出”。
  - 继续沿用旧节点会让 `Global_ToHomePage` 日志表面成功、实际仍停在 `成长` 页，污染后续判断。
- **决策**：
  - 保留 `Global_ToHomePage_Growth_PC` 作为对照，不再作为主入口。
  - 新增 `Global_ToHomePage_GrowthVerify_PC`，并把 `Global_ToHomePage.next` 切到该节点：
    - 仍以 `成长` 标题为锚点
    - 点击目标改到更接近真实箭头中心的位置
    - `detect_roi` 避开左上按钮闪烁区域
    - 使用 `verify_miss_all=[\"Global_ToHomePage_GrowthVerify_PC\"]` + `require_verify=true`
- **影响**：
  - 当前回收链的主要 live 验证点已经从“有没有 PC 节点”收敛为“`GrowthVerify` 能否在真实 `成长` 页稳定退出”。

### 决策 3：推进策略

- **计划**：
  1. 审查现有安卓 pipeline 资源，识别 PC 差异点
  2. 为 P2 通用 UI 差异层准备 PC 覆盖节点框架
  3. 分析 P3 领奖任务的 pipeline，标注需要 PC 适配的节点
  4. 整理发现写入文档
- **原因**：这些分析工作不需要实机验证，可以提前完成，大幅加速后续实际适配进度

### 决策 4：Pipeline 全量扫描与 ADB 节点覆盖

- **时间**：2026-03-21
- **操作**：
  1. 扫描全部 29 个 pipeline JSON 文件，查找 `StartApp`/`StopApp`/`Shell` 动作
  2. 发现 6 个 ADB 专属节点（分布在 `StartGame.json` 和 `Close.json`）
  3. **修复 Codex 遗留问题**：`StartGame_PC.json` 中 `StartGame_Start` 丢失了 `Env_AccountSave_Switch`（存档切换入口），已补回
  4. 新增 `StartGame_Check_App_Alive` 的 PC 覆盖（DoNothing，跳过进程检查）
  5. 新增 `StartGame_RunApp` 的 PC 覆盖（enabled: false）
  6. 创建 `Close_PC.json`（将 StopApp 替换为 StopTask）
- **验证**：所有 PC pipeline JSON 均通过 `json.load()` 验证
- **产出**：
  - 修改 `assets/resource/PC/pipeline/StartGame_PC.json` — 增加 3 个覆盖节点
  - 新建 `assets/resource/PC/pipeline/Close_PC.json` — 1 个覆盖节点
  - 新建 `docs/pc/pipeline_diff_analysis.md` — 全量差异分析文档

### 决策 5：PC 差异分析结论

- **低风险（大概率可以直接复用安卓模板）**：
  - OCR 文字识别（如"抽抽乐"、"确认"等游戏内中文文字）
  - ColorMatch 颜色匹配（720p 缩放后一致）
  - 返回按钮、加载画面等通用 UI 元素
- **中风险（需要实机截图对比验证）**：
  - 主页右上角 Home 图标（`MainHomeIceGE.png`）
  - 底部栏图标（工会、任务等）
  - 邮件红点图标
- **高风险（PC 可能需要专用模板）**：
  - PC 界面中带快捷键字母的图标（如 `H`、`B` 叠加）
  - 底部导航栏布局可能不同
- **阻塞项**：以上中/高风险项均需要 PC 客户端实际截图对比才能确认。建议用户醒后优先运行 `python scripts/pc_capture.py` 截取主页截图

## 当前工作区状态

### PC pipeline 覆盖文件清单

| 文件 | 节点数 | 状态 |
|---|---|---|
| `assets/resource/PC/pipeline/StartGame_PC.json` | 9 | 已修改(Codex创建+Claude修复) |
| `assets/resource/PC/pipeline/PCLoginTouchTest.json` | 4 | Codex 创建 |
| `assets/resource/PC/pipeline/Fishing.json` | 19 | 已存在(仓库原有) |
| `assets/resource/PC/pipeline/Close_PC.json` | 1 | Claude 新建 |

### 文档清单

| 文件 | 状态 |
|---|---|
| `docs/pc/README.md` | Codex 创建 |
| `docs/pc/任务清单与进度.md` | Codex 创建 |
| `docs/pc/pipeline_diff_analysis.md` | Claude 新建 |
| `docs/pc/supervision_log.md` | Claude 新建(本文件) |

## 用户醒后建议操作

1. **审查本文件**所有决策记录
2. **审查 `docs/pc/pipeline_diff_analysis.md`** 中的差异分析
3. **启动 PC 游戏客户端**，运行 `python scripts/pc_capture.py` 截取主页面截图
4. **对比截图与安卓模板**，确认哪些模板需要制作 PC 专用版
5. **运行冒烟测试** `[测试-PC]登录页TOUCH进入广场`，验证登录流程
6. 决定是否提交当前更改（建议先验证通过再提交）

## 后续同步记录

### 2026-03-21 / Codex 文档回写同步

- Codex 已复核本监督日志与 `pipeline_diff_analysis.md`
- 主文档 `docs/pc/README.md` 与 `docs/pc/任务清单与进度.md` 已同步最新离线分析结果
- 当前结论未变化：**下一阻塞点仍是用户本机 PC 实机截图与冒烟验证**

### 2026-03-21 / Codex 启动 P1

- Codex 已再次复核 P1 前置项，结论为：**离线前置项已完成**
- `PCLoginTouchTest.json` 已补齐统一落点判定：
  - 先识别主页“抽抽乐”
  - 若存在右上 Home 按钮，则点击后再次确认主页
- `StartGame_PC.json` 已恢复 `StartGame_TouchStart` 的主要 `next` 链，避免与安卓基线脱节
- 当前 P1 已正式进入“待实机执行”的状态

### 2026-03-21 / Codex 完成首轮实机截图

- Codex 检测到当前游戏窗口：
  - 标题：`BrownDust II`
  - 类名：`UnityWndClass`
  - 进程：`D:\Neowiz\Browndust2\Browndust2_10000001\BrownDust II.exe`
- 截图前发现窗口处于最小化状态；已通过脚本自动恢复后再截图
- 已输出：
  - raw / scaled 截图
  - manifest
  - 常用 ROI 裁剪图
  - PC crop 与手机端模板的对照图
- 当前新结论：
  - P1 已拿到第一批实机截图证据
  - 下一阻塞点从“缺截图”收敛为“缺自动化任务执行日志”

### 2026-03-21 / Codex 增强截图脚本为强制 720p

- 应用户要求，截图脚本已支持通过 `--force-720p` 主动把游戏 client 区域校准到 `1280x720`
- 已对当前游戏进程 `pid=54776` 实测：
  - 调整前：`1282 x 721`
  - 调整后：`1280 x 720`
- 当前结论：
  - P1 后续验证建议统一基于强制 720p client 条件进行

### 2026-03-21 / P1 点击探针脚本与结论补记

- 已新增 `scripts/pc_click.py`
  - 支持 `--pid`
  - 支持 `--force-720p`
  - 支持 `--preset`
  - 支持 `--mode post|send|post_cursor|send_cursor|real`
- 已同步增强：
  - `scripts/pc_capture.py` / `scripts/pc_click.py` 在操作前主动激活目标窗口，减少前台遮挡干扰
- 关键探针结论：
  - 历史登录页样本上，`login_touch + real` 明显强于 `login_touch + post`
    - `post`: `diff mean ≈ 3.34`，`changed ≈ 36,754 / 921,600`
    - `real`: `diff mean ≈ 7.11`，`changed ≈ 317,221 / 921,600`
  - `back_button + send/real`：无明显变化
  - `home_button + send/real`：无明显变化（更像当前已在主页或无返回收益）
- 当前监督判断：
  - P1 的主要技术风险已从“不会截图”转为“**Win32 默认 mouse 模式是否足够可靠**”
  - `assets/interface.json` 当前 `mouse = PostMessageWithWindowPos`，后续优先验证 `SendMessageWithCursorPos` / `PostMessageWithCursorPos`

### 2026-03-21 / 启动器异常与直接拉起补记

- 为了回到更干净的早期界面，本轮尝试重启 PC 客户端
- 结果：
  - 启动 `C:\ProgramData\Neowiz\Browndust2Starter\Browndust2Starter.exe` 后，出现信息框：
    - 标题：`Browndust2 Starter Information`
    - 文本：`No execution information available.`
  - 启动器未能继续拉起游戏
- 降级策略：
  - 直接启动 `D:\Neowiz\Browndust2\Browndust2_10000001\BrownDust II.exe`
  - 重新拿到游戏窗口与新进程（本轮示例 PID：`54564`）
- 补充观察：
  - 在这次“直接拉起”的早期界面上，`login_touch + post` 触发了更大的画面变化：
    - `diff mean ≈ 57.67`
    - `changed ≈ 390,777 / 921,600`
  - 说明点击探针已能介入更早的启动阶段
  - 但由于依旧缺少正式任务执行日志，尚不能据此认定已经稳定落到主页

### 2026-03-21 / DPI 缩放问题定位与修复

- 本轮继续 P1 时发现一个更底层的问题：
  - `UnityWndClass` 的 Win32 坐标最初拿到的是**逻辑坐标**
  - `ImageGrab` / 鼠标 / 屏幕像素使用的是**物理坐标**
  - 结果是：看似已经“校准到 1280x720”，但截图里实际游戏画面只占一小块，ROI 与点击都会偏掉
- 修复动作：
  - `scripts/pc_capture.py` / `scripts/pc_click.py` 启动时主动启用 `PerMonitorV2`
  - 修复后重新读取到的实际 client 一度为 `2241 x 1263`
  - 再执行 `--force-720p` 后，截图终于能与实际游戏画面一一对应
- 监督判断：
  - 之前不少“点击弱响应”的结论需要降级为**参考**，不能再把它们当作最终定论
  - 从这一刻起，P1 的有效证据应优先采用 **DPI 修正后的新截图与新探针**

### 2026-03-21 / DPI 修正后 Home 按钮输入模式验证

- 修复 DPI 后，当前游戏处于箱庭/地图界面，右上 `home_button` 可见，适合作为新的输入模式样本
- 实测结果：
  - `home_button + post`：未观察到有效切页
  - `home_button + send`：未观察到有效切页
  - `home_button + post_cursor`：**成功切到主页，并弹出“登录1000Days通行证”弹窗**
    - 证据：`docs/pc/screenshots/p1_home_post_cursor_after_20260321-220507_raw.png`
    - 差分：`diff mean ≈ 76.47`
    - 变化像素：`≈ 921,550 / 921,600`
- 决策：
  - 将当前分支 `assets/interface.json` 中 `PC客户端.win32.mouse` 暂时改为 `PostMessageWithCursorPos`
- 原因：
  - 这是目前在 **DPI 修正后** 唯一已拿到明确正样本的 Win32 模式
  - 比继续保留 `PostMessageWithWindowPos` 更符合当前证据

### 2026-03-21 / P1 阶段收敛与后台截图优化记账

- 本轮继续在 DPI 修正后的真实启动链路上推进 P1：
  - 已重新抓到 `TOUCH TO START` 界面
  - `login_touch + PostMessageWithCursorPos` 成功进入地图
  - `home_button + PostMessageWithCursorPos` 成功回到主页/弹窗栈
  - `x=58,y=32 + SendMessageWithCursorPos` 成功继续清理弹窗
- 监督判断：
  - **P1 已不再卡在“是否能完成登录页点击”**
  - 当前 P1 所处阶段应更新为：**已拿到实机正样本，待正式任务入口与日志闭环**
- 另记一项后续优化：
  - 当前临时验证脚本 `pc_capture.py` 仍基于桌面截图，会主动激活窗口，影响日常使用
- 但正式 `Win32` 控制器已配置 `FramePool`，后台截图在框架层理论上可行
- 因此将“后台截图 / 无抢前台探针”列为 **后续优化项，非最高优先级**

### 2026-03-21 / 用户确认正式进游戏 + P2 首页差异落点

- 本轮补抓了首页截图：
  - 首页：`p2_home_template_probe_clear2_20260321-234317_raw.png`
- 监督结论更新：
  - **P1 当前阶段**：已拿到实机点击正样本，待正式日志闭环
  - **P2 当前阶段**：已拿到首页公共节点首轮实测结论
- P2 首轮结论：
  - `BackButGe*` / `MailAtMainRedGe`：ROI 仍能覆盖目标，优先判定为**模板差异**
  - `MissionsGE` / `MainBotmUnion*`：当前 PC 首页布局与安卓存在位移，属于**ROI 差异优先**
- 日志侧补充：
  - `install/debug/maa.log` 最新写入仍停留在 `2026-03-21 22:14:30`
  - 目前看到的仍是 `install/interface.json` 的 `error_key=option` 解析失败，尚无新的正式任务成功日志
  - 后续只读排查已进一步收敛：最可疑根因是 `option["5星料理开关"]` 使用了 `type = checkbox` + 数组型 `default_case`，而当前本地 `MaaPiCli/Parser` 版本大概率还不兼容
- 后续修正：
  - `p1_user_confirmed_ingame*` 系列文件已被用户明确判定为错误证据，后续监督记录中不再将其视为有效样本

### 2026-03-22 / 用户人工确认图标与首批 P2 素材

- 用户已明确确认以下标注均正确：
  - 返回按钮
  - 工会按钮
  - 邮件红点
  - 任务按钮
  - 地图/箱庭页 Home 按钮
- 用户另补充：`Home` / `工会` / `任务` / `邮箱` 的右上角均带红点；其语义为“有新内容待查看”，属于安卓/PC 共通设计，不是 PC 独有特征
- 本轮据此落地了首批 PC 资源草案：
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
- 监督判断：
  - P2 已从“只做差异分析”推进到“开始落首批 PC 模板/ROI 覆盖”
  - 这些资源仍是草案，需要继续用实机页面验证命中率与误判率

### 2026-03-22 / Home 按钮误判复核与修正

- 用户明确指出：执行 `p2_continue_20260322_20260322-023547*` 时，当前页面并不存在右上 Home 按钮
- 复核结论：
  - 先前“当前页存在 Home 按钮”的判断应判定为**人工误判**
  - `p2_continue_20260322*` 与 `p2_after_home_click_20260322*` 只能作为“同一 ROI 截图/点击实验”记录，**不能**作为 Home 按钮正样本
  - 当前仍有效的 Home 正样本应继续以地图/箱庭页截图为准，例如：
    - `docs/pc/screenshots/p1_post_login_map_before_home_20260321-225045_raw.png`
- 修正动作：
  - `PCLoginTouchTest_HomeButton` 改为与安卓一致：先识别 `pin/run`，再点击固定 Home 入口
  - 新增 `assets/resource/PC/pipeline/Global_PC.json`，收紧 `Global_OnceHomeButton` 为 `threshold: 0.9`
  - `scripts/pc_capture.py` 中 `home_button` 预设说明已改为“仅地图/箱庭页适用”
- 当前监督判断：
  - P1 的既有正样本未被推翻；被推翻的是我对 `p2_continue_20260322*` 这组截图的解释
  - 后续若要再次确认 Home 模板，只能在**明确处于地图/箱庭页**时验证

### 2026-03-22 / 无弹窗主页复核 + Daily_Busin / Weekly_Arcade 首轮覆盖

- 本轮先手动关闭了首页经营弹窗，重新抓到无弹窗主页：
  - `docs/pc/screenshots/p2_after_cancel_20260322-034109_raw.png`
  - 同时补了一张叠框复核图：
    - `docs/pc/screenshots/p2_after_cancel_20260322-034109_annotated_boxes.png`
- 基于这批截图，监督结论继续收敛：
  - `Daily_Busin_Claim` 的安卓 OCR ROI 已明显偏到“计时/互动按钮”区域，PC 下不能直接复用
  - `Daily_Busin_Claim` 的安卓模板 ROI 也只覆盖到经营管理图标局部，需要单独补 PC 资源
  - `Weekly_Arcade_GoIn` 的安卓 OCR ROI 在 PC 首页会切掉“街机游戏”文本左侧，存在漏识别风险
  - `Weekly_VisitCabin_GoIn` 当前安卓大 ROI 仍能覆盖“我的小屋”，因此继续按“暂不改流程、先不补 override”处理
- 本轮已落实的代码/资源动作：
  - `assets/resource/PC/image/MainBotmBusinGE.png`
  - `assets/resource/PC/image/MainBotmBusin_F_GE.png`
  - `assets/resource/PC/pipeline/Daily_PC.json` 新增 `Daily_Busin_Claim`
  - 新建 `assets/resource/PC/pipeline/Weekly_PC.json`，补 `Weekly_Arcade_GoIn`
  - `scripts/pc_capture.py` 新增 `busin_button` / `arcade_button` 预设
- 监督判断：
  - P2 已从“首页公共按钮模板/ROI 首批草案”继续推进到“**开始覆盖 Daily / Weekly 的首页入口节点**”
  - P3/P4 虽然仍未完成正式任务链验证，但已不再是纯空白状态
- 额外工程化记录：
  - 本轮曾再次遇到一个现象：即使已经按 BrownDust hwnd 定位窗口，只要有其他窗口实际覆盖其显示区域，`pc_capture.py` 仍可能截到覆盖窗口内容
  - 这进一步证明“后台截图 / 无抢前台探针”不是伪需求，而是后续确实值得收敛的工程项；但当前仍保持**非最高优先级**

### 2026-03-22 / VisitCabin 实机点击修正

- 本轮继续在游戏内做了 `VisitCabin` 链的实机验证：
  1. 从首页进入 `我的小屋`
     - `docs/pc/screenshots/p2_visit_cabin_try_20260322-040904_raw.png`
  2. 直接按安卓 `Weekly_VisitCabin_TabChg.target=[136,200]` 点击
     - 结果：未切到参观页
     - 证据：`docs/pc/screenshots/p2_visit_cabin_tabchg_try_20260322-041628_raw.png`
  3. 改为点击 PC 实际“参观”入口（约 `[114,167]`）
     - 结果：成功切入参观页
     - 证据：`docs/pc/screenshots/p2_visit_cabin_bike_try_20260322-042602_raw.png`
  4. 在参观页继续验证 `Weekly_VisitCabin_ModChg`
     - 安卓 `target=[212,175]` 在 PC 上会偏到“好友”
     - 改为约 `[176,145]` 后，成功切到“随机”
     - 证据：`docs/pc/screenshots/p2_visit_cabin_random_try_20260322-044840_raw.png`
- 已据此更新：
  - `assets/resource/PC/pipeline/Weekly_PC.json`
    - `Weekly_VisitCabin_TabChg.target=[114,167]`
    - `Weekly_VisitCabin_ModChg.target=[176,145]`
- 监督判断：
  - `VisitCabin` 这条链目前已经从“只有首页入口推测”推进到“**拿到小屋内页 target 失效/修正的实机证据**”
  - 这说明 PC 端并非只有模板/ROI 差异，**固定 target 也可能在内页发生系统性偏移**
  - 但本轮仍然遵守了最小改动原则：仅在安卓 target 被实机证明确实失效后，才做 PC target override

### 2026-03-22 / VisitCabin 点赞链实机修正

- 本轮继续把 `VisitCabin` 的点赞/再次探查链跑到了更后面：
  - 先清理了主页广告/公告弹窗栈，回到可操作主页：
    - `docs/pc/screenshots/p2_home_cleaned_20260322-110233_raw.png`
    - `docs/pc/screenshots/p2_home_cleaned2_20260322-110351_raw.png`
  - 重新进入 `我的小屋 -> 参观 -> 随机`：
    - `docs/pc/screenshots/p2_like_chain_house_20260322-110822_raw.png`
    - `docs/pc/screenshots/p2_like_chain_visit_20260322-110943_raw.png`
    - `docs/pc/screenshots/p2_like_chain_random_20260322-111113_raw.png`
- 实机结果继续收敛：
  - 顶部点赞点 `target=[1144,94]` 在 PC 参观页仍然有效
    - 连续验证到 `Like1 ~ Like4`
    - 证据：
      - `docs/pc/screenshots/p2_like_chain_after_like1_20260322-111252_raw.png`
      - `docs/pc/screenshots/p2_like_chain_after_like2_20260322-111734_raw.png`
      - `docs/pc/screenshots/p2_like_chain_after_like3_20260322-112233_raw.png`
      - `docs/pc/screenshots/p2_like_chain_after_like4_20260322-112651_raw.png`
  - 底部“再次探查”按钮的安卓 target `=[850,658]` 在 PC 上无效
    - 证据：`docs/pc/screenshots/p2_like_chain_after_reexplore1_20260322-111439_raw.png`
  - 改为点击约 `[1115,666]` 后，连续 3 次均成功切到下一个参观目标
    - 证据：
      - `docs/pc/screenshots/p2_like_chain_after_reexplore1_fix_20260322-111605_raw.png`
      - `docs/pc/screenshots/p2_like_chain_after_reexplore2_20260322-111942_raw.png`
      - `docs/pc/screenshots/p2_like_chain_after_reexplore3_20260322-112442_raw.png`
- 已据此更新：
  - `assets/resource/PC/pipeline/Weekly_PC.json`
    - `Weekly_VisitCabin_Like1Chg.target=[1115,666]`
    - `Weekly_VisitCabin_Like2Chg.target=[1115,666]`
    - `Weekly_VisitCabin_Like3Chg.target=[1115,666]`
- 监督判断：
  - `VisitCabin` 链当前已经不只是“入口与 tab 修正”，而是拿到了**连续点赞 + 连续再次探查**的实机证据
  - 目前最合理的结论是：
    - PC 与安卓在 `VisitCabin` 页面的 OCR 文案基本一致
    - 主要差异集中在底部按钮和部分左侧菜单的固定点击点
  - 这使得 `Weekly_Start` 的 PC 适配信心明显提升

### 2026-03-22 / Glupy 餐厅内页 Home 分流与后台输入结论
- 继续复盘 `Activities_Start` 从 `Glupy Diner` 起跑失败的两类页面：
  - 预览主页变体：底栏完整、右下角存在 `Glupy Diner / 返回战场` banner，可直接作为“可用主页变体”
  - 餐厅内页：左侧餐厅功能入口可见、右上存在 `Home` 图标，但不属于普通主页
- 结合 `debug_pyapi/activities_start_20260322-191517/maa.log` 收敛出新的直接根因：
  - `Global_ToHomePage` 之前只是“文档上认为可把预览页当主页”，但 pipeline 本身并没有真的把预览页识别成成功态
  - 餐厅内页右上 `Home` 用通用 `MainHome*` 模板时，最好得分仅约 `0.8286`，低于现有 `0.9` 阈值，因此根本进不了点击步骤
- 本轮据此落地两项修正：
  - 在 `assets/resource/PC/pipeline/Global_PC.json` 新增 `Global_ToHomePage_GlupyPreview_PC`
    - 直接把 `GlupyDinerReturnPC.png` 识别到的预览页视为成功态
    - 明确不再自动点预览页左上箭头，因为它在 PC 上会进入活动包内页
  - 在 `assets/resource/PC/pipeline/Global_PC.json` 新增 `Global_ToHomePage_GlupyInnerHome_PC`
    - 使用当前实机截图裁出的 `assets/resource/PC/image/GlupyDinerInnerHomePC.png`
    - 先尝试背景安全点击，再保留 `controller_post_cursor` 作为顽固页兜底
    - 点击后显式校验是否落到 `Global_ToHomePage_GlupyPreview_PC` 或 `Global_ToHomePage_Enter`
- 同步结论：
  - `install/resource/PC/pipeline/Global_PC.json`
  - `install/resource/PC/image/GlupyDinerInnerHomePC.png`
- 同时补记“完全后台点击”的最新实测结论：
  - 当前餐厅内页右上 `Home` 已逐项验证 `post` / `send` / `postthread`
  - 结果都是**控制器调用成功，但页面无切换**
  - 额外试探了未暴露的 Win32 输入枚举值 `128/256`，底层直接返回 `Unknown input method`
  - 这说明在当前 MAA Win32 控制单元与 Python 绑定下，至少对这类顽固 PC 场景，**还没有现成的完全后台、零鼠标瞬移方案**
- 监督判断：
  - “不要抢前台 / 不要真实鼠标瞬移”仍然是最高优先级体验目标，但现阶段需要从“默认安全、按需兜底”来推进，而不是假设底层已经支持 `WithWindowPos`
  - P1/P3 当前已经不是缺少方向，而是进入“把顽固页与普通页拆开收敛”的阶段

### 2026-03-22 / 安全闸落地与活动遮罩边界复测

- 本轮先把“默认不抢鼠标”从脚本工具层推进到了正式任务链：
  - `agent/action/smart_scroller.py`
  - `install/agent/action/smart_scroller.py`
  - 默认跳过 `controller_post_cursor` / `controller_send_cursor` / `cursor_*`
  - 只有显式设置 `MFABD2_PC_ALLOW_INTRUSIVE_INPUT=1` 或节点参数 `allow_intrusive=true` 才会放开
- 同步把活动遮罩/返回类节点热区统一修正到 `[82,33]`，并补齐后台策略序列：
  - `assets/resource/PC/pipeline/Global_PC.json`
  - `assets/resource/PC/pipeline/Daily_PC.json`
  - `install/resource/PC/pipeline/Global_PC.json`
  - `install/resource/PC/pipeline/Daily_PC.json`
- 同步把 `Activities_HomePageHub` 补成完整安全策略链，并将 `Activities_ResetTop/Activities_Slip` 的 `controller_mode` 改为 `postthread`
- 实机复测收敛：
  1. `Activities_Start` 安全模式仍可推进到 `Activities_Index -> Activities_GetAll`
     - 证据：`debug_pyapi/activities_start_20260322-210924`
     - 结束截图：`docs/pc/screenshots/after_activities_start_safe_run2_20260322-211031_scaled_720.png`
  2. `Global_ToHomePage_ActivityOverlay` 在安全模式下无法关闭活动遮罩
     - 证据：`debug_pyapi/global_tohomepage_20260322-211104`
     - 日志显示：
       - `message_post` / `message_send` / `controller_postthread` / `controller_post` / `controller_send` 全部“no visual change”
       - `controller_post_cursor` 已被安全闸明确跳过
  3. 即使显式放开 intrusive，再跑一次活动遮罩关闭也仍失败
     - 证据：`debug_pyapi/global_tohomepage_20260322-211220`
     - 结论：当前剩余问题已不是“旧点位偏移”，而是该遮罩页对现有 Win32 注入链整体不响应
  4. `Daily_HomePage` 安全模式复测仍未恢复到稳定主页入口
     - 证据：`debug_pyapi/daily_homepage_20260322-211304`
     - 结束截图：`docs/pc/screenshots/after_daily_homepage_safe_20260322-211504_scaled_720.png`
- 监督判断：
  - “默认不抢鼠标”的生产目标已经落实到正式任务链，不再只是 `pc_click.py` / `pc_run_task.py` 的外层保护
  - 现阶段最真实的两项阻塞已经非常清楚：
    - 活动遮罩退出没有可靠纯后台方案
    - 活动列表滚动没有可靠纯后台方案
  - 这两项阻塞会直接限制 `Activities` / `Daily` 继续闭环；后续如果要恢复自动化完备性，需要在“继续坚持零打扰”与“为顽固页增加显式兜底输入”之间做工程取舍

### 2026-03-22 / 安卓同语义回收后复测 + 无鼠标开源方案检索

- 先按用户要求，把“活动遮罩”从 PC 专用特判回收到安卓同语义：
  - `Global_ToHomePage` 不再把 `Global_ToHomePage_ActivityOverlay` 放在正式 next 链首位
  - `Daily_Union_Hub` / `Daily_Busin_Hub` 不再先走 `Daily_*_ActivityOverlayGuard`
  - 这一步没有回滚 `Glupy` 预览页 / 餐厅内页 Home 分流，只是去掉偏离安卓语义的 overlay guard 正式链
- 新的正式验证结果：
  1. `Global_ToHomePage` 回归后仍可稳定成功
     - 证据：
       - `debug_pyapi/global_tohomepage_20260322-213420`
       - `debug_pyapi/global_tohomepage_20260322-214048`
     - 结论：去掉 `ActivityOverlay` 正式 guard 后，没有把 `Glupy` 主页变体识别打坏
  2. `Daily_HomePage` 的真实阻塞点被进一步收敛到“首页入口按钮纯后台点不动”
     - 证据：
       - `debug_pyapi/daily_homepage_20260322-214100/summary.json`
       - `debug_pyapi/daily_homepage_20260322-214100/agent_stdout.log`
     - 日志直接显示：
       - `Daily_EnterUnion_img` 识别命中，但 `SmartClick` 在 `message_post / message_send / controller_postthread / controller_post / controller_send` 下全部 `verify failed`
       - `Daily_Busin_Claim` 也出现相同结论
       - 安全闸继续跳过 `controller_post_cursor`
       - 最终都落为 `SmartClick exhausted all click strategies without page change`
     - 因此当前 `Daily_HomePage` 已不再是“活动遮罩 guard 设计偏差”的问题，而是“首页工会 / 经营入口按钮对现有纯后台 Win32 注入链不响应”
  3. `Activities_Start` 未因本轮回收安卓语义而回退
     - 证据：`debug_pyapi/activities_start_20260322-213653`
     - 结论：当前活动链剩余问题仍是列表滚动与完整闭环，而不是 overlay guard 是否存在
- 本轮额外做了 GitHub 开源方案检索，聚焦“后台输入且不抢鼠标”：
  - `learncodebygaming/pydirectinput`
    - README 明确说明它目标是用 `DirectInput` 扫描码与 `SendInput()` 替代 PyAutoGUI
    - 判断：这类方案更适合“全局系统输入兼容游戏”，不适合“对后台窗口定向点击且不动真实鼠标”
  - `0x2E757/InputInterceptor`
    - README 明确说明其基础是 Windows `interception driver`，支持拦截和模拟鼠标键盘
    - 判断：它属于驱动级、全局设备级输入，管理员/驱动门槛高，也不天然满足“只影响指定窗口”
  - `wadrych/vmouse`
    - README 明确说明伪造鼠标移动会继续向上传播到 `MouClass.sys` 并进而作用于整个操作系统
    - 判断：这一路线天然不符合“完全不影响真实鼠标位置”的目标
  - `thisismypassport/myinput`
    - README 明确说明它可以按游戏单独启用，并通过 Detours/RawInput/HID/XInput 钩子把键鼠映射到虚拟手柄；游戏在后台也可继续
    - 判断：这是当前最接近“后台且不碰系统光标”的开源方向，但它依赖游戏本身存在足够可用的手柄导航链，对 BD2 是否适用仍需单独验证
- 当前监督判断：
  - P1/P3 的阻塞面已经进一步清晰：
    - 活动遮罩的“语义偏差”已纠正
    - 新的高优阻塞是首页入口按钮与活动列表滚动都缺少可靠纯后台路径
  - 若坚持“零打扰”为生产默认值，下一阶段就不该继续在现有 `PostMessage/SendMessage/postthread` 族里反复试错，而应转向更换输入范式的 PoC

### 2026-03-23 / Debug 模式推进到 Activities 正文

- 先用后台截图重新校验了当前真实页面：
  - `docs/pc/screenshots/current_state_20260322_20260323-000854_scaled_720.png`
  - 结论：当时页面实际停在 `Glupy` 餐厅内页，不是主页；此前 `Activities_HomePageHub` 命中属于模板误判，而不是活动入口真的存在
- 据此先做了入口层修正：
  - 新增 `assets/resource/PC/image/ActivitiesHomePC.png`
  - `Activities_HomePageHub` / `Activities_BackHomePage` / `Activities_InIndex` 全部改为完整“活动图标 + 文字”模板，避免小图标在餐厅内页误命中
  - 同步把对应阈值收敛到 `0.65`
- 随后继续收敛 `Glupy` 回主页能力：
  - 用当前实机截图刷新 `GlupyDinerInnerHomePC.png`
  - 将 `Global_ToHomePage_GlupyInnerHome_PC` / `Global_ToHomePage_HomeButton` / `Global_OnceHomeButton` 阈值统一下调到 `0.6`
  - 单跑验证结果：
    - `debug_pyapi/global_tohomepage_20260323-002652`
    - 成功从餐厅内页点右上 `Home` 回到 `Glupy` 预览主页
- 在这两个前置收敛后，`Activities_Start` 的 debug 正式链首次推进到活动正文：
  - 关键 run：`debug_pyapi/activities_start_20260323-003031`
  - 关键过程：
    - `Activities_Start` 不再在餐厅内页误判主页
    - 能先经 `Global_ToHomePage` 回到 `Glupy` 预览主页
    - `Activities_HomePageHub` 识别命中并进入活动页
    - `Activities_Index` 已能在正文页直接命中 `Activities_GetAll`
    - `Activities_GetAll` 成功点击 `全部领取`
- 额外顺手修了脚本层误报：
  - `scripts/pc_run_task.py`
  - 现在区分：
    - `wait_timeout`: 等待阶段是否超时
    - `timed_out`: 最终是否真的没有完成
  - 这避免了此前“MAA 任务主体成功，但 summary 仍标 `timed_out=true`”的误读
  - 短链路复测：
    - `debug_pyapi/global_tohomepage_20260323-003531`
    - 输出已正确带出 `wait_timeout=false` / `timed_out=false`
- 当前监督判断更新：
  - debug 模式已经从“概念可用”推进到“可回主页、可进活动正文、可执行领取”
  - `Activities` 当前主阻塞不再是入口层，而是后续“领取后继续补漏 / 完整闭环”的稳定性
  - 这比此前的判断更进一步：`Activities` 已经比 `Daily` 更接近可直接升格为 PC 生产配置

### 2026-03-23 / Debug 模式闭环：Activities_Start 正常完成

- 用户补充了一个关键事实：`全部领取` 在“已领过”场景下依然可以点击，只是不会再有任何页面反馈。
- 这直接推翻了“继续区分按钮是否禁用”的主假设；真正需要修的是链路语义，而不是点击能力本身。
- 据此落地了两项最小必要改动：
  - `Activities_GetAll` / `Activities_GetAllRe` / `Activities_GetPinTu` / `Activities_GetBingo` 不再回 `Activities_Index` 重进同一正文面板，而是转为 `FindActive -> Slip`，把“一次尝试后继续扫列表”固定下来。
  - `Activities_FindActive` 回归更接近安卓的判定：
    - 模板恢复为 `ActivePeerGe.png + ActiveGe.png`
    - 恢复 `green_mask: true`
    - 阈值从 `0.6` 收紧回 `0.8`
- 这轮修正前的关键失败 run：
  - `debug_pyapi/activities_start_20260323-005005`
  - 节点序列只在 `Activities_FindActive / Activities_GetAll / Activities_GetPinTu` 之间循环
  - 复盘截图后确认：`FindActive` 命中的不是红点，而是活动卡右侧静态高光边缘；假阳性分数约 `0.64~0.74`
- 修正后的正式成功 run：
  - `debug_pyapi/activities_start_20260323-005549`
  - `wait_timeout=false`
  - `timed_out=false`
  - `latest_node=Global_ToHomePage_Enter`
  - 闭环节点序列：
    - `Activities_Start -> Activities_ResetTop -> Activities_Index -> Activities_GetAll -> Activities_Slip -> Activities_FindActive -> Activities_GetAll -> Activities_FindActive -> Activities_NoFindAndInEnd -> Activities_Fin -> Activities_BackHomePage -> Global_ToHomePage_Enter`
- 当前监督判断更新：
  - `Activities_Start` 已完成 debug 模式正式闭环，不再只是“能进正文”。
  - 当前 `Activities` 剩余问题已收敛为“safe/default 输入模式”和“完全不抢前台鼠标的纯后台滚动”这两个生产化问题，而不是业务链本身。
  - 下一条最值得推进的正式链路应转向 `Weekly_Start`，再回到 `Daily_HomePage`。

### 2026-03-23 / Weekly_Start: LastNight 阻塞重新定性

- `Weekly_LastNight` 的入口层已不再是主问题：
  - 主页入口已从安卓章节按钮改到主页右下 `LAST NIGHT` 预览卡。
  - 珍藏集页 `混战` 卡位 ROI 已改到 PC 实际中间行区域。
  - `Weekly_LastNight_Move` 也已从安卓缺失的 `pin.png` 前置切到 PC 实际可见的 `最高伤害 / 战斗分布` HUD。
- 这使得 `Weekly_Start` 已能稳定推进到 `LastNight` 地图页，而不是停在主页或珍藏集页：
  - `debug_pyapi/weekly_start_20260323-012413`
  - `debug_pyapi/weekly_lastnight_homepage_20260323-015219`
- 最新判断不是“OCR 还没补完”，而是“地图页交互目标尚未识别”：
  - `Weekly_LastNight_Move` 之后，画面稳定停在地图 HUD，NPC 头顶气泡与右下 `F` 提示可见，但 `Weekly_LastNight_MenuPage` 一直识别不到 `末日之书`。
  - 额外做过的探针包括：
    - 背景点击 NPC 气泡/交互提示
    - 前台真实点击 NPC 气泡/交互提示
    - `MAA post/seize`、`WScript.SendKeys`、`user32.keybd_event` 发送 `F`
  - 上述探针都没有把页面推进到 `末日之书` 菜单。
- 因而当前最合理的监督结论是：
  - `Weekly_LastNight_Move -> Weekly_LastNight_MenuPage` 的阻塞并不是“只差一个更强的点击模式”。
  - 需要先确认 PC 端此页真正的交互对象是 NPC、桌面物件、其他热键，还是另一处地图目标。
- 这轮的价值在于，它把 Weekly 的未完成部分压缩到了一个明确的最小问题，而不是整个 `Weekly_Start` 都不通。

### 2026-03-24 / Git checkpoint + 后台键盘探针补齐

- 为了保证后续 P1 / Weekly 继续试错时可随时回滚，本轮先将当前 PC 适配脏改整理为新的 checkpoint：
  - commit：`ae083ba`
  - message：`feat(pc): checkpoint weekly debug groundwork`
- 随后补充了一个最小的 Win32 后台键盘探针能力：
  - `agent/pc_controller_helper.py`
    - 新增 `key` 子命令
    - 支持 `ENTER / SPACE / ESC / F1~F24 / 单字符 / 十六进制 VK` 等按键名解析
  - `scripts/pc_key.py`
    - 作为与 `pc_click.py` / `pc_capture.py` 对齐的直接探针入口
- 当前监督判断：
  - 这一步本身还没有解决 `Weekly_LastNight`，但它把“PC 地图页需要键盘交互时如何最小代价验证”沉淀成了可重复工具，而不必继续临时写一次性脚本。
  - 若后续用户把客户端重新带回有效 in-game 状态，可直接复用这套工具重新验证 `F` 或其他按键。

### 2026-03-24 / P1 复跑：当前 direct exe 启动态重新暴露更底层阻塞

- 本轮先在当前客户端状态下复跑了三个关键入口：
  - `debug_pyapi/global_tohomepage_20260324-055118`
  - `debug_pyapi/pclogintouchtest_start_20260324-055150`
  - `debug_pyapi/startgame_start_20260324-055404`
- 这三条链得到了一致的新证据：
  - 客户端当前稳定停在一个只读到版本号和 logo 的页面
  - OCR 主要结果为：
    - `V2.20.9(FHD-ion:e)`
    - `WNDUSTII / NNDUSTII / VNDUSTI`
  - 没有稳定读到 `TOUCH TO START`
- 围绕这一页又补做了一轮交互探针：
  - safe 点击：`p1_probe_before_safe_20260324-055321_*` → `p1_probe_after_safe_20260324-055329_*`
  - intrusive `post_cursor`：`p1_probe_after_cursor_20260324-055349_*`
  - intrusive `real`：`p1_probe_after_real_20260324-055522_*`
  - 后台键盘：`p1_probe_after_enter_20260324-055539_*`、`p1_probe_after_space_20260324-055545_*`
  - 多点位真实点击网格：`p1_grid_*_20260324-0556*.png`
  - 重新直启后的 logo 点击：`p1_direct_restart_before_20260324-055922_*`、`p1_direct_after_logo_click_20260324-055946_*`
- 结果收敛得非常明确：
  - 各组 before/after 截图平均差分都很低，大约只在 `0.20 ~ 0.63`
  - 这些变化量不足以说明页面被推进到了真正登录链，更像只发生了 hover / 点击闪烁 / 背景动画
  - 换言之，当前失败已经不能再简单归因于“`TOUCH` OCR 阈值不对”
- 监督结论更新：
  - 当前通过直启 `D:\Neowiz\Browndust2\Browndust2_10000001\BrownDust II.exe` 落到的页面，更像静态标题页/无效启动态，而不是可交互的真实登录页。
  - 因此 P1 当前最底层的 blocker 已从“识别不到 TOUCH”升级为“当前启动态本身不对”。
  - 在这个状态下继续推进 `Weekly_Start` / `LastNight` 不划算，因为客户端并没有回到有效 in-game 状态。
- 下一步建议：
  - 等用户方便时，先把客户端重新带回真实登录页或游戏内主页。
  - 回到有效态后，先复测 `PCLoginTouchTest_Start`，再继续 `Weekly_LastNight` 的 `末日之书` 交互识别。

### 2026-03-24 / 用户决策：静态标题页 case 降级旁路

- 用户已明确说明：
  - “跳过这个登录页面卡住的case，属于网络不好时候才会遇到的”
- 因此监督结论同步更新为：
  - 上一条关于 `BrownDust II.exe` 直启后停在静态标题页的分析仍保留为异常 case 证据
  - 但它不再作为当前 P1 主线 blocker，也不再阻断后续 `Weekly_Start` 的推进优先级
- 当前主线重新聚焦到：
  - `Weekly_LastNight_Move -> Weekly_LastNight_MenuPage`
  - 以及为该链补充更低打扰的键盘/后台交互能力

### 2026-03-24 / 为 Weekly 探索补充 pipeline 级按键动作

- 在已有 `scripts/pc_key.py` / `agent/pc_controller_helper.py key` 的基础上，本轮继续下沉了一层可复用能力：
  - 新增 `agent/action/pc_keyboard.py`
  - 注册新的自定义动作：`PressKey`
  - 通过 `agent/action/__init__.py` 接入 agent
- 监督意义：
  - 后续若 `Weekly_LastNight` 需要探索 `F`、`ENTER`、`SPACE` 或其他键盘交互，就不必只靠独立脚本手工探针
  - 可以直接在 pipeline 中做最小一跳的 PC override 或探索节点
- 当前仍保持克制：
  - 还没有在 `Weekly_PC.json` 里贸然把 `F` 键写进正式主链
  - 先把能力沉淀为可调用动作，待重新回到有效 in-game 状态后再做验证

### 2026-03-24 / 为 LastNight 补单独 F 探索入口

- 在不改动正式 `Weekly_Start` 主链的前提下，又补了一个仅供回到有效 in-game 状态后使用的探索节点：
  - `assets/resource/PC/pipeline/Weekly_PC.json`
  - 节点名：`Weekly_LastNight_KeyFProbe_PC`
- 设计原则：
  - 识别条件仍然沿用 `最高伤害 / 战斗分布` 的地图 HUD 门槛
  - 动作为新引入的 `PressKey(key=F, mode=post)`
  - `next` 只尝试：
    - `Weekly_LastNight_MenuPage`
    - `Weekly_LastNight_KeyFProbe_PC`
  - 并通过 `max_hit=2` 把探针限制为一个很小的重试窗口
- 监督结论：
  - 这样做的收益是，等客户端重新回到正常 in-game 状态后，可以直接针对 `F` 做一次 pipeline 内验证
  - 同时不污染当前已经收敛好的 `Weekly_Start` 正式链

### 2026-03-23 / RewardsDaily_Start: debug 闭环完成

- `RewardsDaily_Start` 的 PC 适配先后暴露了两个 OCR 收缩问题：
  - 首页底栏 `任务` 文案在 PC 720p 下会被 OCR 成乱码，导致安卓原始 `RewardsDaily_DailyReward` 门槛失效。
  - 进入任务页后，标题 `每日任务` 又会被 OCR 成 `日任务`，导致 `RewardsDaily_GetDailyReward` 不放行。
- 因此采取了两个最小必要 override：
  - `RewardsDaily_Start.next` 直接改为先尝试 `RewardsDaily_InIndex`，绕过不稳定的首页 OCR 门槛。
  - `RewardsDaily_GetDailyReward.expected` 放宽为 `.*日任务`，接受 PC OCR 缺首字的稳定结果。
- 结果：
  - 中间验证 run：`debug_pyapi/rewardsdaily_inindex_20260323-022327`
    - 已能进入任务页，日志里能看到 `RewardsDaily_GetDailyReward` OCR 到 `日任务`
  - 正式成功 run：`debug_pyapi/rewardsdaily_start_20260323-022532`
    - 节点序列已完整经过 `RewardsDaily_InIndex -> RewardsDaily_GetDailyReward -> RewardsDaily_Get -> RewardsDaily_GetDailyRewardBack -> Global_ToHomePage`
- 最新监督判断更新：
  - `RewardsDaily_Start` 已和 `Activities_Start` 一样，完成了 debug 模式下的正式业务闭环。
  - P3 里“任务页每日/每周领奖”这一项现在不再是阻塞，优先级可以继续后移给 `Daily_HomePage` 与 `Weekly_Start`。

### 2026-03-23 / Daily_HomePage: debug 成功验证

- 之前对 `Daily_HomePage` 的监督结论是：
  - safe/default 下首页入口按钮的纯后台 Win32 点击不响应，导致它不能进入可生产化状态。
- 在当前已登录 PC 客户端上的新复跑：
  - 执行：`python scripts/pc_run_task.py Daily_HomePage --input-profile debug`
  - 成功 run：`debug_pyapi/daily_homepage_20260323-023417`
  - CLI 收尾：`timed_out=false`、`job_status.succeeded=true`、`latest_node=Daily_Busin_DecorCoin_PickUp`
- 关键证据：
  - `agent_stdout.log` 中多次出现 `SmartClick succeeded via controller_post_cursor`
  - 后续还出现 `SmartClick verified via controller_post_cursor`
  - `UI_Cabin_Visit` 冷却检查按预期 `跳过`
  - 这说明 `Daily_EnterUnion_img` / `Daily_Busin_Claim` 已不再停留在“识别到了但点不动”的旧状态
- 最新监督判断更新：
  - `Daily_HomePage` 在 debug 模式下已不再是 P3 阻塞项。
  - 旧结论只继续适用于 safe/default 输入模式；如果接受 intrusive debug 输入作为当前 PC 生产替代，则 `Daily_HomePage` 的业务链已经成立。
  - P3 当前更值得继续推进的未完成部分，重新回到 `Pass_HomePage` 以及“是否把 debug 输入配置提升为 PC 默认模式”的生产化决策。

### 2026-03-23 / Mail_HomePage: debug 闭环完成

- `Mail_HomePage` 的 PC 适配先后暴露了两个最小问题：
  - 首页底栏 `抽抽乐` 在 PC 720p 下会被 OCR 成 `自抽乐/抽乐`，导致 `Mail_GoinMail` 不放行。
  - 入口放行后，领取邮件的业务链本身可以继续，但收尾若仍走安卓 `Global_ToSandBox`，会在 PC 上掉进 `Global_ToSandBox_Reset` 超时。
- 因此采取了三处最小必要 override：
  - `Mail_GoinMail.expected` 放宽为 `.*抽乐`
  - `Mail_NormalEnd.next = [Global_ToHomePage]`
  - `Mail_ERRlEnd.next = [Global_ToHomePage]`
- 关键运行结果：
  - 中间失败 run：`debug_pyapi/mail_homepage_20260323-024717`
    - 已能命中 `Mail_GoinMail -> Mail_NewRed -> Mail_Check_MailPage -> Mail_GetAll -> Mail_GetAllBack`
    - 但最终仍失败在 `Global_ToSandBox_Reset`
  - 正式成功 run：`debug_pyapi/mail_homepage_20260323-024930`
    - `timed_out=false`
    - `job_status.succeeded=true`
    - `latest_node=Global_ToHomePage_GlupyPreview_PC`
- 最新监督判断更新：
  - `Mail_HomePage` 已和 `Daily_HomePage` / `RewardsDaily_Start` 一样，在 debug 模式下完成了正式业务闭环。
  - P3 当前未完成的重点，进一步收缩到 `Pass_HomePage` 与“是否把 debug 输入配置提升为 PC 默认模式”的生产化决策。

### 2026-03-23 / Pass_HomePage: debug 闭环完成

- 本轮先重新定性 `Pass_HomePage` 的真实阻塞：
  - `Pass_SelectPassTask1` 的识别本身是正常命中的，失败点不在 ROI，也不在 `MISSION` 标签坐标。
  - 真正问题是 `SmartClick` 的页面变化验证过于严格；当 `MISSION` 已经选中，或者点击后页面变化很小，它会把业务上可接受的点击误判为失败。
- 本轮采取的最小修正：
  - 保留 `Pass_InToPass`、`Pass_Back` 等真正依赖页面变化确认的 `SmartClick`
  - 仅将 `Pass_SelectPassTask1` 降级为普通 `Click`，并固定到已验证的 PC 点位 `target=[1059,459]`
  - 同时保留此前已验证的 PC 入口/返回修正：
    - 通行证入口改为 `[1098,176]`
    - 左上返回箭头改为 `[82,33]`
    - “全部获得”按钮 ROI 收紧到实际按钮本体
- 关键运行结果：
  - 页内闭环成功：`debug_pyapi/pass_homepage_20260323-034137`
    - 已在通行证页内跑通 `Pass_SelectPassTask1 -> Pass_GetAll -> Pass_Back`
  - 首页态重跑成功：`debug_pyapi/pass_homepage_20260323-034250`
    - 节点序列已明确包含 `Pass_InToPass -> Pass_EnterPass -> Pass_SelectPassTask1 -> Pass_GetAll -> Pass_Back -> Global_ToHomePage_GlupyPreview_PC`
  - 收尾状态截图：
    - `docs/pc/screenshots/pass_after_debug_success_20260323-034239_raw.png`
- 最新监督判断更新：
  - `Pass_HomePage` 已和 `Daily_HomePage` / `RewardsDaily_Start` / `Activities_Start` / `Mail_HomePage` 一样，在 debug 模式下完成正式业务闭环。
  - P3 这批核心领奖任务的 debug 验证已全部完成；当前更值得继续推进的工作，已经转为“是否将 debug 输入配置提升为 PC 默认模式”的生产化决策，以及 P4 `Weekly_Start` 的实质阻塞。

### 2026-03-24 / 标题页恢复链复测结论更新

- 当前客户端真实状态复测后确认：
  - `continue_now_20260324-093319_raw.png` 仍是 `TOUCH TO START` 标题页，而不是可直接执行 `Weekly` 的 in-game 状态
  - 但它不是完全不可推进的死页：使用 intrusive `post_cursor` 点击标题页后，客户端可进入加载页并落回 `Glupy` 餐厅内页
- 本轮落地的最小修正：
  - 新增 `TitleLogoPC.png`，用标题 logo 替代 `TOUCH` OCR 作为 PC 标题页识别锚点
  - `StartGame_TouchStart` / `PCLoginTouchTest_Touch` 改为“识别 logo + 固定点击 `TOUCH TO START`”
  - `Global_ToHomePage` 新增 `Global_ToHomePage_LoginTouch_PC`
  - 所有标题页触发统一限为一次，避免异常网络 case 无限卡死
- 监督结论更新：
  - “标题页入口识别不到”这一层已不再是 blocker
  - 当前仍成立的新结论是：
    - pure background `post` 点击标题页无效
    - debug/intrusive `post_cursor` 可推进标题页
    - 因此标题页场景下 safe/default 输入仍不可生产化

### 2026-03-24 / Weekly_Start 重新复跑后的 blocker 定性

- 正式复跑：
  - `debug_pyapi/weekly_start_20260324-094910`
- 结果：
  - `Weekly_Start` 已能跨过标题页与主页恢复阶段
  - formal chain 再次稳定推进到 `Weekly_LastNight_Move`
  - 随后仍失败在 `Weekly_LastNight_Move -> Weekly_LastNight_MenuPage`
- 关键现场证据：
  - `weekly_after_fail_20260324-095242_raw.png`
  - 从截图可确认当前已经在 `LastNight` 地图 HUD，而不是菜单页：
    - 左上显示 `战斗分布 / 最高伤害`
    - NPC 与交互提示按钮可见
- 因此监督结论收敛为：
  - 当前不是 `Weekly_LastNight_MenuPage` OCR 条件太严
  - 而是 `Move` 之后的 PC 地图交互方式尚未把 HUD 切到菜单页

### 2026-03-24 / LastNight 交互探索补充结论

- 已复验的旧探索：
  - `weekly_lastnight_keyfprobe_pc_20260324-095330`
  - 结论：`F(post)` 探针无效
- 本轮补做的手工/脚本探针：
  - `F(send)`
  - `F(send_cursor)`
  - `SPACE(send)`
  - NPC 气泡点击
  - NPC 本体点击
  - 底部交互提示按钮点击
- 观测结果：
  - 前五种都没有把客户端带入 `Weekly_LastNight_MenuPage`
  - 底部交互提示按钮点击会被游戏接受，能观察到短暂交互反馈，但仍未进入菜单页
- 因此新增一个仅供探索、不接入 formal chain 的节点：
  - `Weekly_LastNight_InteractIcon_PC`
- 最新监督判断更新：
  - `Weekly_LastNight_Move -> Weekly_LastNight_MenuPage` 仍是当前 P4 主 blocker
  - 已知可排除的方向：
    - 仅改 `MenuPage` OCR 文案
    - 仅靠 `F(post/send/send_cursor)` 背景键盘
    - 仅靠 NPC 气泡/本体点击
  - 下一阶段应继续围绕“PC 专用地图交互入口”做最小探索，而不是继续扩散 Weekly 其他节点修改面

### 2026-03-24 / LastNight 追加监督结论：PC 有效移动语义已收敛到虚拟摇杆

- 本轮基于 `lastnight_now_20260324-114746_raw.png` 继续补做了现场探针，价值最大的结论不是“又多了几种无效点击”，而是首次明确了 PC 端在这一页真正接受的移动语义：
  - 世界坐标空地点击不会稳定驱动角色移动
  - 后台 `W(send)` 也不会驱动角色移动
  - 左下虚拟摇杆 `Swipe` 会真实移动队伍，并可把角色送入交互区
- 关键证据：
  - 摇杆上推成功把队伍送到 NPC 旁边，并出现 `F 罗安` 近身态：
    - `docs/pc/screenshots/lastnight_probe_dpad_up_162_588_520_20260324-115137_raw.png`
  - 右下对话按钮会把客户端推进到 NPC 对话层：
    - `docs/pc/screenshots/lastnight_probe_near_npc_talkbtn_click_20260324-115254_raw.png`
  - 连续推进对话后，客户端会回落到带 `罗安 / 对话` 的 NPC 覆盖层，而不是 `末日之书`：
    - `docs/pc/screenshots/lastnight_probe_talk_sequence_btn_then_dialog_20260324-115505_raw.png`
    - `docs/pc/screenshots/lastnight_probe_dialog_advance_x6_20260324-115712_raw.png`
  - 摇杆左移能够把队伍完整拖离 NPC：
    - `docs/pc/screenshots/lastnight_probe_dpad_left_from_npc_20260324-120000_raw.png`
  - 即使把队伍拖到桌面左侧，再直接点击桌面左半边，也没有切到 `末日之书`：
    - `docs/pc/screenshots/lastnight_probe_table_click_from_tableleft_pos_20260324-121754_raw.png`
  - 用户进一步确认了 PC 端的人工目标点：
    - 需要点击 NPC 头顶的交互气泡，而不是右下对话按钮
    - 参考图：会话内用户附图（红框标注气泡）
  - 自动化侧已立即补做了该目标点的输入探针，但截至当前仍未复现人工点击效果：
    - `post_cursor` 气泡点击：`docs/pc/screenshots/lastnight_manual_bubble_click_probe_20260324-130740_raw.png`
    - `real` 气泡点击：`docs/pc/screenshots/lastnight_manual_bubble_click_real_probe_20260324-131130_raw.png`
    - `send_cursor` 气泡邻域点击：`docs/pc/screenshots/lastnight_bubble_neighborhood_sendcursor_probe_20260324-131458_raw.png`
    - 强制前台后的 `real` 气泡点击：`docs/pc/screenshots/lastnight_manual_bubble_click_real_foreground_probe_20260324-132003_raw.png`
- 监督结论更新：
  - `Weekly_LastNight_Move -> Weekly_LastNight_MenuPage` 的 blocker 继续收缩：
    - “如何在 PC 地图页移动”这一层已经不再是核心未知
    - 真正剩余的问题是“摇杆移动之后应该命中哪个对象”
  - 当前已能明确判断：
    - `罗安` NPC 对话链是一个可复现但错误的分支
    - 因此不能把“摇杆上推 + 对话按钮”直接接入 formal chain，否则会把 Weekly 主链引到错误页面
    - 用户确认“正确人工对象是 NPC 气泡”后，问题已进一步收缩为“该对象的自动化输入语义尚未被复现”，而不再是“目标对象未知”
  - 新增探索节点的直接入口验证也补做了：
    - `python scripts/pc_run_task.py Weekly_LastNight_NearNpc_PC --input-profile debug --timeout 60`
    - 结果：节点已能被框架加载，但在已被多轮手工探针改写过的现场上仍会因实时 ROI/OCR 波动超时
    - 这进一步支持当前策略：先把节点作为探索资产沉淀，不贸然接入正式 Weekly 分发
  - 更合理的下一步应是：
    - 围绕 NPC 气泡继续做“输入方式”隔离，而不是继续发散寻找错误对象
    - 在确认真实 `末日之书` 入口前，仅保留新的 PC 探索节点，不污染正式 Weekly 分发逻辑

### 2026-03-24 / LastNight 气泡输入进一步收缩：强前台 hover 与 SendInput 仍未打通

- 本轮新增/调整：
  - 新增 `Weekly_LastNight_NpcBubbleHover_PC`
  - `SmartClick real` 新增 hover/press/restore 参数，并补齐与 `pc_click.py` 一致的强前台激活路径
  - `scripts/pc_click.py` 新增 `real_sendinput` 探针模式
- 本轮实际验证：
  - `python scripts/pc_run_task.py Weekly_LastNight_NpcBubbleHover_PC --input-profile safe --timeout 45`
  - 在补齐强前台激活后再次复跑同一节点
  - `python scripts/pc_click.py --backend legacy --mode real_sendinput --allow-intrusive-input --force-720p --x 959 --y 186 --foreground-activate-ms 220 --real-hover-ms 500 --press-ms 120 --post-click-wait-ms 900`
- 结果：
  - 两次 `Weekly_LastNight_NpcBubbleHover_PC` 都失败
  - agent 日志明确出现：
    - `SmartClick verify failed via real`
    - `SmartClick exhausted all click strategies without page change`
  - `SendInput` 直接探针后，再复核 `Weekly_LastNight_NpcOverlay_PC` 也没有命中已知 NPC 叠层
- 新的 blocker 定性：
  - 问题已经不再只是“普通 Win32 后台点击太弱”
  - 即使提升到“强前台激活 + hover + 更真实的 SendInput 鼠标输入”，当前记录的气泡点也没有推进到已知目标页
  - 剩余不确定性进一步压缩为两种可能：
    - 当前气泡目标点仍不够准，真实热区更偏
    - 人工点击后的第一落点并不是现有 `DialogueOverlay / NpcOverlay / MenuPage` 三类，而是一个尚未建模的新中间态
- 监督建议：
  - 暂不继续污染 formal chain
  - 后续优先拿到“人工点击气泡后的第一落点页面”证据，或者围绕气泡框做小范围坐标扫描

### 2026-03-24 / LastNight 三阶段建模纠偏：旧气泡点位作废

- 新证据：
  - 用户已明确三张图的真实语义：
    - `罗安点击对话.png` 是远距离地图 HUD，不能当成可直接点击页
    - `罗安点击对话2.png` 才是 stage-2，黑色 `...罗安` 标签出现，说明角色已经贴近 NPC
    - `罗安点击对话3.png` 是点击 stage-2 标签后的 NPC 覆盖层
  - 本轮还补抓了 1280x720 live 证据：
    - stage-2：`docs/pc/screenshots/live_after_real_back_20260324-193036_scaled_720.png`
    - stage-3：`docs/pc/screenshots/live_probe_20260324-192557_scaled_720.png`
- 对既有结论的修正：
  - 旧探针使用的 `[959,186]` 实际对应的是远距离页上的旧参考点，不再代表真正的手动点击热区
  - `Weekly_LastNight_NpcBubble_PC` 的真实目标应改为图2 黑色 `...罗安` 标签中的气泡标记
  - `Weekly_LastNight_NpcOverlay_PC` 不再应被视为“可能尚未建模的新中间态”，它已经可以由图3 和 live 证据直接命名为 stage-3 NPC 覆盖层
- 已落地：
  - 新增 live 模板资源：
    - `assets/resource/PC/image/LastNightNearNpcLabelPC.png`
    - `assets/resource/PC/image/LastNightNearNpcInteractFPC.png`
    - `assets/resource/PC/image/LastNightNpcOverlayF1PC.png`
  - `Weekly_PC.json` 中 `Weekly_LastNight_NearNpc_PC / NpcBubble_PC / NpcBubbleHover_PC / TalkButton_PC / NpcOverlay_PC` 已按三阶段语义修正
- 后续建议：
  - 先验证模板化的 `NearNpc -> NpcBubble -> NpcOverlay` 是否稳定
  - 在 stage-3 判定稳定后，再继续验证后续是否会进入 `DialogueOverlay` 或 `Weekly_LastNight_MenuPage`

### 2026-03-24 / LastNight 图2 主点击实证：`NpcBubble_PC` 已可推进到 `NpcOverlay_PC`

- 本轮实机复跑：
  - 先用真实点击把客户端从 stage-3 退回到 stage-2：
    - `docs/pc/screenshots/before_npcbubble_fixed_20260324-200252_scaled_720.png`
  - 然后执行：
    - `python scripts/pc_run_task.py Weekly_LastNight_NpcBubble_PC --input-profile debug --timeout 40`
- 已确认的新事实：
  - `Weekly_LastNight_NpcBubble_PC` 的 `TemplateMatch` 稳定命中 stage-2 标签：
    - 命中框：`[670,185,210,70]`
    - 分数：`0.973213`
  - 固定热区点击 `[725,217]` 已按预期执行
  - 这次 timeout 已经不再停在 `NpcBubble_PC` 或 `NearNpc_PC`
  - timeout 出现在 `pretask.name=Weekly_LastNight_NpcOverlay_PC`
  - 这说明图2 的黑色 `...罗安` 标签点击已经能把链路推进到 stage-3，而当前未收口的是 stage-3 后续
- 监督结论更新：
  - `NearNpc -> NpcBubble` 这一段不再是主 blocker
  - 当前真正的下一问题是：
    - `NpcOverlay_PC` 的背景回退动作是否稳定
    - `NpcOverlay_PC` 后续是应该回退、继续对话，还是还能继续收敛到 `末日之书`
  - 更合理的下一步不是继续扩大 stage-2 点击探针，而是拆开 `NpcOverlay_PC` 的职责并单独验证 stage-3 后续

### 2026-03-24 / LastNight 图2 -> 图3 已形成稳定成功入口

- 新增节点：
  - `Weekly_LastNight_NpcOverlay_Confirmed_PC`
  - 职责：只要确认进入 stage-3 NPC 覆盖层就 `StopTask` 成功收口，不再把 `NpcBubble_PC` 的验证结果绑死在后续回退逻辑上
- 受控复跑：
  - 先退回 stage-2：
    - `docs/pc/screenshots/before_npcbubble_confirmed_controlled_20260324-202020_scaled_720.png`
  - 再执行：
    - `python scripts/pc_run_task.py Weekly_LastNight_NpcBubble_PC --input-profile debug --timeout 40`
  - 结果：
    - `job_status.succeeded = true`
    - `latest_node.name = Weekly_LastNight_NpcOverlay_Confirmed_PC`
    - `NpcBubble_PC` 命中框：`[670,185,210,70]`
    - `NpcBubble_PC` 点击点：`[725,217]`
    - `NpcOverlay_Confirmed_PC` 命中框：`[1120,520,108,160]`
    - `NpcOverlay_Confirmed_PC` 命中分数：`0.994047`
    - 成功停留现场：`docs/pc/screenshots/after_npcbubble_confirmed_controlled_20260324-202154_scaled_720.png`
    - debug 目录：`debug_pyapi/weekly_lastnight_npcbubble_pc_20260324-202149`
- 监督结论更新：
  - `NearNpc -> NpcBubble -> NpcOverlay_Confirmed` 已经可以作为稳定验证入口使用
  - 这意味着当前主 blocker 已正式后移到 stage-3 之后，而不是 stage-2 的点击本身
  - 后续应集中处理：
    - `NpcOverlay_PC` 的回退动作是否可靠
    - stage-3 继续向 `DialogueOverlay` / `末日之书` 推进的真实分支

### 2026-03-24 / LastNight 图3真实入口修正为上方 `对话` 标记，对话链已可持续消费

- 新事实：
  - 图3中真正能把页面推进到大对白的，不是右下圆形 `F1` 按钮，而是 NPC 头顶的 `对话` 标记。
  - 图3 -> 大对白成功证据：
    - `docs/pc/screenshots/after_npcoverlay_dialogmarker_probe_20260324-203730_scaled_720.png`
  - 大对白右侧继续箭头被点击后，不会直接进入 `末日之书`，而是回落到图3或图2：
    - `docs/pc/screenshots/after_dialogue_arrow_probe_20260324-203918_scaled_720.png`
- 本轮落地：
  - `Weekly_LastNight_NpcOverlayTalk_PC`
    - 点击目标从右下 `F1` 圆按钮改为图3上方 `对话` 标记
    - 后期模板分数会降到约 `0.653`，因此阈值由 `0.74` 放宽到 `0.62`
  - `Weekly_LastNight_DialogueOverlay_PC`
    - 识别方式从 OCR 改为模板识别
    - 新模板：`assets/resource/PC/image/LastNightDialogueOverlayIconsPC.png`
    - 继续箭头模板：`assets/resource/PC/image/LastNightDialogueAdvanceArrowPC.png`
    - 点击点改为对白气泡右侧继续箭头
  - 新增对话消费链：
    - `Weekly_LastNight_NearNpcDialogue_PC`
    - `Weekly_LastNight_NpcBubbleToDialogue_PC`
    - `Weekly_LastNight_NpcOverlayTalk_PC`
    - `Weekly_LastNight_DialogueOverlay_PC`
- 长跑验证：
  - 执行：
    - `python scripts/pc_run_task.py Weekly_LastNight_NpcOverlayTalk_PC --input-profile debug --timeout 90`
  - 结果：
    - `debug_pyapi/weekly_lastnight_npcoverlaytalk_pc_20260324-210221`
    - run summary 节点总数：`48`
    - `Weekly_LastNight_NpcOverlayTalk_PC` 命中 `7` 次
    - `Weekly_LastNight_DialogueOverlay_PC` 命中 `40` 次
    - 90 秒内未命中 `Weekly_LastNight_MenuPage`
    - 结束现场仍为图3：`docs/pc/screenshots/after_long_dialogue_loop_20260324-210458_scaled_720.png`
- 监督结论更新：
  - `LastNight` 在 PC 上已经确认存在一条“稳定、可重复、非菜单”的 NPC 剧情消费支路。
  - 当前不应把这条支路并入 `Weekly_Start` formal chain，否则会把正式周常主链稳定带入剧情循环。
  - 当前 blocker 继续收缩为：
    - 剧情消费到一定阶段后，是否会出现新的 stage-3 态或真正的 `末日之书` 入口。
    - 若没有，则需要转向探索其他 PC 专有入口，而不是继续把 NPC 剧情分支误当成菜单入口。

### 2026-03-24 / LastNight 图3对白消费链回归复跑通过

- 回归前现场判读：
  - `docs/pc/screenshots/regression_precheck_20260324-214822_scaled_720.png`
  - 当前仍在图3 `NpcOverlay` 态，可直接复跑 `Weekly_LastNight_NpcOverlayTalk_PC`
- 本轮执行：
  - `python scripts/pc_run_task.py Weekly_LastNight_NpcOverlayTalk_PC --input-profile debug --timeout 45`
  - 输出目录：`debug_pyapi/weekly_lastnight_npcoverlaytalk_pc_20260324-215156`
- 结果收敛：
  - `job_status.succeeded = true`
  - `wait_timeout = true`
  - `timed_out = false`
  - 节点总数：`37`
  - `Weekly_LastNight_NpcOverlayTalk_PC` 命中 `4` 次
  - `Weekly_LastNight_DialogueOverlay_PC` 命中 `33` 次，其中 `32` 次完整收口
  - 回归后现场仍为图3：`docs/pc/screenshots/regression_after_npcoverlaytalk_20260324-2152_20260324-215306_scaled_720.png`
- 监督判断：
  - 这说明“图3点击 `对话` 标记 -> 消费对白 -> 回落图3”的支路没有发生回归，仍然是稳定可重复分支。
  - `summary.json` 末尾的 `latest_node.completed = false` 不应单独视为新故障；结合 `scripts/pc_run_task.py` 的 timeout 逻辑，`wait_timeout = true` 时 wrapper 会主动 `post_stop()`，最后一次节点未完成属于预期收尾噪声。
  - 因而当前主 blocker 不变，仍是“这条稳定对白支路之后，真正的 `末日之书` 入口到底何时、以什么形态出现”。

### 2026-03-24 / LastNight 主页入口收敛完成，监督重点正式后移到 stage-3 菜单语义

- 本轮新增事实：
  - `Weekly_LastNight_HomePage.target` 从旧点位 `1175,652` 修正到 `1009,641` 后，formal 链已可从主页直接落到近 NPC 的 stage-2 场景。
  - 这次主页入口修正不再经过旧假设中的 `Weekly_MoreBook_LastNight`，而是直接把链路推进到 `Weekly_LastNight_NearNpcDialogue_PC` 所在的交互区。
  - `Weekly_LastNight_NearNpc_PC`、`NpcBubble_PC`、`NpcBubbleHover_PC`、`NearNpcDialogue_PC`、`NpcBubbleToDialogue_PC` 已统一使用新的 live ROI `[520,220,270,120]` 与更宽松阈值 `0.6`；黑条气泡点击热点已收敛到 `[621,281]`。
  - 新增 `Weekly_LastNight_NpcOverlayMenuProbe_PC` 后，已能直接验证 stage-3 右下 `F1` 圆按钮本身；当前证据显示它不会把页面推进到 `Weekly_LastNight_MenuPage`。
  - 已补充 `scripts/pc_click_capture_series.py` 作为留档工具，用于“单次点击 + 多时刻截图”抓取第一落点，后续可复用到 stage-3 细粒度探针。
- 关键证据：
  - 主页入口修正后的 probe：`debug_pyapi/weekly_lastnight_homepage_lastnighttextprobe_pc_20260324-225453`
  - formal 主页回归：`debug_pyapi/weekly_lastnight_homepage_20260324-230938`
  - `F1` 探针失败：`debug_pyapi/weekly_lastnight_npcoverlaymenuprobe_pc_20260324-231559`
  - 长跑仍未进菜单：`debug_pyapi/weekly_lastnight_homepage_20260324-231952`
  - 长跑统计收敛到：
    - `Weekly_LastNight_HomePage`: `1`
    - `Weekly_LastNight_NearNpcDialogue_PC`: `1`
    - `Weekly_LastNight_NpcBubbleToDialogue_PC`: `1`
    - `Weekly_LastNight_NpcOverlayTalk_PC`: `20`
    - `Weekly_LastNight_DialogueOverlay_PC`: `40`
- 监督结论更新：
  - 主页入口、地图移动、近 NPC 模板门都不再是当前主 blocker。
  - 当前被证伪的路径应明确冻结：
    - 把右下 `F1` 圆按钮当作菜单入口
    - 继续把 blocker 归因到旧主页点击点 `1175,652`
  - 当前应聚焦的唯一主问题已经更新为：
    - PC 的 stage-2 / stage-3 交互语义是否和安卓 `末日之书` 菜单是两种不同状态
    - 是否需要新增独立 `Weekly_LastNight_MenuPage_PC`，而不是继续沿用安卓菜单页判定
- 后续建议：
  - 先做 git checkpoint，再继续对 stage-3 做 bounded click / first-frame capture probe。
  - 并行审查安卓 `Weekly_LastNight_MenuPage` 的识别条件；若安卓菜单语义与当前 PC 现场明显不一致，则尽早拆分 PC 独立菜单页节点，避免继续用错误抽象逼近。

### 2026-03-25 / LastNight 正式语义纠偏：`罗安` 对话链明确降级为探索支路

- 更正前一轮的关键误判：
  - `Weekly_LastNight_HomePage` 落到近 NPC / `罗安` 对话区域，并不代表已经靠近正式任务目标。
  - `罗安` 对话链可以稳定复现，但它的业务意义只是“错误分支已被建模”，不是 `Weekly_Start` 应该推进的正式方向。
- 这轮重新对照安卓基线 `assets/resource/pipeline/Weekly.json` 后，正式语义已经明确：
  - `Weekly_LastNight` 的任务目标始终是 `末日之书 -> 去战斗`，而不是 NPC 对话。
  - 因此 PC formal chain 必须优先回到 `Weekly_LastNight_Move -> Weekly_LastNight_MenuPage -> Weekly_LastNight_GoBattle` 这条主线。
- 新证据推翻了“PC 可能需要单独 NPC 入口才能进菜单”的旧假设：
  - 共享安卓 `Weekly_LastNight_MenuPage` OCR 已在 PC 真菜单命中：
    - `debug_pyapi/weekly_lastnight_menupage_20260324-234549/summary.json`
    - `末日之书` 识别分数：`0.987229`
  - 在两个不同地图 HUD 现场，左下虚拟摇杆“向右”都能打开真正的 `末日之书` 菜单：
    - `docs/pc/screenshots/lastnight_stage2_move_right_probe_t0500_20260324-234414_scaled_720.png`
    - `docs/pc/screenshots/lastnight_stage_rightcorridor_move_right_probe_t0500_20260324-235422_scaled_720.png`
- 这轮同时确认了两个正式按钮的 PC 特性：
  - `去战斗` OCR 和位置都没问题，但点击必须用 `real`：
    - `docs/pc/screenshots/lastnight_menu_gobattle_realprobe_t2500_20260324-235629_scaled_720.png`
  - `离开` 也是同类问题，必须用 `real` 才能进 loading：
    - `docs/pc/screenshots/lastnight_result_leave_realprobe_t0500_20260325-001411_scaled_720.png`
    - `docs/pc/screenshots/lastnight_result_leave_realprobe_t3000_20260325-001415_scaled_720.png`
  - `创造新纪录` 叠层 `MaybeNew` 也已确认可以 OCR + 点击回收：
    - `debug_pyapi/weekly_lastnight_maybenew_20260325-001951`
- 当前监督结论更新为：
  - `Weekly_LastNight_MenuPage` 不需要先拆 PC 独立节点，至少当前证据足以支撑共享安卓菜单识别继续沿用。
  - `罗安` 对话链全部保留为探索节点，但明确不再作为 formal chain 的成功路径。
  - 当前主 blocker 后移为两个具体问题：
    - `Weekly_LastNight_Move` 对不同 HUD 落点的泛化仍不稳定，至少 `MaybeNew` 回落现场尚未被当前“向右 Swipe”统一覆盖。
    - `Weekly_LastNight_End -> Global_ToHomePage` 的 PC 回收仍待 live 验证，重点是 `Global_ToHomePage_LastNightResult_PC / Global_ToHomePage_GrowthVerify_PC`。
- 后续执行策略：
  - 不回退 `Weekly_LastNight_GoBattle` / `Weekly_LastNight_LeavButt` 的 `real` 点击方案。
  - 优先把 `Weekly_LastNight_Move` 收窄或分叉成更贴近真实 HUD 的正式节点，而不是继续扩大 `罗安` 对话支路。
  - 回收链继续围绕 `Global_ToHomePage` 做 live 验证，不再回到 `Global_BackToQC1` 方向。

### 2026-03-25 / 主页 `返回战场` 入口已坐实，但 `Weekly_LastNight_Move` 仍卡在新续战 HUD

- 已确认的新入口：
  - `Global_ToHomePage` 可以稳定回主页，随后主页右下 `LAST NIGHT / 返回战场` 的 `real` 点击可稳定进 LastNight 地图 HUD：
    - `docs/pc/screenshots/after_global_tohomepage_0310_20260325-031040_scaled_720.png`
    - `docs/pc/screenshots/homepage_returnbattle_real_after_20260325-031205_scaled_720.png`
  - 因此 `Weekly_LastNight_HomePage` 不应继续绑定到旧的 `1009,641` 预览标签区域，而应改为命中 `返回战场` 热点。
- 否定的旧路径：
  - `主页 -> 珍藏集 -> LAST NIGHT` 详情页只会进入剧情确认/序章：
    - `category_probe_external_real_after_20260325-030044_scaled_720.png`
    - `lastnight_mainplay_real_after_20260325-030338_scaled_720.png`
    - `lastnight_mainplay_confirm_real_after_20260325-030641_scaled_720.png`
  - 这条链不再适合作为当前周常 formal battle entry。
- 当前 live blocker 的新证据：
  - `返回战场` 进入后的当前 HUD 是一张新的续战态，画面上有左侧 NPC 气泡与地面蓝色叉标：
    - `docs/pc/screenshots/post_cross_click_check_20260325-032056_scaled_720.png`
  - 在这张 HUD 上，以下动作均未推进到 `末日之书`：
    - 蓝叉点击
    - 后台按键 `D / RIGHT / SPACE / TAB`
    - 后台 `send_cursor` 向右拖摇杆
    - 前台真实向右拖摇杆
    - 前台真实长按左下右箭头
  - 对应截图：
    - `after_key_d_probe_20260325-032805_scaled_720.png`
    - `after_key_right_send_probe_20260325-032854_scaled_720.png`
    - `after_send_cursor_swipe_right_20260325-032948_scaled_720.png`
    - `after_real_swipe_right_probe_20260325-033345_scaled_720.png`
    - `after_key_space_probe_20260325-033534_scaled_720.png`
    - `after_key_tab_probe_20260325-033640_scaled_720.png`
    - `after_real_right_arrow_hold_20260325-033804_scaled_720.png`
- 决策：
  - `Weekly_LastNight_HomePage` / `Weekly_LastNight_HomePage_ReturnBattleProbe_PC` 改到 `1033,676` 的稳定 `返回战场` 热点。
  - `Weekly_LastNight_Move` 的现有“向右推摇杆”结论不能再写成 universal truth；它只在两个旧 HUD 落点上已被验证，面对当前续战 HUD 仍需继续分叉或重新建模。

### 2026-03-25 / 用户确认蓝色地面标识是续战 HUD 的真正战斗入口方向

- 新输入：
  - 用户直接在当前续战 HUD 截图上标注了红框，并明确说明：红框里的蓝色地面标识是入口提示，“往这个方向走就可以进入战斗”。
- 结论修正：
  - 这张 HUD 的首要语义不再是“找菜单/找 NPC”，而是“先朝蓝色入口方向移动”。
  - 因此当前 `Weekly_LastNight_Move` 不应直接覆盖这张 HUD；需要一个更前置的专用分叉，把该现场从 generic map/menu 逻辑里拆出来。
- 本轮落地：
  - 新增模板：
    - `assets/resource/PC/image/LastNightReturnBattleEntranceMarkerPC.png`
    - `install/resource/PC/image/LastNightReturnBattleEntranceMarkerPC.png`
  - 新增节点：
    - `Weekly_LastNight_ReturnBattleEntrance_PC`
  - 接入位置：
    - `Weekly_LastNight_HomePage`
    - `Weekly_MoreBook_LastNight`
    - `Weekly_LastNight_HomePage_LastNightTextProbe_PC`
    - `Weekly_LastNight_HomePage_ReturnBattleProbe_PC`
  - 节点语义：
    - 先识别蓝色地面标识
    - 动作改成沿左下摇杆向右上推，朝入口方向移动
    - `next` 优先检查 `Global_WaitingForLoading / Weekly_LastNight_InBattle`
    - 若只是落回旧 HUD，再继续衔接 `Weekly_LastNight_Move / Weekly_LastNight_MenuPage`
- 风险记录：
  - 这轮一次“真实点击蓝色标识”的直接探针后，客户端进程离开了当前会话，随后需要重启到标题态；因此目前不把“直接点击蓝色标识”升级为 formal 动作，只保留“朝入口方向移动”的用户确认语义。

### 2026-03-25 / ?? `????` ????????????????????????

- ???
  - ???? `Weekly_LastNight_ReturnBattleEntrance_PC` ??????? `MenuPage -> GoBattle -> InBattle -> LeavButt`?
    - `debug_pyapi/weekly_lastnight_returnbattleentrance_pc_20260325-112946`
  - ? formal `Weekly_LastNight_HomePage` ???????????????? `Weekly_LastNight_Move` ????
    - `debug_pyapi/weekly_lastnight_homepage_20260325-113406`
- ???
  - ????/??????????????????? `Weekly_LastNight_HomePage_Click_PC` ? `SmartClick verify`
  - ? `settle_delay=300ms` ???? `????` ????????????????????`Weekly_LastNight_ReturnBattleEntrance_PC` ??????? `0.116 ~ 0.209`
  - ??? formal ????????????????? generic `Weekly_LastNight_Move`
- ???
  - ?? `Weekly_LastNight_ReturnBattleEntrance_PC` ?? dedicated split????? generic `Move`
  - ? `Weekly_LastNight_HomePage_Click_PC.custom_action_param.settle_delay` ??? `1800ms`
  - ?????/??????????????????????
- ???
  - ????? live ???`debug_pyapi/weekly_lastnight_homepage_20260325-113956`
  - formal ?????`HomePage_Click_PC -> ReturnBattleEntrance_PC -> MenuPage -> GoBattle -> InBattle -> LeavButt -> Pin_PC -> End -> Global_ToHomePage`
  - ???? `debug_pyapi/post_weekly_homepage_20260325_20260325-114246_scaled_720.png` ?????
- ??????
  - ???? `Global_ToHomePage` ? standalone / timeout wrapper ?????????????????
  - ????????????????? `Weekly_Start`??????????????

### 2026-03-25 / Login `send` 成立，LastNight 对话节点切到上下双布局

- 本轮 live 结论：
  - 标题页 `TOUCH TO START` 使用 `send` 可推进，`post` 本轮未推进
  - `Weekly_LastNight_DialogueOverlay_PC` 旧 tiny-chevron 模板方案不稳，已改为上下两种白色气泡布局识别
  - 上气泡继续点：`862,227`
  - 下气泡继续点：`856,345`
- 关键现场：
  - 登录进入对话：
    - `debug_pyapi/login_probe_send/touch_20260325-191909_t5000ms_scaled_720.png`
  - 对话推进留档：
    - `debug_pyapi/lastnight_dialogue_manual/send862_227_20260325-192053_t0800ms_scaled_720.png`
    - `debug_pyapi/lastnight_dialogue_manual/send862_227_step2_20260325-192140_t0800ms_scaled_720.png`
    - `debug_pyapi/lastnight_dialogue_manual/send862_227_step3_20260325-192234_t2200ms_scaled_720.png`
    - `debug_pyapi/lastnight_dialogue_manual/send862_227_step4_20260325-192320_t2200ms_scaled_720.png`
- 新落点：
  - 连续消费对白后，live 现场落到自由地图态，右上主线文本为 `去找避难所管理员`
    - `debug_pyapi/after_dialogue_burst2/current_20260325-193010_scaled_720.png`
  - 当前帧 `Weekly_LastNight_ReturnBattleEntrance_PC` 的入口 ROI 为空：
    - `debug_pyapi/entrance_roi_check/current_20260325-193346_crop_536_166_92_80.png`
- 追加探针：
  - 背景 `SPACE`
  - 背景摇杆右推 / 左推
  - 背景 `D`
  - 前台真实 `A`
  - 以上本轮都未把角色从当前死角中推离
- blocker 后移：
  - formal 链已不再卡在登录和对白推进
  - 新 blocker 为“对白结束后的自由地图态如何继续到正确入口/战斗态”
### 2026-03-26 / 720p 再确认：当前实验已统一强制 1280x720，失败主因不是窗口尺寸

- 本轮再次做了两类复核：
  - 直接对当前打开的 `BrownDust II` 进程执行 `python scripts/pc_capture.py --pid 17252 --backend maa --force-720p`
    - 实际输出：`before=1280x720 requested=1280x720 after=1280x720`
  - 对当前非 720p 现场执行 `python scripts/pc_run_task.py Global_ToHomePage_Enter --timeout 20 --input-profile safe --stdout-level info`
    - 实际输出：`before=1601x901 requested=1280x720 after=1280x720 dpi_awareness=PerMonitorV2`
- 同时复扫 `debug_pyapi` 下全部 `*_scaled_720.png`
  - `SCALED_720_COUNT=205`
  - `BAD_COUNT=0`
- 结论：
  - 截至 2026-03-26 本轮继续推进时，当前 PC 自动化实验已统一在强制 720p client 条件下运行
  - 之前这轮 `LastNight` / `Weekly_MoreBook_LastNight` 失败，不是由窗口大小漂移导致
  - 当前真实 blocker 已转移到“卡带页点击验证 / 场景落点判定”，而不是分辨率

### 2026-03-26 / LastNight 今日继续推进结果

- 已落地变更：
  - `Global_ToHomePage` 的 PC 起始判定去掉了安卓蓝色底栏 `ColorMatch` 约束，只保留 PC 已确认可用的 OCR 语义，避免主页左下文案颜色变化时误判
  - `Weekly_MoreBook_LastNight` / `Weekly_MoreBook_LastNight_MapHudStop_PC` 的点击点从旧的卡片偏右下区域，改为更贴近 `LastNightCollectionCardPlayPC.png` 中黄色播放三角的中心点（约 `726,450`）
- 今日正式回归：
  - `python scripts/pc_run_task.py Weekly_LastNight_HomePage_Click_PC --timeout 420 --input-profile safe --stdout-level info`
  - 输出目录：`debug_pyapi/weekly_lastnight_homepage_click_pc_20260326-011711`
  - 结果：失败点已收敛到 `Weekly_MoreBook_LastNight`
  - 现场证据：
    - 识别命中分数达到 `0.999933`
    - 但 `SmartClick` 在 `real` 策略下仍未验证到页面切换，日志为 `SmartClick exhausted all click strategies without page change`
- 当前运行后现场：
  - `PC_FullscreenOCR_Probe` 识别到 `孤独生还者拉德尔 / 鸣哇啊啊！`
  - 说明客户端此刻停在一段 `LastNight` 剧情/对白现场，而不是主页或卡带页
- 下一步：
  - 先补一条“对白/剧情态 -> 主页”恢复路径，避免正式回归失败后把现场留在不可复用状态
  - 再回到 `Weekly_MoreBook_LastNight`，继续验证卡片点击到底是点击热区偏差，还是卡带页仍有未建模的过渡态
### 2026-03-26 / `Weekly_MoreBook_LastNight` 点击语义改为“按识别框点击”

- 背景：
  - 用户补充确认：卡带选择页的卡带顺序会动态调整，不能继续依赖固定屏幕坐标
  - 当前配置虽然能高分命中 `LAST NIGHT` 卡（`0.999933`），但动作层仍在使用固定 `target`
- 本轮修正：
  - 扩展 `SmartClick`，新增按当前识别框中心点击的能力：`target_mode = reco_box_center`
  - `Weekly_MoreBook_LastNight`
  - `Weekly_MoreBook_LastNight_MapHudStop_PC`
  - 两个节点都已从固定 `target` 改为点击当前 `TemplateMatch` 的命中框中心
- 直接收益：
  - 卡带页动态换序时，不再因为记忆绝对坐标而潜在点进错误卡带
  - 仍保留 `SmartClick` 的多策略验证链，而不是退回只能用单一输入方式的普通 `Click`
### 2026-03-26 / `Weekly_LastNight_ReturnBattleEntrance_PC` 改为点击 `战斗` 入口标识移动

- 背景：
  - 用户已将 PC 客户端移动方式改为与安卓一致的“点击地面/目标点移动”
  - 因此 `返回战场` 分支继续使用虚拟摇杆斜向拖动，已经不再符合当前输入语义
- 本轮修改：
  - `Weekly_LastNight_ReturnBattleEntrance_PC`
    - 从 `Swipe` 改为 `SmartClick`
    - 点击目标改为 `target_mode = reco_box_center`
    - 继续复用现有蓝/红两类 `战斗` 入口标识模板
  - install 运行时副本已同步
- 设计说明：
  - **KISS**：识别到入口就直接点入口，不再额外维护 PC 专属摇杆轨迹
  - **DRY**：复用既有模板与 `SmartClick` 的识别框中心点击能力
  - **YAGNI**：先只替换已明确失效的动作，不一次性重写整个 LastNight 移动链
- 下一步：
  - 从主页回归 `Weekly_LastNight_HomePage_Click_PC`
  - 观察是否可稳定推进到 `Loading / InBattle / MenuPage`

### 2026-03-26 / `Weekly_LastNight_Move` 兼容新场景并改为固定点击 `战斗` 入口位

- 新现场：
  - 本轮 formal 回归后，`Weekly_LastNight_HomePage_Click_PC` 未落到旧的 `最高伤害 / 战斗分布` HUD
  - 而是落到带 `天赋技能` 文案、底部角色卡栏的 live 场景
- 本轮修正：
  - `Weekly_LastNight_Move` 的识别从单一 OCR 扩成 `Or`
    - 兼容旧 HUD：`最高伤害 / 战斗分布`
    - 兼容新 HUD：`天赋技能`
  - 动作从旧 `SmartScroll` 改为 `SmartClick`
  - 目标改为用户确认的 `战斗` 入口固定点：约 `576,205`
- 设计说明：
  - **KISS**：当前已知正确动作就是“点击战斗入口位移动”，不再保留摇杆路径作为主动作
  - **SOLID/SRP**：`Move` 节点只负责“识别当前探索态并推进到战斗入口”，不混入卡带页或结果页语义
- 下一步：
  - 先在当前 live 场景直接回归 `Weekly_LastNight_Move`
  - 若成立，再回归完整 `Weekly_LastNight_HomePage_Click_PC`

- 本轮实测：
  - 定向回归：`python scripts/pc_run_task.py Weekly_LastNight_Move --timeout 60 --input-profile safe --stdout-level info`
  - 输出目录：`debug_pyapi/weekly_lastnight_move_20260326-023748`
  - 结果：
    - `Weekly_LastNight_Move` 识别命中成立
    - `SmartClick` 至少多次产生有效画面变化，说明“固定点点击移动”语义已经真正生效
    - 但尚未推进到 `Weekly_LastNight_MenuPage`
  - 失败现场：
    - `debug_pyapi/weekly_lastnight_move_20260326-023748/on_error/Weekly_LastNight_Move_2026.03.26-02.38.26.351.png`
    - 角色被带到了更深的树林区域，仍停留在 `战斗分布 / 最高伤害` 探索态
- 当前判断：
  - 这一步已经证明：**PC 端点击移动有效，旧摇杆语义可以继续后退**
  - 但“单一固定点 576,205”还不足以直接稳定进入 `末日之书`，后续需要继续收敛 waypoint / 入口识别

### 2026-03-26 / `LastNight` 入口正式收敛为“两段式”并重新打通到 `InBattle`

- 本轮复盘后的关键修正：
  - 继续沿用“固定点 `576,205` 直接进 `末日之书`”是不够的。
  - live 现场表明，随机进场时角色可能先卡在树林/走廊边缘；此时正确顺序应为：
    - 先向右上搜索 NPC 区域。
    - 再点击 NPC 右侧的 `战斗` 位置。
- 新证据：
  - `debug_pyapi/nav_probe_real/20260326-033656_scaled_720.png`
    - 一次 `real` 点击 `965,185` 后，队伍从树林死角回到开阔区并露出 NPC。
  - `debug_pyapi/nav_probe_real2/20260326-033747_scaled_720.png`
    - 再次点击同一搜索点后，NPC 右侧已出现蓝色 `战斗` 标识。
  - `debug_pyapi/battleprobe_real/20260326-035446_scaled_720.png`
    - 直接点击 `1068,217` 后，已成功打开 `末日之书` 菜单。
  - `debug_pyapi/weekly_lastnight_gobattle_20260326-035645`
    - 从该菜单继续运行 `Weekly_LastNight_GoBattle`，已重新验证到 `Weekly_LastNight_InBattle`。
- 本轮落地的正式节点调整：
  - `Weekly_LastNight_Move`
    - 改成调度节点，不再直接执行旧固定点点击。
    - 正式链默认先转入 `Weekly_LastNight_FindNpc_PC`，不再把模板直命中分支放在随机进场恢复链最前面。
  - `Weekly_LastNight_FindNpc_PC`
    - 新增，用 `real` 点击 `965,185` 搜索 NPC 区域。
    - 该节点现作为随机落点 formal chain 的主恢复路径。
  - `Weekly_LastNight_BattleMarkerClick_PC`
    - 新增，用 `real` 点击 `1068,217` 进入 `末日之书` 菜单。
  - `Weekly_LastNight_ReturnBattleEntrance_PC`
    - 保留为“入口标识已直接可见”时的次级直达分支，继续尝试“大 ROI + 模板直命中”。
    - 已补充 live 模板 `LastNightReturnBattleEntranceMarkerBlueLiveNpcPC.png`。
- 监督判断：
  - 用户补充的现场事实已经进一步确认：随机进场时，优先做“右上找 NPC”比优先找模板更稳，因为模板缺失时旧链容易把队伍继续带偏。
  - `LastNight` 正式入口的主 blocker 已从“是否知道正确方向”收敛为“如何把当前两段式入口稳定并入更长的 formal chain”。
  - 下一轮优先验证：
    - `Weekly_LastNight_HomePage_Click_PC`
    - `Weekly_LastNight_LeavButt -> Weekly_LastNight_End -> Global_ToHomePage`
    - 之后再回到 `Weekly_Start / Daily / Activities`
### 2026-03-26 / 启动页“公告事项(维护时间延长)”PC 专用收敛

- 安卓一致性复核：
  - 安卓原始 `StartGame_Error_AM` 语义是**错误终点叶子**，不是可恢复弹窗。
  - 安卓原始 `Global_ToHomePage` contract 是**游戏内回主页**，不负责标题页/登录页恢复。
- 本轮 PC 侧已落地：
  - 新增 `StartGame_AnnouncementConfirm_PC`
    - 只处理 PC 启动页可关闭公告。
    - 识别词补充 `维护时间延长公告`。
    - 实机确认有效交互为 `controller_send_cursor / send_cursor` 风格的 cursor-aware 点击。
  - 新增 `StartGame_TouchStart_Quick_PC`
    - 在公告关闭后的短窗口内快速点击 `TOUCH TO START`，避免标题页空等后公告再次盖回。
  - `StartGame_Check_App_Alive` / `StartGame_LoadingPage`
    - PC override 已改为优先走 `StartGame_AnnouncementConfirm_PC`。
    - 不再把 recoverable 公告重新落回共享 `StartGame_Error_AM`。
- 实机证据：
  - `docs/pc/screenshots/startup_popup_send_cursor_series_20260326-120010_t0800ms_scaled_720.png`
    - 证明点中“确认”后，可短暂回到标题/加载态。
  - `docs/pc/screenshots/startup_popup_send_cursor_series3_20260326-120504_t3000ms_scaled_720.png`
    - 证明若标题页空等，公告会再次出现。
  - `debug_pyapi/startgame_announcementconfirm_pc_20260326-122752/summary.json`
    - 证明旧结构会再次落回共享 `StartGame_Error_AM`，已作为不一致点修正。
  - `debug_pyapi/startgame_announcementconfirm_pc_20260326-123110/summary.json`
    - 证明修正后 PC 启动链不再错误落入共享 `StartGame_Error_AM`；当前 live 环境下仍会反复回到公告并停留在 PC 公告恢复链内部。
- 当前监督结论：
  - **结构性问题已收敛**：PC 启动公告不再污染安卓共享 `StartGame_Error_AM` 语义。
  - **live blocker 仍存在**：在当前维护延长公告环境下，客户端会反复回到同一公告；这更接近外部环境/当前服务状态问题，而非纯配置路由错误。
  - 在游戏重新稳定可进服后，应优先回归：
    - `StartGame_Start`
    - `Weekly_Start`
    - `Daily / Activities`

### 2026-03-26 / PC 登录中间链已从手工探针收敛为正式启动节点

- 新的 live 现场结论：
  - 继续关闭维护公告后，客户端并不会停死在公告页，而是会进入 PC 登录弹窗。
  - 该登录弹窗右上角 `X` 无效；正确入口是 `Google Login`。
  - `Google Login` 后进入游戏内嵌的 Google 账号选择页，可见已保存账号与 `使用其他账号`。
  - 继续点首个已保存账号后，会进入 `登录通知 / 自动登录` 确认框。
  - 确认后还会出现一次资源下载确认，随后回到 `TOUCH TO START`，再继续即可进入 in-game。
- 关键证据：
  - `docs/pc/screenshots/continue_now_20260326-172559_scaled_720.png`
  - `docs/pc/screenshots/login_after_google_20260326-172927_scaled_720.png`
  - `docs/pc/screenshots/google_account_after_click_20260326-173042_scaled_720.png`
  - `docs/pc/screenshots/after_download_click_20260326-173241_scaled_720.png`
  - `docs/pc/screenshots/title_followup_20260326-173334_scaled_720.png`
  - `docs/pc/screenshots/after_touch_start_20260326-173444_scaled_720.png`
- 本轮代码落地：
  - `StartGame_PC.json`
    - 新增 `StartGame_GoogleAccountChoose_PC`
    - 新增 `StartGame_LoginNoticeConfirm_PC`
    - `StartGame_LoginPortal_PC` 改为 cursor-aware intrusive click，并要求页面真正离开登录弹窗
    - `StartGame_Check_App_Alive / StartGame_LoadingPage / StartGame_TouchStart / StartGame_TouchStart_Quick_PC / StartGame_AnnouncementConfirm_PC` 全部补齐上述中间链分发
  - `PCLoginTouchTest.json`
    - `PCLoginTouchTest_Start` 复用正式启动链节点，不再只认 `HomeButton + Touch`
    - `PCLoginTouchTest_HomePage` 对齐 `Global_ToHomePage`，去掉旧蓝色高亮 `ColorMatch`
- 当前监督结论：
  - 当前最高 blocker 已从“维护公告无法关闭”转移为“正式任务 clean replay 能否稳定自动穿过 PC 登录中间链”。
  - 该链当前默认前提是：本机已有可复用的 Google 登录会话，且首个保存账号就是目标账号。
  - 因此下一步最有价值的验证顺序应改为：
    - `PCLoginTouchTest_Start`
    - `StartGame_Start`
    - 通过后再回 `Weekly_Start / Daily / Activities`
## 2026-03-26 / P1 冷启动回归新增结论：已拿到“进服到主页”正样本，剩余问题收敛为尾部收口

- 本轮新增资源与节点：
  - 新增模板：
    - `assets/resource/PC/image/StartGameLoginGoogleButtonPC.png`
    - `assets/resource/PC/image/StartGameDataDownloadPromptPC.png`
  - 新增/调整启动节点：
    - `StartGame_LoginPortal_PC`
    - `StartGame_DataDownloadConfirm_PC`
    - `StartGame_TouchStart` / `StartGame_TouchStart_Quick_PC`
      - 新增 `[JumpBack]Global_OnceHomeButton`
      - 用于“进服后若已处于地图页且 Home 图标可见，则先回主页再继续收口”
  - install 运行时副本已同步。
- 两次冷启动回归结果：
  1. `debug_pyapi/startgame_start_20260326-174445`
     - 结果：任务状态失败。
     - 但实机截图 `docs/pc/screenshots/after_startgame_fail_20260326-174846_scaled_720.png` 证明客户端已经重新进入游戏内地图页。
     - 当时 failure 已不在登录前半段，而是 `StartGame_TouchStart` 进入游戏后没有把“地图落点”收成合法终态。
  2. `debug_pyapi/startgame_start_20260326-175226`
     - 结果：任务状态仍失败，但 `summary.json` 已命中 `Global_OnceHomeButton`。
     - 实机截图 `docs/pc/screenshots/after_second_startgame_fail_20260326-175604_scaled_720.png` 证明客户端最终已经落到主页。
     - 后续失败点转移到 `StartGame_MainMsgBox_Remove_CloseX_PC` 尾部错误处理环，并伴随一次窗口句柄/截图失效（`GetClientRect failed`）。
- 当前监督判断：
  - **P1 主目标已拿到正样本**：在强制 `1280x720` 条件下，PC 冷启动链已经可以把客户端重新推进到主页。
  - **当前最高剩余问题已收敛**：不再是“PC 无法启动/登录/进服”，而是“到达主页后任务自身没有在正确节点收口，仍会掉入尾部弹窗清理链”。
  - 因此，P1 当前不再阻塞后续 `Weekly_Start` / `Daily` / `Activities` 的继续验证；但在宣告 P1 完全闭环前，仍应补掉这个尾部收口问题。
- 下一步建议：
  1. 为“已在主页且无中心弹窗”的 PC 场景补一个更明确的停止/成功落点，避免继续误入 `StartGame_MainMsgBox_Remove_CloseX_PC`。
  2. 再做一次干净 `StartGame_Start` 冷启动回归，目标从“进入主页”提升为“任务状态成功结束”。
  3. 在该尾部问题收口后，继续正式回归：
     - `Weekly_Start`
     - `Daily / Activities`
## 2026-03-26 / P2 延续：`Weekly_Start` 正式链当前 blocker 收敛为首页分流识别

- 本轮回归：
  - 命令：`python scripts/pc_run_task.py Weekly_Start --input-profile debug --allow-intrusive-input --timeout 420 --save-on-error --stdout-level warn`
  - 输出目录：`debug_pyapi/weekly_start_20260326-180233`
- 结果：
  - 任务状态失败。
  - `summary.json` 已依次触发：
    - `Weekly_Arcade_Start`
    - `Weekly_VisitCabin_Start`
    - `Weekly_LastNight_Start`
  - 但三者都没有在当前主页场景上稳定完成，最终落在 `Weekly_Start` 首页分流错误处理环。
- 当前 live 现场：
  - `docs/pc/screenshots/after_weekly_start_fail_pidfix_20260326-180458_scaled_720.png`
  - 画面显示客户端停留在正常主页，右上角 Home / 邮箱 / 网格菜单仍可见，说明当前 blocker 不是启动链失效，而是 **Weekly 首页分流节点对 PC 当前主页背景/活动位的识别还不稳**。
- 当前判断：
  - P1 主链已基本打通后，新的 formal blocker 已前移到 `Weekly_Start` 的入口分发层。
  - 下一步应优先复核：
    - `Weekly_Arcade_Start`
    - `Weekly_VisitCabin_Start`
    - `Weekly_LastNight_Start`
  - 看它们在 PC 当前主页下分别依赖了哪些安卓特征，是否需要补 PC 模板或改用更稳的主页图标/入口判定。
### 2026-03-26 / `Weekly_Start` 冷却跳过 error loop 已解除

- 直接原因：
  - `agent/action/cartridge_lib.py` 里的 `CheckCoolDownAction` 返回 `false` 代表“冷却中/跳过”，不是动作异常
  - 旧的 PC `on_error -> [JumpBack]Global_ToHomePage` 会在“当前已在主页”时因为 `Global_ToHomePage.inverse=true` 反向失败，持续重试直到超时
- 最小修复：
  - 去掉以下 PC 节点上的该 on_error
    - `Weekly_Arcade_Start`
    - `Weekly_VisitCabin_Start`
    - `Weekly_LastNight_Start`
  - 给 `Weekly_Start.next` 追加 `Global_Hub_End`
- 回归证据：
  - `debug_pyapi/weekly_start_20260326-204314`
  - 任务最终 `Tasker.Task.Succeeded`
  - `maa.log` 未再出现 `error handling loop detected`
- 监督结论：
  - `Weekly_Start` 的“冷却跳过导致整体失败” blocker 已解除
  - 后续优先级重新回到需要真实执行的 formal 链路回归：`Weekly_LastNight`、`Daily`、`Activities`

### 2026-03-26 / `Weekly_LastNight_HomePage_Click_PC` 源码回退修正：`1180,652` 不是 formal 入口

- 新的对照事实：
  - 文档和更早 live 结论已经明确，当前 `Weekly_LastNight` formal 入口应是主页右下 `返回战场` 热点 `1033,676`。
  - 但源码一度漂移到 `Weekly_LastNight_HomePage_Click_PC.target = [1180,652]`，并重新接受 `Weekly_MoreBook_LastNight` 作为成功兜底。
  - 这会把错误入口重新包装成“可接受落点”，导致 formal chain 在源码层回退到剧情/详情支路而不自知。
- 本轮决策：
  - 把 `Weekly_LastNight_HomePage_Click_PC.target` 修回 `1033,676`。
  - 同时移除 `Weekly_MoreBook_LastNight` 的成功兜底，只保留 map/menu/story-map 这类仍可回到安卓主语义的落点。
  - `Weekly_LastNight_HomePage` / `Weekly_LastNight_HomePage_ReturnBattleProbe_PC` / `Global_ToHomePage(_Enter)` 一并补 `经营/工会` 模板兜底，避免 homepage OCR 垃圾串再次把回归结论污染成“认不到主页”。
- 影响：
  - formal 入口源码已重新与文档对齐。
  - 下一轮再回主页后，`Weekly_LastNight` 不应再被 `1180,652` 这类错误热区带回剧情链。

### 2026-03-26 / `Global_ToHomePage_LastNightStoryControls_PC`：对白页恢复已建模，但 `F3` / `ESC` 仍不足以脱离剧情态

- 当前 live 现场：
  - `docs/pc/screenshots/live_check_now_20260326-212944_scaled_720.png`
  - `PC_FullscreenOCR_Probe` 命中 `孤独生还者拉德尔 / 鸣哇啊啊！`，说明客户端确实停在 `LastNight` 对白页。
- 本轮代码落地：
  - 新增 `Global_ToHomePage_LastNightStoryControls_PC`
    - 先用对白框姓名 OCR `.*拉德尔.*` 锚定当前剧情页
    - 再用后台安全点击命中右上 `F3` 热点 `1193,42`
  - 运行时副本已同步到 `install/resource/PC/pipeline/Global_PC.json`
- live 结果：
  - `debug_pyapi/global_tohomepage_lastnightstorycontrols_pc_20260326-215439`
  - `debug_pyapi/global_tohomepage_lastnightstorycontrols_pc_20260326-215801`
  - 节点现在已经能稳定识别 `孤独生还者拉德尔` 并执行后台 `PostMessageA` 点击；日志里可见：
    - `mode_=PostMessageA`
    - `with_cursor_pos_=false`
    - `point=[1193,42]`
  - 但收尾截图仍停在对白页：
    - `docs/pc/screenshots/after_storycontrols_chain_20260326-215530_scaled_720.png`
    - `docs/pc/screenshots/after_storycontrols_chain_slow_20260326-215913_scaled_720.png`
  - 追加按键探针同样无效：
    - `docs/pc/screenshots/after_key_f3_send_20260326-220248_scaled_720.png`
    - `docs/pc/screenshots/after_key_esc_send_20260326-220406_scaled_720.png`
- 监督结论：
  - 该节点现在具备“稳定识别 + 稳定执行”的最小能力，但 **还不具备稳定恢复** 的能力。
  - 当前 blocker 已明确收缩为：`Global_ToHomePage` 仍缺一条真正能把 `拉德尔` 对白页拉回可恢复态的 PC 语义。
  - 因此，本轮不能继续声称 `Weekly_LastNight` formal chain 已完成 live homepage 回归；后续需要先解决对白页恢复，或等待用户手动把会话拉回主页/地图态后再做正式链验证。
### 2026-03-26 / `Global_ToHomePage` 故事地图恢复已通；`Weekly_LastNight_HomePage_Click_PC` 追加主页复入 fallback

- 现场变化：
  - 用户手动点击右上快速跳过后，live 现场从 `拉德尔` 对白页切到了带主线目标文本的故事地图自由探索页。
  - 该场景右上 Home 图标可见，但不属于 `末日之书` 正式战斗入口场景，继续走 `FindNpc / BattleMarkerClick` 会偏离 formal 目标。
- 实测结果：
  - `python scripts/pc_run_task.py Global_ToHomePage --input-profile debug --timeout 90`
    - 成功命中 `Global_ToHomePage_HomeButton`
    - 后续 `Global_ToHomePage_Enter` 命中主页，说明这类“误入故事地图”恢复链已可用
  - `python scripts/pc_run_task.py Weekly_LastNight_HomePage_Click_PC --input-profile debug --timeout 120`
    - `1033,676` 点击执行成功
    - 但 on-error 截图显示最终仍停在主页
    - 结合点击前截图可确认：主页中心存在大图广告，第一次 formal 点击先把广告打掉，未真正进入 `返回战场`
- 已落地修正：
  - `assets/resource/PC/pipeline/Weekly_PC.json`
  - `install/resource/PC/pipeline/Weekly_PC.json`
    - `Weekly_LastNight_HomePage_Click_PC.verify_hit_any += Weekly_LastNight_HomePage`
    - `Weekly_LastNight_HomePage_Click_PC.next += Weekly_LastNight_HomePage`
  - 含义：
    - 若第一次点击只负责清广告、页面仍为主页，则立即复入 `Weekly_LastNight_HomePage`
    - 由包装层继续执行“先清弹窗，再点返回战场”，避免 clean homepage 超时
- 结论：
  - 当前 formal blocker 已从“剧情/对白恢复失败”进一步缩小为“主页广告吞掉第一次入口点击”。
  - 本轮修正保持最小化，不改变已验证的 `1033,676` 入口语义，只补复入恢复。
### 2026-03-27 / 全局窗口缩放复核：问题核心不是外框，而是 agent 运行期缺少 `client-size guard`

- 用户新质疑：
  - 活动页返回热区 `112,33` 的局部调参仍让人存疑，因为肉眼看到的窗口外框长宽和前几轮并不一致。
  - 用户担心“720p 检查只验证了画面，不代表窗体缩放不会继续影响点击”。
- 本轮复核结果：
  - `pc_run_task.py` / `pc_capture.py` 之前就已经按 client area 强制到 `1280x720`，不是按外框强拉，因此“外框大小变化”本身并不是直接坐标系来源。
  - 但这套保证只发生在起跑前；真正跑任务的 agent 进程此前没有显式开启 DPI awareness，也没有在 `SmartClick` / `SmartScroll` 等执行前统一复核当前 client 是否仍是 `1280x720`。
  - 换句话说，之前缺的不是“再改一个返回热区”，而是“补一层运行期的全局尺寸守护”。
- 本轮代码落地：
  - `agent/main.py`
    - 新增 `pc_window.enable_dpi_awareness()`。
  - `agent/utils/pc_window.py`
    - 新增共享 Win32 工具，统一窗口查找、client 尺寸读取、client resize 与守护逻辑。
  - `agent/action/smart_scroller.py`
    - `SmartSwipe` / `SmartClick` / `SmartScroll` 默认在执行前复核 `short_side=720 => 1280x720 client`。
  - `agent/action/pipeline_manager.py`
    - `PatchAndClick` 也补了同一守护。
- 监督结论：
  - 用户这次质疑是成立的，但根因应从“外框变了所以坐标错”修正为“agent 运行期没有持续守住 client-size，所以局部热区调参可能被全局尺寸漂移污染”。
  - 从这个时间点起，PC 点击偏移问题优先按“先看 client guard 是否触发，再看单点热区是否真需要调”来排查。
- 校验：
  - 已通过静态编译：
    - `python -m py_compile agent/main.py agent/utils/pc_window.py agent/action/smart_scroller.py agent/action/pipeline_manager.py`

### 2026-03-28 / `StartGame_MainMsgBox_Remove` 已在真实 Home 广告页实测收口

- 现场：
  - 用户已回到 Home，但存在广告 banner / 公告弹窗。
  - 第一次直接跑 `StartGame_MainMsgBox_Remove` 时实际并不在 Home，而在地图页，所以超时。
  - 回到真实 Home 广告页后，复用现成脚本重跑成功。
- 证据：
  - `python .\\scripts\\pc_run_task.py StartGame_MainMsgBox_Remove --install-dir .\\install --input-profile debug --timeout 90 --save-draw`
  - `debug_pyapi/startgame_mainmsgbox_remove_20260328-151146`
    - `Tasker.Task.Succeeded`
    - `latest_node = StartGame_HomeReady_PC`
- 结论：
  - `StartGame_MainMsgBox_Remove` 的 PC 语义成立，继续作为 Home 广告/公告弹窗栈的正式清理入口。
  - 当前 `StartGame_Start` 残留风险已收敛到“冷启动整链回归”，不再包含“真实 Home 广告页无法清理”的 blocker。

### 2026-03-28 / `Redemption_HomePage` 纠偏升级：不是 `剧情游戏卡` 前置，而是总览页直进 `Evil Castle`

- 新的 live 证据：
  - 主页底部导航 `珍藏集` 会进入普通珍藏集总览，不是 `游戏卡珍藏集`。
  - 主页右下卡带缩略图才会进入真正的游戏卡页。
  - 进入后不是先前假设的 `剧情游戏卡` 页签页，而是 `游戏卡珍藏集` 总览页。
  - `debug_pyapi/redemption_homepage_20260328-152612/summary.json` 已证明：
    - `Redemption_PC_ToPackByTitle` 命中 `Evil Castle`
    - best score `0.947587`
    - 点击成功后真实进入恶魔城地图
  - 关键截图：
    - `debug_pyapi/redemption_homepage_20260328-052339/on_error/Redemption_PC_ToCollectionHub_2026.03.28-05.24.19.516.png`
    - `debug_pyapi/card_thumb_probe_20260328/card_thumb_probe_20260328-053402_before_scaled_720.png`
    - `debug_pyapi/card_thumb_probe_20260328/card_thumb_probe_20260328-053402_t0800ms_scaled_720.png`
    - `debug_pyapi/redemption_homepage_20260328-152612/on_error/Redemption_PC_ToPackByTitle_2026.03.28-15.26.53.80.png`
    - `debug_pyapi/redemption_homepage_20260328-153250/on_error/Redemption_Evil_Redemption_Start_2026.03.28-15.33.18.726.png`
- 本轮代码决策：
  - 不再把 `Redemption_PC_ToCollectionHub` 绑在底部 `珍藏集` 导航或 `RedemptionHomeCollectionNavPC.png`。
  - 改为主页右下卡带缩略图入口，优先使用 `RedemptionHomeCardThumbLivePC.png` / `RedemptionHomeCardThumbLiveFullPC.png`。
  - 删除 `Redemption_PC_SelectStoryCardTab` 作为 formal 前置；总览页 `.*卡.*珍藏集.*` 直接视为可操作书架态。
  - `Redemption_PC_ToPackByTitle` 的 ROI 上移到总览页可见卡带行，并优先使用 live PC 的 `RedemptionEvilCastleLive*` 模板。
  - 新增 `Redemption_Mapck`、`Redemption_Evil_Move`、`Redemption_Evil_Redemption_Approach_PC`，把 PC 地图 HUD 与“点击地面移动”接回正式链。
- 当前监督判断：
  - 这轮最关键的误判已经纠正：blocker 不再是首页入口，也不是 `剧情游戏卡` 页签。
  - 当前 PC formal chain 已推进到：
    - `Home`
    - `游戏卡珍藏集总览`
    - `Evil Castle`
    - `恶魔城地图`
  - 当前剩余 blocker 是 `Redemption_Evil_Redemption_Start -> Redemption_Evil_Redemption_In`，即角色靠近台阶后仍未稳定触发/识别 `救赎之塔` 入口态。
  - 多次运行前均打印 `client resize: before=1280x720 requested=1280x720 after=1280x720`，所以问题不在 720p，而在地图后二段入口语义。
- 下一步：
  - 恢复游戏窗口后，直接重跑 `Redemption_HomePage`
  - 优先验证刚补的 `Redemption_Evil_Redemption_Approach_PC` 是否足以继续贴近入口。
  - 若仍卡在 `Redemption_Evil_Redemption_In`：
    - 优先检查入口是否根本不是 OCR 文本 `救赎之塔`
    - 再决定是补入口模板，还是继续上移接近点

### 2026-03-28 / 历史脏改动审查：`Global` 与 `P3 fallback` 不是临时垃圾，应补成提交

- 本轮审查对象：
  - 已修改未提交：
    - `assets/resource/PC/pipeline/Global_PC.json`
    - `assets/resource/PC/pipeline/PCLoginTouchTest.json`
    - `assets/resource/PC/pipeline/Daily_PC.json`
    - `assets/resource/PC/pipeline/Activities_PC.json`
    - `assets/resource/PC/pipeline/Pass_PC.json`
    - 对应 install 副本
  - 未跟踪模板：
    - `GlupyQuickCardEntry*.png`
    - `QuickCardAdventureReady*.png`
    - `Pve2CollectionLapisWitchPC.png`
    - `LastNightStoryDpadPC.png`
    - `LastNightReturnBattleEntranceMarker*Live*.png`
    - `RedemptionEvilCastle*.png`
    - `RedemptionHomeStoryNavPC.png`
    - `RedemptionStoryCardTabPC.png`
- 审查结论：
  - 上述 `Global_PC` 改动属于共享恢复链收口，已经被 `StartGame / Daily / Weekly / Setup / PVP / QuickHunt` 等上层主链间接依赖，不能视为旁支试验。
  - `Daily / Activities / Pass` 的改动属于用户已认可的“必要时接受 `real` / intrusive fallback”的生产化收敛，不应继续以“debug 临时调参”形态悬挂。
  - 模板文件按“是否被正式 pipeline 引用”筛选：被引用的补入版本控制；未被引用的 `tmp_*` / `candidate_*` / 未接线模板继续留作工作区探索样本。
- 工程决策：
  - 这批历史脏改动按两类提交：
    - 共享恢复链与漏提交模板
    - P3 `Daily / Activities / Pass` intrusive fallback
  - 文档中明确保留 `🟡` 状态，不把“源码已收敛”误写成“正式链已全量 live 验证”。
