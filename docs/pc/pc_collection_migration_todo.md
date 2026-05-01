# PC 卡带入口统一迁移 TODO

最后更新：2026-04-19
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
- 2026-04-06 起当前口径统一为：所有 PC 脚本默认先校准到 `1280x720 client`，除非显式传 `--no-force-720p` / `--force-client-size`。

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

## 与用户常用任务列表对齐（2026-04-01）

后续默认先按用户最常用任务列表盘点；与本专题直接相关的顺序是：

1. `PVP_TaskStart`
2. `Collect_StartGame_HomePage_OnlyOnce`
3. `Weekly_Start`
4. `Collect_StartGame_HomePage`

当前执行策略：

- `PVP_TaskStart` 已通过 `debug_pyapi/pvp_taskstart_20260404-015813` 正式收口到 `Global_ToHomePage_Enter`；当前“无免费鸡尾酒 / 同轮重复执行”业务态已改为 `PVP_JustUseFreeCancel_PC -> Global_ToHomePage_Reset` 安全回主页。`PVP_PC_Home404Popup` 仅作为首页 `404` 居中弹层的预防 guard 接入，`debug_pyapi/pvp_pc_home404popup_20260404-015643` 当次无 `404` 弹层，不记作已正向验证；后续只在再现场景时回归。
- `Collect_StartGame_HomePage_OnlyOnce` / `Collect_StartGame_HomePage` 保持 `HOLD`，等待“应当可接”的告示牌正样本。
- `Weekly_Start` 仅保留共享恢复残留与非 `LastNight` 回归；`LastNight` 长链继续按用户要求暂挂。
- `Equip_HomePage` 虽不属于 collection 迁移范围，但按用户常用任务顺序盘点时仍需跟踪：
  - 2026-04-03 已确认当前 live 的右侧 `5` 会打开 `移动魔法阵`，不再把它当成正式技能页入口。
  - 当前更可用的最小正路是“普通 HUD 的 `4` 槽白锤子 -> `装备制作`”；本轮已继续把后半链推进到 `立刻前往装备` CTA 模板化、缺料详情页安全回退，以及强化选料页 prompt gate。
  - `debug_pyapi/equip_homepage_20260403-105112` 已证明“装备强化/分解选料页”异常起点现在可以直接接入 `Equip_EquipDec*` 后半链，不再卡在 `Global_BackToQC1`。
  - 随后 `Equip_EquipDecPickFirst_PC` 的 real probe 证明此前 `CloseFilter -> PickFirst` 只是 debug 宽松校验下的假阳性；但 2026-04-03 latest follow-up 也进一步确认，当前优先级已从“绿色对号链”切到 warning 后的装备筛选链正式闭环：`Equip_filter` 先落库存页，库存页右上圆形按钮再开真正筛选弹层，`SR / +9 / 17 / 确认 / 空结果回退` 的 targeted live 语义都已成立。
  - 2026-04-03 second follow-up：`debug_pyapi/equip_filter_20260403-150604` 已把 warning 后 targeted live 推进到 `Equip_RefiningEmptyBack_PC`；`EventBattleStageBackButtonPC.png + SmartClick` 已让空结果页真实返回地图，随后新增的 `Equip_RefiningEmptyBack_MapHud_PC` 也已在 `debug_pyapi/equip_refiningemptyback_maphud_pc_20260403-151657` 直接命中，专门吸收“左上 mini-map 被招募提示挡住”的返图现场。当前 `Equip` 的 residual formal blocker 已回到 `Equip_ToEquipGui`，不再是空结果页回退。
  - 2026-04-03 third follow-up：`debug_pyapi/equip_homepage_20260403-153646` 已把 formal 链继续推进过 `Equip_ToEquipGui`，说明此前“分解选料页被 CTA 假阳性截住”的 blocker 已解除；随后 `debug_pyapi/equip_filteron_20260403-154759` 证明 `Equip_filterON` 改成 `SmartClick + verify_miss_all=[Equip_filterON]` 后，筛选确认按钮会真实收起弹窗并继续落到 `Equip_RefiningEmptyBack_MapHud_PC`。最终 `debug_pyapi/equip_homepage_20260403-154826` 已在 `1065x598` 基线完成 formal replay，到达“空结果页返回 -> 地图 HUD”终态；当前 `Equip_HomePage` 不再是 collection 迁移的优先 blocker。
  - 2026-04-19 latest follow-up：`debug_pyapi/equip_homepage_20260419-164454` 已首次在统一 `1280x720 client` 下推进到 `Equip_Skill4_EquipMake_PC -> Equip_EquipMakeGui` 的制作列表正样本；随后通过放大 `Equip_EquipSelect` 整列 ROI、补入 live `SR` 芯片模板 `EquipFilterSRLivePC.png`，`debug_pyapi/equip_filtersr_20260419-170858` 已把链路继续推到 `Equip_RefiningEmptyBack_MapHud_PC`，而 `debug_pyapi/equip_homepage_20260419-170947` 也已在同一 720p 基线正式 replay 成功。当前 `Equip_HomePage` 的口径已从“仅负路径/回收链”更新为“已有制作列表正样本，但最终仍是空结果回地图 HUD，未拿到真实制作/精炼成功样本”。 
  - 2026-04-19 latest follow-up：用户现场确认了关键业务语义纠偏
    - 制作成功弹窗消失后若回到同一张详情页，且材料已不足，应按缺料失败流处理，而不是继续当成功态。
    - `debug_pyapi/equip_homepage_20260419-220937` 与截图 `docs/pc/screenshots/equip_craft_detail_stop_acceptance_20260419-221042_scaled_720.png` 已证明当前 live 现场可稳定推进到 `SR 英雄剑` 制作详情页。
    - `debug_pyapi/equip_equipmake_20260419-221445` 与 `debug_pyapi/equip_equipmakeclose_20260419-222639/on_error/2026.04.19-22.27.04.762_Equip_EquipMakeClose.png` 已确认“制作”动作会真实成功，`拥有` 数从 `4` 变为 `5`。
    - 随后通过 `EquipCraftMakeButtonLivePC.png` 直接识别 live `制作 18` 按钮，`debug_pyapi/equip_equipmake_20260419-224526` 已把这条链正式收口为：“成功制作 1 次 -> 缺料详情页 -> Equip_RefiningEmptyBack_MapHud_PC -> 回地图 HUD”。
  - 2026-04-25 latest follow-up：
    - 用户现场标注已明确：当前筛选弹层里如果 `+9 / 17` 未真正选中，底部 `保存` 按钮就是灰态不可用；因此“看到 `保存`”不等于筛选链已可提交。
    - `debug_pyapi/equip_homepage_20260425-150020` 已证明当前 720p live 可继续推进到 `Equip_filter<C17Ck -> Equip_filterON`，且当前按钮文案是 `保存` 而不是旧的 `确认`。
    - `debug_pyapi/equip_filteron_20260425-150509` / `debug_pyapi/equip_filteron_20260425-151529` 又证明 `Equip_filterON` 当前 residual blocker 已从“识别不到按钮”前移到“点击仍落不准”。
    - 同轮离线对照与用户标注一起说明：当前更前面的根因仍是 `+9 / 17` 选中态假阳性，尤其 `+9` active 模板对未选中态也过像；本轮已把两条点击链的验证收紧为“active 命中 + inactive 消失”。
    - 但 `debug_pyapi/equip_homepage_20260425-155433` formal replay 尾段又被 `Equip_FilterPanelCloseX_PC` 残留弹层噪声吸住；因此当前只能记“blocker 已前移并分裂”，不能记“筛选链新增闭环”。

状态纠偏（2026-04-04）：

- `Equip_HomePage` 虽然不在 collection 迁移范围，但当前只能记为“负路径/回收链已验证”，不能记为“正向制作/精炼主流程已通”；仍需真实可制作/可精炼现场。
- 2026-04-19 更新后，这个口径进一步细化为：
  - 已有 live 正样本证明当前 720p 现场可以进入 `装备制作 传说` 列表页，并继续走到 `SR` 成品卡选择与材料筛选面板。
  - 但当前 formal replay 的终点仍是 `Equip_RefiningEmptyBack_MapHud_PC`，因此仍不把它记为“真实制作成功 / 真实精炼成功主流程已通”。
- `Gacha_HomePage` 当前已不再只能记“无免费池 -> 返回首页”负路径；`debug_pyapi/gacha_homepage_20260407-000751` 已证明多免费池可连续推进到 `Gacha_GachaResultBack`，而 `debug_pyapi/gacha_homepage_20260419-025533` 又正式补齐了 `Gacha_NoFindFreeAndInEnd -> Gacha_FinGacha -> Global_ToHomePage_Enter` 收口。当前 `Gacha_HomePage` 已不再是 collection 迁移或 PC 主线的残留 blocker。
- `Redemption_HomePage` 当前已确认 `QuickBattUnable -> 返回首页` 负路径与 `ExistingOpening` stop path；正向 QuickBattle 的 `JustFree / QuickBattNoAP / MAX / On / Result` 这组样本按用户要求暂时 `SKIP`，不再作为当前 blocker。
- `Daily_HomePage` 当前已在 2026-04-18 的 live 餐馆现场正式命中 `DecorCoin` 白气泡，并完成 `PanUpperLeft -> PickUp -> 餐馆回主页` 闭环；2026-04-19 又确认 `Daily_Square_PC_ToCollectionHub` 的尾段 stop 是外层 timeout 口径而不是节点坏链，默认预算放宽后 `debug_pyapi/daily_homepage_20260419-023136` 已重新收口到 `Global_Hub_End`。2026-04-20 又正式补入 `Daily_Pray` 与 `Daily_DailyIco_2=创建队伍` 的 live 正样本：`debug_pyapi/daily_homepage_20260420-005313` 已命中 `向女神像许愿` 并完成点击，`debug_pyapi/daily_dailyico_2_20260420-023744` 与 `docs/pc/screenshots/after_dailyico2_target_20260420-024036_scaled_720.png` 已证明右侧 `创建队伍` 会弹出队伍创建对话框；当前 formal blocker 已继续收敛为 `Daily_DailyIco_1` 未完成态样本。

2026-04-06 补记：

- 在统一 `1280x720 client` 口径下，`Redemption_PC_ToCollectionHub` 再次暴露的根因不是分辨率，而是模板列表里残留了一张超出 ROI 的 `RedemptionHomeCardThumbLiveFullPC.png`
- 移除该模板并把 `Redemption_PC_ToCollectionHub.threshold` 从 `0.56` 下调到 `0.40` 后：
  - `debug_pyapi/redemption_pc_tocollectionhub_20260406-151341` 返回 `succeeded=true`
  - `debug_pyapi/redemption_homepage_20260406-151600` 也再次返回 `succeeded=true`
- 当前命中的业务态是 `继续第1层` 的 `ExistingOpening` stop path；正向 QuickBattle 样本需求不变

## 已确认无需改造

- `Gacha_HomePage`
  - 已走首页左下入口，不依赖 `QuickCart`。
  - 2026-04-01 复核：当前仍只有免费抽正样本待补，没有新增 collection / PC 入口缺口。
  - 2026-04-03 formal 复核：`debug_pyapi/gacha_homepage_20260403-201246` 已在 `1601x901` 基线再次跑通 `无免费池 -> 返回首页`，当前仍只缺免费抽正样本。
  - 2026-04-06 夜间 follow-up：`debug_pyapi/gacha_homepage_20260406-215038` 已实际命中 `Gacha_FindFreeGacha -> Gacha_SkipPV -> Gacha_PvAnimeIsOver -> Gacha_TouchFreeGacha -> Gacha_TouchFreeGachaConfirmMenu -> Gacha_TouchFreeGachaBuy -> Gacha_GachaResultBack`；当前 residual blocker 已后移到 `Gacha_GachaResultBack` 之后的退出抽卡/整任务收口。
  - 2026-04-06 深夜 follow-up：`debug_pyapi/gacha_homepage_20260406-220751` 已证明 `Gacha_FindFreeGacha` 会继续命中第二个候选池，不会在第一池结果页返回后直接结束；当前新的 blocker 是第二池在 `Gacha_PvAnimeIsOver -> Gacha_TouchFreeGacha` 之间仍未稳定读到 `免费1次`。
  - 2026-04-07 00:07 follow-up：`debug_pyapi/gacha_homepage_20260407-000751` 已证明多池免费抽本身已能持续推进；当轮已累计命中 `Gacha_FindEquRedDot` 5 次、`Gacha_FindFreeGacha` 6 次、`Gacha_TouchFreeGacha` 7 次、`Gacha_GachaResultBack` 5 次。当前 blocker 已从“第二池按钮变体”后移到“全部免费池处理完后的见底判定与退出抽卡收口”。
  - 2026-04-19 live long-run follow-up：`scripts/pc_run_task.py` 已为 `Gacha_HomePage` 增加任务级默认超时兜底；若调用方未显式传 `--timeout`，该任务现在默认放宽到 `900s`，避免当前多免费池活动现场被外层默认预算提前截断。
  - 2026-04-19 用户现场安全纠偏：当前部分付费单抽池也会显示裸 `抽1次 / 抽10次`，不能再把 `抽1次` 当成免费抽按钮语义。PC `Gacha_TouchFreeGacha` 现已改为只接受显式 `免费1次`；`debug_pyapi/gacha_homepage_20260419-020735` 已确认修正后会继续 `Gacha_Slip`，不再误点当前付费池。
  - 2026-04-19 latest follow-up：PC `Gacha_NoFindFreeAndInEnd` 已改用 `GachaListEndPC.png`；`debug_pyapi/gacha_homepage_20260419-025533` 已确认当前无免费池现场会稳定命中见底模板（最高分 `0.853903`），并继续收口到 `Global_ToHomePage_Enter`。
  - 2026-04-07 用户纠偏：左侧卡片右上角红感叹号不是免费池证据，只能算候选提示；当前正式口径重新回到 `FreeGacha` 与池内 `免费1次 / 抽1次` 真阳性语义。
  - 2026-04-07 继续修正后，`Gacha_FindEquRedDot` 已改成“候选卡池入口”而不是免费池证明：点击左侧候选卡后，仍需继续命中 `Gacha_GachaPage / Gacha_GachaPage2` 与池内 `免费1次 / 抽1次`，才会进入免费抽主链。
- `Equip_HomePage`
  - 已走地图/HUD 入口与技能页，不依赖 `QuickCart`。
  - 2026-04-01 补记：`Equip` 正链仍依赖 `Setup_Entry5` 的快捷技能配置；本轮已补最小 `Setup_PC.json` 入口层，把该前置从安卓 `pin` 语义切到 PC `Home + SPACE` / 技能页高亮语义。
  - 2026-04-02 follow-up：`Setup_SetSkill_3-1 ~ 3-5` 的卡名 OCR ROI 与 `*_Swip / ReLift` 页签锚点已继续 PC 化；`Setup_PC_SkillTap3` 当前也已能命中室内 HUD 的右侧 `5` 按钮（`debug_pyapi/setup_skillscan_now_20260402-231302`, score `0.452869`），但在 `F 马莫尼勒` 交互提示场景下所有点击策略都未能真正打开技能页，因此最新 blocker 已从共享 `3-1` OCR 错层前移到 `Setup_PC_SkillTap3` 的动作层。
  - 2026-04-02 late probe：额外做了 `debug_pyapi/current_setup_probe_20260402-232705_scaled_720.png` -> `debug_pyapi/after_seize_key5_20260402-232757_scaled_720.png` 的后台 `seize 5` 探针，现场仍未切入技能页，且随后客户端假死被手动结束；因此 `PressKey(5, seize)` 目前只能记为高风险失败探针，不纳入正式方案。
  - 2026-04-03 latest follow-up：当前 live 已证实右侧 `5` 会开 `移动魔法阵`，此前“`5`=技能页 opener”结论作废；普通 HUD 的 `4` 槽白锤子已可直达 `装备制作`。本轮继续把后半链推进到“`立刻前往装备` CTA 模板化 + 缺料详情页可安全回退 + 强化/分解选料页异常起点接入”之后，又补齐了 warning 后的筛选链正式桥接：`Equip_filter` 先落装备库存页，库存页右上圆形按钮再开真正筛选弹层，正式 pipeline 已新增 `Equip_FilterInventoryIcon_PC` 并改为模板化 `+9 / 17`。由于 `EquipFilter17ActivePC.png` 对 inactive 帧仍有高分，`Equip_filter<C17Ck` 暂保留现有校验。
  - 2026-04-03 second follow-up：`Equip_filter` targeted 链现已继续闭环到“`空结果页返回 -> 地图 HUD`”，并补了本地终态 `Equip_RefiningEmptyBack_MapHud_PC` 来避开 `Global_BackToQC1_Fin` 被左上招募提示遮住 mini-map 时的漏判；当前 residual blocker 已改回 formal `Equip_HomePage` 的 `Equip_ToEquipGui`，而不是 warning 后筛选链本身。
- `Event_HomePage`
  - 当前 PC 适配集中在活动页/战斗页，不依赖 `QuickCart`。
- `Redemption_HomePage`
  - 已迁移到 `Home -> 游戏卡珍藏集 -> Evil Castle`，并接受当前 live 的 `Home -> Evil Castle 地图直达` 变体。
- `Weekly_LastNight_HomePage`
  - 已迁移到 `Home -> 游戏卡珍藏集 -> LAST NIGHT`。
- `QuickHunt_Start`
  - 已走首页 `快速狩猎` 入口，不再依赖 `QuickCart`。

## 待办总览

| 优先级 | 状态 | 任务/模块 | 现状 | 改造目标 | 验收 |
| --- | --- | --- | --- | --- | --- |
| P0 | `DONE` | 共享基础：Home 弹层清理 + 主页进入珍藏集 | 现有可复用能力已沉淀到 `Global_PC.json` / `PVP_PC.json` / `Redemption_PC.json` / `Weekly_PC.json`；`Global_OnceHomeButton` 也已接入共享 Home promo 清理链 | 收敛出可复用的 Home cleanup + collection 入口 gate，减少后续重复实现 | `PVP/Weekly/Redemption` 等任务已可复用主页缩略图点击 + `游戏卡珍藏集` settle；`Global_OnceHomeButton` 也已 live 走到 `Global_ToHomePage_Enter` |
| P0 | `DONE` | `PVP_TaskStart` | 已通过 `debug_pyapi/pvp_taskstart_20260404-015813` 正式走通 `Home -> 游戏卡珍藏集 -> Mirror Wars -> 无免费鸡尾酒提示 -> 取消 -> Global_ToHomePage_Reset -> 返回首页`；`PVP_PC_Home404Popup` 已接入，但当前只记为待再现场景补正向验证的预防 guard | 改为 `Home -> 游戏卡珍藏集 -> 玩法/PVP 卡带 -> 进入竞技场` | 当前账号现场已能在“无需继续执行”时安全跳过并回主页；后续仅在再现首页 `404` 居中弹层或出现新的可执行 PVP 正样本时补充验证 |
| P1 | `DONE` | 共享恢复：`Global_BackToQC1` | 根节点已改为 `DirectHit` dispatcher；2026-04-02 又把 `Global_BackToQC1_Fin` 从“裸 `Home` / `Home + quest banner`”收紧到 `pin / Run / Home + mini-map`，主页任务追踪与餐馆内页不再误记成剧情地图 | 改为“主页/卡内异常 -> 珍藏集 -> 目标剧情卡恢复”统一语义 | live 证据：`debug_pyapi/global_backtoqc1_20260330-000814`、`debug_pyapi/global_backtoqc1_20260402-142822`、`debug_pyapi/global_backtoqc1_20260402-143205` |
| P1 | `DOING` | `Daily_HomePage` 餐馆/广场切卡 | 餐馆回流已稳定接入共享 `Global_BackToQC1`；2026-04-01 已修正 `Daily_Square` far-right 卡带的纵向 ROI 误裁，并补 `FantasiaSquare` PC 场景确认模板；2026-04-02 已打断 `Daily_Busin_DecorCoin_PickUp` 的 `cursor_send` 假成功空转，并把共享恢复层误收口收敛为 `pin / Run / Home + mini-map`；2026-04-04 后广场入口与回流继续稳定；2026-04-20 又补入当前首页右下 `Path of Adventure` live 缩略图模板 `HomeCardThumbPathAdventurePC.png`、最右侧 `Fantasia Square` 半露卡面模板 `FantasiaSquareCollectionCardRightEdgeLivePC.png`，并把 `Daily_FantasiaSquare` 改回 `向女神像许愿` OCR 落地语义。现已拿到 `Daily_Pray` 与 `Daily_DailyIco_2=创建队伍` 的 live 正样本，剩余 blocker 收敛为 `Daily_DailyIco_1` 未完成态样本 | 改为主页进入珍藏集后匹配目标卡带，再去餐馆/广场链路 | live 已证明 `DecorCoin` 只在真实白气泡出现时才会被消费，并已补到 `Daily_Pray / Daily_DailyIco_2` 正样本；后续只需补齐 `Daily_DailyIco_1` 与残留候选语义 |
| P1 | `DONE` | `StartGame_Start` 异常起点恢复 | 已补 `StartGame_CardCollection_PC` / `StartGame_AtPack_*_PC`，并新增“故事地图 HUD + Home -> Global_BackToQC1_Fin”异常起点接受链；2026-04-01 修正标题页 cold-start 误分流后，2026-04-03 又补证 `StartGame_Check_App_Alive` 可从登录失败提示恢复到 `StartGame_HomeReady_PC`；2026-04-06 又把 battle-lineup 异常起点接入 `Global_ToHomePage_BattleLineup_PC`、补 `StartGame_RewardPopupCloseX_PC`，并把 agent DPI awareness 前移到模块导入前；2026-04-19 又补入 `StartGame_HomeCoinInfoBlank_PC` 与黄金竞技场赛季地图 HUD 分支，当前 `金币` 说明弹层与 `第X赛季 / 未进入名次 / 胜利分` 地图起点都已回到共享恢复链 | 复用共享 collection 恢复与共享地图完成态，不新增重复地图节点 | `debug_pyapi/startgame_start_20260419-162601` 的 `maa.log` 已明确 `Tasker.Task.Succeeded`；`summary.wait_timeout=true` 仅按 wrapper stop/noise 记录，不再视作 formal blocker |
| P1 | `HOLD` | `Collect_StartGame_HomePage` / `Collect_StartGame_HomePage_OnlyOnce` | collection 入口层、剧情确认、教程战斗、战斗结算后的地图恢复已能推进到首块告示板页内，并打通 `前往卢戈镇 -> 移动 -> 卢戈镇地图`；但用户进一步确认告示牌任务是否可接受受“前置条件 / 已接未完成 / 已完成”影响，当前卢戈镇告示板现场无法仅凭“没开页”判断自动化语义，formal blocker 暂挂在 `Collect_PC_PostTutorialNoticeBoardStillPrompt_PC` | 先把当前告示牌接受态改为挂起专题，记录状态判定待办；主线优先级回切给其他任务 | 后续需先拿到稳定“应当可接”的告示牌正样本或可判定的任务状态，再恢复 collection 主线推进 |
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
- `Daily_Square_ToSquare_LabelPC`
- `Daily_Square_PC_CardShelfSwipe`
- `Daily_FantasiaSquare`
- `Daily_FantasiaSquare.on_error -> Global_BackToQC1`
- `Daily_Pray -> Global_BackToQC1`

验收：

- 餐馆链结束后可回到目标卡带/主页，不依赖旧 QuickCart
- 广场链可稳定进入 `Fantasia Square`
- 若当前账号现场没有可祈愿/可点击的日常图标，需显式回收，不在卡带货架或广场场景死循环
- 取得“未完成态”样本后，再补齐“完成祈愿”正链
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
- 2026-04-01 晚间补记：
  - `StartGame_TouchStart` / `StartGame_TouchStart_Quick_PC` 已移除 `[JumpBack]Daily_Busin_Quick_BackPVEPage_Str`，避免标题页点完后误入 `Daily` 私有恢复树
  - `[JumpBack]Global_OnceHomeButton` 已前移到 `[JumpBack]Global_BackToQC1_Fin` 前，并补入 `StartGame_Check_App_Alive.next`
  - 这样“已在游戏内但未回主页”的现场会先经共享 `Home` 回收链统一拉回主页，再交给正式入口收口
- 2026-04-19 latest follow-up：
  - `debug_pyapi/startgame_homecoininfoblank_pc_20260419-161803` 已证明新增 `StartGame_HomeCoinInfoBlank_PC` 后，`金币 / 闪光硬币` 说明弹层可在 `1280x720 client` 下直接命中 OCR `金币`，并沿用安全空白区 `[60,460]` 完成消层。
  - `debug_pyapi/startgame_start_20260419-162125` 又暴露：消层后当前 live 现场会直接落到黄金竞技场赛季地图 HUD，旧版 `StartGame_AtPack_GoldenColosseum_PC` 只认 `BATTLE / 阵型`，因此漏掉了 `第133赛季 / 未进入名次 / 胜利分1596` 顶部条。
  - 现已在 `StartGame_AtPack_GoldenColosseum_PC` 新增“赛季地图 HUD”OCR 分支；`debug_pyapi/startgame_atpack_goldencolosseum_pc_20260419-162537` 已正式命中并重新进入 `Global_BackToQC1_Fin`。
  - 随后的 `debug_pyapi/startgame_start_20260419-162601` `maa.log` 已明确 `Tasker.Task.Succeeded`，说明 `StartGame_Start` 现在可同时吸收这两类 720p live 变体；该轮 `summary.wait_timeout=true` 仅按 wrapper stop/noise 记录。

验收：

- `debug_pyapi/startgame_cardcollection_pc_20260330-030029`
- `debug_pyapi/startgame_start_20260330-030604`
- `debug_pyapi/startgame_start_20260401-214016`
- `debug_pyapi/pclogintouchtest_start_20260401-222457`

## 执行顺序

1. `Daily_HomePage`（已通过 `debug_pyapi/daily_homepage_20260406-162801` 在统一 `1280x720 client` 基线再次返回 `succeeded=true`；当前 formal blocker 仍是 `DecorCoin` 白气泡正样本与 `Daily_Pray / Daily_DailyIco_*` 未完成态）
2. `Collect` 子模块命名/文档清理
3. `Collect_TeleportRecall` / `Collect_Navigation` 回流替换
4. `Weekly_Start` 残留恢复（待用户解除暂挂后回归）
5. `Collect_StartGame_HomePage_OnlyOnce` / `Collect_StartGame_HomePage`（告示牌接受态专题挂起，等待可复现正样本后恢复）

- `Redemption_HomePage`
  - 已通过 `debug_pyapi/redemption_homepage_20260406-151600` 在统一 `1280x720 client` 下再次完成收口
  - `JustFree / QuickBattNoAP / MAX / On / Result` 这组正向 QuickBattle 样本按用户要求暂时 `SKIP`
- `Gacha_HomePage`
  - 已通过 `debug_pyapi/gacha_homepage_20260406-205226` 在统一 `1280x720 client` 下再次完成首页入口与负路径收口
  - `debug_pyapi/gacha_homepage_20260406-215038` 又已把免费抽正链推进到 `Gacha_GachaResultBack`
  - `debug_pyapi/gacha_homepage_20260406-220751` 又证明多池轮询已开始生效；`debug_pyapi/gacha_homepage_20260406-224111` 也已证明左侧红感叹号正向分支开始接管
  - 当前新增的 `Gacha_PC_HomePromoEsc / Gacha_PC_HomePromoDismiss`、`Gacha_FindFreeGacha / Gacha_PvAnimeIsOver / Gacha_TouchFreeGacha` PC override 与 `GachaListEndPC.png` 已共同证明：`Gacha_HomePage` 现在既能处理免费抽正链，也能在无免费池/见底状态下稳定退出抽卡回首页

## 进度记录

- 2026-03-29：结合生产环境 `config/instances/default.json` 与用户最新范围澄清，确认本轮 collection 迁移/回归的优先对象为：
  - `PVP_TaskStart`
  - `Collect_StartGame_HomePage_OnlyOnce`
  - `Collect_StartGame_HomePage`
  - `Daily_HomePage`
  - `StartGame_Start`（仅异常卡带起点恢复）
  - `Weekly_Start`（仅共享恢复残留；`LastNight` 长链继续按用户要求暂挂）
  - `Redemption_HomePage`（已首轮打通；2026-04-01 已补 `QuickBatt` 楼层页 gate，当前 blocker 收敛到正向快速战斗弹窗层缺 PC 样本）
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
- 2026-04-01：`PVP_AutoBattle` 后新增 `PVP_AutoBattle_SucCK_PC`
  - 直接用 `PVPFreeCocktailRowOnPC.png` / `PVPFreeCocktailRowOffPC.png` 确认自动战斗弹窗是否真正打开
  - 目的：减少继续依赖安卓 `PVP_AutoBattle_SucCK` OCR 的风险；即使标题文字偏软，只要“免费鸡尾酒”行出现就能继续走 PC 正链
- 2026-04-02：`PVP_TaskStart` 当前重复执行现场收敛为“业务态跳过”而不是继续重试
  - `debug_pyapi/pvp_pc_tocollectionhub_20260402-000331/maa.log`
    - 已再次证明 `PVP_PC_ToCollectionHub` 稳定命中主页 `Mirror Wars / 返回战场` 缩略图，score `0.904423`
  - `debug_pyapi/pvp_battleleave_20260402-000121`
    - 已再次证明 `PVP_BattleLeave -> PVP_BackPVEPage -> PVP_BackHomePage2` 可把 PVP 结算页收回主页
  - `debug_pyapi/pvp_autobattle_20260402-001419/on_error/PVP_JustUseFreeClick_PC_2026.04.02-00.15.02.233.png`
    - 已明确显示 `当前未拥有任何免费鲜血鸡尾酒。`
    - 用户同时确认：当前这类“点击无响应 / 弹提示”是同轮重复执行导致，应按“已执行完成 / 跳过”处理
  - 因此 `PVP_PC.json` 已新增：
    - `PVP_NoFreeCocktail_PC`
    - `PVP_JustUseFreeCancel_PC`
    - 把这类现场直接接回 `PVP_BackPVEPage`
  - 当前结论：
    - `PVP_JustUseFreeClick_PC` 继续保留“严格失败而非假成功”的安全语义
    - 但当前 PVP formal blocker 不再是这组 toggle 节点本身；它们已在“无免费鸡尾酒 / 重复执行”现场按跳过处理
- 2026-04-03：`PVP_TaskStart` 的新根因已从“`Mirror Wars` 模板失效”收敛为“珍藏集滚动残留”
  - `debug_pyapi/pvp_taskstart_20260403-203758`
    - `PVP_PC_MirrorWars` 实际只拿到 `0.261154 / 0.360078`
    - 同页直接 OCR 读到 `活动游戏卡4/6活动限定提供或复刻后常规提供的游戏卡`，说明现场停在活动卡带区而不是玩法行
  - 本轮已在 `assets/resource/PC/pipeline/PVP_PC.json` / `install/resource/PC/pipeline/PVP_PC.json` 新增 `PVP_PC_CollectionMenuResetTop`
    - `PVP_PC_CollectionMenu.next` 改为先走归顶节点，再进 `PVP_PC_MirrorWars`
    - 归顶动作通过右侧滚动条 `SmartSwipe` 把 `游戏卡珍藏集` 拉回顶部；`on_error` 仍保留继续尝试 `PVP_PC_MirrorWars`
  - `debug_pyapi/pvp_taskstart_20260403-205012`
    - 已实际命中 `PVP_PC_CollectionMenuResetTop -> PVP_PC_MirrorWars`
    - `PVP_PC_MirrorWars` 分数恢复到 `0.969862`
    - 整体再次收口到 `Global_Hub_End`
  - 当前结论：
    - `PVP` 当前 collection 入口层 blocker 已解除
    - 最新 full run 未触发“重启提示 -> 登录恢复”分支，因此该分支继续保留为 targeted 已验证、待机会性整链回归
- 2026-04-04：`PVP_TaskStart` 已完成“无免费鸡尾酒”业务回流修正并正式收口
  - `debug_pyapi/pvp_taskstart_20260404-014142/summary.json`
    - 已证明 `PVP_NoFreeCocktail_PC -> PVP_JustUseFreeCancel_PC` 这条分支可以稳定命中
    - 暴露的问题不是识别不到，而是取消后旧链仍误走 `PVP_BackPVEPage`
  - `debug_pyapi/global_tohomepage_reset_20260404-014650/summary.json`
    - 已单独证明 `Global_ToHomePage_Reset` 能从战前布阵页左上返回，并收口到 `Global_ToHomePage_Enter`
  - 本轮已在 `assets/resource/PC/pipeline/PVP_PC.json` / `install/resource/PC/pipeline/PVP_PC.json` 继续做最小修正：
    - `PVP_JustUseFreeCancel_PC.next` 改为优先走 `Global_ToHomePage_Reset`
    - `PVP_PC_CollectionMenuResetTop.custom_action_param.threshold` 从 `1.0` 放宽到 `0.0`
    - `PVP_PC_MirrorWars_LeftSlot` 新增 live 正样本 `PVPCollectionMirrorWarsCardLiveAltPC.png`，阈值下调到 `0.58`
    - `PVP_PC_HomePopupBlank_PC.threshold` 收紧到 `0.68`
    - 新增 `PVP_PC_Home404Popup` 作为首页 `404` 居中弹层 guard
  - `debug_pyapi/pvp_taskstart_20260404-014721/on_error/PVP_PC_HomePopupBlank_PC_2026.04.04-01.47.47.942.png`
    - 已留下首页 `404` 居中弹层点穿到底层页面的现场证据
  - `debug_pyapi/pvp_pc_home404popup_20260404-015643/summary.json`
    - 当次没有正向命中；预检截图 `debug_pyapi/live_capture_pre_404_test/pre_404_test_20260404-015643_scaled_720.png` 已确认当时主页没有 `404` 弹层，因此 guard 只记为待后续复现场景补验证
  - `debug_pyapi/pvp_taskstart_20260404-015813/summary.json`
    - 已正式走通 `PVP_PC_HomePopupBlank_PC -> PVP_PC_ToCollectionHub -> PVP_PC_CollectionMenu -> PVP_PC_CollectionMenuResetTop -> PVP_PC_MirrorWars_LeftSlot -> PVP_NoFreeCocktail_PC -> PVP_JustUseFreeCancel_PC -> Global_ToHomePage_Reset -> Global_ToHomePage_Enter`
  - 当前结论：
    - `PVP_TaskStart` 当前已不再是 collection 迁移的 formal blocker
    - `PVP_PC_Home404Popup` 当前只算预防性 guard，不单独占用后续优先级
- 2026-03-30：`Global_BackToQC1` 根节点已完成 PC collection 化：
  - 失败旧 run `debug_pyapi/global_backtoqc1_20260330-000454` 证明仅删除识别字段不够，PC override 仍会继承安卓基线 `TemplateMatch`
  - 现已改为显式 `recognition: DirectHit` + `action: DoNothing` dispatcher
  - live 证据 `debug_pyapi/global_backtoqc1_20260330-000814`
    - `Global_BackToQC1 => DirectHit`
    - `Global_BackToPve2#_CardMenu -> Global_BackToPve2#_TouchPVEBook -> Global_BackToPve2#_FinBackMapPage`
    - `Tasker.Task.Succeeded`
- 2026-04-02：`Global_BackToQC1_Fin` 的 PC 地图完成态已进一步收紧：
  - `debug_pyapi/daily_busin_decorcoin_hub_20260402-135752` 暴露餐馆内页会被旧版“裸 `Home`”语义误记成地图完成
  - 实验性 `Glupy` 专用前置拦截在 `debug_pyapi/daily_busin_decorcoin_hub_20260402-140704` 仅拿到 `score≈0.4137`，而且 `debug_pyapi/daily_busin_decorcoin_hub_20260402-142033` 进一步证明旧版 `Home + quest banner` 也会把主页任务追踪误判为地图
  - 因此最终没有保留 `Global_BackToQC1_GlupyInnerHome_PC`，而是直接把 `Global_BackToQC1_Fin` 收紧为只接受：
    - `pin`
    - `Run`
    - `Home + mini-map`
  - 同时明确拒绝：
    - 裸 `Home`
    - `Home + quest banner`
  - live 证据：
    - `debug_pyapi/global_backtoqc1_20260402-142822`：已从主页成功走通 `主页 -> 珍藏集 -> 目标剧情卡 -> 地图`
    - `debug_pyapi/global_backtoqc1_20260402-143205`：已证明真实地图可由新的 `Home + mini-map` 复合语义直接收口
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
- 2026-04-01：`Daily_HomePage` 广场链再次 live 复核，修正 far-right regression：
  - `debug_pyapi/daily_homepage_20260401-031839` 证明此前 miss 的根因不是仅右边缘裁切，而是 `Daily_Square_ToSquare / Daily_Square_ToSquare_LabelPC / Daily_Square_ToSquare_OCRFallback / Daily_Square_PC_CardShelfSwipe.detect_roi` 的纵向 ROI 偏低，真实卡面与 `广场` 标签都落在旧 ROI 之外
  - 已把上述 ROI/detect_roi 上移并放宽到全宽；并新增 `Daily_FantasiaSquare` PC 场景模板 `DailyFantasiaSquarePortalPurplePC.png` / `DailyFantasiaSquarePortalRedPC.png`
  - `debug_pyapi/daily_homepage_20260401-034409` 已实际命中 `Daily_Square_ToSquare_LabelPC -> Daily_FantasiaSquare -> Global_BackToQC1_Fin -> Global_Hub_End`
  - 当前账号现场未出现 `Daily_Pray / Daily_DailyIco_*` 未完成态 UI，因此当前 formal 结论更新为“入口/回流已恢复闭环，祈愿未完成态仍缺 live 正样本”
- 2026-04-02：`Daily_Busin_DecorCoin_PickUp` 已去掉 `cursor_send` 假成功循环：
  - `debug_pyapi/daily_homepage_20260402-010839` 的首个命中 `box=[354,394,36,36]` 确实出现了 `Diff 51.00 > 12.0`，但结合用户现场反馈，目前只能确认发生过场景变化，不能记成 `DecorCoin` 已增加
  - 后续残留候选统一收敛到 `box=[386,328,36,36]`；`cursor_send` / `real` 连续失败时会正确转入 `Daily_Busin_DecorCoin_Move_1/2`，不再在同一候选上无限假成功
  - 对照安卓 `Daily_Busin_DecorCoin_PickUp` 后确认：安卓只识别 `UI_BusinCoin.png` 白气泡，并交给 `IsFull / Move_1 / Move_2` 回路判断；不会根据一次 diff 推断 `coin + 1`
  - 因此 PC `Daily_PC.json` 已移除临时加入的 `BubbleOrder*` 前置模板，回退为白气泡 `BubbleMasked*` 识别，继续等待真实正样本
- 2026-04-02：白气泡语义 live follow-up
  - `debug_pyapi/daily_busin_decorcoin_pickup_20260402-135705` 已证明当前餐馆 live 现场的多枚订单泡泡不会再被 `BubbleMasked*` 命中
  - `debug_pyapi/daily_busin_decorcoin_hub_20260402-135752` 暴露的餐馆内页 `Home` 假完成，已通过收紧共享 `Global_BackToQC1_Fin` 语义解决，不再单独维护 `Glupy` 专用前置拦截
  - `debug_pyapi/global_backtoqc1_20260402-142822` 与 `debug_pyapi/global_backtoqc1_20260402-143205` 已分别证明“主页任务追踪不再误收口”与“真实地图仍能正常通过”
  - 当前 blocker 更新为“真实白气泡正样本 + 残留候选语义/热区待判定”，而不再是共享恢复层或 `cursor_send` 假成功机制本身
- 2026-04-02：`Global_ToHomePage_HomePopupBlank_PC` 夜间补修
  - `debug_pyapi/daily_homepage_20260402-200134/on_error/Global_ToHomePage_HomePopupBlank_PC_2026.04.02-20.05.25.369.png` 已暴露卢戈镇地图 HUD 假阳性，live 分数 `0.65389`
  - 因此已在 `assets/resource/PC/pipeline/Global_PC.json` / `install/resource/PC/pipeline/Global_PC.json` 将 `Global_ToHomePage_HomePopupBlank_PC.threshold` 从 `0.6` 收紧到 `0.68`
  - `debug_pyapi/global_tohomepage_20260402-201425` 已从主页 404 居中弹层证明正向仍能命中，live 分数 `0.737966 / 0.753370`
  - `debug_pyapi/daily_homepage_20260402-201517` 已重新正式收口到 `Global_Hub_End`
  - 当前 `Daily_HomePage` 的 formal blocker 继续维持为 `DecorCoin` 真实白气泡正样本与 `Daily_Pray / Daily_DailyIco_*` 未完成态，不再包含 `HomePopupBlank` 共享假阳性
- 2026-04-04：`Daily_HomePage` 当前 `1601x901` 基线再次拿到 `safe` 正式成功证据
  - `debug_pyapi/daily_homepage_20260404-004757` 已再次完整走过 `工会 -> 拜访小屋 -> 餐馆 -> DecorCoin 无白气泡回收 -> 广场入口`，最终收口到 `Global_Hub_End`
  - `Daily_Busin_DecorCoin_Hub` 本轮没有命中白气泡，超时后按 `Daily_Busin_Quick_BackPVEPage_Str -> Global_BackToQC1` 正确回收；中间 `Global_OnceHomeButton` 首次失败后第二次成功，说明共享回流链仍稳定
  - `Daily_Square_PC_CardShelfSwipe` 第二次 `SmartSwipe` 画面无变化并保存了 on-error 截图，但父层随即回收到 `Global_Hub_End`；这继续只是 far-right 货架尾部观察项，不是 formal blocker
  - `debug_pyapi/daily_homepage_20260404-031953` 再次从首页走过 `工会 / 拜访小屋 / 餐馆 / DecorCoin 无白气泡回收 / Global_BackToQC1`；该次是被外层 `--timeout 150` 截在末段 `Daily_Square_Hub`，不应把它记成新的 blocker
  - 因此 `Daily_HomePage` 当前 formal blocker 继续维持为 `DecorCoin` 白气泡正样本、残留候选语义与 `Daily_Pray / Daily_DailyIco_*` 未完成态样本
- 2026-04-01：`Redemption_HomePage` 根入口假阳性已去除：
  - `Redemption_HomePage.next` 已移除 `Redemption_Mapck / Redemption_Evil_Settlement`
  - `debug_pyapi/redemption_homepage_20260401-025354` / `debug_pyapi/redemption_homepage_20260401-025847` 已证明会先经 `Global_ToHomePage` 再进入 `Home -> 游戏卡珍藏集 -> Evil Castle`，`QuickBattUnable` 负路径再次 live 闭环
- 2026-04-02：`Redemption_HomePage` 当前 live blocker 又前移回赎罪之塔入口触发阶段：
  - `debug_pyapi/redemption_homepage_20260402-144501` 已证明当前从启动页仍可重新走到 `Redemption_Mapck -> Redemption_Evil_Move`
  - 但随后会停在 `Redemption_Evil_Redemption_Approach_PC / Redemption_Evil_Redemption_Reposition_PC` 循环，并最终超时
  - `debug_pyapi/redemption_evil_redemption_start_20260402-145844` 复现同样问题，说明这次不是 collection 入口回退，而是塔入口锚点重新漂移
  - 因此本轮已在 `Redemption_PC.json` 追加：
    - `Redemption_Evil_Redemption_Approach_PlatformDim_PC`
    - `Redemption_Evil_Redemption_Reposition_PlatformActive_PC`
    作为基于平台模板的 fallback，并插回 `Redemption_Evil_Redemption_Start / Approach_PC / Reposition_PC` 的 next 链；当前仍待从干净 `Home` 基线重新 live 验证，不把它记成已闭环
  - 当前口径已更新为：`JustFree / QuickBattNoAP / MAX / On / Result` 正向快速战斗弹窗层样本按用户要求暂时 `SKIP`
- 2026-04-02 夜间追加 live 复测：`Redemption` 已重新从入口/平台回退阶段恢复到正式闭环
  - `docs/pc/screenshots/redemption_back_target82_20260402-193227_scaled_720.png` 已确认 `街机游戏` 子页左上返回需要走 `82,33` 的 foreground `real` 点击
  - `docs/pc/screenshots/redemption_to_collection_real_probe_20260402-193304_scaled_720.png` 已确认当前 Home 右下热点会直接落到 `Redemption_Mapck`，因此 formal chain 不能再只接受 collection 页面
  - 本轮已把 `Redemption_PC_ArcadeSubpage`、`Redemption_HomePage.next`、`Redemption_PC_ToCollectionHub.verify_hit_any/next` 一并更新为接受上述 live 变体
  - `debug_pyapi/redemption_homepage_20260402-193953/summary.json` 已再次证明 `Redemption_Mapck -> Redemption_Evil_Redemption_Start -> Redemption_Evil_Redemption_SelLv-1 -> Redemption_Evil_Redemption_QuickBattUnable -> Global_ToHomePage_Enter` 正式闭环
  - `debug_pyapi/redemption_homepage_20260402-195255/summary.json` 已从当前 Home 的 `Evil Castle / 返回战场` 缩略图现场再次复测，结果仍然是同一条 `QuickBattUnable -> Global_ToHomePage_Enter` 负路径
  - 因此当前 blocker 当时已重新收敛到正向快速战斗弹窗层样本，而不再是 collection 入口或赎罪之塔平台靠近阶段；该组样本现已按用户要求暂时 `SKIP`
- 2026-04-03：`Redemption_HomePage` 当前 live 首页又暴露出 `Mirror Wars / 返回战场` 缩略图变体
  - `debug_pyapi/redemption_homepage_20260403-230707` / `debug_pyapi/redemption_homepage_20260403-231342`
    - 当前 `1601x901` Home 右下 ROI 里，`Redemption_PC_ToCollectionHub` 会出现 `box=[1080,585,150,94]` 与 `box=[1090,598,150,94]` 两个候选
    - 本轮已在 `assets/resource/PC/pipeline/Redemption_PC.json` / `install/resource/PC/pipeline/Redemption_PC.json` 为 `Redemption_PC_ToCollectionHub.template` 补入 `HomeCardThumbMirrorWarsReturnLivePC.png`
    - 但 `safe` profile 仍会在 `Redemption_PC_ToCollectionHub` 耗尽点击策略而提前失败，说明当前 live 首页 `返回战场` 缩略图仍有背景点击残余风险
  - `debug_pyapi/redemption_homepage_20260403-231501`
    - 切到 `debug` profile 后，链路再次走通 `Redemption_PC_ToCollectionHub -> Redemption_PC_CollectionMenu -> Redemption_Mapck -> Redemption_Evil_Redemption_Start -> Redemption_Evil_Redemption_SelLv-1 -> Redemption_Evil_Redemption_QuickBattUnable -> Global_ToHomePage_Enter`
  - 当前判断：
    - 本轮补的 live 模板是有效修正，不再把当前首页 `Mirror Wars / 返回战场` 变体完全漏掉
    - 当时判断：`safe` 入口残余风险重新前移到了 `Redemption_PC_ToCollectionHub` 动作层；该入口残余已于 2026-04-04 通过首页锚点门禁 + `ToPackByTitle` safe 策略补齐后重新消除，当前只剩正向快速战斗弹窗层样本缺口；该组样本现已按用户要求暂时 `SKIP`
- 2026-04-04：`Redemption_HomePage` 的 `safe` 入口与珍藏集内点击已重新收口
  - `debug_pyapi/redemption_homepage_20260404-001008`
    - on-error 截图已确认此前 `safe` 卡在 `Redemption_PC_ToCollectionHub` 的现场并非标准首页，而是标题/小屋随机交互页；旧问题不只是缩略图点不中，而是首页专属节点被跨页面假阳性提前消费
  - `debug_pyapi/redemption_homepage_20260404-002134`
    - 首页门禁修正后，`safe` 已重新进入 `Redemption_PC_CollectionMenu`
    - 后继 blocker 前移到 `Redemption_PC_ToPackByTitle`：识别框正确，但 `safe` 缺少 debug 已验证过的 `cursor_post / cursor_send`
  - `debug_pyapi/redemption_homepage_20260404-003955`
    - 已从当前 `1601x901` 标准首页再次完成整条 `safe` 正式链：
      `Redemption_PC_HomePopupCleanup -> Redemption_PC_ToCollectionHub -> Redemption_PC_CollectionMenu -> Redemption_PC_ToPackByTitle -> Redemption_Mapck -> Redemption_Evil_Redemption_QuickBattUnable -> Redemption_Evil_Redemption_PageBackHub -> Global_ToHomePage_Enter`
  - `debug_pyapi/redemption_homepage_20260404-021350`
    - `Redemption_PC_ToPackByTitle` on-error 截图已确认识别本身正常，但旧 `target_offset=[0,-45]` 会把点击点抬到卡面上缘无效区；随后通过 `docs/pc/screenshots/redemption_after_center_probe_20260404-023003_scaled_720.png` 现场 probe 证明，改回 `[0,0]` 后即可重新进入 `Global_WaitingForLoading / Redemption_Mapck`
  - `debug_pyapi/redemption_homepage_20260404-024109`
    - 入口修复后，`safe` 又在 `Redemption_Evil_Redemption_Reposition_PlatformActive_PC` 失败；同图手工 real probe 证明 `640,620` 点击本身仍然有效，真正问题是该节点仍沿用顶部平台 ROI 做 visual diff，导致动作成功后仍被 SmartClick 误判成“无变化”
  - `debug_pyapi/redemption_homepage_20260404-024919`
    - 将 `Redemption_Evil_Redemption_Reposition_PlatformActive_PC.custom_action_param.detect_roi` 扩大到与 `Redemption_Evil_Redemption_Reposition_PC` 相同的地图主体 ROI `[220,80,840,560]` 后，`safe` 已再次回到 `Redemption_Evil_Redemption_Approach_PlatformDim_PC -> Redemption_Evil_Redemption_In -> Redemption_Evil_Redemption_QuickBattUnable -> Redemption_Evil_Redemption_PageBackHub -> Global_ToHomePage_Reset` 正式闭环
    - 因此 `Redemption_PC_ToPackByTitle` 与 `Redemption_Evil_Redemption_Reposition_PlatformActive_PC` 这两个 2026-04-04 当晚新暴露的动作层问题都已收敛并回归通过
  - `debug_pyapi/redemption_homepage_20260404-031237`
    - 再次从当前首页推进到 `Redemption_Evil_Redemption_ListLast -> Redemption_Evil_Redemption_SelLv-1`
    - 该次停止是被外层 `--timeout 130` 截在楼层列表阶段，不属于新的 pipeline blocker
  - `debug_pyapi/redemption_evil_redemption_quickbatt_20260404-031644`
    - 直接 targeted `Redemption_Evil_Redemption_QuickBatt` 未命中，说明当前现场并不在正向快速战斗页
  - `debug_pyapi/redemption_evil_redemption_sellv-1_20260404-031719`
    - 从同一楼层列表现场再次走到 `Redemption_Evil_Redemption_QuickBattUnable -> Global_ToHomePage_Enter`
    - 说明当前账号仍只有负路径样本；`JustFree / QuickBattNoAP / MAX / On / Result` 这组样本现已按用户要求暂时 `SKIP`
  - 结论：
    - `Redemption_HomePage` 当前 formal blocker 不再维持为正向快速战斗弹窗层样本缺口；该组样本按用户要求暂时 `SKIP`
    - 不再把 `Redemption_PC_ToCollectionHub` 的 `safe` 点击残余风险记作正式 blocker
- 2026-04-01：`StartGame_Start` 的 cold-start collection / Home recovery 已补齐：
  - `StartGame_TouchStart` / `StartGame_TouchStart_Quick_PC` 已移除 `[JumpBack]Daily_Busin_Quick_BackPVEPage_Str`
  - `[JumpBack]Global_OnceHomeButton` 已前移到 `[JumpBack]Global_BackToQC1_Fin` 前，并补入 `StartGame_Check_App_Alive.next`
  - `debug_pyapi/global_oncehomebutton_20260401-213824` 已证明共享 `Home` 回收链能稳定拉回主页
  - `debug_pyapi/startgame_start_20260401-214016` 与 `debug_pyapi/pclogintouchtest_start_20260401-222457` 已证明正式入口与标题页测试入口都能从 live 现场收口到 `StartGame_HomeReady_PC`
- 2026-04-03：`StartGame` 登录恢复链补充验证：
  - `debug_pyapi/startgame_loginportal_pc_20260403-203315`
    - 单独 targeted `StartGame_LoginPortal_PC` 命中 `0.758509` 且点击有效，但这种单节点入口不会自己承接后继状态，因此不能把它记成整链闭环；问题不在阈值
  - `debug_pyapi/startgame_check_app_alive_20260403-203423`
    - 已证明 `StartGame_Check_App_Alive` 可从登录失败提示/加载现场恢复到 `StartGame_HomeReady_PC`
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
- 2026-03-31：`Collect_StartGame_HomePage` 的 `Story_09` 教程战斗后回流已推进到告示板前：
  - `debug_pyapi/collect_pc_story09tutorialbattleresult_pc_20260331-032241`
    - 已反复命中 `Collect_PC_Story09TutorialBattleResult_PC -> Collect_PC_PostTutorialMapResume_PC -> Collect_PC_MainQuestBannerAutoMove_PC -> Collect_PC_MainQuestAutoMoving_PC -> Collect_OperationsMain_Sandplay`
    - 旧的 `PostTutorialMapResume -> Collect_Tab3` blocker 已解除
  - 本轮新增：
    - `Collect_PC_PostTutorialNoticeBoardInteract_PC`
    - `Collect_PC_PostTutorialNoticeBoardStillPrompt_PC`
    - `Collect_PC_PostTutorialNoticeBoardPage_PC`
  - `debug_pyapi/collect_pc_posttutorialnoticeboardinteract_pc_20260331-035404`
    - 已证明当前 live 现场会命中 `Collect_PC_PostTutorialNoticeBoardStillPrompt_PC`
  - `debug_pyapi/collect_operationsmain_sandplay_20260331-035427`
    - 已证明 shared `Collect_OperationsMain_Sandplay` 入口也会稳定前移到同一 blocker
  - 当前剩余 blocker 已从“教程战斗部署/战斗页”继续前移到：
    - `Collect_PC_PostTutorialNoticeBoardStillPrompt_PC`
    - `Collect_PC_PostTutorialNoticeBoardPage_PC`（待交互稳定打开后继续页内推进）
- 2026-04-01：首块告示板页内链已接通，但 formal blocker 在卢戈镇告示板继续后移：
  - 本轮新增：
    - `Collect_PC_PostTutorialNoticeBoardTravelButton_PC`
    - `Collect_PC_PostTutorialNoticeBoardMoveConfirm_PC`
  - agent 侧补齐：
    - `pc_controller_helper.py` 新增 `seize`
    - `smart_scroller.py` 新增 `SmartClick(strategy="seize")`
  - `debug_pyapi/collect_pc_posttutorialnoticeboardpage_pc_20260401-003531`
    - 已证明首块告示板页在弹出任务详情后，`Collect_PC_PostTutorialNoticeBoardPage_PC` 仍能稳定命中
  - `debug_pyapi/captures/noticeboard_gotolugo_seizeprobe_20260401_20260401-004008_scaled_720.png`
    - 已证明首块告示板页内 `前往卢戈镇` 需要 intrusive `seize`
  - `debug_pyapi/captures/noticeboard_moveconfirm_seizeprobe_20260401_20260401-004139_scaled_720.png`
    - 已证明二次确认 `移动` 同样需要 intrusive `seize`
  - `debug_pyapi/captures/noticeboard_moveconfirm_afterload_20260401_20260401-004209_scaled_720.png`
    - 已证明确认后会重新落到 shared sandbox 地图链（卢戈镇地图 HUD）
  - `debug_pyapi/collect_operationsmain_sandplay_20260401-004941`
    - 已证明链路在卢戈镇地图继续自动寻路后，又会命中新的 `F 探索告示板`
    - 当前 formal blocker 仍是 `Collect_PC_PostTutorialNoticeBoardStillPrompt_PC`，但已经不是首块告示板，而是卢戈镇拥挤 NPC 场景下的后续告示板
  - `debug_pyapi/captures/lugotown_noticeboard_manual_seizef_20260401_20260401-005054_scaled_720.png`
    - 已证明该现场下单发 `seize F` 也不会消费提示，说明问题不在 runner profile
- 2026-04-01：按用户要求，当前“告示牌接受任务”专题改为挂起：
  - 用户补充的有效结论：
    - 告示牌里不是所有任务都应该能接
    - 可能存在前置条件未满足，导致当前任务不可接受
    - 可能已经接过且仍未完成，因此当前不可重复接受
    - 可能已经完成过该任务，因此当前不再可接受
  - 因此当前卢戈镇 `F 探索告示板` 现场，不能再简单等价为“输入没生效”或“识别失败”；它也可能是业务状态导致的预期不可接受
  - 当前挂起前已确认可复用的成果：
    - 首块告示板页内 `前往卢戈镇 -> 移动` 两层按钮链已打通
    - shared sandbox 地图恢复未断
  - 挂起后的待办：
    - 先确认哪一类告示牌任务在当前账号/当前剧情进度下“理论上应该可接”
    - 为三种状态分别补最小样本：`前置未满足`、`已接未完成`、`已完成不可接`
    - 判断卢戈镇这块告示板是否实际上需要先完成右侧其他 NPC 主线，或先清空已接任务，再回到告示牌
    - 只有拿到稳定正样本后，才恢复 `Collect_StartGame_HomePage*` 的主线优先级
