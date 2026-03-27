# 2026-03-27 QuickHunt PC Follow-up

## 结论

- PC 顶部免费次数显示与安卓一致，真实文本仍是 `0/60`，问题根因不是正则，而是 ROI 过窄。
- `QuickHunt_Start` 的 PC 正式链路已经跑通，最终成功收口到 `Global_Hub_End`。
- `QuickHunt_CrystalCave` 已改为最小 PC override：先判空次数，再吃掉已打开的 `MAX` 数量弹窗，最后才回退到安卓原始地图入口链。

## 本轮修改

- 文件：
  - `assets/resource/PC/pipeline/Battle_PC.json`
  - `install/resource/PC/pipeline/Battle_PC.json`
- 调整：
  - `QuickHunt_NoRiceAP_Skip`
    - 头部 OCR ROI 改为 `1048,24,84,34`
    - 保持 `expected = ^0/\\d+$`
    - 命中后用 `PatchBatch` 将运行时 `QuickHunt_Hub.next` 改为：
      - `[JumpBack]QuickHunt_AdventureRoute`
      - `[JumpBack]QuickHunt_CrystalCave`
      - `Global_Hub_End`
  - `QuickHunt_NoTorchesAP_Skip`
    - 复用同一组 PC 720p 头部 ROI，避免旧安卓 ROI 只识别到单个 `0`
  - `QuickHunt_CrystalCave`
    - `next` 改为：
      - `QuickHunt_NoTorchesAP_Skip`
      - `QuickHunt_FastBattleMAXTouchCrystalCave`
      - `QuickHunt_CollectMapCrystalCave`
  - `QuickHunt_FastBattleMAXTouchCrystalCave`
    - 新增 PC 专用 `MAX` 识别
    - `roi = [650,372,190,60]`
    - `target = [782,389]`

## 验证

- `debug_pyapi/quickhunt_crystalcave_20260327-133252`
  - 旧的 `CollectMapCrystalCave` 死点已移除
  - 成功命中 `QuickHunt_FastBattleMAXTouchCrystalCave`
- `debug_pyapi/quickhunt_crystalcave_20260327-133706`
  - `QuickHunt_NoTorchesAP_Skip` 已能识别完整 `0/60`
  - 退出弹窗后回到实景页，任务结果 `succeeded = true`
- `debug_pyapi/quickhunt_start_20260327-133839`
  - `job_status.succeeded = true`
  - `latest_node = Global_Hub_End`
  - 关键节点依次出现：
    - `QuickHunt_MapReady_PC`
    - `QuickHunt_NoRiceAP_Skip`
    - `QuickHunt_AdventureRoute`
    - `QuickHunt_CrystalCave`
    - `QuickHunt_NoTorchesAP_Skip`
    - `Global_Hub_End`

## 残留问题

- `Global_ToSandBox_Reset` 在部分实景页仍有 false-negative / timeout，但当前不会阻塞 `QuickHunt_Start` 成功收口。
- `Battle_PC.json` 里仍保留历史实验节点 `QuickHunt_NoRiceMapReady_PC` / `QuickHunt_NoRiceMapBlocked_PC`；本轮未清理，避免在同一轮里引入额外变量。

## 下一步

- QuickHunt 主链优先级可以下调，转入 `Event_HomePage` / `Redemption_HomePage`。
- 若后续回头补 QuickHunt，优先处理 `Global_ToSandBox_Reset` 的实景页误判，而不是继续改 `0/60` 正则。
