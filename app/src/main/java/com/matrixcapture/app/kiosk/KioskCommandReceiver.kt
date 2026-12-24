package com.matrixcapture.app.kiosk

import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.provider.Settings
import android.util.Log
import androidx.core.app.NotificationCompat
import com.matrixcapture.app.MatrixCaptureApp
import com.matrixcapture.app.monitor.MonitorEventStore
import com.matrixcapture.app.monitor.MonitorTab
import com.matrixcapture.app.monitor.NotificationRecord
import com.matrixcapture.app.service.FloatingOverlayService
import com.matrixcapture.app.ui.MainActivity

/**
 * BroadcastReceiver exposing remote RPC commands for ADB and backend synchronization.
 * Supports:
 * - LOCK_EXTERNAL_DISPLAY / RELEASE_LOCK / QUERY_STATUS / AUTO_REFRESH_DISPLAY (Pixel 8 Kiosk)
 * - UPDATE_OVERLAY_STATUS (Pixel 8 Display #0 floating HUD overlay & red stall flash)
 * - PIPELINE_STALL_ALERT / PIPELINE_RECOVERED / PIPELINE_STATUS_UPDATE (Pixel 10 notifications
 *   + persistent on-device Notification & Session Monitor event store + deep-link PendingIntents)
 */
class KioskCommandReceiver : BroadcastReceiver() {

    override fun onReceive(context: Context, intent: Intent) {
        val action = intent.action ?: return
        Log.i(TAG, "Received Kiosk/Monitor RPC action: $action")
        MonitorEventStore.initialize(context)
        intent.getStringExtra("backend_url")?.takeIf { it.isNotBlank() }?.let {
            MonitorEventStore.updateDiscoveredBackendUrl(context, it)
        }

        when (action) {
            ACTION_LOCK_EXTERNAL_DISPLAY -> {
                val displayId = intent.getIntExtra(EXTRA_DISPLAY_ID, -1)
                val packageId = intent.getStringExtra(EXTRA_PACKAGE_ID) ?: ""
                val modeStr = intent.getStringExtra(EXTRA_MODE) ?: "kiosk"
                val suppressHotkeys = intent.getBooleanExtra(EXTRA_SUPPRESS_HOTKEYS, true)
                val disableStatusBar = intent.getBooleanExtra(EXTRA_DISABLE_STATUS_BAR, true)
                val preventSleep = intent.getBooleanExtra(EXTRA_PREVENT_SLEEP, true)

                val mode = when (modeStr.lowercase()) {
                    "freeform" -> KioskDisplayMode.FREEFORM
                    "mirrored" -> KioskDisplayMode.MIRRORED
                    else -> KioskDisplayMode.LOCKED_TASK
                }

                KioskManager.lockExternalDisplay(
                    context = context,
                    targetDisplayId = displayId,
                    packageId = packageId,
                    mode = mode,
                    suppressHotkeys = suppressHotkeys,
                    disableStatusBar = disableStatusBar,
                    preventSleep = preventSleep
                )
            }

            ACTION_RELEASE_LOCK -> {
                KioskManager.releaseLock(context)
            }

            ACTION_QUERY_STATUS -> {
                KioskManager.initialize(context)
                KioskManager.refreshConnectedDisplays()
            }

            ACTION_AUTO_REFRESH_DISPLAY -> {
                KioskManager.initialize(context)
                val displayId = intent.getIntExtra(EXTRA_DISPLAY_ID, -1)
                val resolvedId = if (displayId > 0) displayId else KioskManager.findExternalDisplayId()
                KioskManager.triggerAutoRefreshOnReconnect(resolvedId)
            }

            ACTION_UPDATE_OVERLAY_STATUS -> {
                val autoStart = intent.getBooleanExtra("auto_start", false)
                val resBanner = intent.getStringExtra("resolution_banner").orEmpty()
                val sessionId = intent.getStringExtra("session_id").orEmpty().ifBlank { "default" }
                val sessionName = intent.getStringExtra("session_name").orEmpty().ifBlank { "Primary Session" }
                val project = intent.getStringExtra("project_name").orEmpty()
                val part = intent.getStringExtra("part_label").orEmpty()
                val partFile = intent.getStringExtra("part_file_name").orEmpty()
                val file = intent.getStringExtra("file_name").orEmpty()
                val filePath = intent.getStringExtra("file_path").orEmpty()
                val fileType = intent.getStringExtra("file_type").orEmpty()
                val line = intent.getStringExtra("line_label").orEmpty()
                val dagNode = intent.getStringExtra("dag_node").orEmpty()
                val activityHeadline = intent.getStringExtra("activity_headline").orEmpty()
                val status = intent.getStringExtra("status").orEmpty().ifBlank { "IDLE" }
                val isRunning = intent.getBooleanExtra("is_running", false)
                val isStalled = intent.getBooleanExtra("is_stalled", false)
                val stallSource = intent.getStringExtra("stall_source").orEmpty().ifBlank { "none" }
                val stallReason = intent.getStringExtra("stall_reason").orEmpty()
                val rootCause = intent.getStringExtra("root_cause").orEmpty()
                val delaySeconds = intent.getIntExtra("delay_seconds", 0)
                val completionPct = intent.getIntExtra("completion_pct", 0)
                val mapSummary = intent.getStringExtra("map_summary").orEmpty()
                val textCaptureStatus = intent.getStringExtra("text_capture_status").orEmpty().ifBlank { "idle" }
                val textCaptureSummary = intent.getStringExtra("text_capture_summary").orEmpty()

                val monitorState = FloatingOverlayService.OverlayMonitorState(
                    sessionId = sessionId,
                    sessionName = sessionName,
                    projectName = project,
                    partLabel = part,
                    partFileName = partFile,
                    fileName = file,
                    filePath = filePath,
                    fileType = fileType,
                    activityHeadline = activityHeadline,
                    lineLabel = line,
                    currentPage = intent.getIntExtra("current_page", 0),
                    currentTopLine = intent.getIntExtra("current_top_line", 0),
                    currentBottomLine = intent.getIntExtra("current_bottom_line", 0),
                    frontierLine = intent.getIntExtra("frontier_line", 0),
                    targetTotalLines = intent.getIntExtra("target_total_lines", 0),
                    completionPercent = completionPct,
                    dagNode = dagNode,
                    status = status,
                    isRunning = isRunning,
                    isStalled = isStalled,
                    isHalted = intent.getBooleanExtra("is_halted", status.equals("HALTED", ignoreCase = true)),
                    severity = intent.getStringExtra("severity").orEmpty().ifBlank { "normal" },
                    haltedNode = intent.getStringExtra("halted_node").orEmpty(),
                    haltError = intent.getStringExtra("halt_error").orEmpty(),
                    flashRed = intent.getBooleanExtra("flash_red", false),
                    stallSource = stallSource,
                    stallReason = stallReason,
                    rootCause = rootCause,
                    resolutionBanner = resBanner,
                    resolutionBannerUntilMs = if (resBanner.isNotBlank()) System.currentTimeMillis() + 20_000L else 0L,
                    delaySeconds = delaySeconds,
                    mapSummary = mapSummary,
                    textCaptureStatus = textCaptureStatus,
                    textCaptureSummary = textCaptureSummary,
                    updatedAtMs = System.currentTimeMillis()
                )
                FloatingOverlayService.updateMonitorState(monitorState)
                MonitorEventStore.recordBroadcastSessionState(
                    context = context,
                    sessionId = sessionId,
                    sessionName = sessionName,
                    projectName = project,
                    partLabel = part,
                    fileName = file,
                    filePath = filePath,
                    fileType = fileType,
                    lineLabel = line,
                    dagNode = dagNode,
                    stage = "",
                    activityHeadline = activityHeadline,
                    status = status,
                    completionPct = completionPct,
                    isRunning = isRunning,
                    isStalled = isStalled,
                    stallSource = stallSource,
                    stallReason = stallReason,
                    rootCause = rootCause,
                    delaySeconds = delaySeconds,
                    resolutionSummary = resBanner,
                    mapSummary = mapSummary
                )
                if (autoStart && (monitorState.isRunning || monitorState.isStalled)) {
                    if (Settings.canDrawOverlays(context) && !FloatingOverlayService.isOverlayRunning.value) {
                        runCatching { FloatingOverlayService.start(context) }
                            .onFailure { Log.w(TAG, "Unable to auto-start overlay: ${it.message}") }
                    }
                }
            }

            ACTION_PIPELINE_STALL_ALERT -> {
                val sessionId = intent.getStringExtra("session_id").orEmpty().ifBlank { "default" }
                val sessionName = intent.getStringExtra("session_name").orEmpty().ifBlank { "Primary Session" }
                val eventKind = intent.getStringExtra("event_kind").orEmpty().ifBlank {
                    if (intent.getBooleanExtra("is_halted", false)) "pipeline_halted" else "stall"
                }
                val isHaltedAlert = intent.getBooleanExtra("is_halted", false) || eventKind == "pipeline_halted"
                val severity = intent.getStringExtra("severity").orEmpty().ifBlank { if (isHaltedAlert) "critical" else "error" }
                val actionRequired = intent.getStringExtra("action_required").orEmpty()
                val title = intent.getStringExtra("title").orEmpty().ifBlank {
                    if (isHaltedAlert) "⛔ SEVERE: Pipeline Halted" else "Small Fling Monitor Pipeline Stalled"
                }
                val message = intent.getStringExtra("message").orEmpty().ifBlank { "Capture or DAG process advancement delayed." }
                val rootCause = intent.getStringExtra("root_cause").orEmpty()
                val stage = intent.getStringExtra("stage").orEmpty()
                val project = intent.getStringExtra("project_name").orEmpty()
                val part = intent.getStringExtra("part_label").orEmpty()
                val file = intent.getStringExtra("file_name").orEmpty()
                val filePath = intent.getStringExtra("file_path").orEmpty()
                val fileType = intent.getStringExtra("file_type").orEmpty()
                val activityHeadline = intent.getStringExtra("activity_headline").orEmpty()
                val line = intent.getStringExtra("line_label").orEmpty()
                val dagNode = intent.getStringExtra("dag_node").orEmpty()
                val stallSource = intent.getStringExtra("stall_source").orEmpty()
                val delaySeconds = intent.getIntExtra("delay_seconds", 0)
                val completionPct = intent.getIntExtra("completion_pct", 0)
                val mapSummary = intent.getStringExtra("map_summary").orEmpty()
                val isTest = intent.getBooleanExtra("is_test", false)

                val details = buildString {
                    append(message)
                    if (rootCause.isNotBlank() && !message.contains(rootCause, ignoreCase = true)) {
                        append("\nRoot Cause: ").append(rootCause)
                    }
                    if (actionRequired.isNotBlank()) {
                        append("\nAction: ").append(actionRequired)
                    }
                    if (stage.isNotBlank() && !message.contains(stage, ignoreCase = true)) {
                        append("\nStage: ").append(stage)
                    }
                    val metaParts = listOfNotNull(
                        sessionName.takeIf { it.isNotBlank() }?.let { "Session: $it" },
                        project.takeIf { it.isNotBlank() }?.let { "Project: $it" },
                        part.takeIf { it.isNotBlank() }?.let { "Part: $it" },
                        file.takeIf { it.isNotBlank() }?.let {
                            if (fileType.isNotBlank()) "File: $it ($fileType)" else "File: $it"
                        },
                        line.takeIf { it.isNotBlank() }?.let { "Line: $it" },
                        dagNode.takeIf { it.isNotBlank() }?.let { "Node: $it" },
                        stallSource.takeIf { it.isNotBlank() && it != "none" }?.let { "Source: $it" + if (delaySeconds > 0) " (${delaySeconds}s)" else "" },
                        mapSummary.takeIf { it.isNotBlank() }
                    )
                    if (metaParts.isNotEmpty()) {
                        append("\n")
                        append(metaParts.joinToString(" · "))
                    }
                }

                val nowMs = System.currentTimeMillis()
                val eventId = "${eventKind}_$nowMs"
                MonitorEventStore.recordNotification(
                    context,
                    NotificationRecord(
                        id = eventId,
                        timestampIso = MonitorEventStore.nowIso(),
                        timestampMs = nowMs,
                        eventKind = eventKind,
                        title = title,
                        message = message,
                        rootCause = rootCause,
                        severity = severity,
                        actionRequired = actionRequired,
                        sessionId = sessionId,
                        sessionName = sessionName,
                        projectName = project,
                        partLabel = part,
                        fileName = file,
                        fileType = fileType,
                        lineLabel = line,
                        dagNode = dagNode,
                        activityHeadline = activityHeadline,
                        stallSource = stallSource,
                        delaySeconds = delaySeconds,
                        isTest = isTest,
                        source = "broadcast"
                    )
                )
                MonitorEventStore.recordBroadcastSessionState(
                    context = context,
                    sessionId = sessionId,
                    sessionName = sessionName,
                    projectName = project,
                    partLabel = part,
                    fileName = file,
                    filePath = filePath,
                    fileType = fileType,
                    lineLabel = line,
                    dagNode = dagNode,
                    stage = stage,
                    activityHeadline = activityHeadline,
                    status = if (isHaltedAlert) "HALTED" else "STALLED",
                    completionPct = completionPct,
                    isRunning = !isHaltedAlert,
                    isStalled = true,
                    stallSource = stallSource,
                    stallReason = message,
                    rootCause = rootCause,
                    delaySeconds = delaySeconds,
                    mapSummary = mapSummary,
                    actionRequired = actionRequired
                )

                postStallAlertNotification(context, title, message, details, sessionId, eventId)
                FloatingOverlayService.recordIncomingStallAlert(
                    title = title,
                    message = message,
                    projectName = project,
                    partLabel = part,
                    fileName = file,
                    lineLabel = line,
                    dagNode = dagNode,
                    stallSource = stallSource,
                    delaySeconds = delaySeconds,
                    isHalted = isHaltedAlert
                )
            }

            ACTION_PIPELINE_RECOVERED -> {
                val nm = context.getSystemService(NotificationManager::class.java)
                nm?.cancel(MatrixCaptureApp.NOTIFICATION_ID_STALL_ALERT)

                val sessionId = intent.getStringExtra("session_id").orEmpty().ifBlank { "default" }
                val sessionName = intent.getStringExtra("session_name").orEmpty().ifBlank { "Primary Session" }
                val project = intent.getStringExtra("project_name").orEmpty()
                val part = intent.getStringExtra("part_label").orEmpty()
                val file = intent.getStringExtra("file_name").orEmpty()
                val filePath = intent.getStringExtra("file_path").orEmpty()
                val fileType = intent.getStringExtra("file_type").orEmpty()
                val activityHeadline = intent.getStringExtra("activity_headline").orEmpty()
                val line = intent.getStringExtra("line_label").orEmpty()
                val dagNode = intent.getStringExtra("dag_node").orEmpty()
                val stage = intent.getStringExtra("stage").orEmpty()
                val status = intent.getStringExtra("status").orEmpty().ifBlank { "RUNNING" }
                val completionPct = intent.getIntExtra("completion_pct", 0)
                val isRunning = intent.getBooleanExtra("is_running", status == "RUNNING")
                val mapSummary = intent.getStringExtra("map_summary").orEmpty()
                val originalCause = intent.getStringExtra("original_root_cause").orEmpty()
                val resolutionSummary = intent.getStringExtra("resolution_summary").orEmpty()
                val downtimeSeconds = intent.getIntExtra("downtime_seconds", 0)
                val notifyUser = intent.getBooleanExtra("notify_user", true)

                val title = intent.getStringExtra("title").orEmpty().ifBlank {
                    "Stall Resolved — Resuming${if (part.isNotBlank()) " ($part)" else ""}"
                }
                val shortMsg = intent.getStringExtra("message").orEmpty().ifBlank {
                    resolutionSummary.ifBlank { "Process continuing on ${dagNode.ifBlank { "pipeline" }}" }
                }

                val nowMs = System.currentTimeMillis()
                val eventId = "rec_$nowMs"
                MonitorEventStore.recordNotification(
                    context,
                    NotificationRecord(
                        id = eventId,
                        timestampIso = MonitorEventStore.nowIso(),
                        timestampMs = nowMs,
                        eventKind = "recovered",
                        title = title,
                        message = shortMsg,
                        rootCause = originalCause,
                        resolutionSummary = resolutionSummary.ifBlank { shortMsg },
                        sessionId = sessionId,
                        sessionName = sessionName,
                        projectName = project,
                        partLabel = part,
                        fileName = file,
                        fileType = fileType,
                        lineLabel = line,
                        dagNode = dagNode,
                        activityHeadline = activityHeadline,
                        downtimeSeconds = downtimeSeconds,
                        source = "broadcast"
                    )
                )
                MonitorEventStore.recordBroadcastSessionState(
                    context = context,
                    sessionId = sessionId,
                    sessionName = sessionName,
                    projectName = project,
                    partLabel = part,
                    fileName = file,
                    filePath = filePath,
                    fileType = fileType,
                    lineLabel = line,
                    dagNode = dagNode,
                    stage = stage,
                    activityHeadline = activityHeadline,
                    status = status,
                    completionPct = completionPct,
                    isRunning = isRunning,
                    isStalled = false,
                    resolutionSummary = resolutionSummary.ifBlank { shortMsg },
                    mapSummary = mapSummary
                )

                FloatingOverlayService.clearStallAlert(resolutionBanner = resolutionSummary.ifBlank { shortMsg })

                if (notifyUser) {
                    val expanded = buildString {
                        append(shortMsg)
                        if (originalCause.isNotBlank()) {
                            append("\nResolved Issue: ").append(originalCause)
                        }
                        if (resolutionSummary.isNotBlank() && resolutionSummary != shortMsg) {
                            append("\nResolution: ").append(resolutionSummary)
                        }
                        if (downtimeSeconds > 0) {
                            append("\nStall Duration: ").append(formatShortDuration(downtimeSeconds))
                        }
                        val statusLine = listOfNotNull(
                            project.takeIf { it.isNotBlank() },
                            part.takeIf { it.isNotBlank() },
                            dagNode.takeIf { it.isNotBlank() },
                            line.takeIf { it.isNotBlank() }?.let { if (completionPct > 0) "$it ($completionPct%)" else it }
                        ).joinToString(" · ")
                        if (statusLine.isNotBlank()) {
                            append("\nNow: ").append(statusLine)
                        }
                        if (file.isNotBlank()) {
                            append("\nFile: ").append(file)
                            if (fileType.isNotBlank()) append(" ($fileType)")
                        }
                        if (stage.isNotBlank()) {
                            append("\nStage: ").append(stage)
                        }
                        if (mapSummary.isNotBlank()) {
                            append("\n").append(mapSummary)
                        }
                    }
                    postStatusResolutionNotification(
                        context = context,
                        title = title,
                        shortMessage = shortMsg,
                        expandedDetails = expanded,
                        accentColor = 0xFF10B981.toInt(),
                        iconRes = android.R.drawable.checkbox_on_background,
                        sessionId = sessionId,
                        eventId = eventId
                    )
                }

                postLiveProcessStatusNotification(
                    context = context,
                    sessionId = sessionId,
                    project = project,
                    part = part,
                    file = file,
                    fileType = fileType,
                    line = line,
                    dagNode = dagNode,
                    stage = stage,
                    status = status,
                    completionPct = completionPct,
                    isRunning = isRunning,
                    mapSummary = mapSummary,
                    lastResolution = resolutionSummary.ifBlank { shortMsg }
                )
            }

            ACTION_PIPELINE_STATUS_UPDATE -> {
                val sessionId = intent.getStringExtra("session_id").orEmpty().ifBlank { "default" }
                val sessionName = intent.getStringExtra("session_name").orEmpty().ifBlank { "Primary Session" }
                val eventKind = intent.getStringExtra("event_kind").orEmpty().ifBlank { "progress" }
                val alertUser = intent.getBooleanExtra("alert_user", false)
                val title = intent.getStringExtra("title").orEmpty()
                val message = intent.getStringExtra("message").orEmpty()
                val issueDetail = intent.getStringExtra("issue_detail").orEmpty()
                val resolutionDetail = intent.getStringExtra("resolution_detail").orEmpty()
                val project = intent.getStringExtra("project_name").orEmpty()
                val part = intent.getStringExtra("part_label").orEmpty()
                val file = intent.getStringExtra("file_name").orEmpty()
                val filePath = intent.getStringExtra("file_path").orEmpty()
                val fileType = intent.getStringExtra("file_type").orEmpty()
                val activityHeadline = intent.getStringExtra("activity_headline").orEmpty()
                val line = intent.getStringExtra("line_label").orEmpty()
                val dagNode = intent.getStringExtra("dag_node").orEmpty()
                val stage = intent.getStringExtra("stage").orEmpty()
                val status = intent.getStringExtra("status").orEmpty().ifBlank { "RUNNING" }
                val completionPct = intent.getIntExtra("completion_pct", 0)
                val isRunning = intent.getBooleanExtra("is_running", status == "RUNNING")
                val mapSummary = intent.getStringExtra("map_summary").orEmpty()
                val lastResolution = intent.getStringExtra("last_resolution").orEmpty()

                if (eventKind in setOf("issue_resolved", "resumed", "bundle_complete")) {
                    val nm = context.getSystemService(NotificationManager::class.java)
                    nm?.cancel(MatrixCaptureApp.NOTIFICATION_ID_STALL_ALERT)
                    FloatingOverlayService.clearStallAlert(resolutionBanner = resolutionDetail.ifBlank { message })
                }

                MonitorEventStore.recordBroadcastSessionState(
                    context = context,
                    sessionId = sessionId,
                    sessionName = sessionName,
                    projectName = project,
                    partLabel = part,
                    fileName = file,
                    filePath = filePath,
                    fileType = fileType,
                    lineLabel = line,
                    dagNode = dagNode,
                    stage = stage,
                    activityHeadline = activityHeadline,
                    status = status,
                    completionPct = completionPct,
                    isRunning = isRunning,
                    isStalled = false,
                    resolutionSummary = resolutionDetail.ifBlank { lastResolution },
                    mapSummary = mapSummary
                )

                if (alertUser) {
                    val accent = when (eventKind) {
                        "issue_resolved", "bundle_complete" -> 0xFF10B981.toInt()
                        "auto_recovering" -> 0xFFF59E0B.toInt()
                        else -> 0xFF3B82F6.toInt()
                    }
                    val icon = when (eventKind) {
                        "issue_resolved", "bundle_complete" -> android.R.drawable.checkbox_on_background
                        "auto_recovering" -> android.R.drawable.ic_popup_sync
                        else -> android.R.drawable.ic_dialog_info
                    }
                    val effTitle = title.ifBlank {
                        "Small Fling Monitor${if (part.isNotBlank()) " ($part)" else ""}"
                    }
                    val effShort = message.ifBlank {
                        listOfNotNull(
                            dagNode.takeIf { it.isNotBlank() },
                            file.takeIf { it.isNotBlank() },
                            line.takeIf { it.isNotBlank() }
                        ).joinToString(" · ")
                    }
                    val nowMs = System.currentTimeMillis()
                    val eventId = "${eventKind}_$nowMs"
                    MonitorEventStore.recordNotification(
                        context,
                        NotificationRecord(
                            id = eventId,
                            timestampIso = MonitorEventStore.nowIso(),
                            timestampMs = nowMs,
                            eventKind = eventKind,
                            title = effTitle,
                            message = effShort,
                            rootCause = issueDetail,
                            resolutionSummary = resolutionDetail,
                            sessionId = sessionId,
                            sessionName = sessionName,
                            projectName = project,
                            partLabel = part,
                            fileName = file,
                            fileType = fileType,
                            lineLabel = line,
                            dagNode = dagNode,
                            activityHeadline = activityHeadline,
                            source = "broadcast"
                        )
                    )
                    val expanded = buildString {
                        append(effShort)
                        if (issueDetail.isNotBlank() && !effShort.contains(issueDetail, ignoreCase = true)) {
                            append("\nIssue: ").append(issueDetail)
                        }
                        if (resolutionDetail.isNotBlank() && !effShort.contains(resolutionDetail, ignoreCase = true)) {
                            append("\nAction: ").append(resolutionDetail)
                        }
                        val meta = listOfNotNull(
                            project.takeIf { it.isNotBlank() },
                            part.takeIf { it.isNotBlank() },
                            dagNode.takeIf { it.isNotBlank() },
                            line.takeIf { it.isNotBlank() }?.let { if (completionPct > 0) "$it ($completionPct%)" else it }
                        ).joinToString(" · ")
                        if (meta.isNotBlank()) {
                            append("\nStatus: ").append(meta)
                        }
                        if (file.isNotBlank()) {
                            append("\nFile: ").append(file)
                            if (fileType.isNotBlank()) append(" ($fileType)")
                        }
                        if (stage.isNotBlank()) {
                            append("\nStage: ").append(stage)
                        }
                        if (mapSummary.isNotBlank()) {
                            append("\n").append(mapSummary)
                        }
                    }
                    postStatusResolutionNotification(
                        context = context,
                        title = effTitle,
                        shortMessage = effShort,
                        expandedDetails = expanded,
                        accentColor = accent,
                        iconRes = icon,
                        sessionId = sessionId,
                        eventId = eventId
                    )
                }

                postLiveProcessStatusNotification(
                    context = context,
                    sessionId = sessionId,
                    project = project,
                    part = part,
                    file = file,
                    fileType = fileType,
                    line = line,
                    dagNode = dagNode,
                    stage = stage,
                    status = status,
                    completionPct = completionPct,
                    isRunning = isRunning,
                    mapSummary = mapSummary,
                    lastResolution = resolutionDetail.ifBlank { lastResolution }
                )
            }
        }
    }

    private fun formatShortDuration(seconds: Int): String {
        val sec = seconds.coerceAtLeast(0)
        if (sec < 60) return "${sec}s"
        val mins = sec / 60
        val rem = sec % 60
        if (mins < 60) return if (rem > 0) "${mins}m ${rem}s" else "${mins}m"
        val hrs = mins / 60
        val remM = mins % 60
        return if (remM > 0) "${hrs}h ${remM}m" else "${hrs}h"
    }

    private fun createMainPendingIntent(
        context: Context,
        requestCode: Int,
        openTab: MonitorTab,
        sessionId: String = "default",
        eventId: String = ""
    ): PendingIntent {
        val openIntent = Intent(context, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
            putExtra(MainActivity.EXTRA_OPEN_TAB, openTab.key)
            putExtra(MainActivity.EXTRA_SESSION_ID, sessionId)
            if (eventId.isNotBlank()) putExtra(MainActivity.EXTRA_EVENT_ID, eventId)
        }
        return PendingIntent.getActivity(
            context,
            requestCode,
            openIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
    }

    private fun postStallAlertNotification(
        context: Context,
        title: String,
        shortMessage: String,
        expandedDetails: String,
        sessionId: String,
        eventId: String
    ) {
        val nm = context.getSystemService(NotificationManager::class.java) ?: return
        val pi = createMainPendingIntent(
            context = context,
            requestCode = MatrixCaptureApp.NOTIFICATION_ID_STALL_ALERT,
            openTab = MonitorTab.ALERTS,
            sessionId = sessionId,
            eventId = eventId
        )
        val notification = NotificationCompat.Builder(context, MatrixCaptureApp.CHANNEL_ID_ALERTS)
            .setSmallIcon(android.R.drawable.stat_sys_warning)
            .setContentTitle(title)
            .setContentText(shortMessage)
            .setStyle(NotificationCompat.BigTextStyle().bigText(expandedDetails))
            .setPriority(NotificationCompat.PRIORITY_MAX)
            .setCategory(NotificationCompat.CATEGORY_ALARM)
            .setColor(0xFFDC2626.toInt())
            .setAutoCancel(true)
            .setContentIntent(pi)
            .setDefaults(NotificationCompat.DEFAULT_ALL)
            .build()
        runCatching {
            nm.notify(MatrixCaptureApp.NOTIFICATION_ID_STALL_ALERT, notification)
        }.onFailure {
            Log.w(TAG, "Failed to post stall notification: ${it.message}")
        }
    }

    private fun postStatusResolutionNotification(
        context: Context,
        title: String,
        shortMessage: String,
        expandedDetails: String,
        accentColor: Int,
        iconRes: Int,
        sessionId: String,
        eventId: String
    ) {
        val nm = context.getSystemService(NotificationManager::class.java) ?: return
        val pi = createMainPendingIntent(
            context = context,
            requestCode = MatrixCaptureApp.NOTIFICATION_ID_RESOLUTION,
            openTab = MonitorTab.ALERTS,
            sessionId = sessionId,
            eventId = eventId
        )
        val notification = NotificationCompat.Builder(context, MatrixCaptureApp.CHANNEL_ID_STATUS)
            .setSmallIcon(iconRes)
            .setContentTitle(title)
            .setContentText(shortMessage)
            .setStyle(NotificationCompat.BigTextStyle().bigText(expandedDetails))
            .setPriority(NotificationCompat.PRIORITY_DEFAULT)
            .setCategory(NotificationCompat.CATEGORY_STATUS)
            .setColor(accentColor)
            .setAutoCancel(true)
            .setContentIntent(pi)
            .build()
        runCatching {
            nm.notify(MatrixCaptureApp.NOTIFICATION_ID_RESOLUTION, notification)
        }.onFailure {
            Log.w(TAG, "Failed to post status/resolution notification: ${it.message}")
        }
    }

    private fun postLiveProcessStatusNotification(
        context: Context,
        sessionId: String,
        project: String,
        part: String,
        file: String,
        fileType: String,
        line: String,
        dagNode: String,
        stage: String,
        status: String,
        completionPct: Int,
        isRunning: Boolean,
        mapSummary: String,
        lastResolution: String
    ) {
        val nm = context.getSystemService(NotificationManager::class.java) ?: return
        val pi = createMainPendingIntent(
            context = context,
            requestCode = MatrixCaptureApp.NOTIFICATION_ID_PROCESS_STATUS,
            openTab = MonitorTab.LIVE,
            sessionId = sessionId
        )
        val pct = completionPct.coerceIn(0, 100)
        val header = buildString {
            append(project.ifBlank { "Small Fling Monitor" })
            if (part.isNotBlank()) append(" · ").append(part)
            if (status == "COMPLETED") {
                append(" · Complete")
            } else if (pct > 0) {
                append(" · ").append(pct).append("%")
            }
        }
        val summary = listOfNotNull(
            dagNode.takeIf { it.isNotBlank() },
            file.takeIf { it.isNotBlank() },
            line.takeIf { it.isNotBlank() }
        ).joinToString(" · ").ifBlank { status }

        val expanded = buildString {
            append("Status: ").append(status)
            if (dagNode.isNotBlank()) append(" · ").append(dagNode)
            if (file.isNotBlank()) {
                append("\nFile: ").append(file)
                if (fileType.isNotBlank()) append(" ($fileType)")
            }
            if (line.isNotBlank()) append("\nProgress: ").append(line).append(if (pct > 0) " ($pct%)" else "")
            if (stage.isNotBlank()) append("\nStage: ").append(stage)
            if (lastResolution.isNotBlank()) append("\nLast Resolved: ").append(lastResolution)
            if (mapSummary.isNotBlank()) append("\n").append(mapSummary)
        }

        val builder = NotificationCompat.Builder(context, MatrixCaptureApp.CHANNEL_ID_PROGRESS)
            .setSmallIcon(if (status == "COMPLETED") android.R.drawable.checkbox_on_background else android.R.drawable.stat_notify_sync)
            .setContentTitle(header)
            .setContentText(summary)
            .setStyle(NotificationCompat.BigTextStyle().bigText(expanded))
            .setPriority(NotificationCompat.PRIORITY_LOW)
            .setCategory(NotificationCompat.CATEGORY_PROGRESS)
            .setColor(if (status == "COMPLETED") 0xFF10B981.toInt() else 0xFF22D3EE.toInt())
            .setOnlyAlertOnce(true)
            .setOngoing(isRunning)
            .setAutoCancel(!isRunning)
            .setContentIntent(pi)

        if (isRunning && pct in 1..100) {
            builder.setProgress(100, pct, false)
        } else if (isRunning) {
            builder.setProgress(0, 0, true)
        }

        runCatching {
            nm.notify(MatrixCaptureApp.NOTIFICATION_ID_PROCESS_STATUS, builder.build())
        }.onFailure {
            Log.w(TAG, "Failed to update live process notification: ${it.message}")
        }
    }

    companion object {
        private const val TAG = "KioskCommandReceiver"

        const val ACTION_LOCK_EXTERNAL_DISPLAY = "com.matrixcapture.app.action.LOCK_EXTERNAL_DISPLAY"
        const val ACTION_RELEASE_LOCK = "com.matrixcapture.app.action.RELEASE_LOCK"
        const val ACTION_QUERY_STATUS = "com.matrixcapture.app.action.QUERY_STATUS"
        const val ACTION_AUTO_REFRESH_DISPLAY = "com.matrixcapture.app.action.AUTO_REFRESH_DISPLAY"
        const val ACTION_UPDATE_OVERLAY_STATUS = "com.matrixcapture.app.action.UPDATE_OVERLAY_STATUS"
        const val ACTION_PIPELINE_STALL_ALERT = "com.matrixcapture.app.action.PIPELINE_STALL_ALERT"
        const val ACTION_PIPELINE_RECOVERED = "com.matrixcapture.app.action.PIPELINE_RECOVERED"
        const val ACTION_PIPELINE_STATUS_UPDATE = "com.matrixcapture.app.action.PIPELINE_STATUS_UPDATE"

        const val EXTRA_DISPLAY_ID = "display_id"
        const val EXTRA_PACKAGE_ID = "package_id"
        const val EXTRA_MODE = "mode"
        const val EXTRA_SUPPRESS_HOTKEYS = "suppress_hotkeys"
        const val EXTRA_DISABLE_STATUS_BAR = "disable_status_bar"
        const val EXTRA_PREVENT_SLEEP = "prevent_sleep"
    }
}
