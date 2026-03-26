# 2026-03-27 PC 点击模式矩阵

## 目的

确认哪些 PC 点击模式可以在 **不改变真实鼠标位置** 的前提下，仍然稳定触发 `BrownDust II` 的 Unity 客户端交互。

## 实验环境

- 窗口：`BrownDust II`
- 进程：`D:\Neowiz\Browndust2\Browndust2_10000001\BrownDust II.exe`
- 客户端尺寸：强制 `1280x720`
- 页面：活动页左侧活动卡列表
- 对比目标：活动卡切换，点击后中间活动面板必须发生明显变化

## 实验方法

1. 使用 `real` 点击先把页面恢复到基准活动卡。
2. 记录真实鼠标位置。
3. 对同一目标点分别执行不同点击模式。
4. 再次记录真实鼠标位置，并对点击前后截图做 ROI 差异比对。

## 结果

| 模式 | 真实鼠标是否变化 | 页面是否发生切换 | 结论 |
| --- | --- | --- | --- |
| `post` | 否 | 是 | 可后台触发 |
| `send` | 否 | 是 | 可后台触发 |
| `post_cursor` | 否 | 是 | 可后台触发 |
| `send_cursor` | 否 | 是 | 可后台触发 |
| `postthread` | 否 | 否 | 当前页面下不可用 |
| `real` | 运行后恢复原位置 | 是 | 仅作必须前台悬停时的兜底 |

## 直接结论

- 对 **MAA Win32 controller** 而言，`post_cursor` / `send_cursor` 会携带光标坐标，但 **不会物理移动系统鼠标**。
- 当前 Unity 客户端里，`postthread` 不能作为统一点击方案。
- 结合现有历史回归日志：
  - 一部分页面内节点使用 `post_cursor` 就能命中。
  - 一部分首页入口类节点仍然需要 `real` 悬停点击才能稳定通过。

## 落地策略

- PC 通用 plain click 默认统一为 `post_cursor`。
- `controller_post_cursor` / `controller_send_cursor` 不再视为“会动真实鼠标”的 intrusive 模式。
- 仅对已确认失败的少数入口节点，继续保留 `real` 作为白名单式兜底。

## 证据文件

- `docs/pc/screenshots/clickmode_matrix_post_before_20260327-024114_scaled_720.png`
- `docs/pc/screenshots/clickmode_matrix_post_after_20260327-024117_scaled_720.png`
- `docs/pc/screenshots/clickmode_matrix_postthread_after_20260327-024147_scaled_720.png`
- `docs/pc/screenshots/clickmode_matrix_real_after_20260327-024155_scaled_720.png`
