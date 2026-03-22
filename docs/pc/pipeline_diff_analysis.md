# PC 端 Pipeline 差异分析

> 由 Claude Code 于 2026-03-21 自动分析生成
> 目标：识别所有需要 PC 覆盖的节点，为 P2-P5 阶段提供明确的适配清单

## 一、ADB 专属动作（必须覆盖）

以下节点使用了安卓专属动作，PC 端无法直接使用：

### 已覆盖 ✅

| 节点 | 文件 | 原始动作 | PC 覆盖 | 覆盖文件 |
|---|---|---|---|---|
| `StartGame_Start` | StartGame.json | 调用 Shell(pidof) + StartApp | DoNothing | StartGame_PC.json |
| `StartGame_RunApp` | StartGame.json | StartApp | (跳过，由 Start 的 next 绕过) | StartGame_PC.json |
| `StartGame_TouchStart` | StartGame.json | OCR+Click (roi 不同) | 调整 roi + expected | StartGame_PC.json |
| `StartGame_UpdateCloseGame` | StartGame.json | StopApp | StopTask | StartGame_PC.json |
| `StartGame_UpdateStartEngShop` | StartGame.json | StartApp(Play Store) | enabled:false | StartGame_PC.json |
| `StartGame_UpdateEngShop` | StartGame.json | OCR+Click(Play Store) | enabled:false | StartGame_PC.json |
| `StartGame_UpdateEngShopnothink` | StartGame.json | OCR+Click(Play Store) | enabled:false | StartGame_PC.json |
| `StartGame_UpdateShopEnd` | StartGame.json | StopApp+OCR | enabled:false | StartGame_PC.json |

### 需要覆盖 🟡

| 节点 | 文件 | 原始动作 | 建议 PC 覆盖 | 覆盖文件 |
|---|---|---|---|---|
| `Close_HomePage` | Close.json | StopApp | StopTask | Close_PC.json ✅ 已创建 |
| `StartGame_Check_App_Alive` | StartGame.json | Shell(pidof) | 需要覆盖为 DoNothing 或跳过 | StartGame_PC.json |

## 二、通用主页面检测模式

多个任务模块使用相同的主页面检测逻辑：

```
OCR roi:[98,656,66,32] expected:["抽抽乐"]
+ ColorMatch roi:[104,664,51,17] lower:[0,0,218] upper:[149,5,255]
```

**使用此模式的节点：**
- `Global_ToHomePage` (Global.json)
- `Global_ToHomePage_Enter` (Global.json)
- `Activities_HomePageHub` (Activities.json)
- `Pass_InToPass` (Pass.json)
- `Mail_GoinMail` (Mail.json)
- `Daily_Union_Hub_Post` (Daily.json)

**PC 差异风险评估：**
- OCR "抽抽乐"：这是游戏内文字，PC 和安卓应该一致（同语言设置下）
- ColorMatch：颜色匹配在 720p 缩放后应该一致
- 坐标 `[98,656,66,32]`：底部 UI 栏位置，720p 缩放后理论一致

**结论：** 此检测模式**大概率可以直接复用**，但需要实机截图验证

## 三、TemplateMatch 高频公共模板

以下模板在多个文件中复用，是 PC 适配的重点验证对象：

| 模板 | 用途 | 使用位置 | PC 风险 |
|---|---|---|---|
| `MainHomeIceGE.png` | 主页右上角图标 | Global, PCLoginTouchTest | 中 — PC可能有快捷键叠加 |
| `MainHomeRIceGE.png` | 主页右上角图标(备选) | Global, PCLoginTouchTest | 中 |
| `BackButGe.png` | 返回按钮 | Global, 多个模块 | 低 — 通常一致 |
| `BackButGe2.png` | 返回按钮(备选) | Global | 低 |
| `pin.png` | 箱庭/地图钉图标 | Global | 低 |
| `Run.png` | 箱庭奔跑图标 | Global | 低 |
| `MailAtMainRedGe.png` | 邮件红点 | Mail, Activities | 中 |
| `MissionsGE.png` | 任务图标 | QuestList | 中 |
| `ActiveGe.png` | 活跃图标 | QuestList | 中 |
| `QuickCartGeadai.png` | 快速卡带图标 | Global | 中 |
| `MainBotmUnionGE.png` | 底部工会图标 | Daily | 高 — 底部栏可能有PC差异 |
| `MainBotmUnionAcGE.png` | 底部工会图标(活跃) | Daily | 高 |
| `UI_loading_Tr.png` | 加载转圈 | Global | 低 |

## 三点五、P2 首轮实机首页/游戏内验证（2026-03-21）

基于以下截图进行比对：

- 主页弹窗清理后首页：
  - `docs/pc/screenshots/p2_home_template_probe_clear2_20260321-234317_raw.png`
- 地图/箱庭页 Home 图标验证：
  - `docs/pc/screenshots/p1_post_login_map_before_home_20260321-225045_raw.png`

> 说明：`p1_user_confirmed_ingame*` 系列已被用户判定为错误证据，本节后续不再引用。

### 已确认的结论

1. **P2 已发现两类不同问题**
   - **仅模板差异**：ROI 仍覆盖到目标，但 PC 图标样式与安卓模板不一致
   - **ROI 差异**：PC 首页布局相对安卓发生位移，导致当前 ROI 直接截错位置

### 当前首页公共节点实测结果

| 节点/模板 | 当前现象 | 结论 | 后续建议 |
|---|---|---|---|
| `BackButGe.png` / `BackButGe2.png` | ROI `[1,1,231,124]` 能覆盖左上返回按钮，但模板样式不一致 | **模板差异为主** | 优先补 PC 专用返回按钮模板 |
| `MailAtMainRedGe.png` | 原 ROI `[1003,14,64,58]` 在 PC 首页会把左侧铃铛一并截入 | **模板差异 + 轻度 ROI 偏移** | 补 PC 邮件模板，并将 PC ROI 收紧到邮件按钮本体 |
| `MissionsGE.png` / `ActiveGe.png` | 现有 ROI `[522,610,57,84]` 在 PC 首页实际落到“成就”位置 | **ROI 差异明显** | 需要先做 PC ROI 覆盖，再决定是否补模板 |
| `MainBotmUnionGE.png` / `MainBotmUnionAcGE.png` | 现有 ROI `[256,84,100,111]` 在 PC 首页只能截到工会图标边缘/背景 | **ROI 差异明显** | 需要先做 PC ROI 覆盖，再决定是否补模板 |
| `MainHomeIceGE.png` / `MainHomeRIceGE.png` | 首页本身不出现右上 Home 图标；需在地图/箱庭页单独验证 | **需分场景验证** | 继续沿用 `p1_post_login_map_before_home_*` 这类地图/箱庭截图单独做模板验证 |
| `Run.png` / `pin.png` | 当前首页右侧区域并非地图奔跑/钉图标语义场景 | **当前样本不适用** | 等后续地图采集/P4-P5 再验证 |

### 可直接落地的首批 P2 优先项

按收益/风险排序，建议先做：

1. `BackButGe.png` / `BackButGe2.png` 的 PC 专用模板
2. `MailAtMainRedGe.png` 的 PC 专用模板 + ROI 收紧
3. `RewardsDaily_InIndex`（任务按钮）的 PC ROI 覆盖
4. `Daily_Union_Hub`（工会按钮）的 PC ROI 覆盖
5. `Activities_InIndex`（活动按钮）的 PC ROI 覆盖

### 用户人工确认结果（2026-03-22）

用户已对以下标注逐项确认“正确”：

- 首页 `A-BACK`：返回按钮
- 首页 `B-UNION`：工会按钮
- 首页 `C-MAIL`：邮箱按钮 / 邮件红点
- 首页 `D-MISSION`：任务按钮
- 地图页 `E-HOME`：Home 按钮

并补充说明：

- `Home` / `工会` / `任务` / `邮箱` 右上角均存在红点

这意味着：

- `MainHome*`、`MainBotmUnion*`、`MailAtMainRedGe`、`MissionsGE/ActiveGe` 的 PC 模板设计，都应优先采用“**带红点版本**”。

### 无弹窗主页复核结果（2026-03-22）

基于：

- `docs/pc/screenshots/p2_after_cancel_20260322-034109_raw.png`
- `docs/pc/screenshots/p2_after_cancel_20260322-034109_annotated_boxes.png`

本轮进一步确认：

1. `Daily_Busin_Claim`
   - 安卓 OCR ROI `[85,228,91,29]` 在 PC 首页会落到“计时/互动按钮”附近
   - 安卓 Template ROI `[87,174,98,81]` 也只覆盖到经营管理图标局部
   - 结论：**必须补 PC ROI，且最好同步补 PC 模板**
2. `Weekly_Arcade_GoIn`
   - 安卓 OCR ROI `[240,166,124,109]` 在 PC 首页会切掉“街机游戏”左侧文本
   - 结论：**适合新增 PC ROI override，但仍保持安卓 OCR + target_offset 逻辑**
3. `Weekly_VisitCabin_GoIn`
   - 安卓大 ROI `[16,84,455,275]` 当前仍能覆盖“我的小屋”
   - 结论：**首页入口 ROI 本轮仍可复用；后续重点应转到小屋内页 target**

补充实机结果（同日后续验证）：

- `Weekly_VisitCabin_TabChg.target=[136,200]` 在 PC 小屋页**无效**
- `Weekly_VisitCabin_ModChg.target=[212,175]` 在 PC 参观页会偏到“好友”
- `Weekly_VisitCabin_Like1/Like2/Like3/Like4.target=[1144,94]` 在 PC 参观页**仍然有效**
- `Weekly_VisitCabin_Like1Chg / Like2Chg / Like3Chg.target=[850,658]` 在 PC 上**无效**
- 结论更新为：
  - `GoIn` 仍优先复用安卓识别逻辑
  - `TabChg` / `ModChg` 需要 PC 端固定 target override
  - 点赞节点可继续复用安卓
  - “再次探查”节点需要 PC 端固定 target override

### 节点级 override 建议（基于 2026-03-21 首轮实机）

#### 1) 仅模板差异优先

| 节点 | 文件 | 当前 ROI / 模板 | 建议 |
|---|---|---|---|
| `Global_BackPageHub_Once` | `assets/resource/pipeline/Global.json` | `[1,1,231,124]` + `BackButGe.png/BackButGe2.png` | 保留 ROI，优先补 PC 返回按钮模板 |
| `Global_ToHomePage_Reset` | `assets/resource/pipeline/Global.json` | 同上 | 同上 |
| `Global_ToSandBox_Reset` | `assets/resource/pipeline/Global.json` | 同上 | 同上 |
| `Collect_QuickCart_HomePageHub2` | `assets/resource/pipeline/Collect_Navigation.json` | 同上 | 同上 |
| `Equip_HomePageHub2` | `assets/resource/pipeline/Equip.json` | 同上 | 同上 |
| `Event_LeaveInterrupt` | `assets/resource/pipeline/EventBattle.json` | 同上 | 同上 |
| `Redemption_Evil_Redemption_PageBackHub` | `assets/resource/pipeline/Redemption.json` | 同上 | 同上 |
| `SemiAuto_HomePageHub2` | `assets/resource/pipeline/SemiAuto.json` | 同上 | 同上 |
| `Global_OnceHomeButton` | `assets/resource/pipeline/Global.json` | `[1132,4,122,77]` + `MainHomeIceGE/MainHomeRIceGE` | 地图/箱庭场景保留 ROI，优先补 PC Home 模板 |
| `PCLoginTouchTest_HomeButton` | `assets/resource/PC/pipeline/PCLoginTouchTest.json` | 同上 | 同上 |
| `Activities_Call_Mail_Start` | `assets/resource/pipeline/Activities.json` | `[1003,14,64,58]` + `MailAtMainRedGe.png` | 保留 ROI，优先补 PC 邮件红点模板 |
| `Mail_NewRed` | `assets/resource/pipeline/Mail.json` | 同上 | 同上，但 PC 端已进一步确认应收紧 ROI 到邮件按钮本体 |
| `RewardsDaily_InIndex` | `assets/resource/pipeline/QuestList.json` | `[522,610,57,84]` + `MissionsGE/ActiveGe` | 当前已升级为 **ROI 优先 + 模板同步补齐**；PC 端已实际改为左移后的任务按钮 ROI |
| `Activities_FindActive` | `assets/resource/pipeline/Activities.json` | `[229,131,70,472]` + `ActivePeerGe/ActiveGe` | ROI 很宽，先只补模板 |

#### 2) ROI 差异优先

| 节点 | 文件 | 当前 ROI / 模板 | 建议 |
|---|---|---|---|
| `Activities_InIndex` | `assets/resource/pipeline/Activities.json` | `[694,611,54,56]` + `ActiveGe.png` | PC 端已改为左移后更贴近活动按钮的 ROI（约 `[568,618,57,56]`） |
| `Weekly_Arcade_GoIn` | `assets/resource/pipeline/Weekly.json` | `[240,166,124,109]` + OCR `街机游戏` | 2026-03-22 无弹窗主页复核确认该 ROI 会切掉左侧文本；建议改到约 `[198,160,142,56]`，保持 OCR 点击逻辑不变 |
| `Weekly_VisitCabin_GoIn.any_of[1]` | `assets/resource/pipeline/Weekly.json` | `[16,84,455,275]` + OCR `我的小屋` | 若 PC 首页卡片偏移，优先扩 ROI 到约 `[0,70,520,320]` |
| `Weekly_VisitCabin_TabChg` | `assets/resource/pipeline/Weekly.json` | OCR `[154,0,305,125]` + `target=[136,200]` | 2026-03-22 实机确认 OCR gate 仍可用，但 PC target 应改到约 `[114,167]` |
| `Weekly_VisitCabin_ModChg` | `assets/resource/pipeline/Weekly.json` | OCR `[149,0,259,111]` + `target=[212,175]` | 2026-03-22 实机确认 PC 上会误点到“好友”；建议改到约 `[176,145]` |
| `Weekly_VisitCabin_Like1Chg ~ Like3Chg` | `assets/resource/pipeline/Weekly.json` | OCR gate `[946,597,263,106]` + `target=[850,658]` | 2026-03-22 实机确认底部“再次探查”按钮右移明显；建议统一改到约 `[1115,666]` |

#### 3) ROI + 模板双高风险

| 节点 | 文件 | 当前 ROI / 模板 | 建议 |
|---|---|---|---|
| `Daily_EnterUnion_img` | `assets/resource/pipeline/Daily.json` | `[256,84,100,111]` + `MainBotmUnionGE/MainBotmUnionAcGE` | 这是当前最高优先级；建议 ROI 扩到约 `[220,60,180,160]`，并同步补 PC 工会模板 |
| `Daily_EnterUnion` | `assets/resource/pipeline/Daily.json` | `[256,84,100,111]` + OCR `公会` | 与图像分支一起调 ROI，避免 OCR / Template 两条分支表现不一致 |
| `Daily_Busin_Claim` | `assets/resource/pipeline/Daily.json` | OCR `[85,228,91,29]` / Template `[87,174,98,81]` + `MainBotmBusin*` | 2026-03-22 无弹窗主页复核确认安卓 ROI 不可直接复用；建议改成 OCR 约 `[36,190,96,28]` + Template 约 `[32,136,108,86]`，保留 `Or` 结构 |

#### 4) 已确认可直接复用安卓 target

| 节点 | 文件 | 当前 target | 结论 |
|---|---|---|---|
| `Weekly_VisitCabin_Like1 ~ Like4` | `assets/resource/pipeline/Weekly.json` | `[1144,94]` | 2026-03-22 连续 4 次实机验证有效，PC 暂不需要 override |

## 四、按模块的 PC 适配评估

### P3 领奖/活动任务

| 模块 | Entry | 主要识别方式 | PC 适配难度 | 说明 |
|---|---|---|---|---|
| 日常任务 | `Daily_HomePage` | OCR+Template+Color | 中 | 依赖底部栏图标 |
| 任务页奖励 | `RewardsDaily_Start` | OCR+Template | 中 | 依赖底部任务图标 |
| 活动页奖励 | `Activities_Start` | OCR+Template+Color | 中 | 依赖主页面检测 |
| 通行证 | `Pass_HomePage` | OCR+Color | 低 | 主要是 OCR 和坐标点击 |
| 邮件 | `Mail_HomePage` | OCR+Template | 中 | 邮件红点模板 |

### P4 战斗/扫荡任务

| 模块 | Entry | PC 适配难度 | 说明 |
|---|---|---|---|
| 快速狩猎 | `QuickHunt_Start` | 中 | 菜单导航 + 战斗结算 |
| 赛季活动 | `Event_HomePage` | 中 | 活动界面 |
| 肉鸽塔 | `Redemption_HomePage` | 中 | 独立界面 |
| 周常 | `Weekly_Start` | 中 | 多种周常子任务 |

### P5 复杂导航

| 模块 | Entry | PC 适配难度 | 说明 |
|---|---|---|---|
| 地图采集 | `Collect_*` | 高 | 导航路径长，需要大量模板验证 |
| 装备 | `Equip_HomePage` | 高 | 界面复杂 |
| 抽卡 | `Gacha_HomePage` | 中 | 独立界面 |
| PVP | `PVP_TaskStart` | 中 | 状态切换多 |
| 钓鱼 | `Fishing_Entry` | 低 | 已有 PC 覆盖草案 |

## 五、PC 覆盖优先级建议

### 立即可做（无需实机验证）

1. ✅ `Close_HomePage` → StopTask（已创建 Close_PC.json）
2. 🟡 `StartGame_Check_App_Alive` → 需要在 StartGame_PC.json 中覆盖

### 需要实机验证后决定

3. 主页面检测模式（OCR "抽抽乐" + ColorMatch）
4. 底部栏图标模板（公会、任务等）
5. 主页右上角图标（Home 图标）
6. 邮件红点模板

### 建议验证流程

1. 启动 PC 客户端
2. 用 `scripts/pc_capture.py` 截取 720p 主页截图
3. 与 `assets/resource/image/` 中的模板图对比
4. 记录差异，仅为有差异的模板制作 PC 专用版本
