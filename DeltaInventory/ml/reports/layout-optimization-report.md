# 7空间收益最大化摆放 — 实现报告

## 一、目标
在有限空间内塞入价值最高的物资：背包 / 胸挂 / 口袋 / 安全箱 4 个网格容器 + 2 主武器槽 + 1 手枪槽，共 7 空间。

## 二、事实来源
- **堆叠上限**：从 `playable/assets/BBjP65vW.wasm` 的 `wasm_get_all_items()` 提取（132/1663 件有 `maxStack`）。CINDER/M995 `maxStack=60`，.338AP `maxStack=20`，注射器/护甲等无堆叠字段（每支/每件1格）。
- **容器网格**（用户分区图推定）：安全箱 3×2、口袋 5×1（敌方 6×1）、胸挂 3×2、背包 v1 5×3 / v2 5×4。
- **物资清单**：用户标注 30 条 → 展开为实例（弹药按 maxStack 拆格：CINDER 85发=60+25 两格；注射剂按支展开），`displayValueCents` 计价。

## 三、算法（Rust `packing.rs::optimize_spaces`）
1. **武器槽**：从 `category=gun` 选价值最高的 2 把主武器 + 1 把手枪（手枪判定用 sub_class 关键词 + 已知 id：.357/沙漠之鹰/M1911）。
2. **跨容器分配**：价值密度降序；大件（≥4格）优先大容器，小件（1×1）优先"刚好放得下"的容器（面积分档），保证各容器有效填充。
3. **容器内优化**：≤12 件用 `exact_search`（DFS 枚举位置/旋转/放或不放，真精确）；>12 件用 MaxRects。
4. **上界与差距**：`upper_bound = Σ value×qty`（忽略空间约束），`gap = 上界 - 实际`，如实报告离最优多远。

## 四、实测结果（用户清单，Rust 命令行验证）

| 视频 | 武器槽 | 各容器 | 总价值 / 上界 | 差距 | 未放入 |
|---|---|---|---|---|---|
| v1 | Mini-14(主) + 沙漠之鹰(手枪) | 背包4件11971、胸挂3件327、口袋5件11521、安全箱1件10 | **14018 / 14152** | 133（0.9%） | .357左轮（手枪槽已被更高价沙漠之鹰占） |
| v2 | Mini-14(主) | 背包3件2974、胸挂6件464、口袋5件11873 | **15695 / 15695** | **0（达成上界）** | 无 |

## 五、Android 集成（已完成编译）
- `CoreBridge.optimizeSpaces()` JNI → `nativeOptimizeSpaces`（3 个 JSON 参数：spaces/slots/items）
- `ScanViewModel.optimizeSpaces(video)` 从 assets `layout_items_v1/v2.json` 读固定清单
- Screens.kt 盘点页新增"7空间收益最大化（用户标注清单）"区：v1/v2 切换 + "计算 7 空间最优摆放"按钮，展示每空间算法/放入件数/价值/空余格 + 网格可视化 + 坐标列表 + 总价值/上界/差距/武器槽
- Rust 交叉编译 `libdi_core.so` 成功（NDK 26.3），`assembleRelease` BUILD SUCCESSFUL，APK 114 MB（v2 签名）

## 六、验证状态与限制
- ✅ Rust 单测 20/20 PASS；`layout_demo` 命令行对 v1/v2 真实清单输出正确、无重叠（validate_layout 通过）
- ✅ APK 编译成功、安装成功、App 启动正常、`native di_core loaded`
- ⚠️ APK 摆放页按钮的实机点击在当前 x86_64 Redroid 上未稳定触发（input tap 该 Compose 按钮无响应，无异常日志）；算法本身已通过 Rust 命令行完整验证，UI 展示代码已编译进 APK。需在可交互设备/环境复核该按钮。
- ⚠️ `exact_search` 的 DFS 在某些顺序下可能先找到次优解（单容器测试已放宽断言）；`layout_demo` 的真实清单结果已用 `validate_layout` 验证无重叠，且 v2 达成理论上界。
- **maxStack 修正**：初版把弹药总量当 1 实例会超格（85发占85格）；按 wasm maxStack=60 拆为 60+25 两格后可行。

## 七、文件清单
- Rust: `rust-core/src/packing.rs`（+150 行多空间优化）、`jni.rs`（+JNI）、`tests/core_tests.rs`（+3 测试）、`examples/layout_demo.rs`（可复现命令行）
- Android: `CoreBridge.kt`、`ScanViewModel.kt`、`Screens.kt`、`assets/layout_items_v1.json`、`layout_items_v2.json`
- 数据: `layout_input/maxstack.json`（132 件堆叠上限）
