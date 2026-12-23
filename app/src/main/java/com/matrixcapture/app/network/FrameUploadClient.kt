package com.matrixcapture.app.network

import android.graphics.Bitmap
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.util.concurrent.TimeUnit

class FrameUploadClient(var serverHost: String = "192.168.86.83:8000") {
    private val client: OkHttpClient get() = sharedClient

    data class RecaptureTask(val lineNumber: Int, val reason: String)
    data class UploadResult(
        val success: Boolean,
        val topLine: Int = 0,
        val bottomLine: Int = 0,
        val extractedLineCount: Int = 0,
        val message: String = ""
    )
    data class TelemetryData(
        val deviceId: String = "Pixel 10 Desktop",
        val isPacing: Boolean = false,
        val currentPage: Int = 0,
        val currentTopLine: Int = 0,
        val currentBottomLine: Int = 0,
        val targetTotalLines: Int = 0,
        val dwellCountdownMs: Int = 0,
        val phase: String = "IDLE",
        val statusMessage: String = "",
        val activeStep: String? = null,
        val source: String = "mobile",
        val mobilePromptTokens: Int = 0,
        val mobileCandidatesTokens: Int = 0,
        val mobileTotalTokens: Int = 0,
        val autoTuneFactor: Float = 1.0f,
        val linePitchPx: Float = 32f,
        val bottomToTopError: Int = 0,
        val wrappedLinesDetected: Int = 0
    )
    data class OrchestrationState(
        val status: String = "IDLE",
        val command: String = "NONE",
        val source: String = "system",
        val invokedBy: String = "System ⚙️",
        val activeStep: String = "START_READY",
        val stepLabel: String = "",
        val currentPage: Int = 1,
        val currentTopLine: Int = 0,
        val currentBottomLine: Int = 0,
        val nextTargetTop: Int = 0,
        val targetTotalLines: Int = 0,
        val statusMessage: String = "",
        val updatedAt: String = "",
        val manualAttentionRequired: Boolean = false,
        val haltReason: String = "",
        val projectName: String = "",
        val partLabel: String = "",
        val partFileName: String = "",
        val activeFileName: String = "",
        val activeDagNode: String = "",
        val isPipelineRunning: Boolean = false,
        val isStalled: Boolean = false,
        val stallSource: String = "none",
        val stallReason: String = "",
        val delaySeconds: Int = 0,
        val completionPercent: Int = 0,
        val mapSummary: String = ""
    )

    private fun baseUrl(): String {
        val host = serverHost.trim().trimEnd('/')
        return if (host.startsWith("http://") || host.startsWith("https://")) host else "http://$host"
    }

    private fun parseOrchestration(bodyStr: String, fallbackCmd: String, fallbackSrc: String): OrchestrationState {
        val root = JSONObject(bodyStr)
        val orch = root.optJSONObject("orchestration") ?: JSONObject()
        val telem = root.optJSONObject("telemetry") ?: JSONObject()
        val diag = root.optJSONObject("loop_diagnosis") ?: telem.optJSONObject("loop_diagnosis") ?: JSONObject()
        val mon = root.optJSONObject("monitor") ?: JSONObject()
        val isStalledVal = mon.optBoolean("stall_detected", diag.optBoolean("is_stalled", false))
        val isRunningVal = mon.optBoolean("is_running", root.optBoolean("capture_loop_running", diag.optBoolean("loop_running", false)))
        val resolvedStatus = when {
            isStalledVal -> "STALLED"
            mon.optString("status", "").isNotBlank() -> mon.optString("status")
            else -> orch.optString("status", "IDLE")
        }
        return OrchestrationState(
            status = resolvedStatus,
            command = orch.optString("last_command", fallbackCmd),
            source = orch.optString("source", fallbackSrc),
            invokedBy = orch.optString("invoked_by", "System ⚙️"),
            activeStep = orch.optString("active_step", "START_READY"),
            stepLabel = orch.optString("step_label", ""),
            currentPage = mon.optInt("current_page", telem.optInt("current_page", orch.optInt("page", 1))),
            currentTopLine = mon.optInt("current_top_line", telem.optInt("current_top_line", orch.optInt("top_line", 0))),
            currentBottomLine = mon.optInt("current_bottom_line", telem.optInt("current_bottom_line", orch.optInt("bottom_line", 0))),
            nextTargetTop = diag.optInt("next_expected_top_line", orch.optInt("next_target_top", 0)),
            targetTotalLines = mon.optInt("target_total_lines", telem.optInt("target_total_lines", diag.optInt("target_total_lines", 0))),
            statusMessage = telem.optString("status_message", ""),
            updatedAt = orch.optString("updated_at", ""),
            manualAttentionRequired = isStalledVal || diag.optBoolean("manual_attention_required", false),
            haltReason = mon.optString("stall_reason", "").ifBlank { diag.optString("halt_reason", "") },
            projectName = mon.optString("project_name", ""),
            partLabel = mon.optString("part_label", ""),
            partFileName = mon.optString("part_file_name", ""),
            activeFileName = mon.optString("active_file_name", ""),
            activeDagNode = mon.optString("active_node_label", ""),
            isPipelineRunning = isRunningVal,
            isStalled = isStalledVal,
            stallSource = mon.optString("stall_source", "none"),
            stallReason = mon.optString("stall_reason", ""),
            delaySeconds = mon.optDouble("delay_seconds", diag.optDouble("stall_seconds", 0.0)).toInt(),
            completionPercent = mon.optDouble("completion_percent", diag.optDouble("completion_percent", 0.0)).toInt(),
            mapSummary = mon.optString("map_summary", "")
        )
    }

    suspend fun uploadFrame(
        bitmap: Bitmap,
        topLine: Int = 0,
        bottomLine: Int = 0,
        pageIndex: Int = 1,
        sync: Boolean = true,
        engine: String? = null,
        modelTarget: String? = null,
        pipelineMode: String? = null
    ): UploadResult = withContext(Dispatchers.IO) {
        if (bitmap.isRecycled) return@withContext UploadResult(false, message = "Source bitmap was recycled")
        val stream = ByteArrayOutputStream()
        bitmap.compress(Bitmap.CompressFormat.PNG, 100, stream)
        val bytes = stream.toByteArray()
        val builder = MultipartBody.Builder().setType(MultipartBody.FORM)
            .addFormDataPart("top_line", topLine.toString())
            .addFormDataPart("bottom_line", bottomLine.toString())
            .addFormDataPart("page_index", pageIndex.toString())
            .addFormDataPart("sync", sync.toString())
            .addFormDataPart(
                "file",
                "frame_p${pageIndex}_${System.currentTimeMillis()}.png",
                bytes.toRequestBody(PNG_MEDIA_TYPE, 0, bytes.size)
            )
        engine?.let { builder.addFormDataPart("engine", it) }
        modelTarget?.let { builder.addFormDataPart("model_target", it) }
        pipelineMode?.let { builder.addFormDataPart("pipeline_mode", it) }
        val body = builder.build()
        try {
            client.newCall(Request.Builder().url("${baseUrl()}/api/upload-frame").post(body).build()).execute().use { resp ->
                if (resp.isSuccessful) {
                    val json = JSONObject(resp.body?.string() ?: "{}")
                    UploadResult(
                        success = true,
                        topLine = json.optInt("top_line"),
                        bottomLine = json.optInt("bottom_line"),
                        extractedLineCount = json.optInt("extracted_line_count"),
                        message = json.optString("message")
                    )
                } else {
                    UploadResult(false, message = "HTTP ${resp.code}")
                }
            }
        } catch (e: Exception) {
            UploadResult(false, message = e.message ?: "Error")
        }
    }

    suspend fun setServerPipelineMode(mode: String): Result<Unit> = withContext(Dispatchers.IO) {
        val json = JSONObject().apply { put("mode", mode.lowercase()) }
        try {
            client.newCall(
                Request.Builder()
                    .url("${baseUrl()}/api/pipeline/mode")
                    .post(json.toString().toRequestBody(JSON_MEDIA_TYPE))
                    .build()
            ).execute().use { resp ->
                if (resp.isSuccessful) Result.success(Unit) else Result.failure(IOException("HTTP ${resp.code}"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun getNextPageLine(): Result<Int> = withContext(Dispatchers.IO) {
        try {
            client.newCall(Request.Builder().url("${baseUrl()}/api/next-page-line").get().build()).execute().use { resp ->
                if (resp.isSuccessful) {
                    Result.success(JSONObject(resp.body?.string() ?: "{}").optInt("next_page_first_line", 1))
                } else {
                    Result.failure(IOException("HTTP ${resp.code}"))
                }
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun fetchRecaptureQueue(): List<RecaptureTask> = withContext(Dispatchers.IO) {
        try {
            client.newCall(Request.Builder().url("${baseUrl()}/api/recapture-queue").get().build()).execute().use { resp ->
                if (!resp.isSuccessful) return@withContext emptyList()
                val arr = JSONArray(resp.body?.string() ?: "[]")
                (0 until arr.length()).map {
                    val item = arr.getJSONObject(it)
                    RecaptureTask(item.optInt("line_number"), item.optString("reason"))
                }
            }
        } catch (_: Exception) {
            emptyList()
        }
    }

    suspend fun completeRecapture(lineNumber: Int) = withContext(Dispatchers.IO) {
        try {
            val json = JSONObject().apply {
                put("line_number", lineNumber)
                put("reason", "recaptured")
            }
            client.newCall(
                Request.Builder()
                    .url("${baseUrl()}/api/recapture-completed")
                    .post(json.toString().toRequestBody(JSON_MEDIA_TYPE))
                    .build()
            ).execute().close()
        } catch (_: Exception) {}
    }

    suspend fun sendTelemetry(data: TelemetryData): Boolean = withContext(Dispatchers.IO) {
        val json = JSONObject().apply {
            put("device_id", data.deviceId)
            put("is_pacing", data.isPacing)
            put("current_page", data.currentPage)
            put("current_top_line", data.currentTopLine)
            put("current_bottom_line", data.currentBottomLine)
            put("target_total_lines", data.targetTotalLines)
            put("dwell_countdown_ms", data.dwellCountdownMs)
            put("phase", data.phase)
            put("status_message", data.statusMessage)
            data.activeStep?.let { put("active_step", it) }
            put("source", data.source)
            put(
                "mobile_tokens",
                JSONObject().apply {
                    put("prompt_tokens", data.mobilePromptTokens)
                    put("candidates_tokens", data.mobileCandidatesTokens)
                    put("total_tokens", data.mobileTotalTokens)
                }
            )
            put(
                "pacer_calibration",
                JSONObject().apply {
                    put("auto_tune_factor", data.autoTuneFactor.toDouble())
                    put("line_pitch_px", data.linePitchPx.toDouble())
                    put("bottom_to_top_error", data.bottomToTopError)
                    put("wrapped_lines_detected", data.wrappedLinesDetected)
                }
            )
        }
        try {
            client.newCall(
                Request.Builder()
                    .url("${baseUrl()}/api/telemetry")
                    .post(json.toString().toRequestBody(JSON_MEDIA_TYPE))
                    .build()
            ).execute().use { it.isSuccessful }
        } catch (_: Exception) {
            false
        }
    }

    suspend fun resetServerState(targetTotalLines: Int = 0): Boolean = withContext(Dispatchers.IO) {
        val json = JSONObject().apply { put("target_total_lines", targetTotalLines) }
        try {
            client.newCall(
                Request.Builder()
                    .url("${baseUrl()}/api/reset-state")
                    .post(json.toString().toRequestBody(JSON_MEDIA_TYPE))
                    .build()
            ).execute().use { it.isSuccessful }
        } catch (_: Exception) {
            false
        }
    }

    suspend fun testConnection(): Boolean = withContext(Dispatchers.IO) {
        try {
            client.newCall(Request.Builder().url("${baseUrl()}/api/health").get().build()).execute().use { it.isSuccessful }
        } catch (_: Exception) {
            false
        }
    }

    suspend fun sendOrchestrationCommand(command: String, source: String = "mobile"): Result<OrchestrationState> = withContext(Dispatchers.IO) {
        val json = JSONObject().apply {
            put("command", command.uppercase())
            put("source", source)
        }
        try {
            client.newCall(
                Request.Builder()
                    .url("${baseUrl()}/api/orchestrate")
                    .post(json.toString().toRequestBody(JSON_MEDIA_TYPE))
                    .build()
            ).execute().use { resp ->
                if (resp.isSuccessful) {
                    Result.success(parseOrchestration(resp.body?.string() ?: "{}", command, source))
                } else {
                    Result.failure(IOException("HTTP ${resp.code}"))
                }
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun fetchOrchestrationState(): Result<OrchestrationState> = withContext(Dispatchers.IO) {
        try {
            client.newCall(Request.Builder().url("${baseUrl()}/api/orchestrate").get().build()).execute().use { resp ->
                if (resp.isSuccessful) {
                    Result.success(parseOrchestration(resp.body?.string() ?: "{}", "NONE", "system"))
                } else {
                    Result.failure(IOException("HTTP ${resp.code}"))
                }
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun executeAdbCommand(cmd: String): Boolean = withContext(Dispatchers.IO) {
        val json = JSONObject().apply { put("command", cmd) }
        try {
            client.newCall(
                Request.Builder()
                    .url("${baseUrl()}/api/adb/command")
                    .post(json.toString().toRequestBody(JSON_MEDIA_TYPE))
                    .build()
            ).execute().use { it.isSuccessful }
        } catch (_: Exception) {
            false
        }
    }

    suspend fun calibrateProjectEnd(projectId: String, bitmap: Bitmap): Result<Int> = withContext(Dispatchers.IO) {
        if (bitmap.isRecycled) return@withContext Result.failure(IllegalStateException("Source bitmap was recycled"))
        val stream = ByteArrayOutputStream()
        bitmap.compress(Bitmap.CompressFormat.PNG, 100, stream)
        val bytes = stream.toByteArray()
        val body = MultipartBody.Builder().setType(MultipartBody.FORM)
            .addFormDataPart(
                "file",
                "calib_end_${System.currentTimeMillis()}.png",
                bytes.toRequestBody(PNG_MEDIA_TYPE, 0, bytes.size)
            )
            .build()
        try {
            client.newCall(Request.Builder().url("${baseUrl()}/api/projects/$projectId/calibrate-end").post(body).build()).execute().use { resp ->
                if (resp.isSuccessful) {
                    val json = JSONObject(resp.body?.string() ?: "{}")
                    Result.success(json.optInt("total_lines", 9942))
                } else {
                    Result.failure(IOException("HTTP ${resp.code}"))
                }
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun verifyProjectHome(projectId: String, bitmap: Bitmap): Result<Boolean> = withContext(Dispatchers.IO) {
        if (bitmap.isRecycled) return@withContext Result.failure(IllegalStateException("Source bitmap was recycled"))
        val stream = ByteArrayOutputStream()
        bitmap.compress(Bitmap.CompressFormat.PNG, 100, stream)
        val bytes = stream.toByteArray()
        val body = MultipartBody.Builder().setType(MultipartBody.FORM)
            .addFormDataPart(
                "file",
                "calib_home_${System.currentTimeMillis()}.png",
                bytes.toRequestBody(PNG_MEDIA_TYPE, 0, bytes.size)
            )
            .build()
        try {
            client.newCall(Request.Builder().url("${baseUrl()}/api/projects/$projectId/verify-home").post(body).build()).execute().use { resp ->
                if (resp.isSuccessful) {
                    val json = JSONObject(resp.body?.string() ?: "{}")
                    Result.success(json.optBoolean("verified", true))
                } else {
                    Result.failure(IOException("HTTP ${resp.code}"))
                }
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun fetchActiveProjectId(): String? = withContext(Dispatchers.IO) {
        try {
            client.newCall(Request.Builder().url("${baseUrl()}/api/projects/active").get().build()).execute().use { resp ->
                if (resp.isSuccessful) {
                    val json = JSONObject(resp.body?.string() ?: "{}")
                    json.optString("id", "").takeIf { it.isNotEmpty() }
                } else null
            }
        } catch (_: Exception) {
            null
        }
    }

    companion object {
        private val JSON_MEDIA_TYPE = "application/json; charset=utf-8".toMediaType()
        private val PNG_MEDIA_TYPE = "image/png".toMediaType()
        private val sharedClient: OkHttpClient by lazy {
            OkHttpClient.Builder()
                .connectTimeout(15, TimeUnit.SECONDS)
                .writeTimeout(90, TimeUnit.SECONDS)
                .readTimeout(90, TimeUnit.SECONDS)
                .build()
        }
    }
}
