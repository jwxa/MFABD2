# PC 卡带入口统一迁移 TODO

最后更新：2026-03-30
维护分支：`feature/pc_bd2`

## 目标

把 PC 端中仍沿用安卓“快速卡带 / QuickCart”切换语义、且**目标页面在卡带内部**的任务，统一迁移到：

`Home -> 右下角游戏卡缩略图 -> 游戏卡珍藏集 -> 匹配目标卡带 -> 进入`

范围澄清（2026-03-29 用户确认）：

- `Home` 仍然是所有任务的统一起点。
- 只有“目标页面在卡带内部”的任务，PC 才需要从 `Home` 切到 `卡带缩略图 + 游戏卡珍藏集`。
- `Gacha`、`Equip`、`Event`、`QuickHunt` 这类 Home 原生入口任务，不纳入这次 collection 迁移。

约束：

- 只做 PC override，不回写安卓主链语义。
- 优先复用已验证的 `Weekly_LastNight` / `Redemption` 主页卡带缩略图与 `游戏卡珍藏集` gate。
- 优先 OCR / 模板 / `SmartClick(reco_box_center)`，避免新增死坐标。
- 先覆盖生产环境已勾选任务，再处理共享恢复链和非生产链路。

## 生产配置勾选映射

生产环境 `config/instances/default.json` 当前已勾选任务里，与本轮 collection 迁移直接相关的有：

- `PVP_TaskStart`
- `Collect_StartGame_HomePage_OnlyOnce`
- `Collect_StartGame_HomePage`
- `Daily_HomePage`
- `Weekly_Start`
- `Redemption_HomePage`
- `StartGame_Start`
  - 仅其“异常起点已落在卡带/卡带内页面”时需要复用 collection 恢复。

生产环境已勾选、但**不纳入**本轮 collection 迁移的 Home 原生入口任务：

- `Gacha_HomePage`
- `Equip_HomePage`
- `Event_HomePage`
- `QuickHunt_Start`
- `RewardsDaily_Start`
- `Activities_Start`
- `Pass_HomePage`
- `Mail_HomePage`

## 已确认无需改造

- `Gacha_HomePage`
  - 已走首页左下入口，不依赖 `QuickCart`。
- `Equip_HomePage`
  - 已走地图/HUD 入口与技能页，不依赖 `QuickCart`。
- `Event_HomePage`
  - 当前 PC 适配集中在活动页/战斗页，不依赖 `QuickCart`。
- `Redemption_HomePage`
  - 已迁移到 `Home -> 游戏卡珍藏集 -> Evil Castle`。
- `Weekly_LastNight_HomePage`
  - 已迁移到 `Home -> 游戏卡珍藏集 -> LAST NIGHT`。
- `QuickHunt_Start`
  - 已走首页 `快速狩猎` 入口，不再依赖 `QuickCart`。

## 待办总览

| 优先级 | 状态 | 任务/模块 | 现状 | 改造目标 | 验收 |
| --- | --- | --- | --- | --- | --- |
| P0 | `DONE` | 共享基础：Home 弹层清理 + 主页进入珍藏集 | 现有可复用能力已沉淀到 `Global_PC.json` / `PVP_PC.json` / `Redemption_PC.json` / `Weekly_PC.json`；`Global_OnceHomeButton` 也已接入共享 Home promo 清理链 | 收敛出可复用的 Home cleanup + collection 入口 gate，减少后续重复实现 | `PVP/Weekly/Redemption` 等任务已可复用主页缩略图点击 + `游戏卡珍藏集` settle；`Global_OnceHomeButton` 也已 live 走到 `Global_ToHomePage_Enter` |
| P0 | `DOING` | `PVP_TaskStart` | 已能从 `Home` 进入 `游戏卡珍藏集` 并命中 `Mirror Wars`；`赛季奖励` 遮罩与 `赛季结束` 负路径已吸收，当前待赛季开放后继续回归自动战斗正链 | 改为 `Home -> 游戏卡珍藏集 -> 玩法/PVP 卡带 -> 进入竞技场` | live 成功进入 PVP 并走完整日常分支或负路径收口 |
| P1 | `DONE` | 共享恢复：`Global_BackToQC1` | 根节点已改为 `DirectHit` dispatcher，并在 live 中走通 `Global_BackToPve2#_CardMenu -> _TouchPVEBook -> _FinBackMapPage`；剩余直接打到 `_Menu` 的旧调用转入 `Daily_HomePage` 等任务单独处理 | 改为“主页/卡内异常 -> 珍藏集 -> 目标剧情卡恢复”统一语义 | 根节点已不再依赖 `BusinQuickIcoGE`，live 证据见 `debug_pyapi/global_backtoqc1_20260330-000814` |
| P1 | `DONE` | `Daily_HomePage` 餐馆/广场切卡 | `Daily_Busin_Quick_BackPVEPage_Str` 已切到共享 `Global_BackToQC1` collection root；`Daily_Square_Str/Menu/ToSquare` 也已从安卓 `QuickCart` 改到 `Home -> 游戏卡珍藏集 -> Fantasia Square`，并补齐玩法卡带行的动态拖动 fallback | 改为主页进入珍藏集后匹配目标卡带，再去餐馆/广场链路 | live 已两次跑通 `餐馆 -> 返回 -> 广场 -> 祈愿 -> 收口 -> Global_Hub_End`，证据见 `debug_pyapi/daily_square_hub_20260330-005958` / `debug_pyapi/daily_homepage_20260330-010138` / `debug_pyapi/daily_homepage_20260330-010840` |
| P1 | `DONE` | `StartGame_Start` 异常起点恢复 | 已补 `StartGame_CardCollection_PC` / `StartGame_AtPack_*_PC`，并新增“故事地图 HUD + Home -> Global_BackToQC1_Fin”异常起点接受链 | 复用共享 collection 恢复与共享地图完成态，不新增重复地图节点 | `debug_pyapi/startgame_cardcollection_pc_20260330-030029` 与 `debug_pyapi/startgame_start_20260330-030604` 已分别证明“珍藏集起点”和“故事地图 HUD 起点”都能成功收口 |
| P1 | `DOING` | `Collect_StartGame_HomePage` / `Collect_StartGame_HomePage_OnlyOnce` | collection 入口层已 live 走到 `Story_09_铁假面 -> Global_WaitingForLoading -> Collect_OperationsMain_Sandplay`；`Collect_PC_DialogueSkipConfirm` 已修成真实确认按钮落点，当前 formal blocker 已前移到 `Collect_PC_Story09TutorialBattle_PC` 教程战斗部署页，地图识别与召回分支退为次级待验证项 | 改为 collection menu 分组、选卡、卡带内退出与召回恢复 | live 至少完成单章/完整链各 1 次有效进入与退出 |
| P2 | `HOLD` | `Weekly_Start` 残留恢复 | `Weekly_LastNight_End` 已绕开，但周常其余链仍可能依赖共享旧恢复；且 `LastNight` 长链当前按用户要求暂挂 | 在共享恢复切换后回归 weekly 全链，确认无旧 QuickCart 残留依赖 | weekly 非 LastNight 分支不回归旧恢复链 |
| P2 | `TODO` | `Collect` 子模块文档/命名清理 | 现有命名仍以 `QuickCart` 为主 | PC override 层补充“collection 语义”，必要时保留安卓旧名但明确注释 | 文档能区分“安卓 QuickCart”与“PC Collection” |

## 逐项拆解

### 1. `PVP_TaskStart`

涉及文件：

- `assets/resource/pipeline/PVP.json`
- 新增 `assets/resource/PC/pipeline/PVP_PC.json`
- 可能复用 `assets/resource/PC/pipeline/Weekly_PC.json`
- 可能复用 `assets/resource/PC/pipeline/Redemption_PC.json`

改造点：

- 替换 `PVP_PullUp_QuickCart`
- 替换 `PVP_PullUp_QuickCart_FastUI`
- 替换 `PVP_PullUp_QuickCart_MC_Sort`
- 替换 `PVP_PullUp_QuickCart_MC_Isenable`
- 替换 `PVP_PullUp_QuickCart_PVP`
- 视 live 需要补 `PVP` 卡带模板/OCR gate
- 评估 `PVP` 完成后 `Global_BackToQC1` 的退出路径是否也要同步改造

验收：

- 从真实 Home 起跑
- 稳定进入 `游戏卡珍藏集`
- 能在动态排序下正确命中 `PVP` 卡带
- 能进入竞技场页，并在“无票/票不足/已打完”情况下正常收口

### 2. `Collect_StartGame_HomePage` / `Collect_StartGame_HomePage_OnlyOnce`

涉及文件：

- `assets/resource/pipeline/Collect_Launcher.json`
- `assets/resource/pipeline/Collect_Navigation.json`
- `assets/resource/pipeline/Collect_TeleportRecall.json`
- `assets/resource/PC/pipeline/Global_PC.json`
- `assets/resource/PC/pipeline/Collect_PC.json`

改造点：

- 最小入口覆盖：
  - `Collect_StartGame_HomePage`
  - `Collect_StartGame_HomePage_OnlyOnce`
  - `Collect_Sandplay`
  - `Collect_QuickCart_Menu`
- 回流覆盖：
  - `Collect_QuickCart_FastUI`
  - `Collect_QuickCart_TargetMapEnd`
  - `Collect_QuickCart_TargetMapEnd_End`
  - `Collect_QuickCart_HomePageHub2`
- 召回覆盖：
  - `Collect_TeleportRecall.json` 中所有 `Global_QuickCart_MenuReset`
- 最小策略：
  - 先不要 PC 化整棵 `Collect_LocatePackFrame_* / Collect_PackProbe_*` 老树
  - 先把 `Collect_StartGame_* -> 新 PC collection 入口 -> 旧 Collect_Pack_* 业务节点 -> 新 PC collection 回流` 打通
  - 若首轮 live 发现进卡后落点不是 `pin.png` 箱庭，而是 `Run/Home HUD`，再补 `Collect_OperationsMain_Sandplay_PC`
- 当前已完成：
  - `Collect_PC_ToCollectionHub_Ready` / `Collect_PC_ToCollectionHub_Menu` 已拆分，主页缩略图点击不再在地图 HUD 上误触发
  - `Collect_QuickCart_Menu` 已收紧为“标题 OCR + 可见分组行 OCR”
  - `Collect_PC_CollectionMenuNormalizeAfterEntry` 已改为仅在 `剧情游戏卡` 行缺失时触发
  - `Collect_Pack_Character_5` 已替换为 PC 专用卡面模板 `Character5RouLabyrinthCardPC.png`
  - `Collect_PC_DialogueOverlaySkip` 已从 `PressKey(F2)` 改为点击屏幕 `F2` 按钮模板 `CollectDialogueSkipF2ButtonPC.png`
- 当前 blocker：
  - `debug_pyapi/collect_startgame_homepage_20260330-071734` 已证明 collection 入口层可进入 `Story_09_铁假面`
  - `debug_pyapi/collect_pc_mainquestbannerautomove_pc_20260330-121258` 证明主线条点击后仍会落到剧情页；旧版后台 `F2` 只会推进对白，不会真正跳过，现已切到屏幕 `F2` 按钮点击语义
  - `debug_pyapi/collect_pc_dialogueskipconfirm_20260330-133258` 已证明 `Collect_PC_DialogueSkipConfirm` 真实确认按钮落点修正有效，关闭确认框后现场继续推进
  - `debug_pyapi/pc_fullscreenocr_probe_20260330-133846` 与 `debug_pyapi/collect_pc_story09tutorialbattle_pc_20260330-134014` 已证明当前 live 客户端会落到 `Collect_PC_Story09TutorialBattle_PC`
  - `debug_pyapi/pc_fullscreenocr_probe_20260330-135007` 与 `debug_pyapi/pc_fullscreenocr_probe_20260330-135037` 已证明右下 `BATTLE` 不是“一键自动过场”入口；真实点击后会进入持续存在的回合战斗/教程战斗 UI
  - `Collect_OperationsMain_ToAreaMap / Collect_FindTeleporCircle* / Collect_Tab3` 暂退为次级待验证项，需等待教程战斗部署页先被打通

验收：

- `OnlyOnce` 至少成功进入 1 张目标卡带并退出
- `完整` 链至少验证一次“进卡 -> 箱庭 -> 退出 -> 下一张/收口”
- 卡带内失败恢复不再要求打开 QuickCart 抽屉

### 3. 共享恢复链

涉及文件：

- `assets/resource/pipeline/Global.json`
- `assets/resource/PC/pipeline/Global_PC.json`

改造点：

- 重新定义 PC 侧 `Global_BackToQC1`
- 必要时新增：
  - `Global_PC_ToCollectionHub`
  - `Global_PC_CollectionMenu`
  - `Global_PC_SelectStoryPack`
  - `Global_PC_SelectPveCard`
- 保留旧节点名兼容调用方，但语义切到 collection

验收：

- 任何调用 `Global_BackToQC1` 的 PC 任务，不再依赖 `BusinQuickIcoGE.png`
- 从广场、餐馆、竞技场、异常卡带起点都能稳定恢复

### 4. `Daily_HomePage`

涉及文件：

- `assets/resource/pipeline/Daily.json`
- `assets/resource/PC/pipeline/Daily_PC.json`
- 复用/依赖新的 `Global_PC` collection 恢复

改造点：

- `Daily_Busin_Quick_BackPVEPage_Str`
- `Daily_Square_Str`
- `Daily_Square_Menu`
- `Daily_Square_ToSquare`
- `Daily_Square_PC_CardShelfSwipe`
- `Daily_FantasiaSquare.on_error -> Global_BackToQC1`
- `Daily_Pray -> Global_BackToQC1`

验收：

- 餐馆链结束后可回到目标卡带/主页，不依赖旧 QuickCart
- 广场链可稳定进入并完成祈愿
- `广场` 不在当前视野时，横向拖动必须锚定玩法行真实卡带标签，而不是标题栏/写死 y
- 失败时显式回收，不死循环

### 5. `StartGame_Start`

涉及文件：

- `assets/resource/pipeline/StartGame.json`
- 复用新的 `Global_PC` collection 恢复

状态：

- 已完成

本轮结论：

- `StartGame_CardCollection_PC` 已吸收“客户端直接停在 `游戏卡珍藏集`”的异常起点，并 live 进入 `Global_BackToQC1`
- `StartGame_AtPack_FantasiaSquare_PC` / `StartGame_AtPack_GoldenColosseum_PC` 已覆盖两类已知卡带内异常起点
- 新增共享接受链：`故事地图 HUD + Home -> Global_BackToQC1_Fin`
  - 这样 `立刻前往探索告示板` 这类地图内任务文案不再被误当成新弹窗页

验收：

- `debug_pyapi/startgame_cardcollection_pc_20260330-030029`
- `debug_pyapi/startgame_start_20260330-030604`

## 执行顺序

1. `Collect_StartGame_HomePage_OnlyOnce`
2. `Collect_StartGame_HomePage`
3. `Collect_TeleportRecall` / `Collect_Navigation` 回流替换
4. `PVP_TaskStart` 正链回归（待赛季开放后继续）
5. `Daily_HomePage`（已闭环，仅保留拖动 fallback 专项回归观察）
6. `Weekly_Start` 残留恢复（待用户解除暂挂后回归）
7. `Collect` 子模块命名/文档清理

## 进度记录

- 2026-03-29：结合生产环境 `config/instances/default.json` 与用户最新范围澄清，确认本轮 collection 迁移/回归的优先对象为：
  - `PVP_TaskStart`
  - `Collect_StartGame_HomePage_OnlyOnce`
  - `Collect_StartGame_HomePage`
  - `Daily_HomePage`
  - `StartGame_Start`（仅异常卡带起点恢复）
  - `Weekly_Start`（仅共享恢复残留；`LastNight` 长链继续按用户要求暂挂）
  - `Redemption_HomePage`（已首轮打通，保留 `QuickBatt / QuickBattNoAP / 结算` 分支后续回归）
- 2026-03-29：确认已完成 collection 化、当前无需纳入本轮改造的任务：
  - `Weekly_LastNight_HomePage`
  - `Redemption_HomePage`
  - `QuickHunt_Start`
  - `Gacha_HomePage`
  - `Equip_HomePage`
  - `Event_HomePage`
- 2026-03-29：确认生产环境已勾选但不纳入本轮 collection 迁移的 Home 原生入口任务为：
  - `Gacha_HomePage`
  - `Equip_HomePage`
  - `Event_HomePage`
  - `QuickHunt_Start`
  - `RewardsDaily_Start`
  - `Activities_Start`
  - `Pass_HomePage`
  - `Mail_HomePage`
- 2026-03-29：`PVP_TaskStart` 第一轮 live 已验证：
  - `PVP_PC_CollectionMenu` 能稳定识别 `游戏卡珍藏集`
  - `PVP_PC_MirrorWars` 已成功命中并点击 `Mirror Wars`
  - 当前剩余阻塞不在选卡，而在进场后会先弹 `赛季奖励/点击画面返回` 类遮罩，需要在 `PVP_PC_MirrorWars` 后续判定中吸收这些安卓同语义弹窗
- 2026-03-29：确认 `PVP_PVPMes2` 的安卓 ROI 在 PC 上过低，无法识别 `赛季奖励 -> 点击画面即可返回`，已在 `PVP_PC.json` 中新增同名 PC override，扩大 ROI 并兼容 `赛季奖励` 标题识别。
- 2026-03-29：live 进一步确认 `PVP_PVPMes2` 默认点击 OCR 最优框会落在标题区域，PC 不会收层；已改为识别成功后固定点击底部 `点击画面即可返回` 提示区。
- 2026-03-29：`PVP_TaskStart` 当前新的共享 blocker 已收敛到 `Global_ToHomePage_HomePromoDismiss_PC`
  - `safe + --allow-intrusive-input` 严格验证下，旧的“空白区关闭 banner”已证伪。
  - 当前优先验证方向改为共享 `Home promo` 清理，而不是继续扩大 `PVP` 选卡逻辑。
- 2026-03-29：`PVP_TaskStart` 已补齐竞技场 off-season 负路径：
  - `PVP_SeasonEndedHeader_PC` 会在布阵页先识别顶部 `结束` 并直接 `StopTask`
  - `PVP_AutoBattleBlockedSeasonToast_PC` 作为兜底，会在误点 `自动战斗` 后识别 `可在赛季结算完成后确认。` 并停止
  - live 证据：
    - `debug_pyapi/pc_fullscreenocr_probe_20260329-235213`
    - `debug_pyapi/pvp_pc_battlelineup_20260329-235117`
    - `debug_pyapi/pvp_pc_battlelineup_20260329-235248`
  - 当前 `PVP` 剩余工作回到“等待赛季开放后补齐自动战斗正链 formal 回归”，不再卡死在赛季结束现场。
- 2026-03-30：`Global_BackToQC1` 根节点已完成 PC collection 化：
  - 失败旧 run `debug_pyapi/global_backtoqc1_20260330-000454` 证明仅删除识别字段不够，PC override 仍会继承安卓基线 `TemplateMatch`
  - 现已改为显式 `recognition: DirectHit` + `action: DoNothing` dispatcher
  - live 证据 `debug_pyapi/global_backtoqc1_20260330-000814`
    - `Global_BackToQC1 => DirectHit`
    - `Global_BackToPve2#_CardMenu -> Global_BackToPve2#_TouchPVEBook -> Global_BackToPve2#_FinBackMapPage`
    - `Tasker.Task.Succeeded`
  - 后续优先级前移到 `Daily_HomePage` / `StartGame_Start` / `Collect_*` 的直接 QuickCart 子节点替换
- 2026-03-30：`Daily_Busin_Quick_BackPVEPage_Str` 已完成第一段 PC collection 化：
  - 初版直跳 `Global_BackToPve2#` 失败：`debug_pyapi/daily_busin_quick_backpvepage_str_20260330-002127`
    - 说明 `Global_BackToPve2#` root 本身不吸收“已在游戏卡珍藏集总览”的现场
  - 改为直跳共享 `Global_BackToQC1` root 后成功：`debug_pyapi/daily_busin_quick_backpvepage_str_20260330-002245`
    - `Daily_Busin_Quick_BackPVEPage_Str => Global_BackToQC1 => Global_BackToPve2#_CardMenu -> _TouchPVEBook -> _FinBackMapPage`
    - `Tasker.Task.Succeeded`
- 2026-03-30：`Daily_HomePage` 已完成 PC collection 化并通过两次全链回归：
  - `Daily_Square_Str / Daily_Square_Menu / Daily_Square_ToSquare` 已切到 `Home -> 游戏卡珍藏集 -> Fantasia Square`
  - `Daily_Square_ToSquare` 改为 live `Fantasia Square` 卡面模板优先，`广场` OCR 仅兜底，避免 720p 下标签退化成 `场/HNI` 等碎片
  - `Daily_Square_PC_CardShelfSwipe` 新增/修正为：锚定玩法行已可见卡带底部标签（`PVP / 挑战 / 成长 / 混战 / 经营`）后再回推卡面 y，显式规避误吸顶部 `游戏卡珍藏集` 标题
  - live 证据：
    - `debug_pyapi/daily_square_hub_20260330-005958`
    - `debug_pyapi/daily_homepage_20260330-010138`
    - `debug_pyapi/daily_homepage_20260330-010840`
- 2026-03-30：共享 `Home` 清理与 `Global_OnceHomeButton` 已闭环：
  - `Global_OnceHomeButton` 已从“故事地图 HUD 伪成功”修到“地图 HUD -> Home banner -> 共享清弹层 -> Global_ToHomePage_Enter`
  - `Global_ToHomePage_HomePromoDismiss_PC` 已改为点击 banner 外空白区，而不再误点 `7天内不再显示`
  - `install/agent/action/smart_scroller.py` 已关闭默认隐藏缩放，避免 `SmartClick` 在用户基线窗体上暗改 client size
  - live 证据：
    - `debug_pyapi/global_oncehomebutton_20260330-042843`
    - `debug_pyapi/global_tohomepage_homepromodismiss_pc_20260330-043831`
    - `debug_pyapi/global_oncehomebutton_20260330-044022`
- 2026-03-30：`Collect` 最小 PC migration 方案已通过静态分析收敛：
  - 首轮不要 PC 化整棵 `Collect_LocatePackFrame_* / Collect_PackProbe_*` 老树
  - 先替换入口与回流：
    - 入口：`Collect_StartGame_HomePage` / `Collect_StartGame_HomePage_OnlyOnce` / `Collect_Sandplay` / `Collect_QuickCart_Menu`
    - 回流：`Collect_QuickCart_FastUI` / `Collect_QuickCart_TargetMapEnd*` / `Collect_QuickCart_HomePageHub2`
    - 召回：`Collect_TeleportRecall.json` 中所有 `Global_QuickCart_MenuReset`
  - 主线按“新 PC collection 入口 -> 旧 Collect_Pack_* 业务节点 -> 新 PC collection 回流”推进
- 2026-03-30：`Collect_StartGame_HomePage` 已完成第一轮 live 收口，当前状态从“入口待改”更新为“教程战斗页待补”：
  - `Collect_PC_ToCollectionHub_Ready` / `Collect_PC_ToCollectionHub_Menu` 已拆分
  - `Collect_QuickCart_Menu` 已收紧为“标题 OCR + 可见分组行 OCR”
  - `Collect_PC_CollectionMenuNormalizeAfterEntry` 已改为仅在 `剧情游戏卡` 行缺失时触发
  - `Collect_Pack_Character_5` 已改用 `Character5RouLabyrinthCardPC.png`
  - `PatchByRegex` cache 已修为允许 `resource/PC/pipeline` 覆盖同名安卓节点，避免 `Collect_Pack_Character_5` 在运行时被回写为安卓 `Q_cp5.png`
  - `Collect_Pack_Character_5` 的 live 低分错位进一步确认是 ROI 过低，不是模板错误；识别窗口已从 `[60,280,1180,170]` 上移到 `[60,220,1180,180]`
  - live 证据：
    - `debug_pyapi/collect_startgame_homepage_20260330-071734`
      - 已命中 `Collect_Pack_Story_9 -> Global_WaitingForLoading -> Collect_OperationsMain_Sandplay`
    - `debug_pyapi/collect_pc_dialogueskipconfirm_20260330-133258`
      - 已证实剧情确认框可以被真实点掉，后继不再停在确认弹窗
    - `debug_pyapi/pc_fullscreenocr_probe_20260330-133846`
      - 已证实确认框后真实页面是 `TIP ... / 更换顺序 / 推荐部署 / TURN.1 / BATTLE`
    - `debug_pyapi/collect_pc_story09tutorialbattle_pc_20260330-134014`
      - 已证实 `Collect_PC_Story09TutorialBattle_PC` 可以稳定命中当前 live blocker
    - `debug_pyapi/pc_fullscreenocr_probe_20260330-135007`
      - 已证实点击教程页 `BATTLE` 后不会直接自动收口，而是进入战斗 HUD
    - `debug_pyapi/pc_fullscreenocr_probe_20260330-135037`
      - 已证实等待约 12 秒后仍停在 `TURN.3 / BATTLE` 的回合界面，说明需要真正的战斗内操作
    - `debug_pyapi/collect_startgame_homepage_20260330-070603`
      - 旧安卓 `Q_cp5.png` 在 PC 珍藏集页误命中多个 `23x58` 小框
    - `debug_pyapi/collect_startgame_homepage_20260330-080219`
      - 已确认 PC override 实际生效，但旧 ROI 会把 `鲁的迷宫` 卡面顶部裁掉
  - 当前剩余 blocker：
    - `Collect_PC_Story09TutorialBattle_PC`
    - 教程战斗内 `BATTLE` 点击后的战斗 HUD 页面归类
    - 判断是否存在可复用的手动战斗/教程战斗链路；若无则继续保持显式 blocker
    - 教程战斗通过后的 `Collect_OperationsMain_Sandplay` / `Global_WaitingForLoading` 回流确认
  - 次级待验证：
    - `Collect_OperationsMain_ToAreaMap`
    - `Collect_FindPickupCat`
    - `Collect_FindTeleporCircle0.9`
    - `Collect_FindTeleporCircle`
    - `Collect_Tab3`
