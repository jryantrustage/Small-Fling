package com.matrixcapture.app.monitor

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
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
 * Lean real-time HTTP + WebSocket client for the Small-Fling Mobile Companion Monitor.
 * Automatically fails over between the discovered LAN host (e.g. http://192.168.86.97:8000)
 * and the ADB reverse tunnel (http://127.0.0.1:8000) with short timeouts so the UI stays crisp.
 */
class SmallFlingApiClient {
    @Volatile
    var activeBaseUrl: String = ""
        private set

    data class DashboardFetchResult(
        val snapshot: MobileDashboardSnapshot,
        val baseUrl: String
    )

    suspend fun fetchMobileDashboard(targetSessionId: String?): Result<DashboardFetchResult> = withContext(Dispatchers.IO) {
        val candidates = buildOrderedCandidates()
        var lastError: Exception = IOException("No reachable Small-Fling server")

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
                    .header("X-Small-Fling-Session", "default")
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
            .url("$wsBase/ws?session_id=$encodedSid")
            .build()

        return wsClient.newWebSocket(req, object : WebSocketListener() {
            override fun onOpen(webSocket: WebSocket, response: Response) {
                onConnected()
            }

            override fun onMessage(webSocket: WebSocket, text: String) {
                val evType = runCatching { JSONObject(text).optString("type", "") }.getOrDefault("")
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
            Request.Builder().url("$base/api/sessions").header("X-Small-Fling-Session", "default").get().build()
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
                isDefault = o.optBoolean("is_default", false),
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
            Request.Builder().url("$base/api/monitor/status").header("X-Small-Fling-Session", chosenSid).get().build()
        ).execute().use { r -> if (r.isSuccessful) r.body?.string().orEmpty() else "" }

        val monRoot = if (monBody.isNotBlank()) JSONObject(monBody) else JSONObject()
        val ev = monRoot.optJSONObject("evaluation") ?: JSONObject()
        val selSummary = sessions.firstOrNull { it.sessionId == chosenSid }
        val fn = ev.optString("active_file_name", "")
        val ext = fn.substringAfterLast('.', "").let { if (it.isNotBlank() && fn.contains('.')) ".$it" else "" }
        val typeLbl = if (ext.isNotBlank()) "$ext · ${ext.removePrefix(".").uppercase()}" else ""
        val curLn = ev.optInt("current_bottom_line", ev.optInt("frontier_line", 0))
        val totLn = ev.optInt("target_total_lines", 0)

        val detail = SessionDetail(
            sessionId = chosenSid,
            sessionName = selSummary?.name ?: "Primary Session",
            isDefault = selSummary?.isDefault ?: (chosenSid == "default"),
            wsConnections = selSummary?.wsConnections ?: 0,
            runningGroupCodes = selSummary?.runningGroupCodes ?: emptyList(),
            status = ev.optString("status", selSummary?.status ?: "IDLE"),
            isRunning = ev.optBoolean("is_running", selSummary?.isRunning ?: false),
            isStalled = ev.optBoolean("stall_detected", false),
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
                source = "backend"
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
                isDefault = o.optBoolean("is_default", false),
                status = o.optString("status", "IDLE"),
                isRunning = o.optBoolean("is_running", false),
                isStalled = o.optBoolean("is_stalled", false),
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
                source = "backend"
            )
        }

        val primObj = root.optJSONObject("primary_device")
        val secObj = root.optJSONObject("secondary_device")

        return MobileDashboardSnapshot(
            serverTimeIso = root.optString("server_time_iso", ""),
            backendUrl = root.optString("backend_url", ""),
            activeSessionCount = root.optInt("active_session_count", sessions.size),
            runningSessionCount = root.optInt("running_session_count", sessions.count { it.isRunning }),
            stalledSessionCount = root.optInt("stalled_session_count", sessions.count { it.isStalled }),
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
            MappedPartFile(
                index = f.optInt("index", i + 1),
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
            isDefault = o.optBoolean("is_default", false),
            wsConnections = o.optInt("ws_connections", 0),
            runningGroupCodes = parseStringList(o.optJSONArray("running_group_codes")),
            status = o.optString("status", "IDLE"),
            isRunning = o.optBoolean("is_running", false),
            isStalled = o.optBoolean("is_stalled", false),
            projectId = o.optString("project_id", ""),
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
            fileAtLine = MappedFileAtLine(
                fileName = falObj.optString("file_name", ""),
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
                fileIndex = falObj.optInt("file_index", 0),
                totalFilesInPart = falObj.optInt("total_files_in_part", 0),
                matchSource = falObj.optString("match_source", "none")
            ),
            mapInfo = MapMetadataInfo(
                mapFileName = mapObj.optString("map_file_name", ""),
                mapEofTotalLines = mapObj.optInt("map_eof_total_lines", 0),
                mapFramesCaptured = mapObj.optInt("map_frames_captured", 0),
                auditPassed = auditPassedVal,
                auditPct = mapObj.optInt("audit_pct", 0),
                totalParts = mapObj.optInt("total_parts", 1),
                totalFilesInPart = mapObj.optInt("total_files_in_part", 0),
                expectedPartLines = mapObj.optInt("expected_part_lines", 0)
            ),
            dagGroups = dagGroups,
            mappedFilesTotal = o.optInt("mapped_files_total", mappedFiles.size),
            mappedFiles = mappedFiles
        )
    }

    private fun parseStringList(arr: JSONArray?): List<String> {
        if (arr == null) return emptyList()
        return (0 until arr.length()).mapNotNull { arr.optString(it, "").takeIf { s -> s.isNotBlank() } }
    }

    private fun parseIsoToEpochMs(iso: String): Long {
        if (iso.isBlank()) return System.currentTimeMillis()
        val trimmed = iso.substringBefore(".").substringBefore("+").substringBefore("Z")
        return runCatching {
            SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss", Locale.US).parse(trimmed)?.time ?: System.currentTimeMillis()
        }.getOrDefault(System.currentTimeMillis())
    }

    companion object {
        private val httpClient: OkHttpClient by lazy {
            OkHttpClient.Builder()
                .connectTimeout(2500, TimeUnit.MILLISECONDS)
                .readTimeout(5000, TimeUnit.MILLISECONDS)
                .writeTimeout(5000, TimeUnit.MILLISECONDS)
                .build()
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
