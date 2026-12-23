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
import com.matrixcapture.app.service.FloatingOverlayService
import com.matrixcapture.app.ui.MainActivity

/**
 * BroadcastReceiver exposing remote RPC commands for ADB and backend synchronization.
 * Supports:
 * - LOCK_EXTERNAL_DISPLAY / RELEASE_LOCK / QUERY_STATUS / AUTO_REFRESH_DISPLAY
 * - UPDATE_OVERLAY_STATUS (drives Pixel 8 phone overlay with live project/part/file/line & red stall flash)
 * - PIPELINE_STALL_ALERT (posts high-priority notification on secondary Pixel 10 device on data-driven stall)
 * - PIPELINE_RECOVERED (clears active stall alert & red flash)
 */
class KioskCommandReceiver : BroadcastReceiver() {

    override fun onReceive(context: Context, intent: Intent) {
        val action = intent.action ?: return
        Log.i(TAG, "Received Kiosk/Monitor RPC action: $action")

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
                val monitorState = FloatingOverlayService.OverlayMonitorState(
                    projectName = intent.getStringExtra("project_name").orEmpty(),
                    partLabel = intent.getStringExtra("part_label").orEmpty(),
                    partFileName = intent.getStringExtra("part_file_name").orEmpty(),
                    fileName = intent.getStringExtra("file_name").orEmpty(),
                    lineLabel = intent.getStringExtra("line_label").orEmpty(),
                    currentPage = intent.getIntExtra("current_page", 0),
                    currentTopLine = intent.getIntExtra("current_top_line", 0),
                    currentBottomLine = intent.getIntExtra("current_bottom_line", 0),
                    frontierLine = intent.getIntExtra("frontier_line", 0),
                    targetTotalLines = intent.getIntExtra("target_total_lines", 0),
                    completionPercent = intent.getIntExtra("completion_pct", 0),
                    dagNode = intent.getStringExtra("dag_node").orEmpty(),
                    status = intent.getStringExtra("status").orEmpty().ifBlank { "IDLE" },
                    isRunning = intent.getBooleanExtra("is_running", false),
                    isStalled = intent.getBooleanExtra("is_stalled", false),
                    flashRed = intent.getBooleanExtra("flash_red", false),
                    stallSource = intent.getStringExtra("stall_source").orEmpty().ifBlank { "none" },
                    stallReason = intent.getStringExtra("stall_reason").orEmpty(),
                    delaySeconds = intent.getIntExtra("delay_seconds", 0),
                    mapSummary = intent.getStringExtra("map_summary").orEmpty(),
                    updatedAtMs = System.currentTimeMillis()
                )
                FloatingOverlayService.updateMonitorState(monitorState)
                if (autoStart && (monitorState.isRunning || monitorState.isStalled)) {
                    if (Settings.canDrawOverlays(context) && !FloatingOverlayService.isOverlayRunning.value) {
                        runCatching { FloatingOverlayService.start(context) }
                            .onFailure { Log.w(TAG, "Unable to auto-start overlay: ${it.message}") }
                    }
                }
            }

            ACTION_PIPELINE_STALL_ALERT -> {
                val title = intent.getStringExtra("title").orEmpty().ifBlank { "Small-Fling Pipeline Stalled" }
                val message = intent.getStringExtra("message").orEmpty().ifBlank { "Capture or DAG process advancement delayed." }
                val project = intent.getStringExtra("project_name").orEmpty()
                val part = intent.getStringExtra("part_label").orEmpty()
                val file = intent.getStringExtra("file_name").orEmpty()
                val line = intent.getStringExtra("line_label").orEmpty()
                val dagNode = intent.getStringExtra("dag_node").orEmpty()
                val stallSource = intent.getStringExtra("stall_source").orEmpty()
                val delaySeconds = intent.getIntExtra("delay_seconds", 0)
                val mapSummary = intent.getStringExtra("map_summary").orEmpty()

                val details = buildString {
                    append(message)
                    val metaParts = listOfNotNull(
                        project.takeIf { it.isNotBlank() }?.let { "Project: $it" },
                        part.takeIf { it.isNotBlank() }?.let { "Part: $it" },
                        file.takeIf { it.isNotBlank() }?.let { "File: $it" },
                        line.takeIf { it.isNotBlank() }?.let { "Line: $it" },
                        dagNode.takeIf { it.isNotBlank() }?.let { "Node: $it" },
                        stallSource.takeIf { it.isNotBlank() && it != "none" }?.let { "Source: $it (${delaySeconds}s)" },
                        mapSummary.takeIf { it.isNotBlank() }
                    )
                    if (metaParts.isNotEmpty()) {
                        append("\n")
                        append(metaParts.joinToString(" · "))
                    }
                }

                postStallAlertNotification(context, title, message, details)
                FloatingOverlayService.recordIncomingStallAlert(
                    title = title,
                    message = message,
                    projectName = project,
                    partLabel = part,
                    fileName = file,
                    lineLabel = line,
                    dagNode = dagNode,
                    stallSource = stallSource,
                    delaySeconds = delaySeconds
                )
            }

            ACTION_PIPELINE_RECOVERED -> {
                val nm = context.getSystemService(NotificationManager::class.java)
                nm?.cancel(MatrixCaptureApp.NOTIFICATION_ID_STALL_ALERT)
                FloatingOverlayService.clearStallAlert()
            }
        }
    }

    private fun postStallAlertNotification(
        context: Context,
        title: String,
        shortMessage: String,
        expandedDetails: String
    ) {
        val nm = context.getSystemService(NotificationManager::class.java) ?: return
        val openIntent = Intent(context, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP
        }
        val pi = PendingIntent.getActivity(
            context,
            MatrixCaptureApp.NOTIFICATION_ID_STALL_ALERT,
            openIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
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

    companion object {
        private const val TAG = "KioskCommandReceiver"

        const val ACTION_LOCK_EXTERNAL_DISPLAY = "com.matrixcapture.app.action.LOCK_EXTERNAL_DISPLAY"
        const val ACTION_RELEASE_LOCK = "com.matrixcapture.app.action.RELEASE_LOCK"
        const val ACTION_QUERY_STATUS = "com.matrixcapture.app.action.QUERY_STATUS"
        const val ACTION_AUTO_REFRESH_DISPLAY = "com.matrixcapture.app.action.AUTO_REFRESH_DISPLAY"
        const val ACTION_UPDATE_OVERLAY_STATUS = "com.matrixcapture.app.action.UPDATE_OVERLAY_STATUS"
        const val ACTION_PIPELINE_STALL_ALERT = "com.matrixcapture.app.action.PIPELINE_STALL_ALERT"
        const val ACTION_PIPELINE_RECOVERED = "com.matrixcapture.app.action.PIPELINE_RECOVERED"

        const val EXTRA_DISPLAY_ID = "display_id"
        const val EXTRA_PACKAGE_ID = "package_id"
        const val EXTRA_MODE = "mode"
        const val EXTRA_SUPPRESS_HOTKEYS = "suppress_hotkeys"
        const val EXTRA_DISABLE_STATUS_BAR = "disable_status_bar"
        const val EXTRA_PREVENT_SLEEP = "prevent_sleep"
    }
}
