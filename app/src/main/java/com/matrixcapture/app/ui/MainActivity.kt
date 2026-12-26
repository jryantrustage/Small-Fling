package com.matrixcapture.app.ui

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.core.content.ContextCompat
import com.matrixcapture.app.monitor.DeepLinkRequest
import com.matrixcapture.app.monitor.MonitorEventStore
import com.matrixcapture.app.monitor.MonitorTab
import com.matrixcapture.app.monitor.MonitorViewModel
import com.matrixcapture.app.monitor.SmallFlingMonitorApp
import com.matrixcapture.app.monitor.SmallFlingMonitorTheme
import com.matrixcapture.app.service.FloatingOverlayService

/**
 * Rebuilt Small-Fling Live Session & Pipeline Companion Monitor.
 *
 * Designed specifically for Pixel 10 (and usable on any Android companion device) so tapping
 * any stall/resolution/status notification opens immediately into:
 *  - Active session count & instant session switcher
 *  - Real-time project activity (Map capture line X of Y, Part capture, Batch OCR, Stitching)
 *  - Current part/markdown line being processed + exact file name & type according to `_map.md`
 *  - Persistent notification & alert history with root causes and resolutions
 */
class MainActivity : ComponentActivity() {
    private val viewModel: MonitorViewModel by viewModels()

    private val notificationPermissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { /* Permission granted or denied; app continues smoothly */ }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        MonitorEventStore.initialize(this)
        requestNotificationsPermissionIfNeeded()
        handleIncomingIntent(intent)

        setContent {
            SmallFlingMonitorTheme {
                val uiState by viewModel.uiState.collectAsState()
                val isOverlayRunning by FloatingOverlayService.isOverlayRunning.collectAsState()

                SmallFlingMonitorApp(
                    state = uiState,
                    isOverlayRunning = isOverlayRunning,
                    onSelectTab = viewModel::selectTab,
                    onSelectSession = { sid ->
                        FloatingOverlayService.selectedHudSessionId.value = sid
                        viewModel.selectSession(sid)
                    },
                    onSelectCascadeProject = viewModel::selectCascadeProject,
                    onSelectCascadePart = viewModel::selectCascadePart,
                    onToggleCascadeFileExpanded = viewModel::toggleCascadeFileExpanded,
                    onSelectFileStatusFilter = viewModel::selectFileStatusFilter,
                    onSelectAlertFilter = viewModel::selectAlertFilter,
                    onSelectAlertPriorityFilter = viewModel::selectAlertPriorityFilter,
                    onCycleAlertSortOrder = viewModel::cycleAlertSortOrder,
                    onSetAlertScopeAllSessions = viewModel::setAlertScopeAllSessions,
                    onDismissAlertBySwipe = viewModel::dismissAlertBySwipe,
                    onEscalateAlertBySwipe = viewModel::escalateAlertBySwipe,
                    onUndoLastClearedAlert = viewModel::undoLastClearedAlert,
                    onDismissAlertBanner = viewModel::dismissAlertBanner,
                    onClearSessionAlerts = viewModel::clearSessionAlerts,
                    onRefresh = { viewModel.refreshNow(silent = false) },
                    onRefreshCaptures = { viewModel.refreshCapturesNow() },
                    onToggleCapturesPollPaused = { viewModel.toggleCapturesPollingPaused() },
                    onBrowseMapCaptures = viewModel::browseMapCaptures,
                    onBrowsePartCaptures = viewModel::browsePartCaptures,
                    onFollowLiveCaptures = viewModel::followLiveSessionCaptures,
                    onJumpMiniMapIndex = viewModel::jumpCaptureToMiniMapIndex,
                    onRefreshProjectsTree = { viewModel.refreshProjectsTree(silent = false) },
                    getCachedFrameBitmap = viewModel::getCachedFrameBitmap,
                    loadFrameBitmap = viewModel::loadFrameBitmap,
                    onClearLocalAlerts = viewModel::clearLocalAlerts,
                    onToggleSkipFile = viewModel::toggleSkipFile,
                    onDismissSkipBanner = viewModel::dismissSkipActionBanner,
                    onSaveCustomHost = viewModel::saveCustomServerHost,
                    onTestCustomHost = viewModel::testCustomServerHost,
                    onToggleOverlayHud = { toggleOverlayHud() }
                )
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        handleIncomingIntent(intent)
    }

    override fun onStart() {
        super.onStart()
        viewModel.setAppInForeground(true)
    }

    override fun onResume() {
        super.onResume()
        viewModel.setAppInForeground(true)
        viewModel.refreshNow(silent = true)
    }

    override fun onStop() {
        super.onStop()
        viewModel.setAppInForeground(false)
    }

    private fun handleIncomingIntent(incoming: Intent?) {
        if (incoming == null) return
        val tabKey = incoming.getStringExtra(EXTRA_OPEN_TAB)
        val sessionId = incoming.getStringExtra(EXTRA_SESSION_ID)?.takeIf { it.isNotBlank() }
        val eventId = incoming.getStringExtra(EXTRA_EVENT_ID)?.takeIf { it.isNotBlank() }
        if (tabKey != null || sessionId != null || eventId != null) {
            viewModel.handleDeepLink(
                DeepLinkRequest(
                    tab = MonitorTab.fromKey(tabKey),
                    sessionId = sessionId,
                    eventId = eventId
                )
            )
        }
    }

    private fun requestNotificationsPermissionIfNeeded() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            val granted = ContextCompat.checkSelfPermission(
                this,
                Manifest.permission.POST_NOTIFICATIONS
            ) == PackageManager.PERMISSION_GRANTED
            if (!granted) {
                notificationPermissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
            }
        }
    }

    private fun toggleOverlayHud() {
        if (!Settings.canDrawOverlays(this)) {
            startActivity(Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:$packageName")))
        } else if (FloatingOverlayService.isOverlayRunning.value) {
            FloatingOverlayService.stop(this)
        } else {
            FloatingOverlayService.start(this)
        }
    }

    companion object {
        const val EXTRA_OPEN_TAB = "open_tab"
        const val EXTRA_SESSION_ID = "session_id"
        const val EXTRA_EVENT_ID = "event_id"
    }
}
