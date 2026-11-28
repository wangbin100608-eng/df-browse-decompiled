# 用户标注轮次：模型输出 → 比较 → 修改闭环

基于用户提供的 `物资分析_完整资料/`（30 条物资清单 + 42 张定位图）完成的模型诊断与修改。

- `模型输出比较与修改报告.md`：完整闭环报告（先看数据→模型输出→比较→修改→验证）
- `user_annotated_samples.jsonl` / `user_samples/`：42 个真实域裁剪样本（19 类）
- `sample_extraction_summary.md`：样本提取与核对记录
- `yolo_raw_output.json` / `yolo_v2_output.json`：修改前后模型在视频上的原始输出
- `comparison.json` / `final_comparison_summary.json`：逐条比较结果
- `classes_user.json`：重建的 19 类定义（全部关联 item-database）
- `detector_v2_19class.pt`：19 类检测器 v2（mAP50=0.867，但样本形态错配导致整图检出低）
- `classifier19.onnx` + `.data` / `classifier19_eval.json`：19 类分类器（用户裁剪样本上 95.2%）
- `*.py`：可复现脚本（提取/推理/比较/重训）

原始数据（视频/Excel/定位图）在用户本地 `物资分析_完整资料/`，未入库。
