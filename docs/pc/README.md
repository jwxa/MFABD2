# PC 端适配总览

目标：在 **不修改安卓/模拟器既有流程** 的前提下，为 `PC客户端`（Win32 控制器）补齐可维护的兼容层。

## 当前基线（2026-03-22）

- 当前开发分支：`feature/pc_bd2`
- 分支基线：`v4.2.7`（commit `fbd4fb9091304805c8e75f38c917ac1784cabe2d`，提交日期 2026-03-19）
- 本地生产目录：`D:\Downloads\Compressed\MFABD2-v4.0.5-win-x86_64`
- 版本核验结果：虽然目录名仍是 `v4.0.5`，但该目录 `interface.json` 内实际 `version` 为 **`v4.2.7`**；后续请以文件内版本为准，不以目录名为准。

## 最新同步结论（已合并 Claude 侧 P0/P1 离线分析）

- `P0 基线与文档`：已完成
- `P1 启动/登录冒烟`：已从“离线前置项齐备”推进到 **正式任务闭环 + 冷启动标题页冒烟已验证**
- 2026-04-06 本机接力补记：
  - `scripts/pc_run_task.py` 已补 `agent.child_exec` 回退：当 `install/interface.json` 里的固定 Python 路径失效时，自动退回当前运行解释器；当前机器已用本地提交 `c66272c` 固化该修复。
  - `debug_pyapi/pclogintouchtest_start_20260406-133237` 与 `docs/pc/screenshots/current_state_20260406-133516_scaled_720.png` 再次确认：当前 live 窗体基线就是 `1280x720 client`，不是新的 720p 缩放漂移问题。
  - `debug_pyapi/startgame_start_20260406-133721` 暴露出新的 `StartGame` 异常起点：当前账号可直接落在战前编队类页面，`StartGame_Check_App_Alive` 当时还没有接入 `Global_ToHomePage_BattleLineup_PC`，因此超时进入 error loop。
  - 本轮已把 `[JumpBack]Global_ToHomePage_BattleLineup_PC` 接入 `StartGame_Check_App_Alive.next`，并把 `Global_ToHomePage_HomeButton` 的验证放宽到接受 `Global_ToHomePage_HomeButton / Global_ToHomePage_Reset` 这类“点 Home 后仍需继续回流”的中间页。
  - 随后 replay `debug_pyapi/startgame_start_20260406-142107` / `debug_pyapi/startgame_start_20260406-142310` 又证明：当前 residual blocker 已从 battle-lineup 后移到新的启动奖励弹层变体，现场 OCR 可读到 `签到成功 / 精美礼物` 与 `抽抽乐券`，说明后续需要继续补这类中心奖励弹层的 PC 识别/确认语义。
  - 继续补 `StartGame_RewardPopupCloseX_PC`、同步运行态 `install/agent/main.py` 的 DPI awareness 后，`debug_pyapi/startgame_start_20260406-145854` 已在统一 `1280x720 client` 基线下重新返回 `succeeded=true`；当前剩余的是尾段 stop/noise 级别观察项，不再是分辨率或启动奖励弹层 blocker。
  - `debug_pyapi/redemption_homepage_20260406-150436` 暴露出 `Redemption_PC_ToCollectionHub` 残留超尺寸模板与过高阈值；移除 `RedemptionHomeCardThumbLiveFullPC.png` 并把阈值降到 `0.40` 后，`debug_pyapi/redemption_pc_tocollectionhub_20260406-151341` 与 `debug_pyapi/redemption_homepage_20260406-151600` 都再次返回 `succeeded=true`。
  - `debug_pyapi/daily_homepage_20260406-162801` 已证明：`Daily_HomePage` 在统一 `1280x720 client` 下再次返回 `succeeded=true`；当前命中的仍是“`DecorCoin` 无白气泡 -> 正确回收 + 广场入口/回流”这条负路径/回收链。
  - 2026-04-19 follow-up：
    - `debug_pyapi/daily_homepage_20260419-021639` 的尾段 stop 已确认不是 `Daily_Square_PC_ToCollectionHub` 本身坏链，而是外层 `--timeout 180` 到点后在该节点动作阶段触发了 `post_stop`。
    - 因此 `scripts/pc_run_task.py` 现已为 `Daily_HomePage` 增加任务级默认超时兜底：若调用方未显式传 `--timeout`，自动把该任务默认预算放宽到 `360s`。
    - 随后的 `debug_pyapi/daily_homepage_20260419-023136` 已验证该修正有效：本轮不再停在 `Daily_Square_PC_ToCollectionHub` 尾段，而是正常收口到 `Global_Hub_End`。
  - `debug_pyapi/gacha_homepage_20260406-205226` 已先证明：`Gacha_HomePage` 在统一 `1280x720 client` 下再次返回 `succeeded=true`，且 `Gacha_PC_HomePromoEsc / Gacha_PC_HomePromoDismiss` 已吸收首页广告弹层。
  - 2026-04-06 夜间继续推进后，`debug_pyapi/gacha_homepage_20260406-215038` 已实际跑到：
    - `Gacha_FindFreeGacha -> Gacha_SkipPV -> Gacha_PvAnimeIsOver -> Gacha_TouchFreeGacha(免费1次) -> Gacha_TouchFreeGachaConfirmMenu(确认抽抽乐) -> Gacha_TouchFreeGachaBuy(购买) -> Gacha_GachaResultBack`
    - 这说明 PC 免费抽正链已不再停留在“缺样本”口径；当前 residual blocker 已后移到 `Gacha_GachaResultBack` 之后的“退出抽卡/整任务收口”。
  - 2026-04-06 更晚一轮 `debug_pyapi/gacha_homepage_20260406-220751` 与 `debug_pyapi/gacha_homepage_20260406-221440` 又进一步证明：
    - `Gacha_FindFreeGacha` 已会继续命中第二个候选池，不会在第一池结果页返回后直接停任务。
    - 但第二池当前仍可能在池内只读到 `抽1次 / 付费抽抽乐 / 90 / 抽10次`，没有稳定读到 `免费1次`，因此 residual blocker 已收敛到“第二类池内按钮文案/版式变体”而不是多池轮询语义本身。
  - 2026-04-07 00:07 的长时回归 `debug_pyapi/gacha_homepage_20260407-000751` 又进一步证明：
    - 多免费池处理已经连续推进，不再只停在首池或第二池
    - 当轮日志已累计命中：
      - `Gacha_FindEquRedDot` 5 次
      - `Gacha_FindFreeGacha` 6 次
      - `Gacha_TouchFreeGacha` 7 次
      - `Gacha_TouchFreeGachaConfirmMenu` 6 次
      - `Gacha_TouchFreeGachaBuy` 6 次
      - `Gacha_GachaResultBack` 5 次
    - 说明 `Gacha_TouchFreeGacha` 的右下按钮收紧 ROI 已经把 `抽1次 / 免费1次` 这类池内按钮变体吃住
  - 2026-04-07 用户纠偏后确认：
    - 左侧卡片右上角红感叹号不能视为“免费池”证据，只能算候选提示
    - 因此当前正式口径重新收敛为：只有 `FreeGacha` 标记与池内右下 `免费1次 / 抽1次` 才算免费抽正样本
  - 2026-04-07 随后已把这条语义重新接回 PC 代码层：
    - 左侧红感叹号现在只作为“先点进对应卡池”的候选入口
    - 点击后仍必须继续命中 `Gacha_GachaPage / Gacha_GachaPage2`，并最终由池内 `免费1次 / 抽1次` 决定是否进入免费抽主链
  - 2026-04-19 720p live follow-up：
    - 当前 live 在正式起跑前已漂到 `853x480 client`；按用户要求重新用 `--force-720p` 统一到 `1280x720 client` 后再做 formal replay。
    - `debug_pyapi/gacha_homepage_20260419-013654` 在 `--timeout 480` 下再次证明：免费抽主链本身没有回退。按秒去重后，当轮至少命中 `Gacha_TouchFreeGacha` 9 次、`Gacha_GachaResultBack` 8 次；480 秒结束时最新节点又已重命中新的 `Gacha_FindFreeGacha`（score `0.845907`，点击已完成）。
    - 这说明当前第一优先 blocker 已不再是 `免费1次 / 确认抽抽乐 / 购买 / 结果页返回` 这条链，而是“多免费池现场的外层总超时预算”与“全部免费池耗尽后的见底判定/退出抽卡收口”。
    - 为避免调用方忘记给长任务放预算，`scripts/pc_run_task.py` 现已为 `Gacha_HomePage` 增加任务级默认超时兜底：仅当调用方未显式传 `--timeout` 时，自动把该任务的默认预算放宽到 `900s`。
    - `debug_pyapi/gacha_homepage_20260419-025533` 又进一步证明：PC 专用 `GachaListEndPC.png` 见底模板已让 `Gacha_NoFindFreeAndInEnd` 重新命中（同轮最高分 `0.853903`），并顺着 `Gacha_FinGacha -> Global_ToHomePage_Enter` 正式回到首页；此前 lingering 的最终收口 blocker 已解除。
    - 2026-04-19 用户现场纠偏后又确认：当前部分付费单抽池也会显示裸 `抽1次 / 抽10次`。因此 `Gacha_TouchFreeGacha` 已收紧为只接受显式 `免费1次`，不再把裸 `抽1次` 视为免费抽正样本；`debug_pyapi/gacha_homepage_20260419-020735` 已证明该修正后脚本会回到 `Gacha_Slip`，而不会再误点当前付费池。
- 2026-04-04 口径纠偏：
  - `scripts/pc_run_task.py` 现会把本次起跑的实际 client size 作为 guard baseline 传给 agent；运行中的 `SmartClick / SmartSwipe / SmartScroll` 若发现窗体被其他脚本或外部操作改了尺寸，会优先拉回这次起跑的实际尺寸，而不是默认强拉 `1280x720`
  - `scripts/pc_capture.py` / `scripts/pc_click.py` 现会在启动前提示残留的 `pc_run_task.py / pc_click.py / pc_capture.py` 并发进程，并默认做 `window snapshot -> restore`
  - 任务 3 / 4 / 7 / 9 当前都不能再笼统记为“主链已通，缺样本”；更准确的现状是：
    - `Equip_HomePage`：只确认了“制作/缺料后半链 -> 分解筛选 -> 空结果回地图 HUD”负路径/回收链，正向制作/精炼主流程仍缺 live 样本
    - 2026-04-19 follow-up：`debug_pyapi/equip_homepage_20260419-164454` 已首次在统一 `1280x720 client` 下从 live 现场推进到 `Equip_Skill4_EquipMake_PC -> Equip_EquipMakeGui` 的制作列表正样本；随后通过放大 `Equip_EquipSelect` 第一列 ROI，并补入 live `SR` 芯片模板 `EquipFilterSRLivePC.png`，`debug_pyapi/equip_filtersr_20260419-170858` 已把链路继续推到 `Equip_RefiningEmptyBack_MapHud_PC`，`debug_pyapi/equip_homepage_20260419-170947` 也已在当前 720p 基线正式 replay 成功。
    - 当前口径同步为：`Equip_HomePage` 已不再只停留在旧的负路径入口层，而是已经拿到“制作列表 -> SR 选卡 -> 分解材料过滤 -> 空结果回地图 HUD”的 live 正向样本；但这仍不是“真实制作成功”或“真实精炼成功”样本，因此不把它上调为正向制作/精炼主流程已 fully closed。
    - 2026-04-19 latest follow-up：`debug_pyapi/equip_homepage_20260419-220458` 已证明在当前 720p 基线下可再次推进到制作详情页；随后 `debug_pyapi/equip_equipmake_20260419-221445` 结合 `debug_pyapi/equip_equipmakeclose_20260419-222639/on_error/2026.04.19-22.27.04.762_Equip_EquipMakeClose.png` 已确认“制作”动作本身会真实成功并把 `拥有` 数从 `4` 推到 `5`。按用户纠偏后的业务语义，成功弹窗消失后若回到同一详情页且材料已不足，应进入 `Equip_EquipMakeNoMaterial_PC` 失败流；最新 `debug_pyapi/equip_equipmake_20260419-224526` 已验证这条链会从成功制作 1 次继续落到缺料详情页，再经 `Equip_RefiningEmptyBack_MapHud_PC` 回地图 HUD。
    - 2026-04-25 latest follow-up：用户现场标注已确认当前筛选弹层里，若 `+9 / 17` 没有真正点亮，底部 `保存` 仍是灰态不可用；因此不能把“识别到 `保存`”直接记成筛选已可提交。`debug_pyapi/equip_homepage_20260425-150020` 已证明链路可推进到 `Equip_filter<C17Ck -> Equip_filterON`，`debug_pyapi/equip_filteron_20260425-150509` / `debug_pyapi/equip_filteron_20260425-151529` 又证明当前 live 按钮文案已从旧 `确认` 漂到 `保存`，且 OCR 命中稳定，但点击仍失败；随后本轮把 `Equip_filter+9 / Equip_filter<C17` 的点击后校验收紧为“active 命中 + inactive 消失”后，`debug_pyapi/equip_homepage_20260425-155433` 没再给出“灰色 `保存` 被误记为可提交”的证据，但 formal run 尾段又被 `Equip_FilterPanelCloseX_PC` 噪声吸住，因此当前 blocker 继续拆分为：`+9 / 17` 选中态假阳性、`保存` 按钮点击落点，以及尾段残留弹层噪声，三者都不能混写成“筛选链已通”。
    - `Gacha_HomePage`：当前已同时具备“免费抽 -> 结果页返回”正链证据与“无免费池/见底 -> 退出抽卡 -> 返回首页”负链证据，主流程已正式收口；后续仅保留机会性多免费池长跑回归
    - `Redemption_HomePage`：已确认 `QuickBattUnable -> 返回首页` 负路径与 `ExistingOpening` stop path；正向 QuickBattle 弹窗/结果链样本按用户要求暂时 `SKIP`
    - `Daily_HomePage`：已拿到 `DecorCoin` 白气泡正样本、`Daily_Pray` 正样本与 `Daily_DailyIco_2=创建队伍` 未完成态正样本；当前剩余 formal blocker 已收敛到 `Daily_DailyIco_1`
- 已确认的 **ADB 专属节点覆盖率为 6/6（100%）**
  - `StartGame.json` 侧：`StartGame_Start`、`StartGame_Check_App_Alive`、`StartGame_RunApp`、`StartGame_Update*`
  - `Close.json` 侧：`Close_HomePage`
- 已新增离线分析文档：
  - `docs/pc/pipeline_diff_analysis.md`
  - `docs/pc/supervision_log.md`
- 已补齐 `PCLoginTouchTest.json` 的统一落点判定：
  - 直接识别主页（左下“抽抽乐” + 高亮色）
  - 若检测到右上 Home 按钮，则先点回主页再复检
- 2026-04-19 / `StartGame` latest follow-up：
  - `debug_pyapi/startgame_homecoininfoblank_pc_20260419-161803` 已正式证明新增 `StartGame_HomeCoinInfoBlank_PC` 可在统一 `1280x720 client` 下直接命中首页/卡带内的 `金币` 说明弹层，并继续沿用既有安全空白区 `[60,460]` 完成消层；targeted run 后续停在 `StartGame_BackMapPageOG` 只是因为该单节点入口没有接完整异常起点分流，不再把这次 live 误记成“弹层未解”。
  - `debug_pyapi/startgame_atpack_goldencolosseum_pc_20260419-162537` 已证明 `StartGame_AtPack_GoldenColosseum_PC` 新增的“赛季地图 HUD (`第X赛季 / 未进入名次 / 胜利分`)”分支有效，当前黄金竞技场地图异常起点可再次走回 `Global_BackToQC1_Fin`。
  - `debug_pyapi/startgame_start_20260419-162601` 的 `maa.log` 已明确返回 `Tasker.Task.Succeeded`；`summary.json` 中残留的 `wait_timeout=true` 属于 wrapper stop/noise 口径，不再视作 `StartGame_Start` 的 formal blocker。
  - 2026-04-20 per user directive，`StartGame_PC.json` 又补入了 `StartGame_Error_API -> Global_Hub_End` 的 PC 业务跳过分支；但随后 live 现场转成 Google `2-Step Verification` 页面，尚未拿到新的 API 错误弹层回归证据。
- 已确认 1 组关键 P1 链路正样本：
  - `login_touch + PostMessageWithCursorPos`：可从 `TOUCH TO START` 进入地图
  - `home_button + PostMessageWithCursorPos`：可从地图回到主页/弹窗栈
  - `x=58,y=32 + SendMessageWithCursorPos`：可继续清理弹窗栈
- 2026-04-01 启动页补记：
  - `StartGame_PC.json` / `Global_PC.json` / `PCLoginTouchTest.json` 的标题页触摸节点已从“识别 `TitleLogoPC.png` 后点击固定 `[970,468]`”改为“OCR 锁定 `TOUCH TO START` 文案，再用 `SmartClick(target_mode=reco_box_center)` 点识别框中心”
  - 对 `debug_pyapi/captures/20260401-045358_scaled_720.png` 做离线识别复核，`TOUCH TO START` 命中框为 `[797,451,257,36]`，分数 `0.70977`；因此启动页 OCR 阈值从 `0.75` 下调到 `0.65`
  - `2026-04-01 05:07` 的现场截图 `debug_pyapi/captures/20260401-050703_scaled_720.png` 已不在标题页，而是 `黄金II / 胜利分1495 / 段位下滑 / 确认` 居中弹层；该轮先完成离线校验与代码替换
- 2026-04-01 晚间冷启动回归补记：
  - `debug_pyapi/captures/startup_current_20260401-212722_scaled_720.png` 与 `debug_pyapi/captures/coldstart_before_smoke_20260401-222430_scaled_720.png` 已再次确认 live 现场确实回到标准 `TOUCH TO START` 标题页
  - live 暴露的真实根因不是标题页 OCR，而是 `StartGame_TouchStart` / `StartGame_TouchStart_Quick_PC` 在点击后会被 `Daily_Busin_Quick_BackPVEPage_Str` 这个 `DirectHit` 私有恢复节点无条件抢走
  - 本轮已在 `assets/resource/PC/pipeline/StartGame_PC.json` 与 `install/resource/PC/pipeline/StartGame_PC.json` 同步修正：
    - 从 `StartGame_TouchStart.next` 与 `StartGame_TouchStart_Quick_PC.next` 移除 `[JumpBack]Daily_Busin_Quick_BackPVEPage_Str`
    - 将 `[JumpBack]Global_OnceHomeButton` 前移到 `[JumpBack]Global_BackToQC1_Fin` 之前
    - 在 `StartGame_Check_App_Alive.next` 中新增并前置 `[JumpBack]Global_OnceHomeButton`
  - live 证据：
    - `debug_pyapi/global_oncehomebutton_20260401-213824`：证明共享 `Home` 回收在当前游戏内落点可稳定把现场拉回主页
    - `debug_pyapi/startgame_start_20260401-214016`：`StartGame_Start` 已从游戏内主页现场成功收口到 `StartGame_HomeReady_PC`
    - `debug_pyapi/pclogintouchtest_start_20260401-222457`：`PCLoginTouchTest_Start` 已从冷启动标题页成功到达 `StartGame_HomeReady_PC`
  - 当前结论：
    - `StartGame_Start` 的冷启动标题页主链已完成 live 回归
    - `PCLoginTouchTest_Start` 已从“待实际冒烟验证”更新为“已完成冷启动冒烟验证”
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
- 2026-03-31 最新补记：
  - `Collect_PC_Story09TutorialBattleResult_PC -> Collect_PC_PostTutorialMapResume_PC` 已不再回落到 `Collect_Tab3`；`debug_pyapi/collect_pc_story09tutorialbattleresult_pc_20260331-032241` 已反复命中 `Collect_PC_MainQuestBannerAutoMove_PC / Collect_PC_MainQuestAutoMoving_PC / Collect_OperationsMain_Sandplay`，并把角色送到 `探索告示板` 前。
  - 已新增最小 helper：
    - `Collect_PC_PostTutorialNoticeBoardInteract_PC`
    - `Collect_PC_PostTutorialNoticeBoardStillPrompt_PC`
    - `Collect_PC_PostTutorialNoticeBoardPage_PC`
    - 目的：把“到达告示板前”“按过 `F` 但提示仍在”“已经进入告示板页”三种状态拆开建模，而不是继续混在共享地图恢复里空转。
  - 当前 live 结论：
    - `debug_pyapi/collect_pc_posttutorialnoticeboardinteract_pc_20260331-035404`
    - `debug_pyapi/collect_operationsmain_sandplay_20260331-035427`
    - 两条 run 都证明右侧主线自动寻路与 post-tutorial 地图恢复已经能到 `F 探索告示板`，但单次 `postthread F` 后提示仍留在原地。
  - 因此 `Collect` 当前新的 formal blocker 已从“教程战斗部署页”继续前移到 `Collect_PC_PostTutorialNoticeBoardStillPrompt_PC`；`Collect_PC_PostTutorialNoticeBoardPage_PC` 作为后续页内 blocker 已预留，等待交互稳定打开后再继续页内推进。
- 2026-04-01 最新补记：
  - `agent/pc_controller_helper.py` / `install/agent/pc_controller_helper.py` 已正式接入 `seize` 输入模式；`agent/action/smart_scroller.py` / `install/agent/action/smart_scroller.py` 也已补齐 `SmartClick(strategy="seize")`，避免页内按钮继续退回死坐标探针。
  - `Collect_PC.json` 已新增并接入：
    - `Collect_PC_PostTutorialNoticeBoardTravelButton_PC`
    - `Collect_PC_PostTutorialNoticeBoardMoveConfirm_PC`
    - 两个节点分别处理首块告示板页内已验证的 `前往卢戈镇` / `移动` 按钮，且都要求 intrusive `seize` 点击。
  - live 证据：
    - `debug_pyapi/collect_pc_posttutorialnoticeboardpage_pc_20260401-003531`
      - 已证明首块告示板页在弹出任务详情后仍能稳定命中 `Collect_PC_PostTutorialNoticeBoardPage_PC`
    - `debug_pyapi/captures/noticeboard_gotolugo_seizeprobe_20260401_20260401-004008_scaled_720.png`
      - 已证明 `前往卢戈镇` 在首块告示板页内必须走 `seize`，点击后会弹出 `移动` 二次确认
    - `debug_pyapi/captures/noticeboard_moveconfirm_seizeprobe_20260401_20260401-004139_scaled_720.png`
      - 已证明确认框右下 `移动` 同样必须走 `seize`
    - `debug_pyapi/captures/noticeboard_moveconfirm_afterload_20260401_20260401-004209_scaled_720.png`
      - 已证明确认后会重新落回 shared sandbox 地图链（卢戈镇室内地图 HUD）
    - `debug_pyapi/collect_operationsmain_sandplay_20260401-004941`
      - 已证明链路继续推进到卢戈镇地图后，又会在新的拥挤 NPC 告示板现场落到 `Collect_PC_PostTutorialNoticeBoardStillPrompt_PC`
  - `debug_pyapi/captures/lugotown_noticeboard_manual_seizef_20260401_20260401-005054_scaled_720.png`
      - 已证明在卢戈镇这块告示板上，手工单发 `seize F` 也不会消费 `F 探索告示板`
  - 因此当前 formal blocker 仍是 `Collect_PC_PostTutorialNoticeBoardStillPrompt_PC`，但语义已从“首块告示板开不了页”后移为“卢戈镇拥挤 NPC 告示板仍不吃 `seize F`”；`Collect_PC_PostTutorialNoticeBoardPage_PC` 现在只保留为未知页内状态的次级 blocker，而不再是当前第一问题。
  - 2026-04-01 用户进一步确认：告示牌中不是所有任务都应可接，至少要考虑“前置条件未满足 / 已接未完成 / 已完成不可再接”三类业务状态。
  - 因此当前 `Collect` 的“告示牌接受任务”专题已按用户要求挂起；现阶段保留已打通的首块告示板页内链路结论，但不再把卢戈镇 `still-prompt` 现场继续当作单纯输入链路故障硬推。
- 2026-04-01 顺序补记：
  - 后续默认按用户最常用任务列表继续盘点与推进：
    1. `StartGame_Start`
    2. `Collect_StartGame_HomePage_OnlyOnce`
    3. `Equip_HomePage`
    4. `Gacha_HomePage`
    5. `PVP_TaskStart`
    6. `Event_HomePage`
    7. `Redemption_HomePage`
    8. `Weekly_Start`
    9. `Daily_HomePage`
    10. `RewardsDaily_Start`
    11. `Activities_Start`
    12. `Pass_HomePage`
    13. `Mail_HomePage`
    14. `QuickHunt_Start`
    15. `Collect_StartGame_HomePage`
  - 其中当前未完成项的最新判断：
    - `Collect_StartGame_HomePage_OnlyOnce` / `Collect_StartGame_HomePage`：`HOLD`
    - `Equip_HomePage` / `Redemption_HomePage` / `Weekly_Start` / `Daily_HomePage` / `QuickHunt_Start`：🟡
    - `PVP_TaskStart` / `Event_HomePage` / `RewardsDaily_Start` / `Activities_Start` / `Pass_HomePage` / `Mail_HomePage`：✅
  - `Equip_HomePage` 本轮补了最小 `Setup_PC.json`
    - 新增 `Setup_PC_SkillTap3`
    - 覆盖 `Setup_SkillScan_Now`
    - 覆盖 `Setup_SkillScan_Check`
    - 覆盖 `Setup_SetSkill_Switch` / `Setup_SetSkill_Per`
    - 目标是把 `Equip` 正链依赖的 `Setup_Entry5` 前置，从安卓 `pin` 语义改到已验证的 PC `Home + SPACE` / 技能页高亮语义
    - 2026-04-02 follow-up：已继续把 `Setup_SetSkill_3-1 ~ 3-5` 的卡名 OCR ROI 下移到 PC 实际标题行，并把 `*_Swip / ReLift` 的页签锚点统一收敛到 `天赋技能 + EquipTalentTab3ActivePC`
    - `debug_pyapi/setup_skillscan_now_20260402-231302` 已证明 `Setup_PC_SkillTap3` 在当前室内 HUD 上可以命中右侧 `5` 按钮（live score `0.452869`），但 `SmartClick` 依次尝试 `message_post -> ... -> real` 后仍未触发页面切换；当前 blocker 已从 `Setup_SetSkill_3-1` 的 OCR 裁切前移到“NPC/F 提示场景下，右侧 `5` 图标点不开技能页”
    - 2026-04-02 late probe：保守截帧 `debug_pyapi/current_setup_probe_20260402-232705_scaled_720.png` 复核后，现场仍是 `F 马莫尼勒` 提示 + 右侧 `5` 图标；随后单发后台 `seize 5`，`debug_pyapi/after_seize_key5_20260402-232757_scaled_720.png` 仍未进入技能页，且该探针之后客户端出现假死并被手动结束。因此 `PressKey(5, seize)` 当前只能记为失败且有风险的探索手段，不能接入 formal chain。
    - 2026-04-03 latest follow-up：已确认此前“绿色对号是否可点”并不是当前首要 blocker。当前 live 的 `Equip_filter` 点击后会先落到装备库存列表页，而库存页右上圆形按钮才是真正打开筛选弹层的入口；`SR / +9 / 17 / 确认 / 空结果回退` 这组语义都已被 targeted live probe 证明成立。本轮已把 `Equip_FilterInventoryIcon_PC` 接回正式 pipeline，并把 `+9 / 17` 改回模板点击、把 `SR` 阈值下调到 `0.5`；由于 `EquipFilter17ActivePC.png` 在 inactive 帧上的分数仍偏高，`Equip_filter<C17Ck` 暂不切到该模板。当前 residual blocker 已更新为：在用户标准 `1065x598` 窗体基线上做一次 formal replay，确认新的库存页桥接筛选链能连续命中。
    - 2026-04-03 second follow-up：`debug_pyapi/equip_filter_20260403-150604` 已把 targeted live 进一步推进到 `Equip_RefiningEmptyBack_PC`。该节点现已改为复用 `EventBattleStageBackButtonPC.png + SmartClick`，live 命中分数 `0.852011`，并在 `agent_stdout.log` 中拿到 `SmartClick succeeded via real (Diff: 51.98 > 6.0)`；说明空结果页返回动作本身已经真实生效。返回后现场会直接落到地图 HUD，但左上 `招募情况` 提示会遮住 mini-map，因此共享 `Global_BackToQC1_Fin` 不一定能及时收口。本轮已在 `Equip_PC.json` 新增本地终态 `Equip_RefiningEmptyBack_MapHud_PC`，用 `Home HUD + EquipSkill4HammerPC` 吸收这类返图现场；`debug_pyapi/equip_refiningemptyback_maphud_pc_20260403-151657` 已在同一 `1065x598` 基线直接命中。当前 `Equip_HomePage` 的 formal blocker 已回到 `Equip_ToEquipGui`（见 `debug_pyapi/equip_homepage_20260403-150301`），不再是空结果页回退。
    - 2026-04-03 third follow-up：`debug_pyapi/equip_homepage_20260403-153646` 已证明 `Equip_ToEquipGui` 不再卡死；本轮把 `Equip_EquipMakeNoMaterialBack_PC` / `Equip_ToEquipGui` / `Equip_EquipMakeBack` 的 `next` 统一前置 `Equip_EquipDecGui_PC` 后，链路会从缺料详情页继续进入分解选料页而不是无限自循环。随后又在 `debug_pyapi/equip_filteron_20260403-154759` 把 `Equip_filterON` 升级为 `SmartClick + verify_miss_all=[Equip_filterON]` 并调整 next 顺序，确认筛选确认按钮会真实关闭弹窗并继续走到 `Equip_RefiningEmptyBack_MapHud_PC`。最终 `debug_pyapi/equip_homepage_20260403-154826` 已在同一 `1065x598` 基线完成 formal replay，正式闭环到“`空结果页返回 -> 地图 HUD`”；当前 `Equip_HomePage` 不再有 formal blocker，后续仅需在出现正向精炼样本时补做回归。
  - `Gacha_HomePage` 本轮已从“正链已打到结果页返回”进一步推进到“见底退出抽卡并返回首页正式闭环”
    - `Gacha_EnterGacha` / `Gacha_Slip` 的 `抽乐` OCR 放宽仍是当前有效 override
    - `debug_pyapi/gacha_homepage_20260406-215038` 已实际命中：
      - `Gacha_FindFreeGacha`
      - `Gacha_SkipPV`
      - `Gacha_PvAnimeIsOver`
      - `Gacha_TouchFreeGacha`
      - `Gacha_TouchFreeGachaConfirmMenu`
      - `Gacha_TouchFreeGachaBuy`
      - `Gacha_GachaResultBack`
    - `debug_pyapi/gacha_homepage_20260406-220751` 又证明多池轮询已开始工作：`Gacha_FindFreeGacha` 当轮命中 2 次，第一池完整推进到 `Gacha_GachaResultBack`，第二池也已进入 `Gacha_PvAnimeIsOver`
    - 当前新的 formal blocker 已继续后移：
      - 多池免费抽本身已经连续推进
      - 剩余问题集中在“全部免费池处理完后”的见底判定与 `Gacha_FinGacha / Global_ToHomePage` 最终收口
  - `Redemption_HomePage` 本轮已补两段 live 收敛：
    - `Redemption_HomePage.next` 已移除根入口对 `Redemption_Mapck / Redemption_Evil_Settlement` 的误接；`debug_pyapi/redemption_homepage_20260401-025354` / `debug_pyapi/redemption_homepage_20260401-025847` 已证明会先经 `Global_ToHomePage` 再进 `Home -> 游戏卡珍藏集 -> Evil Castle`
    - `QuickBattUnable` 负路径与 `Redemption_Evil_Redemption_Reposition_PC` 回退链再次 live 闭环；`JustFree / QuickBattNoAP / MAX / On / Result` 这组正向快速战斗弹窗层样本已按用户要求暂时 `SKIP`
    - 2026-04-02 follow-up：`debug_pyapi/redemption_homepage_20260402-144501` 从启动页复测时，链路已重新走到 `Redemption_Mapck -> Redemption_Evil_Move`，但随后回退到 `Redemption_Evil_Redemption_Approach_PC / Reposition_PC` 循环并超时；同图现场 `debug_pyapi/redemption_evil_redemption_start_20260402-145844` 也复现了相同问题，说明当前 live baseline 的 blocker 已临时前移到赎罪之塔入口触发阶段，需重新补入口/平台锚点
    - 2026-04-02 晚间补记：已额外把 `RedemptionTowerPlatformDimPC.png / RedemptionTowerPlatformActivePC.png` 接进 `Redemption_PC.json`，新增 `Redemption_Evil_Redemption_Approach_PlatformDim_PC / Redemption_Evil_Redemption_Reposition_PlatformActive_PC` 作为模板锚点 fallback；当前从异常现场直接重跑仍未闭环，因此先保留为“已落代码、待从干净 Home 基线复测”
    - 2026-04-02 夜间继续验证后，已重新回到 formal 闭环：
      - `docs/pc/screenshots/redemption_back_target82_20260402-193227_scaled_720.png` 已确认当前 `街机游戏` 子页左上返回需要走 `82,33` 的 foreground `real` 点击，背景 `Click` / 宽验证都不足以稳定回流
      - `docs/pc/screenshots/redemption_to_collection_real_probe_20260402-193304_scaled_720.png` 已确认当前 Home 右下热点除了旧的“游戏卡珍藏集”外，还存在直接落到 `Redemption_Mapck` 的 `Evil Castle` 地图分支
      - 因此本轮已把 `Redemption_PC_ArcadeSubpage` 固化为 `real` 返回，并把 `Redemption_HomePage.next`、`Redemption_PC_ToCollectionHub.verify_hit_any/next` 重新接入 `Redemption_Mapck`
      - `debug_pyapi/redemption_homepage_20260402-193953/summary.json` 已再次证明链路可从 `Redemption_Mapck -> Redemption_Evil_Redemption_Start -> Redemption_Evil_Redemption_SelLv-1 -> Redemption_Evil_Redemption_QuickBattUnable -> Global_ToHomePage_Enter` 收口
      - `debug_pyapi/redemption_homepage_20260402-195255/summary.json` 已从当前 Home 真实 `Evil Castle / 返回战场` 缩略图现场再次复测，结果仍是同一条 `Redemption_Mapck -> Redemption_Evil_Redemption_Start -> Redemption_Evil_Redemption_SelLv-1 -> Redemption_Evil_Redemption_QuickBattUnable -> Global_ToHomePage_Enter` 负路径，说明 blocker 未发生位移
      - 当前 formal blocker 已不再是入口/平台靠近阶段；`JustFree / QuickBattNoAP / MAX / On / Result` 这组正向快速战斗弹窗层样本按用户要求暂时 `SKIP`
    - 2026-04-04 latest follow-up：
      - `debug_pyapi/redemption_homepage_20260404-001008` 已确认此前 `safe` 卡在 `Redemption_PC_ToCollectionHub` 的现场并非标准首页，而是标题/小屋随机交互页；因此本轮把 `Redemption_PC_HomePopupCleanup` / `Redemption_PC_ToCollectionHub` 都收紧为“右下缩略图 + 首页锚点(`抽抽乐` OCR 或 `工会` 图标)”联合命中，并为 `Redemption_HomePage` 补了更长的入口 timeout
      - `debug_pyapi/redemption_homepage_20260404-002134` 进一步证明入口层修正后，`safe` 已能重新回到 `Redemption_PC_CollectionMenu`；随后又为 `Redemption_PC_ToPackByTitle` 显式补入 `cursor_post / cursor_send`，让 `safe` 也能走到此前只在 debug 里验证过的 collection 内点卡路径
      - `debug_pyapi/redemption_homepage_20260404-003955` 已从当前 `1601x901` 标准首页再次完成整条 `safe` 正式链：`Redemption_PC_HomePopupCleanup -> Redemption_PC_ToCollectionHub -> Redemption_PC_CollectionMenu -> Redemption_PC_ToPackByTitle -> Redemption_Mapck -> ... -> Redemption_Evil_Redemption_QuickBattUnable -> Redemption_Evil_Redemption_PageBackHub -> Global_ToHomePage_Enter`
      - `debug_pyapi/redemption_homepage_20260404-021350` / `docs/pc/screenshots/redemption_after_center_probe_20260404-023003_scaled_720.png` 已补证 `Redemption_PC_ToPackByTitle` 旧问题并非识别失败，而是 `target_offset=[0,-45]` 会把点击点抬到卡面上缘无效区；将 offset 改回 `[0,0]` 后，入口再次稳定进入 `Global_WaitingForLoading / Redemption_Mapck`
      - `debug_pyapi/redemption_homepage_20260404-024109` 复测时，blocker 又前移到 `Redemption_Evil_Redemption_Reposition_PlatformActive_PC`；同图手工 real probe 已确认 `640,620` 本身仍能把队伍从 NPC 堆里拉开，真正失效的是该节点仍只用顶部平台 ROI 做 visual diff，导致动作成功却被误记成“画面没变化”
      - `debug_pyapi/redemption_homepage_20260404-024919` 随后在当前 `1601x901` 标准首页再次完成整条 `safe` 正式链：`... -> Redemption_Evil_Redemption_Approach_PlatformDim_PC -> Redemption_Evil_Redemption_In -> Redemption_Evil_Redemption_QuickBattUnable -> Redemption_Evil_Redemption_PageBackHub -> Global_ToHomePage_Reset`
      - `debug_pyapi/redemption_homepage_20260404-031237` 再次从当前首页推进到 `Redemption_Evil_Redemption_ListLast -> Redemption_Evil_Redemption_SelLv-1`，但这次是被外层 `--timeout 130` 在楼层列表阶段截断；不应把它误记成新的动作层 blocker
      - `debug_pyapi/redemption_evil_redemption_quickbatt_20260404-031644` 直接 targeted `Redemption_Evil_Redemption_QuickBatt` 未命中；`debug_pyapi/redemption_evil_redemption_sellv-1_20260404-031719` 则从同一楼层列表现场再次走到 `Redemption_Evil_Redemption_QuickBattUnable -> Global_ToHomePage_Enter`，说明当前账号仍只有负路径样本，正向快速战斗弹窗层仍待机会性采样
      - 当前判断更新为：首页入口、珍藏集内点击层与赎罪之塔平台重定位层都不再是 blocker；`JustFree / QuickBattNoAP / MAX / On / Result` 这组正向快速战斗弹窗层样本按用户要求暂时 `SKIP`
  - `PVP_TaskStart` 本轮补了 `PVP_AutoBattle_SucCK_PC`，自动战斗弹窗现在优先用“免费鸡尾酒”行模板确认，不再只依赖安卓 `鲜血鸡尾酒` OCR。
  - 2026-04-02 / `PVP_TaskStart` 补记：
    - `debug_pyapi/pvp_pc_tocollectionhub_20260402-000331/maa.log` 已证明 `PVP_PC_ToCollectionHub` 能稳定命中主页 `Mirror Wars / 返回战场` 缩略图，live 分数 `0.904423`
    - `debug_pyapi/pvp_battleleave_20260402-000121` 已再次证明 `PVP_BattleLeave -> PVP_BackPVEPage -> PVP_BackHomePage2` 能把 PVP 结算页收回主页
    - `PVP_JustUseFreeClick_PC` 已从“可能假成功”收紧为“必须 verify 后继”，不再把战斗画面 diff 误记成弹窗切换成功
    - `debug_pyapi/pvp_autobattle_20260402-001419/on_error/PVP_JustUseFreeClick_PC_2026.04.02-00.15.02.233.png` 证明当前自动战斗弹窗顶部明确出现 `当前未拥有任何免费鲜血鸡尾酒。`
    - 用户已确认：同轮再次执行这类点击无响应/弹提示现场，应按“已执行完成/跳过”处理，而不是继续作为 PVP formal blocker 重试
    - 因此 `PVP_PC.json` 已新增 `PVP_NoFreeCocktail_PC -> PVP_JustUseFreeCancel_PC -> PVP_BackPVEPage`，把该业务态直接接回主页回收链
  - 2026-04-03 / `PVP_TaskStart` 补记：
    - `debug_pyapi/pvp_taskstart_20260403-203758` 证明当前 miss 不是 `Mirror Wars` 模板失效，而是珍藏集滚动位置残留停在 `活动游戏卡 4/6`；现场 `PVP_PC_MirrorWars` 得分只剩 `0.261154 / 0.360078`
    - `assets/resource/PC/pipeline/PVP_PC.json` 与 `install/resource/PC/pipeline/PVP_PC.json` 已新增 `PVP_PC_CollectionMenuResetTop`，让 `PVP_PC_CollectionMenu.next` 先经右侧滚动条归顶再进入 `PVP_PC_MirrorWars`
    - `debug_pyapi/pvp_taskstart_20260403-205012` 已再次证明 `PVP_PC_CollectionMenuResetTop -> PVP_PC_MirrorWars` 生效，`Mirror Wars` 分数恢复到 `0.969862`，整体收口回 `Global_Hub_End`
  - 2026-04-04 / `PVP_TaskStart` latest follow-up：
    - `debug_pyapi/pvp_taskstart_20260404-014142/summary.json` 已证明 `PVP_NoFreeCocktail_PC -> PVP_JustUseFreeCancel_PC` 这条业务分支可稳定命中；但取消后旧链仍会误走 `PVP_BackPVEPage`
    - `debug_pyapi/global_tohomepage_reset_20260404-014650/summary.json` 已单独验证 `Global_ToHomePage_Reset` 能从战前布阵页左上返回并收口到 `Global_ToHomePage_Enter`
    - 因此本轮在 `assets/resource/PC/pipeline/PVP_PC.json` 与 `install/resource/PC/pipeline/PVP_PC.json` 继续做了最小修正：
      - 把 `PVP_JustUseFreeCancel_PC.next` 改为优先走 `Global_ToHomePage_Reset`，`PVP_BackPVEPage` 仅保留兜底
      - 把 `PVP_PC_CollectionMenuResetTop.custom_action_param.threshold` 从 `1.0` 放宽到 `0.0`，允许“已经在顶端无变化”时继续推进
      - 为 `PVP_PC_MirrorWars_LeftSlot` 补入当前 live 正样本 `PVPCollectionMirrorWarsCardLiveAltPC.png`，并把阈值下调到 `0.58`
      - 把 `PVP_PC_HomePopupBlank_PC.threshold` 对齐共享 `Global` 收紧到 `0.68`
      - 新增 `PVP_PC_Home404Popup`，专门兜首页 `404` 居中弹层
    - `debug_pyapi/pvp_taskstart_20260404-014721/on_error/PVP_PC_HomePopupBlank_PC_2026.04.04-01.47.47.942.png` 已暴露：首页 `404` 居中弹层下，`PVP_PC_HomePopupBlank_PC` 会点穿到底层页面；这是当前新增 guard 的直接现场证据
    - `debug_pyapi/pvp_pc_home404popup_20260404-015643/summary.json` 当次没有拿到正向命中，因为预检截图 `debug_pyapi/live_capture_pre_404_test/pre_404_test_20260404-015643_scaled_720.png` 已确认当时主页并不存在 `404` 弹层；因此 `PVP_PC_Home404Popup` 目前只记为预防性接入，不记为已验证闭环
    - `debug_pyapi/pvp_taskstart_20260404-015813/summary.json` 已从当前 PC 基线正式走通
      `PVP_PC_HomePopupBlank_PC -> PVP_PC_ToCollectionHub -> PVP_PC_CollectionMenu -> PVP_PC_CollectionMenuResetTop -> PVP_PC_MirrorWars_LeftSlot -> PVP_NoFreeCocktail_PC -> PVP_JustUseFreeCancel_PC -> Global_ToHomePage_Reset -> Global_ToHomePage_Enter`
    - 因此 `PVP_TaskStart` 当前已从“入口层 blocker”升级为“正式收口完成”；后续仅在再次复现首页 `404` 居中弹层时，补 `PVP_PC_Home404Popup` 的正向命中验证
  - 2026-04-03 / `StartGame` / `Gacha` 补记：
    - `debug_pyapi/startgame_loginportal_pc_20260403-203315` 说明单独 targeted `StartGame_LoginPortal_PC` 命中 `0.758509` 且点击有效，但这种单节点入口不会自己承接后继状态，问题不在阈值
    - `debug_pyapi/startgame_check_app_alive_20260403-203423` 已证明 `StartGame_Check_App_Alive` 可从登录失败提示恢复到 `StartGame_HomeReady_PC`
    - `debug_pyapi/gacha_homepage_20260403-201246` 已在 `1601x901` 基线再次跑通 `无免费池 -> 返回首页`，说明 `Gacha_HomePage` 当前仍只缺免费抽正样本
  - `Daily_HomePage` 本轮把 `Daily_Square` 的 far-right regression 收口：
    - 根因不是仅右侧裁剪，而是 `Daily_Square_ToSquare / Daily_Square_ToSquare_LabelPC / Daily_Square_ToSquare_OCRFallback / Daily_Square_PC_CardShelfSwipe.detect_roi` 的纵向 ROI 整体偏低，真实 `Fantasia Square` 卡面与底部 `广场` 标签都落在旧 ROI 之外
    - `debug_pyapi/daily_homepage_20260401-034409` 已实际命中 `Daily_Square_ToSquare_LabelPC -> Daily_FantasiaSquare -> Global_BackToQC1_Fin -> Global_Hub_End`，不再停在卡带货架假成功
    - 当前账号现场未出现 `Daily_Pray / Daily_DailyIco_*` 的“未完成态”UI，因此仍缺祈愿正向 PC live 样本；但入口、广场场景确认与安全回收已恢复闭环
  - 2026-04-02 / `Daily_Busin_DecorCoin_PickUp` 补记：
    - `debug_pyapi/daily_homepage_20260402-010839` 已把 `Daily_Busin_DecorCoin_PickUp` 从“`cursor_send` 假成功空转”收紧为“`cursor_send -> real` 验证链”
    - 首次命中 `box=[354,394,36,36]` 时日志记录了 `SmartClick succeeded via cursor_send (Diff: 51.00 > 12.0)`；但结合用户现场反馈，当前只能把它视为一次场景变化，不能记成 `DecorCoin` 已增加
    - 后续残留候选统一收敛到 `box=[386,328,36,36]`；`cursor_send` / `real` 连续 6 次都无状态变化，节点会正确失败并进入 `Daily_Busin_DecorCoin_Move_1/2`，不再原地刷假成功
    - 重新对齐安卓 `Daily_Busin_DecorCoin_PickUp` 后确认：安卓只识别 `UI_BusinCoin.png` 白色气泡，再交给 `IsFull / Move_1 / Move_2` 回路继续判断，不会把一次 diff 直接记成 `coin + 1`
    - 因此 PC `Daily_PC.json` 已移除 2026-04-02 临时前置的 `BubbleOrder*` 模板，回退为白气泡 `BubbleMasked*` 识别
    - 当前 formal 结论更新为“已打断 `cursor_send` 假成功空转，但 `Diff 51` 仅代表场景变化，尚未证明 `DecorCoin` 增加；残留候选与祈愿未完成态仍待样本”
  - 2026-04-02 / `Daily_Busin_DecorCoin_Hub` follow-up：
    - `debug_pyapi/daily_busin_decorcoin_pickup_20260402-135705` 在当前餐馆 live 现场连续多轮都未命中任何 `BubbleMasked*`，说明这批可见订单泡泡已不再被白气泡模板误识别
    - `debug_pyapi/daily_busin_decorcoin_hub_20260402-135752` / `debug_pyapi/daily_busin_decorcoin_hub_20260402-140704` 证明旧版共享恢复会把餐馆内页右上 `Home` 当成剧情地图完成态，而实验性的 `Glupy` 专用预点击模板在餐馆现场最高只有 `score≈0.4137`，不足以形成稳定拦截
    - `debug_pyapi/daily_busin_decorcoin_hub_20260402-142033` 进一步证明：即使先通过 `Global_OnceHomeButton` 退回主页，旧版 `Home + quest banner` 语义仍会把主页右侧任务追踪误认成“已回到剧情地图”
    - 因此最终落地改为：`Global_BackToQC1_Fin` 只接受 `pin / Run / Home + mini-map` 三类地图锚点，并从 `Global_BackToQC1` dispatcher 移除实验性的 `Glupy` 专用预点击，统一回到共享 `Home -> 主页弹层清理 -> 珍藏集 -> 目标卡带 -> 地图` 语义
    - live 证据：`debug_pyapi/global_backtoqc1_20260402-142822` 已从主页成功恢复到目标剧情地图；`debug_pyapi/global_backtoqc1_20260402-143205` 已证明真实地图现场可由 `Global_BackToQC1_Fin` 直接通过 `Home + mini-map` 收口，事后截图为 `docs/pc/screenshots/global_backtoqc1_after2_20260402_20260402-142857_scaled_720.png`
    - 当前剩余 formal blocker 已重新收敛回 `DecorCoin` 自身：仍缺真实白气泡正样本，尚不能证明 coin 增加
  - 2026-04-02 / `Global_ToHomePage_HomePopupBlank_PC` 补记：
    - `debug_pyapi/daily_homepage_20260402-200134/on_error/Global_ToHomePage_HomePopupBlank_PC_2026.04.02-20.05.25.369.png` 已暴露新的共享尾部假阳性：卢戈镇地图 HUD 上的左侧控件会把 `HomePopupBlank` 模板顶到 `score=0.65389`
    - 本轮已在 `assets/resource/PC/pipeline/Global_PC.json` 与 `install/resource/PC/pipeline/Global_PC.json` 将 `Global_ToHomePage_HomePopupBlank_PC.threshold` 从 `0.6` 收紧到 `0.68`
    - 正向回归：`debug_pyapi/global_tohomepage_20260402-201425` 已从主页 404 居中弹层再次命中 `Global_ToHomePage_HomePopupBlank_PC`，live 分数仍有 `0.737966 / 0.753370`，并成功收口到 `Global_ToHomePage_Enter`
    - 整链回归：`debug_pyapi/daily_homepage_20260402-201517` 已重新正式收口到 `Global_Hub_End`
    - `debug_pyapi/daily_homepage_20260402-201517/on_error/Daily_Square_PC_CardShelfSwipe_2026.04.02-20.16.56.3.png` 显示 `Fantasia Square` 已经在 far-right 可见，当前 swipe 失败只剩非阻塞尾部观察意义
    - 因此 `Daily_HomePage` 当前 blocker 继续维持为 `DecorCoin` 真实白气泡正样本与 `Daily_Pray / Daily_DailyIco_*` 未完成态样本，而不再包含 `HomePopupBlank` 共享假阳性
  - 2026-04-04 latest follow-up：
    - `debug_pyapi/daily_homepage_20260404-004757` 已在当前 `1601x901` 基线再次完成 `safe` 正式回归：从首页依次覆盖 `工会 -> 拜访小屋 -> 餐馆 -> DecorCoin 无白气泡回收 -> 广场入口`，最终再次收口到 `Global_Hub_End`
    - `debug_pyapi/daily_homepage_20260404-004757/on_error/Daily_Busin_DecorCoin_Hub_2026.04.04-00.50.00.454.png` 说明当前餐馆 live 现场仍是“无白气泡可拾取 -> 正确回收”，没有回退到订单泡泡误命中或 coin 假成功
    - 同一 run 里 `Global_OnceHomeButton` 首次 on-error 后第二次成功，说明餐馆回流链里的单 Home click 恢复仍有效
    - `debug_pyapi/daily_homepage_20260404-004757/on_error/Daily_Square_PC_CardShelfSwipe_2026.04.04-00.52.01.662.png` 复现了 far-right 货架二次 swipe 无变化；但 run 随后仍按设计回收到 `Global_Hub_End`，因此该 swipe 失败继续只记为非阻塞尾部观察项
    - `debug_pyapi/daily_homepage_20260404-031953` 再次从首页走过 `工会 / 拜访小屋 / 餐馆 / DecorCoin 无白气泡回收 / Global_BackToQC1`；这次是被外层 `--timeout 150` 截在末段 `Daily_Square_Hub`，不构成新的 formal blocker
    - 随后对 `Daily_Square_PC_ToCollectionHub` 做 live 对照：旧参数在 `debug_pyapi/daily_square_hub_20260404-035011` 仍会卡在主页右下卡带缩略图入口；将该节点对齐到共享 collection 缩略图 matcher 后，`debug_pyapi/daily_square_hub_20260404-040257` 已从当前首页再次命中 `Daily_Square_PC_ToCollectionHub -> Daily_Square_Menu -> Daily_Square_PC_CardShelfSwipe`
    - 新 run 里 `Daily_Square_PC_ToCollectionHub` 已通过当前 live 缩略图模板与中心点击位成功进入 `游戏卡珍藏集`；后续停止点重新回到已知的 `Daily_Square_PC_CardShelfSwipe` 二次无变化观察项，说明本轮修掉的是“主页右下卡带入口漂移”，不是新的 formal blocker
    - 因此 `Daily_HomePage` 当前 formal blocker 继续维持为 `DecorCoin` 真实白气泡正样本与 `Daily_Pray / Daily_DailyIco_*` 未完成态样本，不再包含入口/回流层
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
- 默认把游戏 client 区域校准到 `1280x720`
- 如需保留当前尺寸，可显式传 `--no-force-720p`
- 截图前主动激活目标窗口，降低被其他窗口遮挡时的误判风险
- 进程启动后主动启用 `PerMonitorV2` DPI awareness，避免 Windows 缩放导致的坐标虚拟化

当前点击探针脚本已支持：

- 基于 `--pid` 直接锁定目标进程
- 点击前默认强制校准 `1280x720`
- 如需保留当前尺寸，可显式传 `--no-force-720p`
- 复用与截图脚本一致的 ROI 预设：`--preset`
- 五种点击实现：`--mode post|send|post_cursor|send_cursor|real`
- 点击前主动激活目标窗口，减少 Win32 后台点击与遮挡干扰
- 进程启动后主动启用 `PerMonitorV2` DPI awareness，避免点击坐标与屏幕物理像素不一致

当前正式执行口径（2026-04-06 更新）：

- 当前用户已明确要求：**所有 PC 脚本统一跑在 `1280x720 client`**
- `scripts/pc_run_task.py` / `scripts/pc_capture.py` / `scripts/pc_click.py` 现默认都会在起跑前校准到 `1280x720`
- 如需保留非 720p 尺寸，只能显式传 `--no-force-720p` 或 `--force-client-size`
- agent 侧 `SmartClick` / `SmartSwipe` / `SmartScroll` 继续按起跑后的实际 client size 做 guard；在默认口径下，这个实际尺寸就是 `1280x720`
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
- `scripts/pc_run_task.py` 现默认会在执行前记录原始窗体 placement，并先校准到 `1280x720`，任务结束后自动恢复；如需保留临时改动后的窗体大小可显式传 `--no-restore-window`
- `scripts/pc_capture.py` 现也默认只允许 MAA 后台截图；若要退回桌面前台截图，必须显式允许
- 后续仍需继续验证：
  - 纯后台 `PostMessage` 在登录早期界面的稳定性
  - 若某些极早期界面确实只能靠 `*_cursor` 命中，是否值得只做“显式调试兜底”而不是恢复为默认行为
- 下一步优先候选应为：
  - `Redemption_HomePage` 的正向 QuickBattle 样本验证已按用户要求暂时 `SKIP`
  - 优先继续 `Daily_HomePage` 的祈愿未完成态，并收敛 `DecorCoin` 残留第二枚候选的语义/热区
  - `PVP_TaskStart` 已通过 `debug_pyapi/pvp_taskstart_20260404-015813` 正式收口；后续仅在首页 `404` 居中弹层再次复现场景时，补 `PVP_PC_Home404Popup` 的正向验证

## 约束

- **默认不改** `assets/resource/pipeline/*`
- 只有当某段逻辑对所有平台都应修复时，才考虑回写公共资源
- 当前优先级是“能稳定跑通 PC 端日常/活动任务”，不是一次性覆盖全部实验任务

## 关联文档

- 任务看板：`docs/pc/任务清单与进度.md`
- 差异分析：`docs/pc/pipeline_diff_analysis.md`
- 监督日志：`docs/pc/supervision_log.md`

## 2026-04-07 / `Daily_HomePage` follow-up

- `debug_pyapi/daily_homepage_20260407-034019/on_error/2026.04.07-03.42.38.411_Daily_Busin_DecorCoin_Hub.png` 已证明：当前餐馆 live 现场并不是“完全没有样本”，而是已经能看到多枚白色气泡包裹订单图标的 `DecorCoin` 候选；当前 blocker 已收敛成 PC `BubbleMasked*` 对这类 live 白气泡仍有漏识别。
- 本轮已在 `assets/resource/PC/pipeline/Daily_PC.json` 与 `install/resource/PC/pipeline/Daily_PC.json` 落两处最小修正：
  - `Daily_Busin_DecorCoin_PickUp` 重新接入 `UI_BusinCoinPC_BubbleOrderBlue/Feather 36/40` 变体模板。
  - 新增 `Daily_Busin_DecorCoin_PanUpperLeft_PC`，在 `PickUp` 失败后先执行一次“拖场景到右下、把视角移到左上”的显式恢复，再回到 `IsFull / PickUp` 回路。
- formal 验证口径暂不抬高：
  - `debug_pyapi/daily_homepage_20260407-085729` 没有再次重进可重复的 `DecorCoin` 正链，而是被当轮其他日常态分流。
  - `debug_pyapi/daily_busin_hub_20260407-090209` 也没有稳定回到可复现的餐馆正样本，而是停在 `Global_ToHomePage` 回流观察。
  - 因此当前只能记为“已补根因修正，待下一次真实餐馆白气泡现场重新 formal 回归”，不能记成 `DecorCoin` 已闭环。

## 2026-04-18 / `Daily_HomePage` follow-up

- `debug_pyapi/daily_homepage_20260418-225143` 已把 `DecorCoin` 从“只有候选”推进到“正式命中 live 白气泡”：
  - `Daily_Busin_DecorCoin_PickUp` 实际命中 `box=[353,397,36,36]`
  - `Daily_Busin_DecorCoin_PanUpperLeft_PC` 也已实际执行，`agent_stdout.log` 记录 `SmartSwipe 成功 (Diff: 47.94 > 1.2)`
  - 同轮里出现了多次 `SmartClick succeeded via cursor_send`
- 同轮又暴露出新的尾部问题：`Daily_Busin_DecorCoin_PickUp` 在本地 `PanUpperLeft / Move_1 / Move_2` 次数耗尽后，会停在 `bad next`。本轮已继续把 `PickUp.on_error` 补上 `Daily_Busin_Quick_BackPVEPage_Str -> Global_ToHomePage / Global_BackToQC1` 的最终收口。
- `debug_pyapi/daily_busin_hub_20260418-230024` 先证明这条新收口不再停在 `bad next`，而是继续后移到共享 `Global_BackToPve2#_TouchPVEBook`。
- 随后把 `Daily_Busin_Quick_BackPVEPage_Str` 调整为优先 `Global_ToHomePage`，只把 `Global_BackToQC1` 作为兜底：
  - `debug_pyapi/daily_busin_hub_20260418-231517` 已重新返回 `succeeded=true`
  - `debug_pyapi/daily_homepage_20260418-231718` 也再次返回 `succeeded=true`
- 当前口径更新为：
  - `DecorCoin` 白气泡 live 正样本已拿到，且餐馆退出回主页已重新闭环
  - `Daily_HomePage` 剩余 formal blocker 已后移到 `Daily_Pray / Daily_DailyIco_*` 未完成态样本
  - `Daily_Square_PC_ToCollectionHub` 仍有 click-verify 噪声，但在当前 run 里没有阻止任务最终 `succeeded=true`
