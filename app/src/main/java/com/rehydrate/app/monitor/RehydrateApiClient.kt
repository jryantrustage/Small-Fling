package com.rehydrate.app.monitor

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.util.LruCache
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.net.URLEncoder
import java.text.SimpleDateFormat
import java.util.Locale
import java.util.concurrent.TimeUnit

/**
 * Lean real-time HTTP + WebSocket client for Rehydrate.
 * Automatically fails over between the discovered LAN host (e.g. http://192.168.86.97:8000)
 * and the ADB reverse tunnel (http://127.0.0.1:8000) with short timeouts so the UI stays crisp.
 *
 * Image captures and bitmaps are fetched strictly ON-DEMAND only when the user opens the
 * Captures PageFlow section (app tab or HUD drawer).
 */
class RehydrateApiClient {
    @Volatile
    var activeBaseUrl: String = ""
        private set

    data class DashboardFetchResult(
        val snapshot: MobileDashboardSnapshot,
        val baseUrl: String
    )

    data class CapturesFetchResult(
        val snapshot: RecentCapturesSnapshot,
        val baseUrl: String
    )

    data class ProjectsTreeFetchResult(
        val snapshot: ProjectsTreeSnapshot,
        val baseUrl: String
    )

    suspend fun fetchMobileDashboard(targetSessionId: String?): Result<DashboardFetchResult> = withContext(Dispatchers.IO) {
        val candidates = buildOrderedCandidates()
        var lastError: Exception = IOException("No reachable Rehydrate server")

        for (base in candidates) {
            try {
                val query = buildString {
                    if (!targetSessionId.isNullOrBlank()) {
                        append("?target_session_id=")
                        append(URLEncoder.encode(targetSessionId.trim(), "UTF-8"))
                    }
                }
                val req = Request.Builder()
                    .url("$base/api/monitor/mobile-dashboard$query")
                    .header("X-Rehydrate-Session", "default")
                    .get()
                    .build()

                httpClient.newCall(req).execute().use { resp ->
                    if (resp.code == 404) {
                        val legacySnap = fetchLegacyDashboardFallback(base, targetSessionId)
                        if (legacySnap != null) {
                            activeBaseUrl = base
                            return@withContext Result.success(DashboardFetchResult(legacySnap, base))
                        }
                        lastError = IOException("HTTP 404 from $base")
                        return@use
                    }
                    if (!resp.isSuccessful) {
                        lastError = IOException("HTTP ${resp.code} from $base")
                        return@use
                    }
                    val body = resp.body?.string().orEmpty()
                    if (body.isBlank()) {
                        lastError = IOException("Empty response from $base")
                        return@use
                    }
                    val parsed = parseDashboardSnapshot(body)
                    activeBaseUrl = base
                    return@withContext Result.success(DashboardFetchResult(parsed, base))
                }
            } catch (ex: Exception) {
                lastError = ex
            }
        }
        Result.failure(lastError)
    }

    suspend fun testHost(rawHost: String): Boolean = withContext(Dispatchers.IO) {
        val base = MonitorEventStore.normalizeUrl(rawHost)
        runCatching {
            val req = Request.Builder().url("$base/api/health").get().build()
            httpClient.newCall(req).execute().use { it.isSuccessful }
        }.getOrDefault(false)
    }

    /**
     * Triggers a data-driven file skip/unskip from Rehydrate for the selected session.
     * Calls `POST /api/monitor/files/skip` (with automatic fallback to project/bundle skip routes),
     * immediately updating SQLite, Web UI sidebar highlight, and the running G3 capture loop.
     */
    suspend fun toggleSkipFile(
        sessionId: String?,
        projectId: String = "",
        bundleId: String = "",
        partNumber: Int = 0,
        filePath: String = "",
        fileNumber: Int = 0,
        skipped: Boolean = true,
        reason: String = ""
    ): Result<SkipFileResult> = withContext(Dispatchers.IO) {
        val effSid = sessionId?.trim().takeIf { !it.isNullOrBlank() } ?: "default"
        val candidates = buildOrderedCandidates()
        var lastError: Exception = IOException("No reachable Rehydrate server")

        val bodyJson = JSONObject().apply {
            put("session_id", effSid)
            if (projectId.isNotBlank()) put("project_id", projectId.trim())
            if (bundleId.isNotBlank()) put("bundle_id", bundleId.trim())
            if (partNumber > 0) put("part_number", partNumber)
            if (filePath.isNotBlank()) {
                put("file_path", filePath.trim())
                put("normalized_path", filePath.trim())
            }
            if (fileNumber > 0) put("file_number", fileNumber)
            put("skipped", skipped)
            put(
                "reason",
                reason.ifBlank {
                    if (skipped) "Skipped from Rehydrate (mobile)" else ""
                }
            )
        }
        val mediaType = "application/json; charset=utf-8".toMediaType()

        for (base in candidates) {
            val urls = buildList {
                add("$base/api/monitor/files/skip")
                if (projectId.isNotBlank()) {
                    add("$base/api/projects/${URLEncoder.encode(projectId.trim(), "UTF-8")}/files/skip")
                }
                if (bundleId.isNotBlank() && partNumber > 0) {
                    add("$base/api/bundles/${URLEncoder.encode(bundleId.trim(), "UTF-8")}/parts/$partNumber/files/skip")
                }
            }
            for (url in urls) {
                try {
                    val req = Request.Builder()
                        .url(url)
                        .header("X-Rehydrate-Session", effSid)
                        .post(bodyJson.toString().toRequestBody(mediaType))
                        .build()
                    httpClient.newCall(req).execute().use { resp ->
                        if (resp.code == 404 && url.endsWith("/api/monitor/files/skip")) {
                            return@use // try fallback project/bundle route on older running server
                        }
                        val raw = resp.body?.string().orEmpty()
                        if (!resp.isSuccessful) {
                            val detail = runCatching { JSONObject(raw).optString("detail", "") }.getOrDefault("")
                            lastError = IOException(detail.ifBlank { "HTTP ${resp.code} from $base" })
                            return@use
                        }
                        val root = if (raw.isNotBlank()) JSONObject(raw) else JSONObject()
                        val plan = root.optJSONObject("skip_plan")
                        val fObj = root.optJSONObject("file")
                        val fName = root.optString("file_name", "").ifBlank {
                            fObj?.optString("short_name", "").orEmpty().ifBlank {
                                filePath.substringAfterLast('/')
                            }
                        }
                        val nextName = root.optString("next_file_name", "").ifBlank {
                            plan?.optString("next_file_name", "").orEmpty()
                        }
                        val nextStart = root.optInt("next_start_line", plan?.optInt("next_start_line", 0) ?: 0)
                        val allRem = root.optBoolean(
                            "all_remaining_skipped",
                            plan?.optBoolean("all_remaining_skipped", false) ?: false
                        )
                        val msg = root.optString("message", "").ifBlank {
                            if (skipped) {
                                when {
                                    allRem -> "Skipped $fName → completing part & advancing"
                                    nextStart > 0 -> "Skipped $fName → jumping to ${nextName.ifBlank { "L$nextStart" }} (L$nextStart)"
                                    else -> "Flagged $fName as SKIPPED"
                                }
                            } else {
                                "Restored $fName (unskipped)"
                            }
                        }
                        activeBaseUrl = base
                        return@withContext Result.success(
                            SkipFileResult(
                                updated = root.optBoolean("updated", true),
                                skipped = root.optBoolean("skipped", skipped),
                                fileName = fName,
                                nextFileName = nextName,
                                nextStartLine = nextStart,
                                allRemainingSkipped = allRem,
                                message = msg
                            )
                        )
                    }
                } catch (ex: Exception) {
                    lastError = ex
                }
            }
        }
        Result.failure(lastError)
    }

    /**
     * One-tap Retry & Continue DAG after a Teams Incorrect PIN lockout or pipeline halt/stall.
     * Backend verifies Pixel 8 screen read-only when [verifyScreenFirst] is true (never auto-types PIN!),
     * clears the lockout/halt state once resolved, clears Pixel 10 stall alerts, and resumes R.3 -> G3.1.
     */
    suspend fun retryContinueDag(
        sessionId: String?,
        projectId: String = "",
        resetPinLockout: Boolean = true,
        verifyScreenFirst: Boolean = true,
        resumeMode: String = "continue_dag",
        triggerSource: String = "mobile_stall_notice_retry_continue"
    ): Result<RetryContinueDagResult> = withContext(Dispatchers.IO) {
        val effSid = sessionId?.trim().takeIf { !it.isNullOrBlank() } ?: "default"
        val candidates = buildOrderedCandidates()
        var lastError: Exception = IOException("No reachable Rehydrate server")

        val bodyJson = JSONObject().apply {
            put("session_id", effSid)
            if (projectId.isNotBlank()) put("project_id", projectId.trim())
            put("reset_pin_lockout", resetPinLockout)
            put("verify_screen_first", verifyScreenFirst)
            put("resume_mode", resumeMode)
            put("trigger_source", triggerSource)
        }
        val mediaType = "application/json; charset=utf-8".toMediaType()

        for (base in candidates) {
            try {
                val req = Request.Builder()
                    .url("$base/api/monitor/retry-continue-dag")
                    .header("X-Rehydrate-Session", effSid)
                    .post(bodyJson.toString().toRequestBody(mediaType))
                    .build()
                httpClient.newCall(req).execute().use { resp ->
                    val raw = resp.body?.string().orEmpty()
                    if (!resp.isSuccessful) {
                        val detail = runCatching { JSONObject(raw).optString("detail", "") }.getOrDefault("")
                        lastError = IOException(detail.ifBlank { "HTTP ${resp.code} from $base" })
                        return@use
                    }
                    val root = if (raw.isNotBlank()) JSONObject(raw) else JSONObject()
                    activeBaseUrl = base
                    val statusStr = root.optString("status", "")
                    val recovered = root.optBoolean("recovered", statusStr.equals("resumed", ignoreCase = true))
                    val pinStill = root.optBoolean("pin_still_required", statusStr.equals("still_locked", ignoreCase = true))
                    val msg = root.optString("message", "").ifBlank {
                        when {
                            pinStill -> "Teams PIN screen is still visible on Pixel 8 — unlock Teams first or tap Force Continue."
                            recovered -> "DAG flow resumed from frontier"
                            else -> "Retry request completed ($statusStr)"
                        }
                    }
                    return@withContext Result.success(
                        RetryContinueDagResult(
                            status = statusStr,
                            recovered = recovered,
                            pinStillRequired = pinStill,
                            pinLockoutCleared = root.optBoolean("pin_lockout_cleared", false),
                            workerSpawned = root.optBoolean("worker_spawned", false),
                            resumeTargetLine = root.optInt("resume_target_line", 0),
                            message = msg
                        )
                    )
                }
            } catch (ex: Exception) {
                lastError = ex
            }
        }
        Result.failure(lastError)
    }

    /**
     * Fetches the strictly read-only nested Projects -> (`_map.md` + Markdown Parts) -> Files tree.
     * Falls back cleanly to `/api/projects` + `/api/projects/bundle-maps` when the desktop backend
     * has not yet restarted.
     */
    suspend fun fetchProjectsTree(
        targetSessionId: String?
    ): Result<ProjectsTreeFetchResult> = withContext(Dispatchers.IO) {
        val effSid = targetSessionId?.trim().takeIf { !it.isNullOrBlank() } ?: "default"
        val candidates = buildOrderedCandidates()
        var lastError: Exception = IOException("No reachable Rehydrate server")

        for (base in candidates) {
            try {
                val url = "$base/api/monitor/projects-tree?target_session_id=${URLEncoder.encode(effSid, "UTF-8")}"
                val req = Request.Builder()
                    .url(url)
                    .header("X-Rehydrate-Session", effSid)
                    .get()
                    .build()

                httpClient.newCall(req).execute().use { resp ->
                    if (resp.code == 404) {
                        val fallback = fetchLegacyProjectsTreeFallback(base, effSid)
                        if (fallback != null) {
                            activeBaseUrl = base
                            return@withContext Result.success(ProjectsTreeFetchResult(fallback, base))
                        }
                        lastError = IOException("HTTP 404 from $base")
                        return@use
                    }
                    if (!resp.isSuccessful) {
                        lastError = IOException("HTTP ${resp.code} from $base")
                        return@use
                    }
                    val body = resp.body?.string().orEmpty()
                    if (body.isBlank()) {
                        lastError = IOException("Empty projects-tree response from $base")
                        return@use
                    }
                    val parsed = parseProjectsTreeSnapshot(body)
                    activeBaseUrl = base
                    return@withContext Result.success(ProjectsTreeFetchResult(parsed, base))
                }
            } catch (ex: Exception) {
                lastError = ex
            }
        }
        Result.failure(lastError)
    }

    /**
     * Fetches captured frames (newest-first) + full Mini-Map strictly on demand and read-only.
     * Supports `_map.md` captures, arbitrary markdown part captures, file anchor-line jumps,
     * and Mini-Map window offsets without EVER altering the Web UI session state.
     */
    suspend fun fetchRecentCaptures(
        targetSessionId: String?,
        target: CaptureBrowseTarget = CaptureBrowseTarget(),
        limit: Int = 36,
        fallbackBundleId: String = "",
        fallbackMapFileName: String = ""
    ): Result<CapturesFetchResult> = withContext(Dispatchers.IO) {
        val effLimit = limit.coerceIn(1, 80)
        val effSid = targetSessionId?.trim().takeIf { !it.isNullOrBlank() } ?: "default"
        val candidates = buildOrderedCandidates()
        var lastError: Exception = IOException("No reachable Rehydrate server")

        val queryParams = buildString {
            append("?target_session_id=").append(URLEncoder.encode(effSid, "UTF-8"))
            append("&limit=").append(effLimit)
            if (target.offset > 0) append("&offset=").append(target.offset)
            if (target.source.isNotBlank() && target.source != "auto") {
                append("&source=").append(URLEncoder.encode(target.source, "UTF-8"))
            }
            if (target.projectId.isNotBlank()) {
                append("&project_id=").append(URLEncoder.encode(target.projectId, "UTF-8"))
            }
            if (target.bundleId.isNotBlank()) {
                append("&bundle_id=").append(URLEncoder.encode(target.bundleId, "UTF-8"))
            }
            if (target.mapFileName.isNotBlank()) {
                append("&map_file_name=").append(URLEncoder.encode(target.mapFileName, "UTF-8"))
            }
            if (target.anchorLine != null && target.anchorLine > 0) {
                append("&anchor_line=").append(target.anchorLine)
            }
            if (target.anchorPage != null && target.anchorPage > 0) {
                append("&anchor_page=").append(target.anchorPage)
            }
        }

        for (base in candidates) {
            try {
                val url = "$base/api/monitor/recent-captures$queryParams"
                val req = Request.Builder()
                    .url(url)
                    .header("X-Rehydrate-Session", effSid)
                    .get()
                    .build()

                capturesHttpClient.newCall(req).execute().use { resp ->
                    if (resp.code == 404) {
                        val fallback = if (target.source == "map") {
                            fetchLegacyMapFramesFallback(
                                base = base,
                                sessionId = effSid,
                                bundleId = target.bundleId.ifBlank { fallbackBundleId },
                                mapFileName = target.mapFileName.ifBlank { fallbackMapFileName },
                                limit = effLimit,
                                offset = target.offset,
                                anchorLine = target.anchorLine
                            )
                        } else {
                            fetchLegacyFramesFallback(base, effSid, effLimit)
                        }
                        if (fallback != null) {
                            activeBaseUrl = base
                            return@withContext Result.success(CapturesFetchResult(fallback, base))
                        }
                        lastError = IOException("HTTP 404 from $base")
                        return@use
                    }
                    if (!resp.isSuccessful) {
                        lastError = IOException("HTTP ${resp.code} from $base")
                        return@use
                    }
                    val body = resp.body?.string().orEmpty()
                    if (body.isBlank()) {
                        lastError = IOException("Empty captures response from $base")
                        return@use
                    }
                    val parsed = parseRecentCapturesSnapshot(body)
                    // Compatibility rescue when running against an older backend process that
                    // ignores `source=map` / returns 0 frames while `_map.md` frames exist!
                    val effectiveBid = target.bundleId.ifBlank { parsed.bundleId }.ifBlank { fallbackBundleId }
                    val effectiveMfn = target.mapFileName.ifBlank { parsed.mapFileName }.ifBlank { fallbackMapFileName }
                    val needsMapFallback = (
                        (target.source == "map" && !parsed.isMapCaptures) ||
                            (parsed.frames.isEmpty() && target.source != "part" && effectiveBid.isNotBlank())
                        )
                    if (needsMapFallback && effectiveBid.isNotBlank()) {
                        val mapSnap = fetchLegacyMapFramesFallback(
                            base = base,
                            sessionId = effSid,
                            bundleId = effectiveBid,
                            mapFileName = effectiveMfn,
                            limit = effLimit,
                            offset = target.offset,
                            anchorLine = target.anchorLine
                        )
                        if (mapSnap != null && mapSnap.frames.isNotEmpty()) {
                            activeBaseUrl = base
                            return@withContext Result.success(CapturesFetchResult(mapSnap, base))
                        }
                    }
                    activeBaseUrl = base
                    return@withContext Result.success(CapturesFetchResult(parsed, base))
                }
            } catch (ex: Exception) {
                lastError = ex
            }
        }
        Result.failure(lastError)
    }

    fun getCachedFrameBitmap(cacheKey: String, fullRes: Boolean = false): Bitmap? {
        val cache = if (fullRes) fullResBitmapCache else thumbBitmapCache
        return synchronized(cache) { cache.get(cacheKey) }
    }

    fun clearBitmapCaches() {
        synchronized(thumbBitmapCache) { thumbBitmapCache.evictAll() }
        synchronized(fullResBitmapCache) { fullResBitmapCache.evictAll() }
    }

    suspend fun fetchFrameBitmap(
        baseUrl: String,
        relativeOrFullUrl: String,
        cacheKey: String,
        fullRes: Boolean = false
    ): Bitmap? = withContext(Dispatchers.IO) {
        if (relativeOrFullUrl.isBlank()) return@withContext null
        val cache = if (fullRes) fullResBitmapCache else thumbBitmapCache
        synchronized(cache) { cache.get(cacheKey) }?.let { return@withContext it }

        val fullUrl = when {
            relativeOrFullUrl.startsWith("http://") || relativeOrFullUrl.startsWith("https://") -> relativeOrFullUrl
            else -> {
                val base = baseUrl.trim().ifBlank { activeBaseUrl.trim() }.trimEnd('/')
                if (base.isBlank()) return@withContext null
                val path = if (relativeOrFullUrl.startsWith("/")) relativeOrFullUrl else "/$relativeOrFullUrl"
                "$base$path"
            }
        }

        runCatching {
            val req = Request.Builder().url(fullUrl).get().build()
            imageHttpClient.newCall(req).execute().use { resp ->
                if (!resp.isSuccessful) return@use null
                val bytes = resp.body?.bytes() ?: return@use null
                if (bytes.isEmpty()) return@use null
                val opts = BitmapFactory.Options().apply {
                    inPreferredConfig = if (fullRes) Bitmap.Config.ARGB_8888 else Bitmap.Config.RGB_565
                }
                val bmp = BitmapFactory.decodeByteArray(bytes, 0, bytes.size, opts)
                if (bmp != null) {
                    synchronized(cache) { cache.put(cacheKey, bmp) }
                }
                bmp
            }
        }.getOrNull()
    }

    fun connectWebSocket(
        baseUrl: String,
        sessionId: String,
        onConnected: () -> Unit,
        onEvent: (String) -> Unit,
        onDisconnected: () -> Unit
    ): WebSocket {
        val wsBase = baseUrl
            .trim()
            .trimEnd('/')
            .replaceFirst("https://", "wss://")
            .replaceFirst("http://", "ws://")
        val encodedSid = URLEncoder.encode(sessionId.ifBlank { "default" }, "UTF-8")
        val req = Request.Builder()
            .url("$wsBase/ws?session_id=$encodedSid&lite=1")
            .build()

        return wsClient.newWebSocket(req, object : WebSocketListener() {
            override fun onOpen(webSocket: WebSocket, response: Response) {
                onConnected()
            }

            override fun onMessage(webSocket: WebSocket, text: String) {
                // Zero-allocation event type extraction from the first 256 chars (never parses huge payloads into JSONObject!)
                val head = if (text.length > 256) text.substring(0, 256) else text
                val evType = WS_TYPE_REGEX.find(head)?.groupValues?.getOrNull(1).orEmpty()
                if (evType.isNotBlank() && evType != "pong") {
                    onEvent(evType)
                }
            }

            override fun onClosing(webSocket: WebSocket, code: Int, reason: String) {
                webSocket.close(1000, null)
                onDisconnected()
            }

            override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                onDisconnected()
            }

            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                onDisconnected()
            }
        })
    }

    private fun buildOrderedCandidates(): List<String> {
        val list = LinkedHashSet<String>()
        val active = activeBaseUrl.trim()
        if (active.isNotBlank()) list.add(active)
        list.addAll(MonitorEventStore.getCandidateBaseUrls())
        return list.toList()
    }

    /**
     * Seamless compatibility fallback if the desktop FastAPI backend has not yet restarted
     * to expose `/api/monitor/mobile-dashboard`: combines `/api/sessions` + `/api/monitor/status`.
     */
    private fun fetchLegacyDashboardFallback(base: String, targetSessionId: String?): MobileDashboardSnapshot? = runCatching {
        val sessBody = httpClient.newCall(
            Request.Builder().url("$base/api/sessions").header("X-Rehydrate-Session", "default").get().build()
        ).execute().use { r -> if (r.isSuccessful) r.body?.string().orEmpty() else "" }
        if (sessBody.isBlank()) return@runCatching null

        val sessRoot = JSONObject(sessBody)
        val sessArr = sessRoot.optJSONArray("sessions") ?: JSONArray()
        val sessions = (0 until sessArr.length()).mapNotNull { i ->
            val o = sessArr.optJSONObject(i) ?: return@mapNotNull null
            val running = o.optBoolean("is_any_dag_running", false) || o.optBoolean("capture_loop_running", false)
            SessionSummary(
                sessionId = o.optString("session_id", "default"),
                name = o.optString("name", "Session"),
                description = o.optString("description", ""),
                shortDescription = o.optString("short_description", ""),
                isDefault = o.optBoolean("is_default", false),
                dbBackend = o.optString("db_backend", "sqlite"),
                dbName = o.optString("db_name", ""),
                deviceModel = o.optString("device_model", "pixel_8"),
                projectsCount = o.optInt("projects_count", 0),
                bundlesCount = o.optInt("bundles_count", 0),
                totalParts = o.optInt("total_parts", 0),
                totalFiles = o.optInt("total_files", 0),
                overallCompletionPct = o.optDouble("overall_completion_pct", 0.0),
                capturePct = o.optDouble("capture_pct", 0.0),
                ocrPct = o.optDouble("ocr_pct", 0.0),
                sandboxPct = o.optDouble("sandbox_pct", 0.0),
                status = if (running) "RUNNING" else o.optString("phase", "IDLE"),
                isRunning = running,
                projectId = o.optString("active_project_id", ""),
                projectName = o.optString("active_project_name", "").ifBlank { "No Project" },
                runningGroupCodes = parseStringList(o.optJSONArray("running_group_codes")),
                wsConnections = o.optInt("ws_connections", 0),
                activityLabel = if (running) "Running" else "Standby",
                activityHeadline = o.optString("status_message", ""),
                currentLine = o.optInt("line_count", 0),
                lastActiveAt = o.optString("last_active_at", "")
            )
        }

        val chosenSid = targetSessionId?.takeIf { sid -> sessions.any { it.sessionId == sid } }
            ?: sessions.firstOrNull { it.isRunning }?.sessionId
            ?: sessions.firstOrNull()?.sessionId
            ?: "default"

        val monBody = httpClient.newCall(
            Request.Builder().url("$base/api/monitor/status").header("X-Rehydrate-Session", chosenSid).get().build()
        ).execute().use { r -> if (r.isSuccessful) r.body?.string().orEmpty() else "" }

        val monRoot = if (monBody.isNotBlank()) JSONObject(monBody) else JSONObject()
        val ev = monRoot.optJSONObject("evaluation") ?: JSONObject()
        val selSummary = sessions.firstOrNull { it.sessionId == chosenSid }
        val fn = ev.optString("active_file_name", "")
        val ext = fn.substringAfterLast('.', "").let { if (it.isNotBlank() && fn.contains('.')) ".$it" else "" }
        val typeLbl = if (ext.isNotBlank()) "$ext · ${ext.removePrefix(".").uppercase()}" else ""
        val curLn = ev.optInt("current_bottom_line", ev.optInt("frontier_line", 0))
        val totLn = ev.optInt("target_total_lines", 0)

        val statusVal = ev.optString("status", selSummary?.status ?: "IDLE")
        val isHaltedLegacy = ev.optBoolean("pipeline_halted", false) ||
            ev.optBoolean("is_halted", false) ||
            statusVal.equals("HALTED", ignoreCase = true) ||
            statusVal.equals("ERROR", ignoreCase = true) ||
            ev.optString("stall_source", "").equals("pipeline_halted", ignoreCase = true)

        val detail = SessionDetail(
            sessionId = chosenSid,
            sessionName = selSummary?.name ?: "Primary Session",
            description = selSummary?.description.orEmpty(),
            shortDescription = selSummary?.shortDescription.orEmpty(),
            dbBackend = selSummary?.dbBackend ?: "sqlite",
            dbName = selSummary?.dbName.orEmpty(),
            deviceModel = selSummary?.deviceModel ?: "pixel_8",
            projectsCount = selSummary?.projectsCount ?: 0,
            bundlesCount = selSummary?.bundlesCount ?: 0,
            totalPartsCount = selSummary?.totalParts ?: 0,
            totalFilesCount = selSummary?.totalFiles ?: 0,
            overallCompletionPct = selSummary?.overallCompletionPct ?: 0.0,
            capturePct = selSummary?.capturePct ?: 0.0,
            ocrPct = selSummary?.ocrPct ?: 0.0,
            sandboxPct = selSummary?.sandboxPct ?: 0.0,
            isDefault = selSummary?.isDefault ?: (chosenSid == "default"),
            wsConnections = selSummary?.wsConnections ?: 0,
            runningGroupCodes = selSummary?.runningGroupCodes ?: emptyList(),
            status = if (isHaltedLegacy) "HALTED" else statusVal,
            isRunning = ev.optBoolean("is_running", selSummary?.isRunning ?: false),
            isStalled = ev.optBoolean("stall_detected", false) || isHaltedLegacy,
            isHalted = isHaltedLegacy,
            severity = ev.optString("severity", if (isHaltedLegacy) "critical" else "normal"),
            haltedNodeId = ev.optString("halted_node_id", ""),
            haltedNodeLabel = ev.optString("halted_node_label", ev.optString("active_node_label", "")),
            haltError = ev.optString("halt_error", ev.optString("root_cause", "")),
            haltActionRequired = ev.optString("halt_action_required", ""),
            projectId = ev.optString("project_id", selSummary?.projectId ?: ""),
            projectName = ev.optString("project_name", selSummary?.projectName ?: ""),
            partNumber = ev.optInt("part_number", 1),
            totalParts = ev.optInt("total_parts", 1),
            partLabel = ev.optString("part_label", ""),
            partFileName = ev.optString("part_file_name", ""),
            lineLabel = ev.optString("line_label", ""),
            capturedFramesCount = ev.optInt("captured_frames_count", 0),
            verifiedLinesCount = ev.optInt("verified_lines_count", 0),
            stallSource = ev.optString("stall_source", "none"),
            stallReason = ev.optString("stall_reason", ""),
            rootCause = ev.optString("root_cause", ""),
            delaySeconds = ev.optDouble("delay_seconds", 0.0),
            captureIdleSeconds = ev.optDouble("capture_idle_seconds", 0.0),
            processIdleSeconds = ev.optDouble("process_idle_seconds", 0.0),
            lastResolutionSummary = ev.optString("last_resolution_summary", ""),
            lastResolutionAtIso = ev.optString("last_resolution_at_iso", ""),
            mapSummary = ev.optString("map_summary", ""),
            activity = ActivitySnapshot(
                kind = if (ev.optBoolean("is_running", false)) "PART_CAPTURE" else "IDLE",
                label = if (ev.optBoolean("is_running", false)) "Live Pipeline" else "Standby",
                headline = ev.optString("active_group_stage", "").ifBlank { selSummary?.activityHeadline ?: "Ready" },
                subjectFile = ev.optString("part_file_name", fn),
                topLine = ev.optInt("current_top_line", 0),
                bottomLine = ev.optInt("current_bottom_line", 0),
                currentLine = curLn,
                totalLines = totLn,
                percent = ev.optDouble("completion_percent", 0.0).toInt(),
                currentPage = ev.optInt("current_page", 0),
                stageDetail = ev.optString("active_group_stage", ""),
                dagNodeLabel = ev.optString("active_node_label", "Standby")
            ),
            fileAtLine = MappedFileAtLine(
                fileName = fn,
                filePath = ev.optString("active_file_path", fn),
                extension = ext,
                fileType = typeLbl,
                typeLabel = typeLbl,
                matchSource = if (fn.isNotBlank()) "map_index" else "none"
            )
        )

        val recentArr = monRoot.optJSONArray("recent_alerts") ?: JSONArray()
        val notifs = (0 until recentArr.length()).mapNotNull { i ->
            val o = recentArr.optJSONObject(i) ?: return@mapNotNull null
            val tsIso = o.optString("timestamp_iso", "")
            val title = o.optString("title", "")
            val kind = o.optString("event_kind", "progress")
            NotificationRecord(
                id = "leg_${tsIso}_${kind}_${title.hashCode()}",
                timestampIso = tsIso,
                timestampMs = parseIsoToEpochMs(tsIso),
                eventKind = kind,
                title = title,
                message = o.optString("message", ""),
                rootCause = o.optString("root_cause", ""),
                resolutionSummary = o.optString("resolution_summary", ""),
                stallSource = o.optString("stall_source", ""),
                delaySeconds = o.optInt("delay_seconds", 0),
                downtimeSeconds = o.optInt("downtime_seconds", 0),
                isTest = o.optBoolean("is_test", false),
                source = "backend",
                bundleId = o.optString("bundle_id", ""),
                projectId = o.optString("project_id", ""),
                mapFileName = o.optString("map_file_name", ""),
                mapPage = o.optInt("map_page", 0),
                mapLine = o.optInt("map_line", 0),
                partNumber = o.optInt("part_number", 0),
                partFileName = o.optString("part_file_name", ""),
                partLine = o.optInt("part_line", 0)
            )
        }

        MobileDashboardSnapshot(
            backendUrl = base,
            activeSessionCount = sessions.size,
            runningSessionCount = sessions.count { it.isRunning },
            stalledSessionCount = if (detail.isStalled) 1 else 0,
            selectedSessionId = chosenSid,
            sessions = sessions,
            selectedSession = detail,
            notifications = notifs
        )
    }.getOrNull()

    private fun parseDashboardSnapshot(raw: String): MobileDashboardSnapshot {
        val root = JSONObject(raw)
        val sessionsArr = root.optJSONArray("sessions") ?: JSONArray()
        val sessions = (0 until sessionsArr.length()).mapNotNull { i ->
            val o = sessionsArr.optJSONObject(i) ?: return@mapNotNull null
            SessionSummary(
                sessionId = o.optString("session_id", "default"),
                name = o.optString("name", "Session"),
                description = o.optString("description", ""),
                shortDescription = o.optString("short_description", ""),
                isDefault = o.optBoolean("is_default", false),
                dbBackend = o.optString("db_backend", "sqlite"),
                dbName = o.optString("db_name", ""),
                deviceModel = o.optString("device_model", "pixel_8"),
                projectsCount = o.optInt("projects_count", 0),
                bundlesCount = o.optInt("bundles_count", 0),
                totalParts = o.optInt("total_parts", 0),
                totalFiles = o.optInt("total_files", 0),
                overallCompletionPct = o.optDouble("overall_completion_pct", 0.0),
                capturePct = o.optDouble("capture_pct", 0.0),
                ocrPct = o.optDouble("ocr_pct", 0.0),
                sandboxPct = o.optDouble("sandbox_pct", 0.0),
                status = o.optString("status", "IDLE"),
                isRunning = o.optBoolean("is_running", false),
                isStalled = o.optBoolean("is_stalled", false),
                isHalted = o.optBoolean("is_halted", false) || o.optString("status", "").equals("HALTED", ignoreCase = true),
                severity = o.optString("severity", "normal"),
                haltedNodeLabel = o.optString("halted_node_label", ""),
                haltError = o.optString("halt_error", ""),
                projectId = o.optString("project_id", ""),
                projectName = o.optString("project_name", ""),
                partLabel = o.optString("part_label", ""),
                partFileName = o.optString("part_file_name", ""),
                runningGroupCodes = parseStringList(o.optJSONArray("running_group_codes")),
                wsConnections = o.optInt("ws_connections", 0),
                activityKind = o.optString("activity_kind", "IDLE"),
                activityLabel = o.optString("activity_label", "Standby"),
                activityHeadline = o.optString("activity_headline", ""),
                currentLine = o.optInt("current_line", 0),
                totalLines = o.optInt("total_lines", 0),
                percent = o.optInt("percent", 0),
                activeFileName = o.optString("active_file_name", ""),
                activeFileType = o.optString("active_file_type", ""),
                activeFileSkipped = o.optBoolean("active_file_skipped", false),
                dagNodeLabel = o.optString("dag_node_label", "Standby"),
                stallReason = o.optString("stall_reason", ""),
                delaySeconds = o.optDouble("delay_seconds", 0.0),
                lastActiveAt = o.optString("last_active_at", "")
            )
        }

        val selObj = root.optJSONObject("selected_session")
        val selectedSession = if (selObj != null) parseSessionDetail(selObj) else SessionDetail()

        val notifArr = root.optJSONArray("notifications") ?: JSONArray()
        val notifications = (0 until notifArr.length()).mapNotNull { i ->
            val o = notifArr.optJSONObject(i) ?: return@mapNotNull null
            val tsIso = o.optString("timestamp_iso", "")
            val tsMs = parseIsoToEpochMs(tsIso)
            val title = o.optString("title", "")
            val msg = o.optString("message", "")
            val kind = o.optString("event_kind", "progress")
            NotificationRecord(
                id = "be_${tsIso}_${kind}_${title.hashCode()}",
                timestampIso = tsIso,
                timestampMs = tsMs,
                eventKind = kind,
                title = title,
                message = msg,
                rootCause = o.optString("root_cause", ""),
                resolutionSummary = o.optString("resolution_summary", ""),
                severity = o.optString("severity", if (kind == "pipeline_halted") "critical" else "normal"),
                actionRequired = o.optString("action_required", ""),
                sessionId = o.optString("session_id", "default"),
                sessionName = o.optString("session_name", "Primary Session"),
                projectName = o.optString("project_name", ""),
                partLabel = o.optString("part_label", ""),
                fileName = o.optString("file_name", ""),
                fileType = o.optString("file_type", ""),
                lineLabel = o.optString("line_label", ""),
                dagNode = o.optString("dag_node", ""),
                activityHeadline = o.optString("activity_headline", ""),
                stallSource = o.optString("stall_source", ""),
                delaySeconds = o.optInt("delay_seconds", 0),
                downtimeSeconds = o.optInt("downtime_seconds", 0),
                isTest = o.optBoolean("is_test", false),
                source = "backend",
                bundleId = o.optString("bundle_id", ""),
                projectId = o.optString("project_id", ""),
                mapFileName = o.optString("map_file_name", ""),
                mapPage = o.optInt("map_page", 0),
                mapLine = o.optInt("map_line", 0),
                partNumber = o.optInt("part_number", 0),
                partFileName = o.optString("part_file_name", ""),
                partLine = o.optInt("part_line", 0)
            )
        }

        val primObj = root.optJSONObject("primary_device")
        val secObj = root.optJSONObject("secondary_device")

        return MobileDashboardSnapshot(
            serverTimeIso = root.optString("server_time_iso", ""),
            backendUrl = root.optString("backend_url", ""),
            wsLiteSupported = root.optBoolean("ws_lite_supported", false),
            activeSessionCount = root.optInt("active_session_count", sessions.size),
            runningSessionCount = root.optInt("running_session_count", sessions.count { it.isRunning }),
            stalledSessionCount = root.optInt("stalled_session_count", sessions.count { it.isStalled }),
            haltedSessionCount = root.optInt("halted_session_count", sessions.count { it.isHalted }),
            selectedSessionId = root.optString("selected_session_id", selectedSession.sessionId),
            sessions = sessions,
            selectedSession = selectedSession,
            notifications = notifications,
            primaryDeviceSerial = primObj?.optString("serial", "").orEmpty(),
            secondaryDeviceModel = secObj?.optString("model", "").orEmpty()
        )
    }

    private fun parseSessionDetail(o: JSONObject): SessionDetail {
        val actObj = o.optJSONObject("activity") ?: JSONObject()
        val falObj = o.optJSONObject("file_at_line") ?: JSONObject()
        val mapObj = o.optJSONObject("map_info") ?: JSONObject()

        val dagArr = o.optJSONArray("dag_groups") ?: JSONArray()
        val dagGroups = (0 until dagArr.length()).mapNotNull { i ->
            val g = dagArr.optJSONObject(i) ?: return@mapNotNull null
            DagGroupStatus(
                id = g.optString("id", ""),
                code = g.optString("code", ""),
                label = g.optString("label", ""),
                status = g.optString("status", "idle"),
                percent = g.optInt("percent", 0),
                stage = g.optString("stage", "")
            )
        }

        val mfArr = o.optJSONArray("mapped_files") ?: JSONArray()
        val mappedFiles = (0 until mfArr.length()).mapNotNull { i ->
            val f = mfArr.optJSONObject(i) ?: return@mapNotNull null
            val idxVal = f.optInt("index", i + 1)
            val fSkipped = f.optBoolean("skipped", false) ||
                f.optString("verification_status", "").equals("skipped", ignoreCase = true)
            val fAutoMaster = f.optBoolean("auto_skipped_master", false) ||
                f.optString("change_status", "").equals("unchanged_master_match", ignoreCase = true)
            MappedPartFile(
                index = idxVal,
                fileNumber = f.optInt("file_number", idxVal),
                fileName = f.optString("file_name", ""),
                filePath = f.optString("file_path", ""),
                extension = f.optString("extension", ""),
                fileType = f.optString("file_type", ""),
                typeLabel = f.optString("type_label", ""),
                category = f.optString("category", "other"),
                startLine = f.optInt("start_line", 0),
                endLine = f.optInt("end_line", 0),
                declaredLines = f.optInt("declared_lines", 0),
                declaredBytes = f.optInt("declared_bytes", 0),
                declaredChars = f.optInt("declared_chars", 0),
                skipped = fSkipped,
                autoSkippedMaster = fAutoMaster,
                skipReason = f.optString("skip_reason", ""),
                verificationStatus = f.optString("verification_status", if (fSkipped) "skipped" else "pending"),
                isActive = f.optBoolean("is_active", false)
            )
        }

        val auditPassedVal = if (mapObj.has("audit_passed") && !mapObj.isNull("audit_passed")) {
            mapObj.optBoolean("audit_passed")
        } else {
            null
        }

        return SessionDetail(
            sessionId = o.optString("session_id", "default"),
            sessionName = o.optString("session_name", "Primary Session"),
            description = o.optString("description", ""),
            shortDescription = o.optString("short_description", ""),
            dbBackend = o.optString("db_backend", "sqlite"),
            dbName = o.optString("db_name", ""),
            deviceModel = o.optString("device_model", "pixel_8"),
            projectsCount = o.optInt("projects_count", 0),
            bundlesCount = o.optInt("bundles_count", 0),
            totalPartsCount = o.optInt("total_parts", 0),
            totalFilesCount = o.optInt("total_files", 0),
            overallCompletionPct = o.optDouble("overall_completion_pct", 0.0),
            capturePct = o.optDouble("capture_pct", 0.0),
            ocrPct = o.optDouble("ocr_pct", 0.0),
            sandboxPct = o.optDouble("sandbox_pct", 0.0),
            isDefault = o.optBoolean("is_default", false),
            wsConnections = o.optInt("ws_connections", 0),
            runningGroupCodes = parseStringList(o.optJSONArray("running_group_codes")),
            status = o.optString("status", "IDLE"),
            isRunning = o.optBoolean("is_running", false),
            isStalled = o.optBoolean("is_stalled", false),
            isHalted = o.optBoolean("is_halted", false) || o.optString("status", "").equals("HALTED", ignoreCase = true),
            severity = o.optString("severity", "normal"),
            haltedNodeId = o.optString("halted_node_id", ""),
            haltedNodeLabel = o.optString("halted_node_label", ""),
            haltError = o.optString("halt_error", ""),
            haltActionRequired = o.optString("halt_action_required", ""),
            pinLockoutActive = o.optBoolean("pin_lockout_active", false),
            waitingForManualPinResolution = o.optBoolean("waiting_for_manual_pin_resolution", false),
            canRetryContinueDag = o.optBoolean("can_retry_continue_dag", false),
            projectId = o.optString("project_id", ""),
            bundleId = o.optString("bundle_id", mapObj.optString("bundle_id", "")),
            projectName = o.optString("project_name", ""),
            partNumber = o.optInt("part_number", 1),
            totalParts = o.optInt("total_parts", 1),
            partLabel = o.optString("part_label", ""),
            partFileName = o.optString("part_file_name", ""),
            lineLabel = o.optString("line_label", ""),
            capturedFramesCount = o.optInt("captured_frames_count", 0),
            verifiedLinesCount = o.optInt("verified_lines_count", 0),
            executionMode = o.optString("execution_mode", ""),
            stallSource = o.optString("stall_source", "none"),
            stallReason = o.optString("stall_reason", ""),
            rootCause = o.optString("root_cause", ""),
            delaySeconds = o.optDouble("delay_seconds", 0.0),
            captureIdleSeconds = o.optDouble("capture_idle_seconds", 0.0),
            processIdleSeconds = o.optDouble("process_idle_seconds", 0.0),
            resolutionBanner = o.optString("resolution_banner", ""),
            lastResolutionSummary = o.optString("last_resolution_summary", ""),
            lastResolutionAtIso = o.optString("last_resolution_at_iso", ""),
            mapSummary = o.optString("map_summary", ""),
            activity = ActivitySnapshot(
                kind = actObj.optString("kind", "IDLE"),
                label = actObj.optString("label", "Standby"),
                headline = actObj.optString("headline", ""),
                subjectFile = actObj.optString("subject_file", ""),
                topLine = actObj.optInt("top_line", 0),
                bottomLine = actObj.optInt("bottom_line", 0),
                currentLine = actObj.optInt("current_line", 0),
                totalLines = actObj.optInt("total_lines", 0),
                percent = actObj.optInt("percent", 0),
                currentPage = actObj.optInt("current_page", 0),
                totalPages = actObj.optInt("total_pages", 0),
                stageDetail = actObj.optString("stage_detail", ""),
                dagGroupCode = actObj.optString("dag_group_code", ""),
                dagNodeLabel = actObj.optString("dag_node_label", "Standby")
            ),
            fileAtLine = parseMappedFileAtLine(falObj, mappedFiles.size),
            mapInfo = MapMetadataInfo(
                bundleId = mapObj.optString("bundle_id", o.optString("bundle_id", "")),
                mapFileName = mapObj.optString("map_file_name", ""),
                mapEofTotalLines = mapObj.optInt("map_eof_total_lines", 0),
                mapFramesCaptured = mapObj.optInt("map_frames_captured", 0),
                liveCapturing = mapObj.optBoolean("live_capturing", false),
                auditPassed = auditPassedVal,
                auditPct = mapObj.optInt("audit_pct", 0),
                totalParts = mapObj.optInt("total_parts", 1),
                totalFilesInPart = mapObj.optInt("total_files_in_part", 0),
                skippedFilesCount = mapObj.optInt("skipped_files_count", mappedFiles.count { it.skipped }),
                expectedPartLines = mapObj.optInt("expected_part_lines", 0)
            ),
            dagGroups = dagGroups,
            textCaptureHealth = parseTextCaptureHealth(o.optJSONObject("text_capture_health")),
            latestCapture = parseLatestCapturePreview(o.optJSONObject("latest_capture")),
            mappedFilesTotal = o.optInt("mapped_files_total", mappedFiles.size),
            skippedFilesCount = o.optInt("skipped_files_count", mappedFiles.count { it.skipped }),
            mappedFiles = mappedFiles
        )
    }

    private fun parseMappedFileAtLine(falObj: JSONObject?, fallbackTotalFiles: Int = 0): MappedFileAtLine {
        if (falObj == null) return MappedFileAtLine()
        val fSkipped = falObj.optBoolean("skipped", false) ||
            falObj.optString("verification_status", "").equals("skipped", ignoreCase = true)
        val matchSrc = falObj.optString("match_source", "none")
        val fName = falObj.optString("file_name", "")
        val defaultCanSkip = fName.isNotBlank() && matchSrc !in setOf("map_markdown", "part_markdown", "none")
        return MappedFileAtLine(
            fileNumber = falObj.optInt("file_number", falObj.optInt("file_index", 0)),
            fileName = fName,
            filePath = falObj.optString("file_path", ""),
            extension = falObj.optString("extension", ""),
            fileType = falObj.optString("file_type", ""),
            typeLabel = falObj.optString("type_label", ""),
            category = falObj.optString("category", "other"),
            startLine = falObj.optInt("start_line", 0),
            endLine = falObj.optInt("end_line", 0),
            fileLineOffset = falObj.optInt("file_line_offset", 0),
            declaredLines = falObj.optInt("declared_lines", 0),
            declaredBytes = falObj.optInt("declared_bytes", 0),
            declaredChars = falObj.optInt("declared_chars", 0),
            fileIndex = falObj.optInt("file_index", 0),
            totalFilesInPart = falObj.optInt("total_files_in_part", fallbackTotalFiles),
            skipped = fSkipped,
            skipReason = falObj.optString("skip_reason", ""),
            verificationStatus = falObj.optString("verification_status", if (fSkipped) "skipped" else "pending"),
            canSkip = if (falObj.has("can_skip")) falObj.optBoolean("can_skip", defaultCanSkip) else defaultCanSkip,
            nextFileName = falObj.optString("next_file_name", ""),
            nextStartLine = falObj.optInt("next_start_line", 0),
            allRemainingSkipped = falObj.optBoolean("all_remaining_skipped", false),
            matchSource = matchSrc
        )
    }

    private fun parseLatestCapturePreview(o: JSONObject?): LatestCapturePreview? {
        if (o == null) return null
        val fid = o.optString("frame_id", "").trim()
        if (fid.isBlank()) return null
        return LatestCapturePreview(
            frameId = fid,
            pageIndex = o.optInt("page_index", 0),
            topLine = o.optInt("top_line", 0),
            bottomLine = o.optInt("bottom_line", 0),
            createdAt = o.optString("created_at", ""),
            isMapFrame = o.optBoolean("is_map_frame", false),
            liveCapturing = o.optBoolean("live_capturing", false),
            mapFileName = o.optString("map_file_name", ""),
            totalFramesCount = o.optInt("total_frames_count", 0),
            thumbnailUrl = o.optString("thumbnail_url", "/api/frames/$fid/thumbnail?w=480&h=270&q=78&fmt=webp"),
            imageUrl = o.optString("image_url", "/api/frames/$fid/image")
        )
    }

    private fun parseTextCaptureHealth(o: JSONObject?): TextCaptureHealth {
        if (o == null) return TextCaptureHealth()
        val overlapRows = if (o.has("wrap_overlap_rows") && !o.isNull("wrap_overlap_rows")) {
            o.optInt("wrap_overlap_rows")
        } else {
            null
        }
        return TextCaptureHealth(
            status = o.optString("status", "idle"),
            isCapturingText = o.optBoolean("is_capturing_text", true),
            trackingMode = o.optString("tracking_mode", "idle"),
            lineTrackingOk = o.optBoolean("line_tracking_ok", true),
            wrapTrackingOk = o.optBoolean("wrap_tracking_ok", true),
            issueCode = o.optString("issue_code", "none"),
            summary = o.optString("summary", ""),
            gapCount = o.optInt("gap_count", 0),
            frozenCount = o.optInt("frozen_count", 0),
            emptyTextCount = o.optInt("empty_text_count", 0),
            wrapOverlapLossCount = o.optInt("wrap_overlap_loss_count", 0),
            framesChecked = o.optInt("frames_checked", 0),
            latestLineRange = o.optString("latest_line_range", ""),
            wrapPlaceStamp = o.optString("wrap_place_stamp", ""),
            wrapTopAnchor = o.optString("wrap_top_anchor", ""),
            wrapBottomAnchor = o.optString("wrap_bottom_anchor", ""),
            wrapOverlapRows = overlapRows,
            affectedFrameIds = parseStringList(o.optJSONArray("affected_frame_ids")),
            latestFrameNotCapturing = o.optBoolean("latest_frame_not_capturing", false)
        )
    }

    private fun parsePhaseMetric(o: JSONObject?): PhaseProgressMetric {
        if (o == null) return PhaseProgressMetric()
        return PhaseProgressMetric(
            pct = o.optDouble("pct", 0.0),
            completed = o.optInt("completed", 0),
            total = o.optInt("total", 0),
            framesCount = o.optInt("frames_count", 0),
            recreated = o.optInt("recreated", 0),
            matched = o.optBoolean("matched", false),
            status = o.optString("status", "pending")
        )
    }

    private fun parseHierarchyPhases(o: JSONObject?): HierarchyPhases {
        if (o == null) return HierarchyPhases()
        return HierarchyPhases(
            imageCapture = parsePhaseMetric(o.optJSONObject("image_capture")),
            ocrInspect = parsePhaseMetric(o.optJSONObject("ocr_inspect")),
            sandboxIde = parsePhaseMetric(o.optJSONObject("sandbox_ide"))
        )
    }

    private fun parseIntMap(o: JSONObject?): Map<String, Int> {
        if (o == null) return emptyMap()
        val out = LinkedHashMap<String, Int>()
        val keys = o.keys()
        while (keys.hasNext()) {
            val k = keys.next()
            out[k] = o.optInt(k, 0)
        }
        return out
    }

    private fun parseProjectsTreeSnapshot(raw: String): ProjectsTreeSnapshot {
        val root = JSONObject(raw)
        val bArr = root.optJSONArray("bundles") ?: JSONArray()
        val bundles = (0 until bArr.length()).mapNotNull { bi ->
            val bo = bArr.optJSONObject(bi) ?: return@mapNotNull null
            val mfObj = bo.optJSONObject("map_file")
            val auditPassed = if (mfObj != null && mfObj.has("audit_passed") && !mfObj.isNull("audit_passed")) {
                mfObj.optBoolean("audit_passed")
            } else null
            val mapNode = ProjectMapNode(
                bundleId = mfObj?.optString("bundle_id", bo.optString("bundle_id", "")).orEmpty(),
                bundleName = mfObj?.optString("bundle_name", bo.optString("bundle_name", "")).orEmpty(),
                mapFileName = mfObj?.optString("map_file_name", "").orEmpty(),
                mapFramesCount = mfObj?.optInt("map_frames_count", bo.optInt("map_frames_count", 0)) ?: 0,
                mapEofTotalLines = mfObj?.optInt("map_eof_total_lines", 0) ?: 0,
                auditPassed = auditPassed,
                auditPct = mfObj?.optInt("audit_pct", 0) ?: 0
            )
            val pArr = bo.optJSONArray("parts") ?: JSONArray()
            val parts = (0 until pArr.length()).mapNotNull { pi ->
                val po = pArr.optJSONObject(pi) ?: return@mapNotNull null
                val fArr = po.optJSONArray("files") ?: JSONArray()
                val files = (0 until fArr.length()).mapNotNull { fi ->
                    val fo = fArr.optJSONObject(fi) ?: return@mapNotNull null
                    val idxVal = fo.optInt("index", fi + 1)
                    val fSkipped = fo.optBoolean("skipped", false) ||
                        fo.optString("verification_status", "").equals("skipped", ignoreCase = true)
                    val fAutoMaster = fo.optBoolean("auto_skipped_master", false) ||
                        fo.optString("change_status", "").equals("unchanged_master_match", ignoreCase = true)
                    val synValid = if (fo.has("syntax_valid") && !fo.isNull("syntax_valid")) {
                        fo.optBoolean("syntax_valid")
                    } else null
                    val verSt = fo.optString("verification_status", if (fSkipped) "skipped" else "pending")
                    MappedPartFile(
                        index = idxVal,
                        fileNumber = fo.optInt("file_number", idxVal),
                        fileName = fo.optString("file_name", ""),
                        filePath = fo.optString("file_path", ""),
                        dirPath = fo.optString("dir_path", ""),
                        extension = fo.optString("extension", ""),
                        fileType = fo.optString("file_type", ""),
                        typeLabel = fo.optString("type_label", ""),
                        category = fo.optString("category", "other"),
                        tuningProfile = fo.optString("tuning_profile", ""),
                        startLine = fo.optInt("start_line", 0),
                        endLine = fo.optInt("end_line", 0),
                        declaredLines = fo.optInt("declared_lines", 0),
                        declaredBytes = fo.optInt("declared_bytes", 0),
                        declaredChars = fo.optInt("declared_chars", 0),
                        ocrLines = fo.optInt("ocr_lines", 0),
                        ocrBytes = fo.optInt("ocr_bytes", 0),
                        ocrChars = fo.optInt("ocr_chars", 0),
                        sandboxLines = fo.optInt("sandbox_lines", 0),
                        sandboxBytes = fo.optInt("sandbox_bytes", 0),
                        markersPaired = fo.optBoolean("markers_paired", false),
                        syntaxValid = synValid,
                        accuracyPct = fo.optDouble("accuracy_pct", 0.0),
                        skipped = fSkipped,
                        autoSkippedMaster = fAutoMaster,
                        skipReason = fo.optString("skip_reason", ""),
                        verificationStatus = verSt,
                        swarmStatus = fo.optString("swarm_status", verSt),
                        mismatchReasons = parseStringList(fo.optJSONArray("mismatch_reasons")),
                        isActive = fo.optBoolean("is_active", false),
                        overallPct = fo.optDouble("overall_pct", 0.0),
                        phases = parseHierarchyPhases(fo.optJSONObject("phases"))
                    )
                }
                ProjectPartNode(
                    projectId = po.optString("project_id", ""),
                    bundleId = po.optString("bundle_id", bo.optString("bundle_id", "")),
                    partNumber = po.optInt("part_number", pi + 1),
                    totalParts = po.optInt("total_parts", pArr.length().coerceAtLeast(1)),
                    partFileName = po.optString("part_file_name", ""),
                    status = po.optString("status", "idle"),
                    isActiveInSession = po.optBoolean("is_active_in_session", false),
                    frameCount = po.optInt("frame_count", 0),
                    targetTotalLines = po.optInt("target_total_lines", 0),
                    verifiedLinesCount = po.optInt("verified_lines_count", 0),
                    declaredBytes = po.optInt("declared_bytes", files.sumOf { it.declaredBytes }),
                    declaredChars = po.optInt("declared_chars", files.sumOf { it.declaredChars }),
                    filesCount = po.optInt("files_count", files.size),
                    matchedFilesCount = po.optInt("matched_files_count", files.count { it.verificationStatus in setOf("matched", "verified") }),
                    mismatchFilesCount = po.optInt("mismatch_files_count", files.count { it.verificationStatus == "mismatch" }),
                    skippedFilesCount = po.optInt("skipped_files_count", files.count { it.skipped }),
                    directoriesCount = po.optInt("directories_count", 0),
                    overallPct = po.optDouble("overall_pct", 0.0),
                    phases = parseHierarchyPhases(po.optJSONObject("phases")),
                    files = files
                )
            }
            ProjectBundleNode(
                bundleId = bo.optString("bundle_id", "bundle_$bi"),
                bundleName = bo.optString("bundle_name", "Project"),
                isActiveInSession = bo.optBoolean("is_active_in_session", false),
                overallPct = bo.optDouble("overall_pct", 0.0),
                phases = parseHierarchyPhases(bo.optJSONObject("phases")),
                totalParts = bo.optInt("total_parts", parts.size),
                createdParts = bo.optInt("created_parts", parts.count { it.projectId.isNotBlank() }),
                completedParts = bo.optInt("completed_parts", parts.count { it.overallPct >= 99.5 }),
                totalFiles = bo.optInt("total_files", 0),
                matchedFilesCount = bo.optInt("matched_files_count", parts.sumOf { it.matchedFilesCount }),
                mismatchFilesCount = bo.optInt("mismatch_files_count", parts.sumOf { it.mismatchFilesCount }),
                skippedFilesCount = bo.optInt("skipped_files_count", parts.sumOf { it.skippedFilesCount }),
                totalLines = bo.optInt("total_lines", 0),
                verifiedLinesCount = bo.optInt("verified_lines_count", parts.sumOf { it.verifiedLinesCount }),
                totalBytes = bo.optInt("total_bytes", parts.sumOf { it.declaredBytes }),
                totalChars = bo.optInt("total_chars", parts.sumOf { it.declaredChars }),
                totalPartFrames = bo.optInt("total_part_frames", parts.sumOf { it.frameCount }),
                mapFramesCount = bo.optInt("map_frames_count", mapNode.mapFramesCount),
                totalCaptures = bo.optInt("total_captures", parts.sumOf { it.frameCount } + mapNode.mapFramesCount),
                fileTypesSummary = parseIntMap(bo.optJSONObject("file_types_summary")),
                updatedAt = bo.optString("updated_at", ""),
                mapFile = mapNode,
                parts = parts
            )
        }

        val ssObj = root.optJSONObject("session_summary")
        val sessSummary = if (ssObj != null) {
            SessionHierarchySummary(
                sessionId = ssObj.optString("session_id", root.optString("session_id", "default")),
                sessionName = ssObj.optString("session_name", "Primary Session"),
                description = ssObj.optString("description", ""),
                shortDescription = ssObj.optString("short_description", ""),
                status = ssObj.optString("status", "IDLE"),
                isRunning = ssObj.optBoolean("is_running", false),
                isHalted = ssObj.optBoolean("is_halted", false),
                isStalled = ssObj.optBoolean("is_stalled", false),
                runningGroupCodes = parseStringList(ssObj.optJSONArray("running_group_codes")),
                dbBackend = ssObj.optString("db_backend", "sqlite"),
                dbName = ssObj.optString("db_name", ""),
                deviceModel = ssObj.optString("device_model", "pixel_8"),
                overallPct = ssObj.optDouble("overall_pct", 0.0),
                uniqueProjectsCount = ssObj.optInt("unique_projects_count", bundles.size),
                totalParts = ssObj.optInt("total_parts", bundles.sumOf { it.totalParts }),
                completedParts = ssObj.optInt("completed_parts", bundles.sumOf { it.completedParts }),
                totalFiles = ssObj.optInt("total_files", bundles.sumOf { it.totalFiles }),
                matchedFilesCount = ssObj.optInt("matched_files_count", bundles.sumOf { it.matchedFilesCount }),
                mismatchFilesCount = ssObj.optInt("mismatch_files_count", bundles.sumOf { it.mismatchFilesCount }),
                skippedFilesCount = ssObj.optInt("skipped_files_count", bundles.sumOf { it.skippedFilesCount }),
                totalLines = ssObj.optInt("total_lines", bundles.sumOf { it.totalLines }),
                verifiedLinesCount = ssObj.optInt("verified_lines_count", bundles.sumOf { it.verifiedLinesCount }),
                totalBytes = ssObj.optInt("total_bytes", bundles.sumOf { it.totalBytes }),
                totalFrames = ssObj.optInt("total_frames", bundles.sumOf { it.totalCaptures }),
                phases = parseHierarchyPhases(ssObj.optJSONObject("phases"))
            )
        } else {
            SessionHierarchySummary(
                sessionId = root.optString("session_id", "default"),
                uniqueProjectsCount = bundles.size,
                totalParts = bundles.sumOf { it.totalParts },
                totalFiles = bundles.sumOf { it.totalFiles },
                totalLines = bundles.sumOf { it.totalLines },
                totalFrames = bundles.sumOf { it.totalCaptures }
            )
        }

        return ProjectsTreeSnapshot(
            sessionId = root.optString("session_id", "default"),
            activeProjectId = root.optString("active_project_id", ""),
            activeBundleId = root.optString("active_bundle_id", ""),
            sessionSummary = sessSummary,
            bundles = bundles
        )
    }

    private fun fetchLegacyProjectsTreeFallback(base: String, sessionId: String): ProjectsTreeSnapshot? = runCatching {
        val projBody = httpClient.newCall(
            Request.Builder().url("$base/api/projects").header("X-Rehydrate-Session", sessionId).get().build()
        ).execute().use { r -> if (r.isSuccessful) r.body?.string().orEmpty() else "" }
        val bmBody = httpClient.newCall(
            Request.Builder().url("$base/api/projects/bundle-maps").header("X-Rehydrate-Session", sessionId).get().build()
        ).execute().use { r -> if (r.isSuccessful) r.body?.string().orEmpty() else "" }
        if (projBody.isBlank()) return@runCatching null

        val projArr = JSONArray(projBody)
        val bmRoot = if (bmBody.isNotBlank()) JSONObject(bmBody).optJSONObject("bundle_maps") ?: JSONObject() else JSONObject()
        val grouped = LinkedHashMap<String, MutableList<JSONObject>>()
        for (i in 0 until projArr.length()) {
            val po = projArr.optJSONObject(i) ?: continue
            val pid = po.optString("id", "")
            if (pid.isBlank()) continue
            val bid = po.optString("bundle_id", "").ifBlank { "standalone_$pid" }
            grouped.getOrPut(bid) { mutableListOf() }.add(po)
        }

        val bundles = grouped.entries.map { (bid, rawParts) ->
            rawParts.sortBy { it.optInt("part_number", 1) }
            val rep = rawParts.first()
            val bname = rep.optString("bundle_name", rep.optString("name", bid))
            val bmObj = bmRoot.optJSONObject(bid)
            val bmAud = bmObj?.optJSONObject("audit")
            val mapFramesCnt = bmObj?.optInt("map_frames_captured", 0) ?: 0
            val mapNode = ProjectMapNode(
                bundleId = bid,
                bundleName = bname,
                mapFileName = bmObj?.optString("map_file_name", "${bname}_map.md") ?: "${bname}_map.md",
                mapFramesCount = mapFramesCnt,
                mapEofTotalLines = bmObj?.optInt("stitched_lines_count", 0) ?: 0,
                auditPassed = if (bmAud != null && bmAud.has("passed")) bmAud.optBoolean("passed") else null,
                auditPct = bmAud?.optDouble("integrity_pct", 0.0)?.toInt() ?: 0
            )
            val parts = rawParts.mapIndexed { idx, po ->
                val csArr = po.optJSONArray("codescan_index") ?: JSONArray()
                val files = (0 until minOf(csArr.length(), 250)).mapNotNull { fi ->
                    val fo = csArr.optJSONObject(fi) ?: return@mapNotNull null
                    val fp = fo.optString("path", fo.optString("file_path", fo.optString("name", "")))
                    val fn = fo.optString("short_name", fo.optString("name", "")).ifBlank { fp.substringAfterLast('/') }
                    if (fn.isBlank()) return@mapNotNull null
                    val ext = fn.substringAfterLast('.', "").let { if (it.isNotBlank() && fn.contains('.')) ".$it" else "" }
                    val idxVal = fo.optInt("index", fo.optInt("#", fi + 1))
                    val fSkipped = fo.optBoolean("skipped", false) ||
                        fo.optString("verification_status", "").equals("skipped", ignoreCase = true)
                    val fAutoMaster = fo.optBoolean("auto_skipped_master", false) ||
                        fo.optString("change_status", "").equals("unchanged_master_match", ignoreCase = true)
                    MappedPartFile(
                        index = idxVal,
                        fileNumber = fo.optInt("file_number", idxVal),
                        fileName = fn,
                        filePath = fp.ifBlank { fn },
                        extension = ext,
                        fileType = ext.removePrefix(".").uppercase().ifBlank { "FILE" },
                        typeLabel = if (ext.isNotBlank()) "$ext · ${ext.removePrefix(".").uppercase()}" else "File",
                        category = if (ext in setOf(".ts", ".tsx", ".js", ".jsx", ".py", ".kt", ".java")) "code" else if (ext == ".json") "data" else if (ext == ".md") "docs" else "other",
                        startLine = fo.optInt("start_line", fo.optInt("startLine", 0)),
                        endLine = fo.optInt("end_line", fo.optInt("endLine", 0)),
                        declaredLines = fo.optInt("lines", 0),
                        declaredBytes = fo.optInt("bytes", fo.optInt("size_bytes", fo.optInt("size", 0))),
                        declaredChars = fo.optInt("chars", 0),
                        skipped = fSkipped,
                        autoSkippedMaster = fAutoMaster,
                        skipReason = fo.optString("skip_reason", ""),
                        verificationStatus = fo.optString("verification_status", if (fSkipped) "skipped" else "pending"),
                        isActive = false
                    )
                }
                ProjectPartNode(
                    projectId = po.optString("id", ""),
                    bundleId = bid,
                    partNumber = po.optInt("part_number", idx + 1),
                    totalParts = po.optInt("total_parts", rawParts.size),
                    partFileName = po.optString("part_file_name", po.optString("name", "Part ${idx + 1}")),
                    status = po.optString("status", "idle"),
                    isActiveInSession = po.optBoolean("is_active", false),
                    frameCount = po.optInt("frame_count", 0),
                    targetTotalLines = po.optInt("target_total_lines", po.optInt("declared_part_lines", 0)),
                    verifiedLinesCount = po.optInt("verified_line_count", po.optInt("line_count", 0)),
                    filesCount = maxOf(csArr.length(), po.optInt("declared_file_count", 0)),
                    skippedFilesCount = files.count { it.skipped },
                    files = files
                )
            }
            val partFrames = parts.sumOf { it.frameCount }
            ProjectBundleNode(
                bundleId = bid,
                bundleName = bname,
                isActiveInSession = parts.any { it.isActiveInSession },
                totalParts = maxOf(parts.size, bmObj?.optInt("total_parts", 0) ?: 0),
                totalFiles = maxOf(parts.sumOf { it.filesCount }, bmObj?.optInt("total_project_files", 0) ?: 0),
                totalLines = maxOf(parts.sumOf { it.targetTotalLines }, bmObj?.optInt("total_lines", 0) ?: 0),
                totalPartFrames = partFrames,
                mapFramesCount = mapFramesCnt,
                totalCaptures = partFrames + mapFramesCnt,
                mapFile = mapNode,
                parts = parts
            )
        }.sortedWith(compareByDescending<ProjectBundleNode> { it.isActiveInSession }.thenByDescending { it.totalCaptures })

        ProjectsTreeSnapshot(sessionId = sessionId, bundles = bundles)
    }.getOrNull()

    private fun fetchLegacyMapFramesFallback(
        base: String,
        sessionId: String,
        bundleId: String,
        mapFileName: String,
        limit: Int,
        offset: Int,
        anchorLine: Int?
    ): RecentCapturesSnapshot? = runCatching {
        val qs = if (mapFileName.isNotBlank()) "?map_file_name=${URLEncoder.encode(mapFileName, "UTF-8")}" else ""
        val url = "$base/api/projects/bundle/${URLEncoder.encode(bundleId, "UTF-8")}/map$qs"
        val body = httpClient.newCall(
            Request.Builder().url(url).header("X-Rehydrate-Session", sessionId).get().build()
        ).execute().use { r -> if (r.isSuccessful) r.body?.string().orEmpty() else "" }
        if (body.isBlank()) return@runCatching null

        val root = JSONObject(body)
        val arr = root.optJSONArray("map_frames") ?: JSONArray()
        val chrono = (0 until arr.length()).mapNotNull { i ->
            val o = arr.optJSONObject(i) ?: return@mapNotNull null
            val fid = o.optString("frame_id", "").ifBlank { o.optString("filename", "").removeSuffix(".png") }
            if (fid.isBlank()) return@mapNotNull null
            CapturedFramePreview(
                frameId = fid,
                pageIndex = o.optInt("page_index", i + 1),
                topLine = o.optInt("top_line", 0),
                bottomLine = o.optInt("bottom_line", 0),
                extractedLineCount = o.optInt("lines_count", 0),
                createdAt = o.optString("captured_at", ""),
                status = "captured",
                modelUsed = "map_capture",
                isMapFrame = true,
                textCaptureStatus = "ok",
                thumbnailUrl = "/api/frames/$fid/thumbnail?w=480&h=360&q=76&fmt=webp",
                imageUrl = "/api/frames/$fid/image"
            )
        }.sortedBy { it.pageIndex }

        val total = chrono.size
        val newestAll = chrono.asReversed().mapIndexed { idx, f -> f.copy(newestIndex = idx) }
        val minimap = newestAll.map {
            CaptureMiniMapEntry(
                newestIndex = it.newestIndex,
                pageIndex = it.pageIndex,
                topLine = it.topLine,
                bottomLine = it.bottomLine,
                status = "ok",
                isWrap = false
            )
        }
        val targetRevIdx = if (anchorLine != null && anchorLine > 0) {
            newestAll.indexOfFirst { it.topLine > 0 && it.bottomLine >= it.topLine && anchorLine in it.topLine..it.bottomLine }
                .takeIf { it >= 0 } ?: 0
        } else {
            offset.coerceIn(0, (total - 1).coerceAtLeast(0))
        }
        val winOff = if (anchorLine != null && anchorLine > 0) {
            (targetRevIdx - limit / 2).coerceIn(0, (total - limit).coerceAtLeast(0))
        } else {
            offset.coerceIn(0, (total - limit).coerceAtLeast(0))
        }
        val slice = if (total > 0) newestAll.subList(winOff, minOf(total, winOff + limit)) else emptyList()
        val focusIdx = (targetRevIdx - winOff).coerceIn(0, (slice.size - 1).coerceAtLeast(0))
        val mfn = root.optString("map_file_name", mapFileName.ifBlank { "${bundleId}_map.md" })
        val bname = root.optString("bundle_name", bundleId)
        val eofLn = root.optInt("map_end_line", root.optJSONArray("ocr_map_lines")?.length() ?: 0)

        RecentCapturesSnapshot(
            fetchedAtIso = MonitorEventStore.nowIso(),
            sessionId = sessionId,
            bundleId = bundleId,
            projectName = bname,
            partLabel = "Bundle Map (_map.md)",
            partFileName = mfn,
            mapFileName = mfn,
            source = "map",
            readOnlyBrowse = true,
            targetTotalLines = eofLn,
            isMapCaptures = true,
            mapFramesCount = total,
            totalFramesCount = total,
            windowOffset = winOff,
            focusIndexInWindow = focusIdx,
            returnedCount = slice.size,
            newestFrameId = newestAll.firstOrNull()?.frameId.orEmpty(),
            textCaptureHealth = TextCaptureHealth(
                status = if (total > 0) "ok" else "idle",
                isCapturingText = total > 0,
                trackingMode = "line_number",
                summary = if (total > 0) "_map.md · $total captured pages (read-only)" else "No _map.md captures yet",
                framesChecked = slice.size,
                latestLineRange = newestAll.firstOrNull()?.let { if (it.topLine > 0) "Ln ${it.topLine}–${it.bottomLine}" else "Pg ${it.pageIndex}" }.orEmpty()
            ),
            minimap = minimap,
            frames = slice
        )
    }.getOrNull()

    private fun parseRecentCapturesSnapshot(raw: String): RecentCapturesSnapshot {
        val root = JSONObject(raw)
        val arr = root.optJSONArray("frames") ?: JSONArray()
        val winOff = root.optInt("window_offset", 0)
        val frames = (0 until arr.length()).mapNotNull { i ->
            val f = arr.optJSONObject(i) ?: return@mapNotNull null
            val fid = f.optString("frame_id", "")
            if (fid.isBlank()) return@mapNotNull null
            val delta = if (f.has("delta_seconds") && !f.isNull("delta_seconds")) f.optDouble("delta_seconds") else null
            val overlap = if (f.has("wrap_overlap_rows") && !f.isNull("wrap_overlap_rows")) f.optInt("wrap_overlap_rows") else null
            CapturedFramePreview(
                frameId = fid,
                newestIndex = f.optInt("newest_index", winOff + i),
                pageIndex = f.optInt("page_index", 0),
                topLine = f.optInt("top_line", 0),
                bottomLine = f.optInt("bottom_line", 0),
                extractedLineCount = f.optInt("extracted_line_count", 0),
                createdAt = f.optString("created_at", ""),
                deltaSeconds = delta,
                status = f.optString("status", "captured"),
                modelUsed = f.optString("model_used", ""),
                isMapFrame = f.optBoolean("is_map_frame", false),
                isWrapFrame = f.optBoolean("is_wrap_frame", false),
                wrapPlaceStamp = f.optString("wrap_place_stamp", ""),
                wrapParentLine = f.optInt("wrap_parent_line", 0),
                wrapPdFromParent = f.optInt("wrap_pd_from_parent", 0),
                wrapSubpage = f.optInt("wrap_subpage", 0),
                wrapEstCharStart = f.optInt("wrap_est_char_start", 0),
                wrapEstCharEnd = f.optInt("wrap_est_char_end", 0),
                wrapEstTotalChars = f.optInt("wrap_est_total_chars", 0),
                wrapOverlapRows = overlap,
                textPreviewTop = f.optString("text_preview_top", ""),
                textPreviewBottom = f.optString("text_preview_bottom", ""),
                gapBeforeLines = f.optInt("gap_before_lines", 0),
                gapFromLine = f.optInt("gap_from_line", 0),
                gapToLine = f.optInt("gap_to_line", 0),
                textCaptureStatus = f.optString("text_capture_status", "ok"),
                textCaptureIssueCode = f.optString("text_capture_issue_code", "none"),
                textCaptureIssue = f.optString("text_capture_issue", ""),
                thumbnailUrl = f.optString("thumbnail_url", "/api/frames/$fid/thumbnail?w=480&h=360&q=76&fmt=webp"),
                imageUrl = f.optString("image_url", "/api/frames/$fid/image")
            )
        }
        val mmArr = root.optJSONArray("minimap") ?: JSONArray()
        val minimap = (0 until mmArr.length()).mapNotNull { i ->
            val m = mmArr.optJSONObject(i) ?: return@mapNotNull null
            CaptureMiniMapEntry(
                newestIndex = m.optInt("i", i),
                pageIndex = m.optInt("pg", 0),
                topLine = m.optInt("top", 0),
                bottomLine = m.optInt("bot", 0),
                status = m.optString("st", "ok"),
                isWrap = m.optBoolean("w", false)
            )
        }
        val isMap = root.optBoolean("is_map_captures", false)
        return RecentCapturesSnapshot(
            fetchedAtIso = root.optString("fetched_at_iso", ""),
            sessionId = root.optString("session_id", "default"),
            sessionName = root.optString("session_name", "Primary Session"),
            projectId = root.optString("project_id", ""),
            bundleId = root.optString("bundle_id", ""),
            projectName = root.optString("project_name", ""),
            partNumber = root.optInt("part_number", 0),
            partLabel = root.optString("part_label", ""),
            partFileName = root.optString("part_file_name", ""),
            mapFileName = root.optString("map_file_name", ""),
            source = root.optString("source", if (isMap) "map" else "part"),
            readOnlyBrowse = root.optBoolean("read_only_browse", false),
            targetTotalLines = root.optInt("target_total_lines", 0),
            isRunning = root.optBoolean("is_running", false),
            isMapCaptures = isMap,
            liveCapturing = root.optBoolean("live_capturing", false),
            activeFile = parseMappedFileAtLine(root.optJSONObject("active_file")),
            mapFramesCount = root.optInt("map_frames_count", if (isMap) root.optInt("total_frames_count", frames.size) else 0),
            partFramesCount = root.optInt("part_frames_count", if (!isMap) root.optInt("total_frames_count", frames.size) else 0),
            totalFramesCount = root.optInt("total_frames_count", frames.size),
            windowOffset = winOff,
            focusIndexInWindow = root.optInt("focus_index_in_window", 0),
            returnedCount = root.optInt("returned_count", frames.size),
            newestFrameId = root.optString("newest_frame_id", frames.firstOrNull()?.frameId ?: ""),
            textCaptureHealth = parseTextCaptureHealth(root.optJSONObject("text_capture_health")),
            minimap = minimap,
            frames = frames
        )
    }

    /**
     * Compatibility fallback when running against an already-running backend that hasn't
     * restarted yet to expose `/api/monitor/recent-captures`: fetches `/api/frames?include_boxes=false`
     * and performs the exact same newest-first slicing + line-number & word-wrap text capture checks.
     */
    private fun fetchLegacyFramesFallback(
        base: String,
        sessionId: String,
        limit: Int
    ): RecentCapturesSnapshot? = runCatching {
        val body = httpClient.newCall(
            Request.Builder()
                .url("$base/api/frames?include_boxes=false")
                .header("X-Rehydrate-Session", sessionId)
                .get()
                .build()
        ).execute().use { r -> if (r.isSuccessful) r.body?.string().orEmpty() else "" }
        if (body.isBlank()) return@runCatching null

        val arr = JSONArray(body)
        val rawList = ArrayList<JSONObject>(arr.length())
        for (i in 0 until arr.length()) {
            arr.optJSONObject(i)?.let { rawList.add(it) }
        }
        rawList.sortWith(
            compareBy<JSONObject>(
                { val pg = it.optInt("page_index", 0); if (pg > 0) pg else Int.MAX_VALUE },
                { it.optString("created_at", "") },
                { it.optInt("top_line", 0) },
                { it.optString("frame_id", "") }
            )
        )

        val totalCount = rawList.size
        val windowSize = minOf(totalCount, maxOf(limit + 5, 40))
        val window = if (windowSize > 0) rawList.subList(totalCount - windowSize, totalCount) else emptyList()

        val analyzedChronological = ArrayList<CapturedFramePreview>(window.size)
        var gapCount = 0
        var frozenCount = 0
        var emptyTextCount = 0
        var wrapOverlapLossCount = 0
        var lineFramesSeen = 0
        var wrapFramesSeen = 0
        var lineIssues = 0
        var wrapIssues = 0
        val affectedIds = mutableListOf<String>()

        var prevObj: JSONObject? = null
        var prevTsMs: Long? = null

        for ((idx, f) in window.withIndex()) {
            val fid = f.optString("frame_id", "")
            if (fid.isBlank()) continue
            val pg = f.optInt("page_index", 0)
            val topL = f.optInt("top_line", 0)
            val botL = f.optInt("bottom_line", 0)
            val extCnt = f.optInt("extracted_line_count", 0)
            val fStatus = f.optString("status", "captured")
            val modelUsed = f.optString("model_used", "")
            val createdAt = f.optString("created_at", "")
            val wt = f.optJSONObject("wrap_telemetry")
            val isWrap = (wt?.optBoolean("is_zero_gutter", false) == true) ||
                f.optBoolean("is_wrapped_continuation", false) ||
                fid.contains("_wrap", ignoreCase = true) ||
                (topL > 0 && topL == botL && wt != null && (wt.optInt("pd_from_parent", 0) > 0 || wt.optInt("wrap_subpage", 0) > 0))
            val vhash = f.optString("viewport_hash", "").ifBlank { wt?.optString("viewport_hash", "").orEmpty() }.trim()
            val chash = f.optString("content_hash", "").ifBlank { wt?.optString("content_hash", "").orEmpty() }.trim()

            val curTsMs = if (createdAt.isNotBlank()) parseIsoToEpochMs(createdAt) else null
            val deltaS = if (curTsMs != null && prevTsMs != null) {
                val diff = (curTsMs - prevTsMs) / 1000.0
                if (diff in 0.0..86400.0) kotlin.math.round(diff * 10.0) / 10.0 else null
            } else null

            var frameState = "ok"
            var issueCode = "none"
            var issueMsg = ""
            var gapBefore = 0
            var gapFrom = 0
            var gapTo = 0

            val parentLn = wt?.optInt("parent_line", 0)?.takeIf { it > 0 } ?: topL
            val pdVal = wt?.optInt("pd_from_parent", 0) ?: 0
            val placeStamp = wt?.optString("place_stamp", "").orEmpty().ifBlank {
                if (isWrap && parentLn > 0) "L${parentLn}+PD${pdVal}" else ""
            }
            val topAnc = wt?.optString("top_text_anchor", "").orEmpty().trim()
            val botAnc = wt?.optString("bottom_text_anchor", "").orEmpty().trim()
            val overlapRows = if (wt != null && wt.has("stitch_overlap_rows") && !wt.isNull("stitch_overlap_rows")) {
                wt.optInt("stitch_overlap_rows")
            } else null

            if (isWrap) {
                wrapFramesSeen++
                val normTop = topAnc.lowercase().replace(Regex("\\s+"), " ")
                val normBot = botAnc.lowercase().replace(Regex("\\s+"), " ")
                val visRows = if (wt != null && wt.has("visual_text_lines_count") && !wt.isNull("visual_text_lines_count")) {
                    wt.optInt("visual_text_lines_count")
                } else null
                if ((visRows != null && visRows == 0) || (wt?.optBoolean("is_zero_gutter", false) == true && normTop.isBlank() && normBot.isBlank() && extCnt == 0 && chash.isBlank())) {
                    frameState = "not_capturing"
                    issueCode = "wrap_text_empty"
                    issueMsg = "No word-wrap text captured on ${placeStamp.ifBlank { "WRAP" }} (empty viewport)"
                    emptyTextCount++
                    wrapIssues++
                }
                if (prevObj != null) {
                    val pWt = prevObj.optJSONObject("wrap_telemetry")
                    val pTopL = prevObj.optInt("top_line", 0)
                    val pBotL = prevObj.optInt("bottom_line", 0)
                    val pIsWrap = (pWt?.optBoolean("is_zero_gutter", false) == true) ||
                        prevObj.optString("frame_id", "").contains("_wrap", ignoreCase = true) ||
                        (pTopL > 0 && pTopL == pBotL && pWt != null)
                    val pParent = pWt?.optInt("parent_line", 0)?.takeIf { it > 0 } ?: pTopL
                    if (pIsWrap && pParent == parentLn) {
                        val pVhash = prevObj.optString("viewport_hash", "").ifBlank { pWt?.optString("viewport_hash", "").orEmpty() }.trim()
                        val pChash = prevObj.optString("content_hash", "").ifBlank { pWt?.optString("content_hash", "").orEmpty() }.trim()
                        val pNormTop = pWt?.optString("top_text_anchor", "").orEmpty().trim().lowercase().replace(Regex("\\s+"), " ")
                        val pNormBot = pWt?.optString("bottom_text_anchor", "").orEmpty().trim().lowercase().replace(Regex("\\s+"), " ")
                        val sameHash = (vhash.isNotBlank() && pVhash == vhash) || (chash.isNotBlank() && pChash == chash)
                        val sameAnc = normTop.isNotBlank() && normTop == pNormTop && normBot.isNotBlank() && normBot == pNormBot
                        if (sameHash || sameAnc) {
                            frameState = "not_capturing"
                            issueCode = "wrap_text_frozen"
                            issueMsg = "Word-wrap text frozen on ${placeStamp.ifBlank { "WRAP" }} (not advancing)"
                            frozenCount++
                            wrapIssues++
                        } else if (frameState == "ok" && (
                                (wt != null && wt.has("continuity_verified") && !wt.optBoolean("continuity_verified", true)) ||
                                    (overlapRows == 0 && wt?.optBoolean("anchor_matched", true) == false)
                                )
                        ) {
                            frameState = "warning"
                            issueCode = "wrap_overlap_lost"
                            issueMsg = "Word-wrap overlap lost on ${placeStamp.ifBlank { "WRAP" }} (0 matching rows)"
                            wrapOverlapLossCount++
                            wrapIssues++
                        }
                    }
                }
            } else {
                lineFramesSeen++
                if (topL <= 0 && botL <= 0) {
                    frameState = "not_capturing"
                    issueCode = "missing_gutter_line"
                    issueMsg = "No gutter line numbers on Pg ${if (pg > 0) pg else idx + 1}"
                    emptyTextCount++
                    lineIssues++
                } else {
                    val mLow = modelUsed.lowercase()
                    val ocrRan = fStatus.lowercase() in setOf("processed", "verified") &&
                        mLow.isNotBlank() && !mLow.contains("deferred") && mLow !in setOf("fast_burst", "fast_capture")
                    if (ocrRan && extCnt <= 0) {
                        frameState = "not_capturing"
                        issueCode = "empty_ocr_text"
                        issueMsg = "OCR extracted 0 text lines on Ln $topL–$botL"
                        emptyTextCount++
                        lineIssues++
                    }
                    if (prevObj != null) {
                        val pWt = prevObj.optJSONObject("wrap_telemetry")
                        val pTop = prevObj.optInt("top_line", 0)
                        val pBot = prevObj.optInt("bottom_line", 0)
                        val pIsWrap = (pWt?.optBoolean("is_zero_gutter", false) == true) || prevObj.optString("frame_id", "").contains("_wrap", ignoreCase = true)
                        val pEffBot = if (pIsWrap) (pWt?.optInt("parent_line", 0)?.takeIf { it > 0 } ?: pBot.takeIf { it > 0 } ?: pTop) else pBot
                        if (pEffBot > 0 && topL > pEffBot + 1) {
                            gapBefore = topL - pEffBot - 1
                            gapFrom = pEffBot + 1
                            gapTo = topL - 1
                            gapCount++
                            lineIssues++
                            if (frameState == "ok") {
                                frameState = "warning"
                                issueCode = "line_gap"
                                issueMsg = "Skipped $gapBefore line${if (gapBefore != 1) "s" else ""}: Ln $gapFrom→$gapTo missing"
                            }
                        } else if (!pIsWrap && pTop > 0 && pBot > 0 && topL == pTop && botL == pBot) {
                            val pVhash = prevObj.optString("viewport_hash", "").trim()
                            val pChash = prevObj.optString("content_hash", "").trim()
                            val diffHash = (vhash.isNotBlank() && pVhash.isNotBlank() && vhash != pVhash) ||
                                (chash.isNotBlank() && pChash.isNotBlank() && chash != pChash)
                            if (!diffHash) {
                                frameState = "not_capturing"
                                issueCode = "frozen_line_range"
                                issueMsg = "Line range frozen at Ln $topL–$botL"
                                frozenCount++
                                lineIssues++
                            }
                        }
                    } else if (pg == 1 && topL > 1) {
                        gapBefore = topL - 1
                        gapFrom = 1
                        gapTo = topL - 1
                        gapCount++
                        lineIssues++
                        if (frameState == "ok") {
                            frameState = "warning"
                            issueCode = "line_gap"
                            issueMsg = "Missing leading lines Ln 1→${topL - 1}"
                        }
                    }
                }
            }

            if (frameState != "ok") affectedIds.add(fid)

            analyzedChronological.add(
                CapturedFramePreview(
                    frameId = fid,
                    pageIndex = pg,
                    topLine = topL,
                    bottomLine = botL,
                    extractedLineCount = extCnt,
                    createdAt = createdAt,
                    deltaSeconds = deltaS,
                    status = fStatus,
                    modelUsed = modelUsed,
                    isWrapFrame = isWrap,
                    wrapPlaceStamp = placeStamp,
                    wrapParentLine = if (isWrap) parentLn else 0,
                    wrapPdFromParent = if (isWrap) pdVal else 0,
                    wrapSubpage = if (isWrap) (wt?.optInt("wrap_subpage", 0) ?: 0) else 0,
                    wrapEstCharStart = if (isWrap) (wt?.optInt("est_char_start", 0) ?: 0) else 0,
                    wrapEstCharEnd = if (isWrap) (wt?.optInt("est_char_end", 0) ?: 0) else 0,
                    wrapEstTotalChars = if (isWrap) (wt?.optInt("est_total_chars", 0) ?: 0) else 0,
                    wrapOverlapRows = overlapRows,
                    textPreviewTop = topAnc.take(120),
                    textPreviewBottom = botAnc.take(120),
                    gapBeforeLines = gapBefore,
                    gapFromLine = gapFrom,
                    gapToLine = gapTo,
                    textCaptureStatus = frameState,
                    textCaptureIssueCode = issueCode,
                    textCaptureIssue = issueMsg,
                    thumbnailUrl = "/api/frames/$fid/thumbnail?w=640&h=480&q=78&fmt=webp",
                    imageUrl = "/api/frames/$fid/image"
                )
            )
            prevObj = f
            if (curTsMs != null) prevTsMs = curTsMs
        }

        val newestFirst = analyzedChronological.takeLast(limit).asReversed()
        val latest = newestFirst.firstOrNull()
        val trackingMode = when {
            wrapFramesSeen > 0 && lineFramesSeen > 0 -> "hybrid"
            wrapFramesSeen > 0 -> "word_wrap"
            lineFramesSeen > 0 -> "line_number"
            else -> "idle"
        }
        val latestRange = when {
            latest == null -> ""
            latest.isWrapFrame -> "Wrap ${latest.wrapPlaceStamp.ifBlank { "L${latest.wrapParentLine}" }}"
            latest.topLine > 0 -> "Ln ${latest.topLine}–${latest.bottomLine}"
            else -> ""
        }
        val overallStatus = when {
            latest == null -> "idle"
            latest.textCaptureStatus == "not_capturing" -> "not_capturing"
            latest.textCaptureStatus == "warning" || gapCount > 0 || frozenCount > 0 || emptyTextCount > 0 || wrapOverlapLossCount > 0 -> "warning"
            else -> "ok"
        }
        val overallCode = when {
            latest != null && latest.textCaptureStatus != "ok" -> latest.textCaptureIssueCode
            gapCount > 0 -> "line_gap"
            frozenCount > 0 -> if (wrapIssues > 0) "wrap_text_frozen" else "frozen_line_range"
            emptyTextCount > 0 -> "empty_ocr_text"
            wrapOverlapLossCount > 0 -> "wrap_overlap_lost"
            else -> "none"
        }
        val overallSummary = when (overallStatus) {
            "idle" -> "Standby · No image captures yet"
            "not_capturing" -> latest?.textCaptureIssue?.ifBlank { "Text is not being captured" } ?: "Text is not being captured"
            "warning" -> latest?.textCaptureIssue?.takeIf { it.isNotBlank() }
                ?: "$gapCount gap(s) / ${frozenCount + emptyTextCount} capture issue(s) in recent frames"
            else -> "Capturing text cleanly · ${latestRange.ifBlank { "Ready" }} · 0 gaps"
        }

        RecentCapturesSnapshot(
            fetchedAtIso = MonitorEventStore.nowIso(),
            sessionId = sessionId,
            totalFramesCount = totalCount,
            returnedCount = newestFirst.size,
            newestFrameId = latest?.frameId.orEmpty(),
            textCaptureHealth = TextCaptureHealth(
                status = overallStatus,
                isCapturingText = overallStatus in setOf("ok", "warning"),
                trackingMode = trackingMode,
                lineTrackingOk = lineIssues == 0,
                wrapTrackingOk = wrapIssues == 0,
                issueCode = overallCode,
                summary = overallSummary,
                gapCount = gapCount,
                frozenCount = frozenCount,
                emptyTextCount = emptyTextCount,
                wrapOverlapLossCount = wrapOverlapLossCount,
                framesChecked = analyzedChronological.size,
                latestLineRange = latestRange,
                wrapPlaceStamp = latest?.wrapPlaceStamp.orEmpty(),
                wrapTopAnchor = latest?.textPreviewTop.orEmpty(),
                wrapBottomAnchor = latest?.textPreviewBottom.orEmpty(),
                wrapOverlapRows = latest?.wrapOverlapRows,
                affectedFrameIds = affectedIds.takeLast(15),
                latestFrameNotCapturing = latest?.textCaptureStatus == "not_capturing"
            ),
            frames = newestFirst
        )
    }.getOrNull()

    private fun parseStringList(arr: JSONArray?): List<String> {
        if (arr == null) return emptyList()
        return (0 until arr.length()).mapNotNull { arr.optString(it, "").takeIf { s -> s.isNotBlank() } }
    }

    /**
     * Fetches OCR text lines belonging to a single `_map.md` or part capture frame.
     * Strictly read-only — used by the mobile `Image` / `Image + OCR` / `OCR` lightbox toggle.
     */
    suspend fun fetchFrameOcrLines(
        frame: CapturedFramePreview,
        bundleId: String = "",
        mapFileName: String = "",
        projectId: String = "",
        sessionId: String? = null
    ): Result<FrameOcrLinesResult> = withContext(Dispatchers.IO) {
        val effSid = sessionId?.trim().takeIf { !it.isNullOrBlank() } ?: "default"
        val candidates = buildOrderedCandidates()
        var lastError: Exception = IOException("No reachable Rehydrate server")
        val queryParams = buildString {
            append("?frame_id=").append(URLEncoder.encode(frame.frameId, "UTF-8"))
            append("&is_map_frame=").append(frame.isMapFrame)
            append("&target_session_id=").append(URLEncoder.encode(effSid, "UTF-8"))
            if (bundleId.isNotBlank()) append("&bundle_id=").append(URLEncoder.encode(bundleId, "UTF-8"))
            if (mapFileName.isNotBlank()) append("&map_file_name=").append(URLEncoder.encode(mapFileName, "UTF-8"))
            if (projectId.isNotBlank()) append("&project_id=").append(URLEncoder.encode(projectId, "UTF-8"))
            if (frame.topLine > 0) append("&top_line=").append(frame.topLine)
            if (frame.bottomLine > 0) append("&bottom_line=").append(frame.bottomLine)
            if (frame.pageIndex > 0) append("&page_index=").append(frame.pageIndex)
        }
        for (base in candidates) {
            try {
                val req = Request.Builder()
                    .url("$base/api/monitor/frame-ocr$queryParams")
                    .header("X-Rehydrate-Session", effSid)
                    .get()
                    .build()
                httpClient.newCall(req).execute().use { resp ->
                    if (resp.code == 404 && !frame.isMapFrame) {
                        // Graceful fallback to /api/ocr/inspect if backend hasn't restarted with /api/monitor/frame-ocr yet
                        val fbReq = Request.Builder()
                            .url("$base/api/ocr/inspect?image_id=${URLEncoder.encode(frame.frameId, "UTF-8")}")
                            .header("X-Rehydrate-Session", effSid)
                            .get()
                            .build()
                        httpClient.newCall(fbReq).execute().use { fbResp ->
                            if (fbResp.isSuccessful) {
                                val fbRoot = JSONObject(fbResp.body?.string().orEmpty())
                                val fbArr = fbRoot.optJSONArray("lines") ?: JSONArray()
                                val fbLines = (0 until fbArr.length()).mapNotNull { i ->
                                    val o = fbArr.optJSONObject(i) ?: return@mapNotNull null
                                    val ln = o.optInt("line_number", 0)
                                    if (ln <= 0) return@mapNotNull null
                                    FrameOcrLine(
                                        lineNumber = ln,
                                        text = o.optString("text", ""),
                                        confidence = o.optDouble("confidence", 0.0),
                                        frameId = frame.frameId,
                                        pageIndex = fbRoot.optInt("page_index", frame.pageIndex)
                                    )
                                }
                                activeBaseUrl = base
                                return@withContext Result.success(
                                    FrameOcrLinesResult(
                                        frameId = frame.frameId,
                                        isMapFrame = false,
                                        bundleId = bundleId,
                                        mapFileName = mapFileName,
                                        projectId = fbRoot.optString("project_id", projectId),
                                        pageIndex = fbRoot.optInt("page_index", frame.pageIndex),
                                        topLine = fbRoot.optInt("top_line", frame.topLine),
                                        bottomLine = fbRoot.optInt("bottom_line", frame.bottomLine),
                                        lines = fbLines
                                    )
                                )
                            }
                        }
                    }
                    if (!resp.isSuccessful) {
                        lastError = IOException("HTTP ${resp.code} from $base")
                        return@use
                    }
                    val body = resp.body?.string().orEmpty()
                    val root = JSONObject(body)
                    val arr = root.optJSONArray("lines") ?: JSONArray()
                    val lines = (0 until arr.length()).mapNotNull { i ->
                        val o = arr.optJSONObject(i) ?: return@mapNotNull null
                        val ln = o.optInt("line_number", 0)
                        if (ln <= 0) return@mapNotNull null
                        FrameOcrLine(
                            lineNumber = ln,
                            text = o.optString("text", ""),
                            confidence = o.optDouble("confidence", 0.0),
                            frameId = o.optString("frame_id", frame.frameId),
                            pageIndex = o.optInt("page_index", frame.pageIndex)
                        )
                    }
                    activeBaseUrl = base
                    return@withContext Result.success(
                        FrameOcrLinesResult(
                            frameId = root.optString("frame_id", frame.frameId),
                            isMapFrame = root.optBoolean("is_map_frame", frame.isMapFrame),
                            bundleId = root.optString("bundle_id", bundleId),
                            mapFileName = root.optString("map_file_name", mapFileName),
                            projectId = root.optString("project_id", projectId),
                            pageIndex = root.optInt("page_index", frame.pageIndex),
                            topLine = root.optInt("top_line", frame.topLine),
                            bottomLine = root.optInt("bottom_line", frame.bottomLine),
                            lines = lines
                        )
                    )
                }
            } catch (ex: Exception) {
                lastError = ex
            }
        }
        Result.failure(lastError)
    }

    private fun parseIsoToEpochMs(iso: String): Long {
        if (iso.isBlank()) return System.currentTimeMillis()
        val trimmed = iso.substringBefore(".").substringBefore("+").substringBefore("Z")
        return runCatching {
            SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss", Locale.US).parse(trimmed)?.time ?: System.currentTimeMillis()
        }.getOrDefault(System.currentTimeMillis())
    }

    /**
     * Fetches live PostgreSQL / SQLite persistence, Pixel 8 & Pixel 10 ADB SharedPreferences,
     * and interface capability summary from `GET /api/architecture/dashboard`.
     */
    suspend fun fetchArchitectureDashboard(forceRefresh: Boolean = false): Result<ArchitectureDashboardSnapshot> =
        withContext(Dispatchers.IO) {
            val candidates = buildOrderedCandidates()
            var lastError: Exception = IOException("No reachable Rehydrate server")
            val q = if (forceRefresh) "?refresh=true" else ""
            for (base in candidates) {
                try {
                    val req = Request.Builder()
                        .url("$base/api/architecture/dashboard$q")
                        .header("X-Rehydrate-Session", "default")
                        .get()
                        .build()
                    httpClient.newCall(req).execute().use { resp ->
                        if (!resp.isSuccessful) {
                            lastError = IOException("HTTP ${resp.code} from $base")
                            return@use
                        }
                        val raw = resp.body?.string().orEmpty()
                        if (raw.isBlank()) {
                            lastError = IOException("Empty architecture dashboard response")
                            return@use
                        }
                        val parsed = parseArchitectureDashboard(raw)
                        activeBaseUrl = base
                        return@withContext Result.success(parsed)
                    }
                } catch (ex: Exception) {
                    lastError = ex
                }
            }
            Result.failure(lastError)
        }

    private fun parseArchitectureDashboard(raw: String): ArchitectureDashboardSnapshot {
        val root = JSONObject(raw)
        val ele = root.optJSONObject("elephant_summary") ?: JSONObject()
        val be = root.optJSONObject("backend") ?: JSONObject()
        val beSess = be.optJSONObject("sessions") ?: JSONObject()
        val pers = root.optJSONObject("persistence") ?: JSONObject()
        val pg = pers.optJSONObject("postgres") ?: JSONObject()
        val sq = pers.optJSONObject("sqlite") ?: JSONObject()
        val coreDb = sq.optJSONObject("core_db") ?: JSONObject()
        val coreM = sq.optJSONObject("core_metrics") ?: JSONObject()
        val ctrlDb = sq.optJSONObject("control_db") ?: JSONObject()
        val sessDbs = sq.optJSONObject("session_dbs") ?: JSONObject()
        val disk = pers.optJSONObject("disk") ?: JSONObject()
        val diskFrames = disk.optJSONObject("frames_png") ?: JSONObject()
        val diskThumbs = disk.optJSONObject("thumbnails_webp") ?: JSONObject()
        val diskSb = disk.optJSONObject("sandbox_workspaces") ?: JSONObject()
        val devs = root.optJSONObject("devices") ?: JSONObject()

        val pgDbsArr = pg.optJSONArray("databases") ?: JSONArray()
        val pgDbs = (0 until pgDbsArr.length()).mapNotNull { i ->
            val o = pgDbsArr.optJSONObject(i) ?: return@mapNotNull null
            ArchPgDatabaseInfo(
                name = o.optString("name", ""),
                role = o.optString("role", "session"),
                sizeMb = o.optDouble("size_mb", 0.0),
                tableCount = o.optInt("table_count", 0),
                totalRows = o.optInt("total_rows", 0)
            )
        }

        val topSessArr = sessDbs.optJSONArray("top_dbs") ?: JSONArray()
        val topSess = (0 until topSessArr.length()).mapNotNull { i ->
            val o = topSessArr.optJSONObject(i) ?: return@mapNotNull null
            ArchSessionDbInfo(
                name = o.optString("name", ""),
                sizeMb = o.optDouble("size_mb", 0.0),
                tableCount = o.optInt("table_count", 0),
                dynamicProjectTables = o.optInt("dynamic_project_tables", 0),
                mapFiles = o.optInt("map_files", 0),
                frameImages = o.optInt("frame_images", 0),
                fileVerificationRuns = o.optInt("file_verification_runs", 0)
            )
        }

        fun parseDev(o: JSONObject?): ArchDeviceNodeInfo? {
            if (o == null) return null
            val prefs = o.optJSONObject("persisted_ui_data") ?: JSONObject()
            val dispsArr = o.optJSONArray("active_displays") ?: JSONArray()
            val dispLabels = (0 until dispsArr.length()).mapNotNull { i ->
                val d = dispsArr.optJSONObject(i) ?: return@mapNotNull null
                val w = d.optInt("width", 0)
                val h = d.optInt("height", 0)
                if (w > 0 && h > 0) "${w}x${h}" else d.optString("label", "").takeIf { it.isNotBlank() }
            }
            return ArchDeviceNodeInfo(
                deviceKey = o.optString("device_key", ""),
                displayName = o.optString("display_name", ""),
                codename = o.optString("codename", ""),
                role = o.optString("role", ""),
                roleBadge = o.optString("role_badge", ""),
                connected = o.optBoolean("connected", false),
                serial = o.optString("serial", ""),
                androidVersion = o.optString("android_version", ""),
                activeDisplayLabels = dispLabels,
                runningServices = parseStringList(o.optJSONArray("running_services")),
                overlayHudRunning = o.optBoolean("overlay_hud_running", false),
                totalPrefsBytes = prefs.optLong("total_prefs_bytes", 0L),
                monitorPrefsBytes = prefs.optLong("monitor_prefs_bytes", 0L),
                legacyPrefsBytes = prefs.optLong("legacy_prefs_bytes", 0L),
                discoveredBackendUrl = prefs.optString("discovered_backend_url", ""),
                cachedNotificationsCount = prefs.optInt("cached_notifications_count", 0),
                dismissedAlertsCount = prefs.optInt("dismissed_alerts_count", 0),
                escalatedAlertsCount = prefs.optInt("escalated_alerts_count", 0),
                cachedSnapshotSummary = prefs.optString("cached_snapshot_summary", ""),
                keysPresent = parseStringList(prefs.optJSONArray("keys_present")),
                capabilities = parseStringList(o.optJSONArray("capabilities"))
            )
        }

        val ifArr = root.optJSONArray("interfaces") ?: JSONArray()
        val ifRows = (0 until ifArr.length()).mapNotNull { i ->
            val o = ifArr.optJSONObject(i) ?: return@mapNotNull null
            ArchInterfaceRow(
                id = o.optString("id", ""),
                name = o.optString("name", ""),
                platform = o.optString("platform", ""),
                role = o.optString("role", ""),
                authority = o.optString("authority", ""),
                transport = o.optString("transport", ""),
                persistedData = o.optString("persisted_data", ""),
                capabilities = parseStringList(o.optJSONArray("capabilities"))
            )
        }

        return ArchitectureDashboardSnapshot(
            generatedAtIso = root.optString("generated_at_iso", ""),
            fallbackSynthesized = false,
            elephantSeverity = ele.optString("severity", "warning"),
            elephantTitle = ele.optString("title", ""),
            elephantDetail = ele.optString("detail", ""),
            backendUrl = be.optString("backend_url", ""),
            wsClientsTotal = be.optInt("ws_clients_total", 0),
            wsClientsWebFull = be.optInt("ws_clients_web_full", 0),
            wsClientsMobileLite = be.optInt("ws_clients_mobile_lite", 0),
            sessionsTotal = beSess.optInt("total", 0),
            sessionsRunning = beSess.optInt("running", 0),
            sessionsStalled = beSess.optInt("stalled", 0),
            activeProjectName = beSess.optString("active_project_name", ""),
            activeStage = beSess.optString("active_stage", ""),
            activeLineLabel = beSess.optString("line_label", ""),
            activeDriver = pers.optString("active_driver", "sqlite"),
            configuredBackend = pers.optString("configured_backend", "auto"),
            pgReachable = pg.optBoolean("reachable", false),
            pgHost = pg.optString("host", "127.0.0.1"),
            pgPort = pg.optInt("port", 5432),
            pgControlDb = pg.optString("control_db", "rehydrate_control"),
            pgSessionPrefix = pg.optString("session_db_prefix", "rehydrate_sess_"),
            pgTotalSizeMb = pg.optDouble("total_size_mb", 0.0),
            pgTotalRows = pg.optInt("total_rows", 0),
            pgError = pg.optString("error", ""),
            pgDatabases = pgDbs,
            coreDbName = coreDb.optString("name", "rehydrate.db"),
            coreDbSizeMb = coreDb.optDouble("size_mb", 0.0),
            coreDbTableCount = coreDb.optInt("table_count", 0),
            coreProjectsCount = coreM.optInt("projects", 0),
            coreFramesCount = coreM.optInt("frames", 0),
            coreDocumentLinesCount = coreM.optInt("document_lines", 0),
            coreVfsFilesCount = coreM.optInt("vfs_files", 0),
            corePlatformMasterCount = coreM.optInt("platform_master_files", 0),
            coreAuditsCount = coreM.optInt("platform_scan_file_audits", 0),
            coreSessionsCount = coreM.optInt("sessions", 0),
            coreDagNodesCount = coreM.optInt("dag_nodes", 0),
            coreDagEdgesCount = coreM.optInt("dag_edges", 0),
            controlRegistryCount = ctrlDb.optInt("session_registry_count", 0),
            sessionDbFilesCount = sessDbs.optInt("total_db_files", 0),
            sessionDbsTotalGb = sessDbs.optDouble("total_size_gb", 0.0),
            totalSqliteSizeMb = sq.optDouble("total_sqlite_size_mb", 0.0),
            topSessionDbs = topSess,
            diskFramesCount = diskFrames.optInt("file_count", 0),
            diskFramesMb = diskFrames.optDouble("size_mb", 0.0),
            diskThumbsCount = diskThumbs.optInt("file_count", 0),
            diskThumbsMb = diskThumbs.optDouble("size_mb", 0.0),
            diskSandboxesCount = diskSb.optInt("file_count", 0),
            pixel8 = parseDev(devs.optJSONObject("pixel_8")),
            pixel10 = parseDev(devs.optJSONObject("pixel_10")),
            interfaces = ifRows
        )
    }

    companion object {
        private val WS_TYPE_REGEX = Regex(""""type"\s*:\s*"([^"]+)"""")

        private val httpClient: OkHttpClient by lazy {
            OkHttpClient.Builder()
                .connectTimeout(3000, TimeUnit.MILLISECONDS)
                .readTimeout(10000, TimeUnit.MILLISECONDS)
                .writeTimeout(5000, TimeUnit.MILLISECONDS)
                .build()
        }

        private val capturesHttpClient: OkHttpClient by lazy {
            OkHttpClient.Builder()
                .connectTimeout(3000, TimeUnit.MILLISECONDS)
                .readTimeout(25000, TimeUnit.MILLISECONDS)
                .writeTimeout(5000, TimeUnit.MILLISECONDS)
                .build()
        }

        private val imageHttpClient: OkHttpClient by lazy {
            OkHttpClient.Builder()
                .connectTimeout(3000, TimeUnit.MILLISECONDS)
                .readTimeout(15000, TimeUnit.MILLISECONDS)
                .writeTimeout(5000, TimeUnit.MILLISECONDS)
                .build()
        }

        // Byte-budgeted LruCaches (in KB) to prevent OOM on Android Desktop Mode 1080p
        private val thumbBitmapCache = object : LruCache<String, Bitmap>(16 * 1024) {
            override fun sizeOf(key: String, value: Bitmap): Int = (value.byteCount / 1024).coerceAtLeast(1)
        }
        private val fullResBitmapCache = object : LruCache<String, Bitmap>(12 * 1024) {
            override fun sizeOf(key: String, value: Bitmap): Int = (value.byteCount / 1024).coerceAtLeast(1)
        }

        private val wsClient: OkHttpClient by lazy {
            OkHttpClient.Builder()
                .connectTimeout(3000, TimeUnit.MILLISECONDS)
                .readTimeout(0, TimeUnit.MILLISECONDS)
                .pingInterval(20, TimeUnit.SECONDS)
                .build()
        }
    }
}
