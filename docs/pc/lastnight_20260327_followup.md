# 2026-03-27 LastNight PC Formal Follow-up

## 本轮完成

- 恢复 `Weekly_LastNight_FindNpc_PC -> Weekly_LastNight_BattleMarkerClick_PC` 的两段式正式链连接。
- 显式给 `Weekly_LastNight_Move` 增加 `action: DoNothing`，阻断共享安卓 `Weekly.json` 继承下来的旧 `LongPress(765,316)`。
- 收窄 `Weekly_LastNight_ReturnBattleEntrance_PC`：
  - 去掉 `Global_WaitingForLoading / Weekly_LastNight_InBattle` 的 verify 和 next 误判路径。
  - 去掉绿色模板 `LastNightReturnBattleEntranceMarkerGreenLivePC.png`。
  - 将 ROI 下压到地图区域，避免继续吃到右上主线任务/UI 角标。

## 已验证结论

- `Weekly_LastNight_Move` 的旧摇杆动作确实是当前 formal 链被重新带偏的直接原因；修掉后不再出现该回流。
- `Weekly_LastNight_ReturnBattleEntrance_PC` 之前会把右上主线任务旁的绿色 UI 光斑误识别为入口；ROI 下压后，这条假阳性已明显收敛。
- `Weekly_LastNight_FindNpc_PC.target = [1075,185]` 会把角色顶到工业走廊右侧死角，不可用，已回退到 `[965,185]`。

## 当前 blocker

- 工业走廊场景里，formal 链目前仍停在：
  - `FindNpc_PC`
  - `BattleMarkerClick_PC`
  - `Move`
  的循环中。
- 现有证据说明：
  - “误匹配 UI” 已不是最高 blocker。
  - 最高 blocker 变成“当前工业走廊场景里，真正的 `战斗` 入口点位/可见位置仍未校准”。

## 当前稳定工作树结论

- 推荐保留当前代码状态继续迭代：
  - `assets/resource/PC/pipeline/Weekly_PC.json`
  - `install/resource/PC/pipeline/Weekly_PC.json`
- 这两个文件现在至少已经满足：
  - 不再继承旧安卓摇杆动作。
  - 不再把右上 UI 作为 `ReturnBattleEntrance_PC` 的主要假阳性来源。
  - `FindNpc_PC` 的探索点仍维持在可运行的 `965,185`。

## 下一步建议

1. 需要一张“工业走廊场景里可见 `战斗` 标识”的 PC 截图，或者用户直接指出从当前画面应点击的大致区域。
2. 在拿到该图后，优先只调以下两个参数之一，不要同时大改：
   - `Weekly_LastNight_BattleMarkerClick_PC.target`
   - `Weekly_LastNight_FindNpc_PC.target`
3. 点位坐实后，再回归完整链：
   - `Global_ToHomePage`
   - `Weekly_LastNight_HomePage`
   - `Weekly_LastNight_GoBattle`

## 当前决策

- `Weekly_LastNight` 工业走廊 formal case 先暂挂，不再作为当前主线 blocker。
- 本轮之后优先转去推进其余遗留任务，顺序按：
  1. `P3 Daily / Activities / Pass / Mail` 的 safe/default 输入生产化回归
  2. `P1` 首页成功落点与 clean success 收口
  3. 最后再回到 `Weekly_LastNight` 做截图校点与整链打通
