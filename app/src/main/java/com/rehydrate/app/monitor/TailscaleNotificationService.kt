package com.rehydrate.app.monitor

import android.app.Notification
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.util.Log
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.rehydrate.app.RehydrateApp
import com.rehydrate.app.ui.MainActivity
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import okhttp3.WebSocket
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Persistent background notification monitor over Tailscale VPN (HTTP + WebSocket).
 *
 * Delivers Rehydrate stall, halt, recovery, milestone, and live progress notifications directly
 * over Tailscale (`http://100.122.63.74:8000` / `http://reframer.tail4688ee.ts.net:8000`) even
 * when away from home Wi-Fi on 5G cellular and even if ADB is disconnected.
 *
 * Deduplicates cleanly against ADB broadcasts in [MonitorEventStore] so alerts never double-fire.
 */
class TailscaleNotificationService : Service() {

    private val serviceScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val api = RehydrateApiClient()
    private val pollInFlight = AtomicBoolean(false)

    private var pollLoopJob: Job? = null
    private var wsDebounceJob: Job? = null
    private var activeWs: WebSocket? = null
    private var wsBaseUrl: String = ""
    @Volatile
    private var wsConnected: Boolean = false
    private var lastAlertStateBySession: MutableMap<String, String> = mutableMapOf()

    override fun onCreate() {
        super.onCreate()
        MonitorEventStore.initialize(this)
        _isRunning.value = true
        promoteToForeground(
            buildOngoingStatusNotification(
                context = this,
                title = "Rehydrate · Tailscale Monitor",
                summary = "Connecting over Tailscale VPN...",
                expanded = "Monitoring autonomous Rehydrate sessions over Tailscale VPN (100.122.63.74:8000).",
                completionPct = 0,
                isRunning = false,
                isAlert = false,
                sessionId = "default"
            )
        )
        TailscaleAlertWorker.schedule(this)
        startMonitorLoop()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == ACTION_STOP) {
            stopSelf()
            return START_NOT_STICKY
        }
        _isRunning.value = true
        if (pollLoopJob?.isActive != true) {
            startMonitorLoop()
        } else {
            serviceScope.launch { pollOnce() }
        }
        return START_STICKY
    }

    override fun onTimeout(startId: Int, fgsType: Int) {
        Log.w(TAG, "Foreground dataSync timeout reached; handing off to WorkManager backup")
        TailscaleAlertWorker.schedule(this)
        stopSelf(startId)
    }

    override fun onDestroy() {
        _isRunning.value = false
        closeWebSocket()
        pollLoopJob?.cancel()
        wsDebounceJob?.cancel()
        serviceScope.cancel()
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    private fun promoteToForeground(notification: Notification) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            startForeground(
                RehydrateApp.NOTIFICATION_ID_PROCESS_STATUS,
                notification,
                ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC
            )
        } else {
            startForeground(RehydrateApp.NOTIFICATION_ID_PROCESS_STATUS, notification)
        }
    }

    private fun startMonitorLoop() {
        pollLoopJob?.cancel()
        pollLoopJob = serviceScope.launch {
            while (isActive) {
                pollOnce()
                delay(if (wsConnected) WS_POLL_INTERVAL_MS else HTTP_POLL_INTERVAL_MS)
            }
        }
    }

    private suspend fun pollOnce() {
        if (!pollInFlight.compareAndSet(false, true)) return
        try {
            val result = api.fetchMobileDashboard(targetSessionId = null)
            result.onSuccess { fetched ->
                ensureWebSocketConnected(fetched.baseUrl, fetched.snapshot.selectedSessionId)
                TailscaleAlertEvaluator.processSnapshot(
                    context = this@TailscaleNotificationService,
                    snapshot = fetched.snapshot,
                    baseUrl = fetched.baseUrl,
                    wsConnected = wsConnected,
                    lastAlertStateBySession = lastAlertStateBySession
                )
            }.onFailure { err ->
                Log.w(TAG, "Tailscale poll failed: ${err.message}")
                val nm = getSystemService(NotificationManager::class.java)
                nm?.notify(
                    RehydrateApp.NOTIFICATION_ID_PROCESS_STATUS,
                    buildOngoingStatusNotification(
                        context = this@TailscaleNotificationService,
                        title = "Rehydrate · Tailscale Reconnecting",
                        summary = "Waiting for 100.122.63.74:8000...",
                        expanded = "Tailscale VPN monitor will automatically reconnect and resume stall/progress alerts.\nLast error: ${err.message ?: "unreachable"}",
                        completionPct = 0,
                        isRunning = false,
                        isAlert = false,
                        sessionId = "default"
                    )
                )
            }
        } finally {
            pollInFlight.set(false)
        }
    }

    private fun ensureWebSocketConnected(baseUrl: String, sessionId: String) {
        val cleanBase = baseUrl.trim()
        if (cleanBase.isBlank()) return
        if (activeWs != null && wsBaseUrl == cleanBase && wsConnected) return
        closeWebSocket()
        wsBaseUrl = cleanBase
        activeWs = api.connectWebSocket(
            baseUrl = cleanBase,
            sessionId = sessionId.ifBlank { "default" },
            onConnected = {
                wsConnected = true
                Log.i(TAG, "Tailscale monitor WebSocket connected: $cleanBase")
            },
            onEvent = { evType ->
                if (evType in WATCHED_WS_EVENTS) {
                    scheduleDebouncedPoll()
                }
            },
            onDisconnected = {
                wsConnected = false
                activeWs = null
            }
        )
    }

    private fun scheduleDebouncedPoll() {
        if (wsDebounceJob?.isActive == true) return
        wsDebounceJob = serviceScope.launch {
            delay(450L)
            pollOnce()
        }
    }

    private fun closeWebSocket() {
        runCatching { activeWs?.close(1000, "shutdown") }
        activeWs = null
        wsConnected = false
        wsBaseUrl = ""
    }

    companion object {
        private const val TAG = "TailscaleMonitorSvc"
        private const val HTTP_POLL_INTERVAL_MS = 12_000L
        private const val WS_POLL_INTERVAL_MS = 20_000L
        const val ACTION_START = "com.rehydrate.app.action.START_TAILSCALE_MONITOR"
        const val ACTION_STOP = "com.rehydrate.app.action.STOP_TAILSCALE_MONITOR"

        private val WATCHED_WS_EVENTS = setOf(
            "pipeline_stall_alert",
            "pipeline_stall_recovered",
            "pipeline_status_notification",
            "dag_updated",
            "sessions_updated",
            "multipart_transition_status",
            "project_switched"
        )

        private val _isRunning = MutableStateFlow(false)
        val isRunning = _isRunning.asStateFlow()

        fun ensureRunning(context: Context) {
            val appCtx = context.applicationContext
            TailscaleAlertWorker.schedule(appCtx)
            if (_isRunning.value) return
            val intent = Intent(appCtx, TailscaleNotificationService::class.java).apply {
                action = ACTION_START
            }
            runCatching {
                ContextCompat.startForegroundService(appCtx, intent)
            }.onFailure { err ->
                Log.w(TAG, "Unable to start TailscaleNotificationService: ${err.message}")
            }
        }

        fun stop(context: Context) {
            val appCtx = context.applicationContext
            val intent = Intent(appCtx, TailscaleNotificationService::class.java).apply {
                action = ACTION_STOP
            }
            runCatching { appCtx.stopService(intent) }
        }

        internal fun createMainPendingIntent(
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

        internal fun buildOngoingStatusNotification(
            context: Context,
            title: String,
            summary: String,
            expanded: String,
            completionPct: Int,
            isRunning: Boolean,
            isAlert: Boolean,
            sessionId: String
        ): Notification {
            val pi = createMainPendingIntent(
                context = context,
                requestCode = RehydrateApp.NOTIFICATION_ID_PROCESS_STATUS,
                openTab = if (isAlert) MonitorTab.ALERTS else MonitorTab.LIVE,
                sessionId = sessionId
            )
            val pct = completionPct.coerceIn(0, 100)
            val iconRes = when {
                isAlert -> android.R.drawable.stat_sys_warning
                isRunning -> android.R.drawable.stat_notify_sync
                else -> android.R.drawable.ic_dialog_info
            }
            val accentColor = when {
                isAlert -> 0xFFDC2626.toInt()
                isRunning -> 0xFF22D3EE.toInt()
                else -> 0xFF10B981.toInt()
            }
            val builder = NotificationCompat.Builder(context, RehydrateApp.CHANNEL_ID_PROGRESS)
                .setSmallIcon(iconRes)
                .setContentTitle(title)
                .setContentText(summary)
                .setStyle(NotificationCompat.BigTextStyle().bigText(expanded))
                .setPriority(NotificationCompat.PRIORITY_LOW)
                .setCategory(NotificationCompat.CATEGORY_PROGRESS)
                .setColor(accentColor)
                .setOnlyAlertOnce(true)
                .setOngoing(true)
                .setContentIntent(pi)

            if (isRunning && pct in 1..100) {
                builder.setProgress(100, pct, false)
            } else if (isRunning) {
                builder.setProgress(0, 0, true)
            }
            return builder.build()
        }
    }
}

/**
 * Shared alert evaluator used by both [TailscaleNotificationService] (real-time) and
 * [TailscaleAlertWorker] (WorkManager 15-minute safety net).
 */
internal object TailscaleAlertEvaluator {
    private const val TAG = "TailscaleAlertEval"
    private const val RECENT_ALERT_WINDOW_MS = 30L * 60L * 1000L // 30 minutes
    private val ALERT_EVENT_KINDS = setOf(
        "pipeline_halted",
        "stall",
        "recovered",
        "issue_resolved",
        "bundle_complete",
        "milestone",
        "auto_recovering",
        "resumed"
    )

    fun processSnapshot(
        context: Context,
        snapshot: MobileDashboardSnapshot,
        baseUrl: String,
        wsConnected: Boolean,
        lastAlertStateBySession: MutableMap<String, String>? = null
    ) {
        MonitorEventStore.initialize(context)
        val nm = context.getSystemService(NotificationManager::class.java) ?: return
        val seenKeys = MonitorEventStore.getVpnSeenAlertKeys(context)
        val baselineReady = MonitorEventStore.isVpnBaselineReady(context)
        val newlySeenKeys = mutableListOf<String>()
        val nowMs = System.currentTimeMillis()

        // 1. Seed baseline on very first run so historical alerts don't re-buzz
        if (!baselineReady) {
            for (n in snapshot.notifications) {
                newlySeenKeys.add(n.id)
                newlySeenKeys.add(n.stableAlertKey())
            }
            MonitorEventStore.markVpnAlertKeysSeen(context, newlySeenKeys)
            MonitorEventStore.markVpnBaselineReady(context)
            lastAlertStateBySession?.let { map ->
                for (s in snapshot.sessions) {
                    map[s.sessionId] = stateTagFor(s)
                }
            }
            Log.i(TAG, "Tailscale notification baseline seeded (${snapshot.notifications.size} historical records)")
        } else {
            // 2. Dispatch any NEW backend alerts not yet seen and not already delivered by ADB broadcast
            val ordered = snapshot.notifications.sortedBy { it.timestampMs }
            for (rec in ordered) {
                val stableKey = rec.stableAlertKey()
                if (rec.id in seenKeys || stableKey in seenKeys) continue
                newlySeenKeys.add(rec.id)
                newlySeenKeys.add(stableKey)

                val kind = rec.eventKind.trim().lowercase()
                if (kind !in ALERT_EVENT_KINDS) continue
                if (rec.timestampMs > 0L && (nowMs - rec.timestampMs) > RECENT_ALERT_WINDOW_MS) continue
                if (MonitorEventStore.isDismissed(rec)) continue
                if (MonitorEventStore.wasRecentlyNotifiedByBroadcast(rec)) {
                    Log.d(TAG, "Skipping VPN notification (already delivered via ADB): ${rec.title}")
                    continue
                }

                postBackendNotification(context, nm, rec)
            }
            if (newlySeenKeys.isNotEmpty()) {
                MonitorEventStore.markVpnAlertKeysSeen(context, newlySeenKeys)
            }

            // 3. Session state transition guard (catches immediate halt/stall/recovery transitions)
            if (lastAlertStateBySession != null) {
                for (s in snapshot.sessions) {
                    val prev = lastAlertStateBySession[s.sessionId]
                    val next = stateTagFor(s)
                    lastAlertStateBySession[s.sessionId] = next
                    if (prev == null || prev == next) continue

                    if (next == "HALTED" || next == "STALLED") {
                        val synKey = "state|${s.sessionId}|$next|${s.projectName}|${s.partLabel}|${s.haltedNodeLabel}|${nowMs / 60_000L}"
                        if (synKey !in seenKeys) {
                            MonitorEventStore.markVpnAlertKeysSeen(context, listOf(synKey))
                            val isHalt = next == "HALTED"
                            val title = if (isHalt) {
                                "⛔ SEVERE: Pipeline Halted (${s.name})"
                            } else {
                                "Rehydrate Stalled (${s.name})"
                            }
                            val msg = s.haltError.ifBlank { s.stallReason }.ifBlank {
                                "${s.projectName} · ${s.partLabel} · ${s.dagNodeLabel}"
                            }
                            postHighPriorityAlert(
                                context = context,
                                nm = nm,
                                title = title,
                                shortMessage = msg,
                                expandedDetails = buildString {
                                    append(msg)
                                    append("\nSession: ").append(s.name)
                                    if (s.projectName.isNotBlank()) append(" · ").append(s.projectName)
                                    if (s.partLabel.isNotBlank()) append(" · ").append(s.partLabel)
                                    if (s.activeFileName.isNotBlank()) append("\nFile: ").append(s.activeFileName)
                                    append("\nDelivered via Tailscale VPN")
                                },
                                sessionId = s.sessionId,
                                eventId = synKey
                            )
                        }
                    } else if ((prev == "HALTED" || prev == "STALLED") && (next == "RUNNING" || next == "COMPLETED")) {
                        nm.cancel(RehydrateApp.NOTIFICATION_ID_STALL_ALERT)
                    }
                }
            }
        }

        // 4. Update the quiet live ongoing progress card
        updateLiveStatusCard(context, nm, snapshot, baseUrl, wsConnected)
    }

    private fun stateTagFor(s: SessionSummary): String = when {
        s.isHalted || s.status.equals("HALTED", ignoreCase = true) -> "HALTED"
        s.isStalled || s.status.equals("STALLED", ignoreCase = true) -> "STALLED"
        s.isRunning -> "RUNNING"
        s.status.equals("COMPLETED", ignoreCase = true) -> "COMPLETED"
        else -> "IDLE"
    }

    private fun postBackendNotification(context: Context, nm: NotificationManager, rec: NotificationRecord) {
        val kind = rec.eventKind.trim().lowercase()
        val isSevere = kind == "pipeline_halted" || kind == "stall" || rec.severity.equals("critical", ignoreCase = true)
        val expanded = buildString {
            append(rec.message.ifBlank { rec.title })
            if (rec.rootCause.isNotBlank() && !rec.message.contains(rec.rootCause, ignoreCase = true)) {
                append("\nRoot Cause: ").append(rec.rootCause)
            }
            if (rec.resolutionSummary.isNotBlank() && !rec.message.contains(rec.resolutionSummary, ignoreCase = true)) {
                append("\nResolution: ").append(rec.resolutionSummary)
            }
            if (rec.actionRequired.isNotBlank()) {
                append("\nAction: ").append(rec.actionRequired)
            }
            val meta = listOfNotNull(
                rec.sessionName.takeIf { it.isNotBlank() }?.let { "Session: $it" },
                rec.projectName.takeIf { it.isNotBlank() },
                rec.partLabel.takeIf { it.isNotBlank() },
                rec.fileName.takeIf { it.isNotBlank() },
                rec.lineLabel.takeIf { it.isNotBlank() },
                rec.dagNode.takeIf { it.isNotBlank() }
            ).joinToString(" · ")
            if (meta.isNotBlank()) append("\n").append(meta)
            append("\nVia Tailscale VPN")
        }

        if (isSevere) {
            postHighPriorityAlert(
                context = context,
                nm = nm,
                title = rec.title.ifBlank { "Rehydrate Pipeline Alert" },
                shortMessage = rec.message.ifBlank { rec.rootCause.ifBlank { "Pipeline needs attention" } },
                expandedDetails = expanded,
                sessionId = rec.sessionId,
                eventId = rec.id
            )
        } else {
            if (kind in setOf("recovered", "issue_resolved", "resumed", "bundle_complete")) {
                nm.cancel(RehydrateApp.NOTIFICATION_ID_STALL_ALERT)
            }
            val accent = when (kind) {
                "recovered", "issue_resolved", "bundle_complete" -> 0xFF10B981.toInt()
                "auto_recovering" -> 0xFFF59E0B.toInt()
                else -> 0xFF3B82F6.toInt()
            }
            val icon = when (kind) {
                "recovered", "issue_resolved", "bundle_complete" -> android.R.drawable.checkbox_on_background
                "auto_recovering" -> android.R.drawable.ic_popup_sync
                else -> android.R.drawable.ic_dialog_info
            }
            val pi = TailscaleNotificationService.createMainPendingIntent(
                context = context,
                requestCode = RehydrateApp.NOTIFICATION_ID_RESOLUTION,
                openTab = MonitorTab.ALERTS,
                sessionId = rec.sessionId,
                eventId = rec.id
            )
            val notif = NotificationCompat.Builder(context, RehydrateApp.CHANNEL_ID_STATUS)
                .setSmallIcon(icon)
                .setContentTitle(rec.title.ifBlank { "Rehydrate Update" })
                .setContentText(rec.message.ifBlank { rec.resolutionSummary })
                .setStyle(NotificationCompat.BigTextStyle().bigText(expanded))
                .setPriority(NotificationCompat.PRIORITY_DEFAULT)
                .setCategory(NotificationCompat.CATEGORY_STATUS)
                .setColor(accent)
                .setAutoCancel(true)
                .setContentIntent(pi)
                .build()
            runCatching { nm.notify(RehydrateApp.NOTIFICATION_ID_RESOLUTION, notif) }
        }
    }

    private fun postHighPriorityAlert(
        context: Context,
        nm: NotificationManager,
        title: String,
        shortMessage: String,
        expandedDetails: String,
        sessionId: String,
        eventId: String
    ) {
        val pi = TailscaleNotificationService.createMainPendingIntent(
            context = context,
            requestCode = RehydrateApp.NOTIFICATION_ID_STALL_ALERT,
            openTab = MonitorTab.ALERTS,
            sessionId = sessionId,
            eventId = eventId
        )
        val notif = NotificationCompat.Builder(context, RehydrateApp.CHANNEL_ID_ALERTS)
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
        runCatching { nm.notify(RehydrateApp.NOTIFICATION_ID_STALL_ALERT, notif) }
    }

    private fun updateLiveStatusCard(
        context: Context,
        nm: NotificationManager,
        snapshot: MobileDashboardSnapshot,
        baseUrl: String,
        wsConnected: Boolean
    ) {
        val focus = snapshot.sessions.firstOrNull { it.isHalted || it.isStalled }
            ?: snapshot.sessions.firstOrNull { it.isRunning }
            ?: snapshot.sessions.firstOrNull { it.sessionId == snapshot.selectedSessionId }
            ?: snapshot.sessions.firstOrNull()

        val isAlert = (snapshot.haltedSessionCount > 0 || snapshot.stalledSessionCount > 0) ||
            (focus?.isHalted == true || focus?.isStalled == true)
        val anyRunning = snapshot.runningSessionCount > 0 || focus?.isRunning == true
        val viaLabel = when {
            baseUrl.contains("100.") || baseUrl.contains(".ts.net") ->
                if (wsConnected) "Tailscale VPN · Live WS" else "Tailscale VPN · HTTP"
            else -> baseUrl.removePrefix("http://").removePrefix("https://")
        }

        val title = buildString {
            append(focus?.projectName?.ifBlank { "Rehydrate" } ?: "Rehydrate")
            focus?.partLabel?.takeIf { it.isNotBlank() }?.let { append(" · ").append(it) }
            when {
                isAlert -> append(" · ATTENTION")
                anyRunning && (focus?.percent ?: 0) > 0 -> append(" · ").append(focus?.percent).append("%")
                anyRunning -> append(" · RUNNING")
                else -> append(" · ").append(focus?.status?.ifBlank { "READY" } ?: "READY")
            }
        }

        val summary = listOfNotNull(
            focus?.dagNodeLabel?.takeIf { it.isNotBlank() && it != "Standby" },
            focus?.activeFileName?.takeIf { it.isNotBlank() },
            focus?.activityHeadline?.takeIf { it.isNotBlank() }
        ).firstOrNull() ?: "${snapshot.runningSessionCount}/${snapshot.activeSessionCount} sessions active · $viaLabel"

        val expanded = buildString {
            append("Sessions: ${snapshot.runningSessionCount} running / ${snapshot.activeSessionCount} total")
            if (snapshot.haltedSessionCount > 0 || snapshot.stalledSessionCount > 0) {
                append(" · ${snapshot.haltedSessionCount} halted, ${snapshot.stalledSessionCount} stalled")
            }
            if (focus != null) {
                append("\nActive: ${focus.name} (${focus.status})")
                if (focus.projectName.isNotBlank()) append(" · ${focus.projectName}")
                if (focus.partLabel.isNotBlank()) append(" · ${focus.partLabel}")
                if (focus.activeFileName.isNotBlank()) append("\nFile: ${focus.activeFileName}")
                if (focus.activityHeadline.isNotBlank()) append("\n${focus.activityHeadline}")
            }
            append("\nConnection: $viaLabel")
        }

        val notif = TailscaleNotificationService.buildOngoingStatusNotification(
            context = context,
            title = title,
            summary = summary,
            expanded = expanded,
            completionPct = focus?.percent ?: 0,
            isRunning = anyRunning,
            isAlert = isAlert,
            sessionId = focus?.sessionId ?: snapshot.selectedSessionId
        )
        runCatching { nm.notify(RehydrateApp.NOTIFICATION_ID_PROCESS_STATUS, notif) }
    }
}

/**
 * Periodic WorkManager backup worker (every 15 minutes) that polls Rehydrate over Tailscale VPN
 * and posts any unseen critical alerts even if Android stops the foreground service after 6 hours.
 */
class TailscaleAlertWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        MonitorEventStore.initialize(applicationContext)
        val api = RehydrateApiClient()
        val fetched = api.fetchMobileDashboard(targetSessionId = null).getOrNull() ?: return Result.retry()
        TailscaleAlertEvaluator.processSnapshot(
            context = applicationContext,
            snapshot = fetched.snapshot,
            baseUrl = fetched.baseUrl,
            wsConnected = false,
            lastAlertStateBySession = null
        )
        return Result.success()
    }

    companion object {
        private const val UNIQUE_WORK_NAME = "rehydrate_tailscale_alert_poll"

        fun schedule(context: Context) {
            val constraints = Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
            val req = PeriodicWorkRequestBuilder<TailscaleAlertWorker>(15, TimeUnit.MINUTES)
                .setConstraints(constraints)
                .build()
            runCatching {
                WorkManager.getInstance(context.applicationContext).enqueueUniquePeriodicWork(
                    UNIQUE_WORK_NAME,
                    ExistingPeriodicWorkPolicy.KEEP,
                    req
                )
            }
        }
    }
}
