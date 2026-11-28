package com.deltainventory.app.vision

import android.content.Context
import android.graphics.Bitmap
import android.util.Log
import ai.onnxruntime.*
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.nio.FloatBuffer

/**
 * 19 类物品分类器（基于用户标注的真实域裁剪样本训练，ResNet18 迁移学习）。
 * 输入 input [1,3,96,96] RGB，ImageNet 归一化（mean/std）
 * 输出 logits [1,19]，softmax 后取类别与置信度。
 * 用途：给定已切好的格子裁剪图 → 识别物品名（与 item-database 关联）。
 */
class Classifier19 private constructor(private val ctx: Context) {
    data class Result(val classId: Int, val label: String, val itemId: String, val conf: Float)

    companion object {
        const val TAG = "Classifier19"
        const val SZ = 96
        const val MIN_CONF = 0.35f
        @Volatile private var inst: Classifier19? = null
        fun get(ctx: Context): Classifier19 = inst ?: synchronized(this) {
            inst ?: Classifier19(ctx.applicationContext).also { inst = it }
        }
        private val MEAN = floatArrayOf(0.485f,0.456f,0.406f)
        private val STD = floatArrayOf(0.229f,0.224f,0.225f)
    }

    private var session: OrtSession? = null
    private var env: OrtEnvironment? = null
    var labels: List<String> = emptyList(); private set
    var itemIds: List<String> = emptyList(); private set
    var available = false; private set

    init {
        try {
            val jo = org.json.JSONObject(ctx.assets.open("models/classifier19_labels.json").use { it.readBytes().toString(Charsets.UTF_8) })
            val arr = jo.getJSONArray("labels")
            val lb = mutableListOf<String>(); val ids = mutableListOf<String>()
            for (i in 0 until arr.length()) {
                val o = arr.getJSONObject(i)
                lb.add(o.getString("name")); ids.add(o.optString("item_id", ""))
            }
            labels = lb; itemIds = ids
            val bytes = ctx.assets.open("models/classifier19.onnx").use { it.readBytes() }
            env = OrtEnvironment.getEnvironment()
            session = env!!.createSession(bytes, OrtSession.SessionOptions().apply {
                setOptimizationLevel(OrtSession.SessionOptions.OptLevel.ALL_OPT)
            })
            available = true
            Log.i(TAG, "19类分类器加载成功 labels=${labels.size}")
        } catch (e: Exception) {
            Log.w(TAG, "19类分类器不可用: ${e.message}")
        }
    }

    private fun preprocess(bmp: Bitmap): FloatArray {
        val wh = SZ * SZ
        val buf = FloatArray(wh * 3)
        val px = IntArray(wh)
        val scaled = Bitmap.createScaledBitmap(bmp, SZ, SZ, true)
        scaled.getPixels(px, 0, SZ, 0, 0, SZ, SZ)
        scaled.recycle()
        for (i in 0 until wh) {
            val c = px[i]
            buf[i] = ((c shr 16 and 0xFF)/255f - MEAN[0]) / STD[0]
            buf[wh + i] = ((c shr 8 and 0xFF)/255f - MEAN[1]) / STD[1]
            buf[2*wh + i] = ((c and 0xFF)/255f - MEAN[2]) / STD[2]
        }
        return buf
    }

    /** 给定格子裁剪图，返回识别结果（含置信度，低置信度返回 null 由上层进待确认） */
    suspend fun classify(crop: Bitmap): Result? = withContext(Dispatchers.Default) {
        if (!available || session == null) return@withContext null
        try {
            val input = preprocess(crop)
            val t = OnnxTensor.createTensor(env, FloatBuffer.wrap(input), longArrayOf(1L,3L,SZ.toLong(),SZ.toLong()))
            val out = session!!.run(mapOf(session!!.inputNames.first() to t))
            t.close()
            val logits = (out[0].value as Array<FloatArray>)[0]
            var maxI = 0; var mx = Float.NEGATIVE_INFINITY; var sum = 0f
            for (i in logits.indices) { if (logits[i] > mx) { mx = logits[i]; maxI = i }; sum += Math.exp(logits[i].toDouble()).toFloat() }
            val conf = Math.exp(mx.toDouble()).toFloat() / sum
            out.close()
            if (conf < MIN_CONF || maxI >= labels.size) return@withContext null
            Result(maxI, labels[maxI], itemIds.getOrNull(maxI) ?: "", conf)
        } catch (e: Exception) {
            Log.e(TAG, "分类推理失败: ${e.message}")
            null
        }
    }
}
