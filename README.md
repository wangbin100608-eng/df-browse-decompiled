# df-browse-decompiled — DeltaInventory 智能物品盘点与背包优化

> **仓库**：[wangbin100608-eng/df-browse-decompiled](https://github.com/wangbin100608-eng/df-browse-decompiled) · `main` 分支
> **定位**：从《三角洲行动》网页模块逆向提取真实游戏数据，构建 **纯本地** 的 Android 物资识别、价值统计与背包装箱工具。全部识别与统计在设备端完成，不依赖云端 AI。

---

## 一、仓库结构

| 路径 | 内容 |
|---|---|
| `index.html` → `browse反编译.html` | 仓库起点：《三角洲行动》`/browse`（浏览游戏）路由的 Vite/React 打包产物反编译查看器（43 个模块，单文件 5.6 MB） |
| `playable/` | 可玩的"理包模拟器"前端镜像（PWA）+ Node `server.js` 静态托管与上游 API 反代 |
| `DeltaInventory/` | **主体**：Android 原生应用完整工程、数据资产、离线训练管线（`ml/`）、分析报告 |
| `research/` | 第一~三阶段的只读研究记录、源码核查、对照实验与结论文档 |
| `yolov8n.pt` | YOLOv8n COCO 预训练权重（迁移学习用，6.3 MB） |

## 二、这是什么

- **数据**：1663 件物资（普通物品 795 / 枪械配件 582 / 弹药 119 / 防具 98 / 枪械 69），名称与尺寸由原站 WASM `wasm_get_all_items()` 真实提取，价格来自 DFPB v6（2026-11-17）快照。
- **识别目标**：从游戏画面识别物资、统计价值、给出背包 + 保险箱 + 地面的 MaxRects 二维装箱策略。
- **全部离线**：屏幕采集 → 本地 ONNX 推理 / 本地特征匹配 → Room 数据库查价 → 本地装箱，无云端调用。

## 三、识别架构（当前实现，非旧 README 所述）

> **重要**：早期 README 与 `docs/accuracy-report.md` 描述"未训练模型 mAP=0、只用 dHash"的**第一代实现**。第二~三阶段已实际训练并部署了 ONNX 模型，主链路已升级为"YOLO 检测 + 19 类分类器二次确认 + dHash 兜底"。

```
屏幕帧 → CaptureService(MediaProjection + 前台服务 + 悬浮球, 后台 HandlerThread)
       → Binder 帧流(有界缓冲/背压) → ScanProcessor.processFrame
            ├─ YoloDetector       YOLOv8n ONNX 检测 bbox（16 类，conf≥0.25 + NMS）
            ├─ Classifier19       对 bbox 裁剪二次确认类别（ResNet18 19 类 ONNX，conf≥0.35）
            ├─ IconMatcher        dHash + 颜色直方图兜底（pHash 高16位分桶加速）
            └─ ClusterMerger      跨格合并 / 置信度分流（低置信度→待确认队列）
       → ScanViewModel(StateFlow) → Compose UI（8 页）
       → Room 9 表（items/prices/instances/sessions/frames/events/optimizations/containers/images）
       → Rust 核心 libdi_core.so（跨帧追踪/去重/价值/MaxRects） + OpenCV JNI（变化检测/phash）
```

### 模型与阈值

| 组件 | 模型 | 输入 → 输出 | 阈值 |
|---|---|---|---|
| 检测 | `assets/models/detector_yolov8n.onnx`（13 MB） | `[1,3,640,640] RGB[0,1]` → `[1,20,8400]`，NMS | conf 0.25 / NMS 0.45 |
| 分类确认 | `assets/models/classifier19.onnx`（43 MB） | `[1,3,96,96]` ImageNet 归一化 → `[1,19]` logits | conf 0.35 |
| 兜底匹配 | `item-features.json`（1663 条 dHash + 16 桶 hist） | `matchRegion` / `matchTop` | 距离 20 / score 0.35~0.55 |

* 旧骨架 `item_detector.onnx`（untrained-stub-v1，mAP=0）仍留在 assets 中，仅作历史兼容，不参与主链路。

## 四、三步运行流程

1. **开始识别全部物资**：授权 MediaProjection → 自适应工作图（长边 640）后台采集 → YOLO 检测 bbox → 19 类分类器裁剪确认 → 低置信度进待确认队列。
2. **结束并比对数据库**：停止采集 → 跨格合并 → Room 查最新价格（含来源与时间）→ 确认名称/格数/价格/数量。
3. **输出摆放策略**：背包与保险箱分别 MaxRects 装箱，给出坐标、总价值、未放入物品、空余格数与网格可视化，写入 Room。

## 五、训练与评估（`DeltaInventory/ml/`）

完整管线：数据构建 → 迁移学习 → 评估 → ONNX 导出 → Android 集成，均可复现（见 `ml/README.md`）。

| 模型 | 数据 | 关键指标 | 说明 |
|---|---|---|---|
| 分类器 A（ResNet18，旧 16 类） | 98 条真实帧标注 / 16 类 | test acc **86.5%**，macro-F1 0.77，2.37 ms/张 | 给定裁剪的识别 |
| 检测器 v1（YOLOv8n，旧 16 类） | 11 张检测帧 | P 0.71 / R 0.34 / **mAP50 0.51** | 首版整图检测，召回偏低 |
| 检测器 v2（19 类，用户标注轮） | 42 个用户格子样本 | mAP50 **0.867** | 裁剪样本训练，整图部署存在形态错配 |
| 分类器 19 类（用户标注轮，当前部署） | 42 个用户格子样本 | test acc 80%；用户裁剪样本 **95.2%（40/42）** | 当前 APK 二次确认模型 |

**诚实结论**（详见 `ml/reports/` 与 `ml/user_annotation_round/模型输出比较与修改报告.md`）：
- dHash 在纯图标域可自匹配（1663/1663），但在真实游戏渲染格上 4/4 全错配，属算法级域漂移（`docs/accuracy-report.md`）。
- 检测器 v2 的高 mAP 来自裁剪小图测试集，**在完整游戏画面上检出率反而下降**；格子裁剪样本适合分类器而非整图检测器。
- 当前 APK 在 Redroid 11 x86_64 上：两模型均加载成功、端到端"比对完成"、无崩溃；但真实游戏画面的召回仍受训练样本规模限制，**尚不能宣称游戏内识别可用**。

## 六、构建与交付

```bash
cd DeltaInventory
bash tools/fetch-opencv.sh        # OpenCV ARM64 构建依赖（gitignore，不入库）
bash tools/build-rust-android.sh  # Rust core -> jniLibs（Rust 工具链需自行安装）
# JDK17 + Android SDK34 + NDK26 + CMake3.22
./gradlew assembleRelease         # app/build/outputs/apk/release/app-release.apk
```

### APK 交付物（务必区分新旧）

| APK | 大小 | 含模型 | 说明 |
|---|---|---|---|
| `DeltaInventory/DeltaInventory-v1.0.0-release.apk` | 66 MB | **仅旧骨架 `item_detector.onnx`，不含 YOLO/分类器** | 仓库内正式签名交付物（v2，SHA256 `e202065b81f0…24c850`）；对应"第一代"dHash 实现 |
| `DeltaInventory/DeltaInventory-v1.0.0-debug.apk` | 70 MB | 旧模型，Debug 自签 | 调试版 |
| `DeltaInventory/app/build/outputs/apk/release/app-release.apk` | 118 MB | **含 YOLOv8n + 19 类分类器 + labels 全套新模型** | 最新可重建产物，v2 签名、同一证书（cert SHA256 `2f44f5af…`），SHA256 `67ef5c9c…`；超过 GitHub 单文件 100 MB 限制，**未入库** |

> 想用当前 README 描述的新识别链路，必须用源码重新构建出 118 MB 的 release APK；仓库里的 66 MB `v1.0.0-release.apk` 仍是旧实现。本地构建环境实测：`./gradlew --offline assembleRelease` BUILD SUCCESSFUL。

## 七、文档索引

| 主题 | 位置 |
|---|---|
| 仓库盘点、运行、翻译桥修复 | `research/docs/` |
| 视觉数据资产审计（四份） | `DeltaInventory/analysis/audit/` |
| 第二阶段训练/部署/评估 | `DeltaInventory/ml/README.md`、`ml/reports/` |
| 第三阶段视觉诊断（四份） | `DeltaInventory/ml/reports/{visual-diagnosis,dataset-quality-report,classification-error-report,improvement-roadmap}.md` |
| 用户标注比较与模型修改 | `DeltaInventory/ml/user_annotation_round/` |
| 准确性、架构、数据库、测试、性能（**第一阶段文档，仍称 mAP=0/未训练，历史记录**） | `DeltaInventory/docs/` |

> **文档时效性**：`docs/` 下 5 份报告与 `analysis/audit/dataset-gap-report.md`（G4 称 train_detector.py 缺失）均为第一阶段产物，描述的是旧 dHash 实现；当前实现以本 README 第三节和 `ml/reports/`、`ml/user_annotation_round/` 为准。训练脚本实际位于 `DeltaInventory/ml/scripts/train_detector.py`（不在 `tools/`）。

## 八、测试

仓库内测试源码：`rust-core/tests/core_tests.rs`、`app/src/test/.../CoreLogicTest.kt`、`FlowLogicTest.kt`（另有 `androidTest` 的 `DeviceSmokeTest`）。以下数字来自仓库原有 `docs/test-report.md` 与旧 README 的作者记录，**本次未重新执行**：

| 套件 | 作者记录结果 |
|---|---|
| Rust `cargo test` | 17/17 PASS（追踪/去重/滑动/拆分合并/价格/装箱） |
| Android `CoreLogicTest` | 9/9 PASS |
| Android `FlowLogicTest` | 9/9 PASS |
| `DeviceSmokeTest` | 真机冒烟代码；无设备环境未执行 |
| ML 评估 | 本次实测，见第五节（`ml/experiments/`、`ml/user_annotation_round/`） |

## 九、已知限制

1. **真实游戏识别尚未生产可用**：检测器召回偏低（v1 R=0.34）；分类器虽在用户格子裁剪上 95.2%，但需要 APK 稳定切格才能发挥。
2. **训练数据规模小**：初版 98 条/16 类；用户标注轮 42 条/19 类。低频类别样本极少。
3. **同外观物品物理上限**：1663 件仅 1400 唯一外观，87 组共 350 件图标相同，视觉无法区分。
4. **x86_64 环境限制**：Redroid 翻译桥跳过部分 arm64 指令，OCR 降级且推理非原生速度；原生 ARM64 设备效果更好。
5. **版权**：游戏数据、图片、素材版权归腾讯公司及《三角洲行动》官方所有，本项目仅用于个人本地技术研究。
