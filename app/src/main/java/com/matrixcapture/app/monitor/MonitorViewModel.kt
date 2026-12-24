package com.matrixcapture.app.monitor

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import okhttp3.WebSocket
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

class MonitorViewModel(application: Application) : AndroidViewModel(application) {
    private val appCtx = application.applicationContext
    private val api = SmallFlingApiClient()

    private val _uiState = MutableStateFlow(MonitorUiState())
    val uiState = _uiState.asStateFlow()

    private var activeWs: WebSocket? = null
    private var wsBaseUrl: String = ""
    private var wsSessionId: String = ""
    private var wsRefreshDebounceJob: Job? = null
    private var lastBackendNotifications: List<NotificationRecord> = emptyList()

    init {
        MonitorEventStore.initialize(appCtx)
        _uiState.update {
            it.copy(
                customServerHost = MonitorEventStore.customServerHost.value,
                discoveredBackendUrl = MonitorEventStore.discoveredBackendUrl.value
            )
        }

        // Observe local on-device ADB broadcast notifications & fallback telemetry immediately
        viewModelScope.launch {
            MonitorEventStore.localNotifications.collect { localList ->
                val merged = mergeNotifications(lastBackendNotifications, localList)
                _uiState.update { it.copy(notifications = merged) }
            }
        }
        viewModelScope.launch {
            MonitorEventStore.lastBroadcastSession.collect { fallback ->
                if (fallback != null && !_uiState.value.hasLiveDashboard) {
                    applyBroadcastFallback(fallback)
                }
            }
        }
        viewModelScope.launch {
            MonitorEventStore.discoveredBackendUrl.collect { url ->
                _uiState.update { it.copy(discoveredBackendUrl = url) }
            }
        }
        viewModelScope.launch {
            MonitorEventStore.deepLink.collect { req ->
                if (req != null) {
                    handleDeepLink(req)
                    MonitorEventStore.consumeDeepLink(req.nonce)
                }
            }
        }

        // Continuous real-time sync loop (fast 2s poll + instant WebSocket event triggers)
        viewModelScope.launch {
            while (isActive) {
                refreshNow(silent = true)
                delay(if (_uiState.value.wsConnected) 3_000L else 1_800L)
            }
        }
    }

    fun selectTab(tab: MonitorTab) {
        _uiState.update { it.copy(activeTab = tab) }
    }

    fun selectAlertFilter(filter: String) {
        _uiState.update { it.copy(alertFilter = filter) }
    }

    fun selectSession(sessionId: String) {
        val cleaned = sessionId.trim()
        if (cleaned.isBlank()) return
        _uiState.update { it.copy(requestedSessionId = cleaned, isSwitchingSession = true) }
        viewModelScope.launch {
            refreshNow(silent = false)
            _uiState.update { it.copy(isSwitchingSession = false) }
        }
    }

    fun handleDeepLink(req: DeepLinkRequest) {
        _uiState.update {
            it.copy(
                activeTab = req.tab,
                requestedSessionId = req.sessionId ?: it.requestedSessionId
            )
        }
        viewModelScope.launch { refreshNow(silent = false) }
    }

    fun refreshNow(silent: Boolean = false) {
        viewModelScope.launch {
            if (!silent) {
                _uiState.update { it.copy(isRefreshing = true) }
            }
            val targetSid = _uiState.value.requestedSessionId
            val result = api.fetchMobileDashboard(targetSid)
            result.onSuccess { res ->
                val snap = res.snapshot
                if (snap.backendUrl.isNotBlank()) {
                    MonitorEventStore.updateDiscoveredBackendUrl(appCtx, snap.backendUrl)
                }
                lastBackendNotifications = snap.notifications
                val mergedNotifs = mergeNotifications(snap.notifications, MonitorEventStore.localNotifications.value)
                val timeLabel = SimpleDateFormat("HH:mm:ss", Locale.US).format(Date())

                _uiState.update { cur ->
                    cur.copy(
                        hasLiveDashboard = true,
                        isRefreshing = false,
                        connectionMode = if (cur.wsConnected) ConnectionMode.LIVE_WS else ConnectionMode.LIVE_HTTP,
                        activeEndpoint = res.baseUrl,
                        lastSyncLabel = timeLabel,
                        lastError = null,
                        activeSessionCount = snap.activeSessionCount,
                        runningSessionCount = snap.runningSessionCount,
                        stalledSessionCount = snap.stalledSessionCount,
                        selectedSessionId = snap.selectedSessionId,
                        requestedSessionId = snap.selectedSessionId,
                        sessions = snap.sessions,
                        selectedSession = snap.selectedSession,
                        notifications = mergedNotifs
                    )
                }
                ensureWebSocketConnected(res.baseUrl, snap.selectedSessionId)
            }.onFailure { err ->
                val fallback = MonitorEventStore.lastBroadcastSession.value
                val mode = if (fallback != null || MonitorEventStore.localNotifications.value.isNotEmpty()) {
                    ConnectionMode.LOCAL_CACHE
                } else {
                    ConnectionMode.OFFLINE
                }
                _uiState.update { cur ->
                    cur.copy(
                        isRefreshing = false,
                        wsConnected = false,
                        connectionMode = mode,
                        lastError = err.message ?: "Unable to reach Small-Fling backend"
                    )
                }
                if (fallback != null && !_uiState.value.hasLiveDashboard) {
                    applyBroadcastFallback(fallback)
                }
            }
        }
    }

    fun saveCustomServerHost(host: String) {
        MonitorEventStore.setCustomServerHost(appCtx, host)
        _uiState.update { it.copy(customServerHost = host.trim(), hostTestResult = null) }
        closeWebSocket()
        refreshNow(silent = false)
    }

    fun testCustomServerHost(host: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(hostTestResult = "Testing...") }
            val ok = api.testHost(host)
            _uiState.update {
                it.copy(hostTestResult = if (ok) "Connected ✔" else "Unreachable — check IP / ADB reverse")
            }
        }
    }

    fun clearLocalAlerts() {
        MonitorEventStore.clearLocalNotifications(appCtx)
        val merged = mergeNotifications(lastBackendNotifications, emptyList())
        _uiState.update { it.copy(notifications = merged) }
    }

    private fun applyBroadcastFallback(detail: SessionDetail) {
        val card = SessionSummary(
            sessionId = detail.sessionId,
            name = detail.sessionName,
            isDefault = detail.isDefault,
            status = detail.status,
            isRunning = detail.isRunning,
            isStalled = detail.isStalled,
            projectName = detail.projectName,
            partLabel = detail.partLabel,
            activityKind = detail.activity.kind,
            activityLabel = detail.activity.label,
            activityHeadline = detail.activity.headline,
            percent = detail.activity.percent,
            activeFileName = detail.fileAtLine.fileName,
            activeFileType = detail.fileAtLine.typeLabel,
            dagNodeLabel = detail.activity.dagNodeLabel,
            stallReason = detail.stallReason,
            delaySeconds = detail.delaySeconds
        )
        _uiState.update { cur ->
            cur.copy(
                connectionMode = ConnectionMode.LOCAL_CACHE,
                activeSessionCount = maxOf(1, cur.activeSessionCount),
                runningSessionCount = if (detail.isRunning) 1 else 0,
                stalledSessionCount = if (detail.isStalled) 1 else 0,
                selectedSessionId = detail.sessionId,
                sessions = listOf(card),
                selectedSession = detail
            )
        }
    }

    private fun ensureWebSocketConnected(baseUrl: String, sessionId: String) {
        val effSid = sessionId.ifBlank { "default" }
        if (activeWs != null && wsBaseUrl == baseUrl && wsSessionId == effSid) {
            return
        }
        closeWebSocket()
        wsBaseUrl = baseUrl
        wsSessionId = effSid
        activeWs = api.connectWebSocket(
            baseUrl = baseUrl,
            sessionId = effSid,
            onConnected = {
                _uiState.update { it.copy(wsConnected = true, connectionMode = ConnectionMode.LIVE_WS) }
            },
            onEvent = { evType ->
                if (evType in LIVE_REFRESH_EVENTS) {
                    scheduleDebouncedRefresh()
                }
            },
            onDisconnected = {
                activeWs = null
                _uiState.update { cur ->
                    cur.copy(
                        wsConnected = false,
                        connectionMode = if (cur.hasLiveDashboard) ConnectionMode.LIVE_HTTP else cur.connectionMode
                    )
                }
            }
        )
    }

    private fun scheduleDebouncedRefresh() {
        if (wsRefreshDebounceJob?.isActive == true) return
        wsRefreshDebounceJob = viewModelScope.launch {
            delay(350L)
            refreshNow(silent = true)
        }
    }

    private fun closeWebSocket() {
        runCatching { activeWs?.close(1000, "switch") }
        activeWs = null
        wsBaseUrl = ""
        wsSessionId = ""
    }

    private fun mergeNotifications(
        backend: List<NotificationRecord>,
        local: List<NotificationRecord>
    ): List<NotificationRecord> {
        val combined = ArrayList<NotificationRecord>(backend.size + local.size)
        combined.addAll(backend)
        for (loc in local) {
            val dup = combined.any { b ->
                b.eventKind == loc.eventKind &&
                    b.title == loc.title &&
                    kotlin.math.abs(b.timestampMs - loc.timestampMs) < 15_000L
            }
            if (!dup) combined.add(loc)
        }
        return combined.sortedByDescending { it.timestampMs }.take(60)
    }

    override fun onCleared() {
        super.onCleared()
        closeWebSocket()
    }

    data class MonitorUiState(
        val activeTab: MonitorTab = MonitorTab.LIVE,
        val alertFilter: String = "all", // all, stall, resolved, milestone
        val hasLiveDashboard: Boolean = false,
        val isRefreshing: Boolean = false,
        val isSwitchingSession: Boolean = false,
        val wsConnected: Boolean = false,
        val connectionMode: ConnectionMode = ConnectionMode.OFFLINE,
        val activeEndpoint: String = "",
        val discoveredBackendUrl: String = "",
        val customServerHost: String = "",
        val hostTestResult: String? = null,
        val lastSyncLabel: String = "",
        val lastError: String? = null,
        val activeSessionCount: Int = 0,
        val runningSessionCount: Int = 0,
        val stalledSessionCount: Int = 0,
        val requestedSessionId: String? = null,
        val selectedSessionId: String = "default",
        val sessions: List<SessionSummary> = emptyList(),
        val selectedSession: SessionDetail = SessionDetail(),
        val notifications: List<NotificationRecord> = emptyList()
    )

    companion object {
        private val LIVE_REFRESH_EVENTS = setOf(
            "dag_updated",
            "sessions_updated",
            "telemetry_updated",
            "frame_processed",
            "rescan_all_frames_progress",
            "pipeline_stall_alert",
            "pipeline_stall_recovered",
            "pipeline_status_notification",
            "project_updated",
            "project_deleted"
        )
    }
}
