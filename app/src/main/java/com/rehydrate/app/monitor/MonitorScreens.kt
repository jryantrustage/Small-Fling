package com.rehydrate.app.monitor

import android.graphics.Bitmap
import android.view.Display
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Undo
import androidx.compose.material.icons.filled.AccountTree
import androidx.compose.material.icons.filled.Bolt
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.ChevronRight
import androidx.compose.material.icons.filled.Code
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.DeleteSweep
import androidx.compose.material.icons.filled.Description
import androidx.compose.material.icons.filled.DesktopWindows
import androidx.compose.material.icons.filled.ExpandMore
import androidx.compose.material.icons.filled.FolderOpen
import androidx.compose.material.icons.filled.Layers
import androidx.compose.material.icons.filled.Map
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material.icons.filled.PhotoLibrary
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.PriorityHigh
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Replay
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.SkipNext
import androidx.compose.material.icons.filled.Smartphone
import androidx.compose.material.icons.filled.SwapVert
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.rehydrate.app.R
import java.text.NumberFormat
import java.util.Locale
import kotlin.math.roundToInt

object MonitorPalette {
    val Canvas = Color(0xFF070A10)
    val Surface = Color(0xFF101622)
    val SurfaceElevated = Color(0xFF161F30)
    val SurfaceInset = Color(0xFF0B101A)
    val Border = Color(0xFF1F2B3E)
    val BorderBright = Color(0xFF334460)

    val TextPrimary = Color(0xFFF1F5F9)
    val TextSecondary = Color(0xFF94A3B8)
    val TextMuted = Color(0xFF64748B)

    val Emerald = Color(0xFF10B981)
    val EmeraldSoft = Color(0xFF064E3B)
    val Cyan = Color(0xFF22D3EE)
    val Sky = Color(0xFF38BDF8)
    val Violet = Color(0xFFA78BFA)
    val Amber = Color(0xFFF59E0B)
    val Crimson = Color(0xFFEF4444)
    val CrimsonSurface = Color(0xFF2C0D12)
}

@Composable
fun RehydrateTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = darkColorScheme(
            primary = MonitorPalette.Cyan,
            secondary = MonitorPalette.Emerald,
            background = MonitorPalette.Canvas,
            surface = MonitorPalette.Surface,
            onPrimary = Color.Black,
            onBackground = MonitorPalette.TextPrimary,
            onSurface = MonitorPalette.TextPrimary,
            error = MonitorPalette.Crimson
        ),
        content = content
    )
}

@Composable
fun RehydrateRoot(
    state: MonitorViewModel.MonitorUiState,
    isOverlayRunning: Boolean,
    onSelectTab: (MonitorTab) -> Unit,
    onSelectSession: (String) -> Unit,
    onSelectCascadeProject: (String) -> Unit,
    onSelectCascadePart: (String) -> Unit,
    onToggleCascadeFileExpanded: (String) -> Unit,
    onSelectFileStatusFilter: (String) -> Unit,
    onSelectAlertFilter: (String) -> Unit,
    onSelectAlertPriorityFilter: (AlertPriorityFilter) -> Unit,
    onCycleAlertSortOrder: () -> Unit,
    onSetAlertScopeAllSessions: (Boolean) -> Unit,
    onDismissAlertBySwipe: (NotificationRecord) -> Unit,
    onEscalateAlertBySwipe: (NotificationRecord) -> Unit,
    onUndoLastClearedAlert: () -> Unit,
    onDismissAlertBanner: () -> Unit,
    onClearSessionAlerts: (List<NotificationRecord>) -> Unit,
    onRefresh: () -> Unit,
    onRefreshCaptures: () -> Unit,
    onToggleCapturesPollPaused: () -> Unit,
    onBrowseMapCaptures: (String, String, String) -> Unit,
    onBrowseMapAtLine: (String, String, String, Int?, Int?) -> Unit,
    onBrowsePartCaptures: (String, String, String, Int?) -> Unit,
    onOpenAlertMapTarget: (AlertMapTarget, String?) -> Unit,
    onOpenAlertPartTarget: (AlertPartTarget, String?) -> Unit,
    onJumpCapturesToLine: (Int) -> Unit,
    onConsumePendingLightboxOpen: () -> Unit,
    onDesktopModeChanged: (Boolean) -> Unit = {},
    loadFrameOcrLines: suspend (CapturedFramePreview) -> FrameOcrLinesResult?,
    onFollowLiveCaptures: () -> Unit,
    onJumpMiniMapIndex: (Int) -> Unit,
    onRefreshProjectsTree: () -> Unit,
    getCachedFrameBitmap: (String, Boolean) -> Bitmap?,
    loadFrameBitmap: suspend (String, String, Boolean) -> Bitmap?,
    onClearLocalAlerts: () -> Unit,
    onToggleSkipFile: (String, String, Int, Boolean, String, String, Int) -> Unit,
    onRetryContinueDag: (String?, String?, Boolean, Boolean) -> Unit = { _, _, _, _ -> },
    onDismissSkipBanner: () -> Unit,
    onSaveCustomHost: (String) -> Unit,
    onTestCustomHost: (String) -> Unit,
    onToggleOverlayHud: () -> Unit,
    onOpenArchitectureDashboard: () -> Unit = {},
    onDismissArchitectureDashboard: () -> Unit = {},
    onRefreshArchitectureDashboard: () -> Unit = {},
    onChangeHideArchOnLaunch: (Boolean) -> Unit = {}
) {
    var showSettings by remember { mutableStateOf(false) }
    var layoutPreference by remember { mutableStateOf(DisplayLayoutPreference.AUTO) }

    val detail = state.selectedSession
    val sessionNotifications = remember(state.notifications, state.selectedSessionId, detail.sessionName, detail.isDefault) {
        state.notifications.filter {
            it.belongsToSession(state.selectedSessionId, detail.sessionName, detail.isDefault)
        }
    }
    val sessionHighPriorityCount = remember(sessionNotifications) {
        sessionNotifications.count { it.priority.rank >= AlertPriority.HIGH.rank || it.eventKind in setOf("stall", "pipeline_halted") }
    }
    val hasCriticalAlert = detail.isHalted || detail.isStalled || sessionHighPriorityCount > 0
    val textHealthAlert = detail.textCaptureHealth.status == "not_capturing"
    val liveMapCapturing = detail.mapInfo.liveCapturing ||
        (detail.isRunning && detail.activity.kind in setOf("MAP_CAPTURE", "MAP_OCR"))
    val sessionAlertCount = sessionNotifications.size
    val sessionMapBadgeCount = detail.mappedFilesTotal

    val context = LocalContext.current
    val configuration = LocalConfiguration.current

    BoxWithConstraints(
        modifier = Modifier
            .fillMaxSize()
            .background(MonitorPalette.Canvas)
    ) {
        val viewportWidth = maxWidth
        val viewportHeight = maxHeight
        val currentDisplayId = remember(context, configuration) {
            runCatching { context.display?.displayId ?: Display.DEFAULT_DISPLAY }.getOrDefault(Display.DEFAULT_DISPLAY)
        }
        val isExternalDisplay = currentDisplayId != Display.DEFAULT_DISPLAY
        val detectedDesktopMode = (viewportWidth >= 820.dp && viewportHeight >= 450.dp) || (isExternalDisplay && viewportWidth >= 680.dp)
        val useDesktopWorkbench = when (layoutPreference) {
            DisplayLayoutPreference.AUTO -> detectedDesktopMode
            DisplayLayoutPreference.DESKTOP -> viewportWidth >= 600.dp
            DisplayLayoutPreference.PHONE -> false
        }
        val resolutionTag = if (isExternalDisplay || viewportWidth >= 1000.dp) {
            "DESKTOP 1080p"
        } else if (useDesktopWorkbench) {
            "DESKTOP ${viewportWidth.value.toInt()}dp"
        } else {
            "PHONE"
        }

        LaunchedEffect(useDesktopWorkbench) {
            onDesktopModeChanged(useDesktopWorkbench)
        }

        if (useDesktopWorkbench) {
            DesktopWorkbenchScreen(
                state = state,
                sessionNotifications = sessionNotifications,
                isOverlayRunning = isOverlayRunning,
                viewportWidth = viewportWidth,
                resolutionTag = resolutionTag,
                layoutPreference = layoutPreference,
                onCycleLayoutPreference = { layoutPreference = layoutPreference.next() },
                onSelectSession = onSelectSession,
                onSelectCascadeProject = onSelectCascadeProject,
                onSelectCascadePart = onSelectCascadePart,
                onToggleCascadeFileExpanded = onToggleCascadeFileExpanded,
                onSelectFileStatusFilter = onSelectFileStatusFilter,
                onSelectAlertFilter = onSelectAlertFilter,
                onSelectAlertPriorityFilter = onSelectAlertPriorityFilter,
                onCycleAlertSortOrder = onCycleAlertSortOrder,
                onSetAlertScopeAllSessions = onSetAlertScopeAllSessions,
                onDismissAlertBySwipe = onDismissAlertBySwipe,
                onEscalateAlertBySwipe = onEscalateAlertBySwipe,
                onUndoLastClearedAlert = onUndoLastClearedAlert,
                onDismissAlertBanner = onDismissAlertBanner,
                onClearSessionAlerts = onClearSessionAlerts,
                onClearLocalAlerts = onClearLocalAlerts,
                onRefresh = onRefresh,
                onRefreshCaptures = onRefreshCaptures,
                onToggleCapturesPollPaused = onToggleCapturesPollPaused,
                onBrowseMapCaptures = onBrowseMapCaptures,
                onBrowseMapAtLine = onBrowseMapAtLine,
                onBrowsePartCaptures = onBrowsePartCaptures,
                onOpenAlertMapTarget = onOpenAlertMapTarget,
                onOpenAlertPartTarget = onOpenAlertPartTarget,
                onJumpCapturesToLine = onJumpCapturesToLine,
                onConsumePendingLightboxOpen = onConsumePendingLightboxOpen,
                onFollowLiveCaptures = onFollowLiveCaptures,
                onJumpMiniMapIndex = onJumpMiniMapIndex,
                onRefreshProjectsTree = onRefreshProjectsTree,
                getCachedFrameBitmap = getCachedFrameBitmap,
                loadFrameBitmap = loadFrameBitmap,
                loadFrameOcrLines = loadFrameOcrLines,
                onToggleSkipFile = onToggleSkipFile,
                onRetryContinueDag = onRetryContinueDag,
                onDismissSkipBanner = onDismissSkipBanner,
                onToggleOverlayHud = onToggleOverlayHud,
                onOpenArchitectureDashboard = onOpenArchitectureDashboard,
                onOpenSettings = { showSettings = true }
            )
        } else {
            Scaffold(
                modifier = Modifier.fillMaxSize(),
                containerColor = MonitorPalette.Canvas,
                topBar = {
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .background(MonitorPalette.Surface)
                            .statusBarsPadding()
                    ) {
                        MonitorTopBar(
                            state = state,
                            isOverlayRunning = isOverlayRunning,
                            canToggleDesktopPreview = viewportWidth >= 600.dp,
                            onCycleLayoutPreference = { layoutPreference = layoutPreference.next() },
                            onToggleHud = onToggleOverlayHud,
                            onOpenArchitectureDashboard = onOpenArchitectureDashboard,
                            onRefresh = onRefresh,
                            onOpenSettings = { showSettings = true }
                        )
                        SessionSwitcherBar(
                            sessions = state.sessions,
                            selectedSessionId = state.selectedSessionId,
                            selectedDetail = detail,
                            sessionHierarchySummary = state.projectsTree.sessionSummary,
                            lastSyncLabel = state.lastSyncLabel,
                            activeCount = state.activeSessionCount,
                            isSwitching = state.isSwitchingSession,
                            onSelectSession = onSelectSession
                        )
                        HorizontalDivider(color = MonitorPalette.Border, thickness = 1.dp)
                    }
                },
                bottomBar = {
            Column {
                HorizontalDivider(color = MonitorPalette.Border, thickness = 1.dp)
                NavigationBar(
                    containerColor = MonitorPalette.Surface,
                    tonalElevation = 0.dp
                ) {
                    NavigationBarItem(
                        selected = state.activeTab == MonitorTab.LIVE,
                        onClick = { onSelectTab(MonitorTab.LIVE) },
                        icon = { Icon(Icons.Default.Bolt, contentDescription = "Live Status", modifier = Modifier.size(20.dp)) },
                        label = { Text("Live", fontSize = 11.sp, fontWeight = FontWeight.Medium) },
                        colors = navItemColors()
                    )
                    NavigationBarItem(
                        selected = state.activeTab == MonitorTab.CAPTURES,
                        onClick = { onSelectTab(MonitorTab.CAPTURES) },
                        icon = {
                            BadgedBox(
                                badge = {
                                    if (textHealthAlert) {
                                        Badge(containerColor = MonitorPalette.Crimson, contentColor = Color.White) {
                                            Text("!", fontSize = 9.sp, fontWeight = FontWeight.ExtraBold)
                                        }
                                    } else if (liveMapCapturing) {
                                        Badge(containerColor = MonitorPalette.Amber)
                                    }
                                }
                            ) {
                                Icon(Icons.Default.PhotoLibrary, contentDescription = "Image Captures", modifier = Modifier.size(20.dp))
                            }
                        },
                        label = { Text("Captures", fontSize = 11.sp, fontWeight = FontWeight.Medium) },
                        colors = navItemColors()
                    )
                    NavigationBarItem(
                        selected = state.activeTab == MonitorTab.MAP_FILES,
                        onClick = { onSelectTab(MonitorTab.MAP_FILES) },
                        icon = {
                            BadgedBox(
                                badge = {
                                    if (sessionMapBadgeCount > 0) {
                                        Badge(containerColor = MonitorPalette.SurfaceElevated, contentColor = MonitorPalette.TextSecondary) {
                                            Text("${sessionMapBadgeCount.coerceAtMost(99)}", fontSize = 8.5.sp, fontWeight = FontWeight.Bold)
                                        }
                                    }
                                }
                            ) {
                                Icon(Icons.Default.Map, contentDescription = "Session Map", modifier = Modifier.size(20.dp))
                            }
                        },
                        label = { Text("Map", fontSize = 11.sp, fontWeight = FontWeight.Medium) },
                        colors = navItemColors()
                    )
                    NavigationBarItem(
                        selected = state.activeTab == MonitorTab.ALERTS,
                        onClick = { onSelectTab(MonitorTab.ALERTS) },
                        icon = {
                            BadgedBox(
                                badge = {
                                    if (sessionAlertCount > 0) {
                                        Badge(
                                            containerColor = if (hasCriticalAlert) MonitorPalette.Crimson else MonitorPalette.Cyan,
                                            contentColor = if (hasCriticalAlert) Color.White else Color.Black
                                        ) {
                                            Text("${sessionAlertCount.coerceAtMost(99)}", fontSize = 9.sp, fontWeight = FontWeight.Bold)
                                        }
                                    }
                                }
                            ) {
                                Icon(Icons.Default.Notifications, contentDescription = "Session Alerts", modifier = Modifier.size(20.dp))
                            }
                        },
                        label = { Text("Alerts", fontSize = 11.sp, fontWeight = FontWeight.Medium) },
                        colors = navItemColors()
                    )
                }
            }
        }
    ) { innerPadding ->
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
        ) {
            when (state.activeTab) {
                MonitorTab.LIVE -> LiveSessionScreen(
                    state = state,
                    sessionNotifications = sessionNotifications,
                    getCachedFrameBitmap = getCachedFrameBitmap,
                    loadFrameBitmap = loadFrameBitmap,
                    loadFrameOcrLines = loadFrameOcrLines,
                    onSelectCascadeProject = onSelectCascadeProject,
                    onSelectCascadePart = onSelectCascadePart,
                    onOpenCaptures = { onSelectTab(MonitorTab.CAPTURES) },
                    onOpenMapCaptures = {
                        val d = state.selectedSession
                        val bid = d.bundleId.ifBlank { d.mapInfo.bundleId }
                        val mfn = d.mapInfo.mapFileName.ifBlank { "${d.projectName}_map.md" }
                        onBrowseMapCaptures(bid, mfn, mfn)
                    },
                    onOpenAlertMapTarget = { tgt -> onOpenAlertMapTarget(tgt, state.selectedSessionId) },
                    onOpenAlertPartTarget = { tgt -> onOpenAlertPartTarget(tgt, state.selectedSessionId) },
                    onOpenAlerts = { onSelectTab(MonitorTab.ALERTS) },
                    onOpenMapFiles = { onSelectTab(MonitorTab.MAP_FILES) },
                    onToggleSkipFile = onToggleSkipFile,
                    onRetryContinueDag = onRetryContinueDag,
                    onDismissSkipBanner = onDismissSkipBanner
                )
                MonitorTab.CAPTURES -> PageFlowCapturesScreen(
                    state = state,
                    onRefreshNow = onRefreshCaptures,
                    onTogglePollPaused = onToggleCapturesPollPaused,
                    onBrowseMapCaptures = onBrowseMapCaptures,
                    onBrowsePartCaptures = onBrowsePartCaptures,
                    onFollowLiveCaptures = onFollowLiveCaptures,
                    onJumpMiniMapIndex = onJumpMiniMapIndex,
                    onJumpCapturesToLine = onJumpCapturesToLine,
                    onConsumePendingLightboxOpen = onConsumePendingLightboxOpen,
                    loadFrameOcrLines = loadFrameOcrLines,
                    onOpenProjectsBrowser = { onSelectTab(MonitorTab.MAP_FILES) },
                    onToggleSkipFile = onToggleSkipFile,
                    onDismissSkipBanner = onDismissSkipBanner,
                    getCachedFrameBitmap = getCachedFrameBitmap,
                    loadFrameBitmap = loadFrameBitmap
                )
                MonitorTab.MAP_FILES -> ProjectsBrowserScreen(
                    state = state,
                    onRefreshTree = onRefreshProjectsTree,
                    onSelectProject = onSelectCascadeProject,
                    onSelectPart = onSelectCascadePart,
                    onToggleFileExpanded = onToggleCascadeFileExpanded,
                    onSelectFileStatusFilter = onSelectFileStatusFilter,
                    onBrowseMapCaptures = onBrowseMapCaptures,
                    onBrowseMapAtLine = onBrowseMapAtLine,
                    onBrowsePartCaptures = onBrowsePartCaptures,
                    onToggleSkipFile = onToggleSkipFile,
                    onDismissSkipBanner = onDismissSkipBanner
                )
                MonitorTab.ALERTS -> AlertsFeedScreen(
                    selectedSession = detail,
                    allNotifications = state.notifications,
                    sessionNotifications = sessionNotifications,
                    scopeAllSessions = state.alertScopeAllSessions,
                    activeFilter = state.alertFilter,
                    priorityFilter = state.alertPriorityFilter,
                    sortOrder = state.alertSortOrder,
                    lastClearedAlert = state.lastClearedAlert,
                    actionBanner = state.lastAlertActionBanner,
                    onToggleScopeAllSessions = onSetAlertScopeAllSessions,
                    onSelectFilter = onSelectAlertFilter,
                    onSelectPriorityFilter = onSelectAlertPriorityFilter,
                    onCycleSortOrder = onCycleAlertSortOrder,
                    onDismissAlertBySwipe = onDismissAlertBySwipe,
                    onEscalateAlertBySwipe = onEscalateAlertBySwipe,
                    onUndoLastCleared = onUndoLastClearedAlert,
                    onDismissBanner = onDismissAlertBanner,
                    onOpenAlertMapTarget = onOpenAlertMapTarget,
                    onOpenAlertPartTarget = onOpenAlertPartTarget,
                    isRetryingContinueDag = state.retryingContinueDag,
                    retryContinueStillLocked = state.retryContinueStillLocked,
                    onRetryContinueDag = onRetryContinueDag,
                    onJumpToSession = { sid ->
                        onSelectSession(sid)
                        onSelectTab(MonitorTab.LIVE)
                    },
                    onClearVisibleAlerts = { visible ->
                        if (visible.isNotEmpty()) {
                            onClearSessionAlerts(visible)
                        } else {
                            onClearLocalAlerts()
                        }
                    }
                )
            }
        }
    }
        }
        if (state.showArchitectureDashboard) {
            ArchitectureDashboardDialog(
                state = state,
                isDesktopWide = useDesktopWorkbench,
                resolutionTag = resolutionTag,
                onRefresh = onRefreshArchitectureDashboard,
                onChangeHideOnStartup = onChangeHideArchOnLaunch,
                onDismiss = onDismissArchitectureDashboard
            )
        }
    }

    if (showSettings) {
        SettingsBottomSheet(
            state = state,
            isOverlayRunning = isOverlayRunning,
            onDismiss = { showSettings = false },
            onSaveHost = onSaveCustomHost,
            onTestHost = onTestCustomHost,
            onToggleOverlayHud = onToggleOverlayHud
        )
    }
}

@Composable
private fun navItemColors() = NavigationBarItemDefaults.colors(
    selectedIconColor = MonitorPalette.Cyan,
    selectedTextColor = MonitorPalette.Cyan,
    indicatorColor = MonitorPalette.Cyan.copy(alpha = 0.14f),
    unselectedIconColor = MonitorPalette.TextMuted,
    unselectedTextColor = MonitorPalette.TextMuted
)

@Composable
private fun MonitorTopBar(
    state: MonitorViewModel.MonitorUiState,
    isOverlayRunning: Boolean,
    canToggleDesktopPreview: Boolean = false,
    onCycleLayoutPreference: () -> Unit = {},
    onToggleHud: () -> Unit,
    onOpenArchitectureDashboard: () -> Unit = {},
    onRefresh: () -> Unit,
    onOpenSettings: () -> Unit
) {
    val connColor = when (state.connectionMode) {
        ConnectionMode.LIVE_WS -> MonitorPalette.Emerald
        ConnectionMode.LIVE_HTTP -> MonitorPalette.Cyan
        ConnectionMode.LOCAL_CACHE -> MonitorPalette.Amber
        ConnectionMode.OFFLINE -> MonitorPalette.Crimson
    }

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 10.dp, vertical = 5.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Row(
            modifier = Modifier.weight(1f).padding(end = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Box(
                modifier = Modifier
                    .size(26.dp)
                    .clip(RoundedCornerShape(7.dp))
                    .background(
                        Brush.linearGradient(
                            colors = listOf(Color(0xFF15294A), Color(0xFF0A1222))
                        )
                    )
                    .border(
                        1.dp,
                        Brush.linearGradient(
                            colors = listOf(MonitorPalette.Cyan.copy(alpha = 0.8f), MonitorPalette.Violet.copy(alpha = 0.7f))
                        ),
                        RoundedCornerShape(7.dp)
                    ),
                contentAlignment = Alignment.Center
            ) {
                Image(
                    painter = painterResource(id = R.drawable.ic_launcher_foreground),
                    contentDescription = "Rehydrate",
                    modifier = Modifier.size(30.dp)
                )
            }
            Text(
                "Rehydrate",
                color = MonitorPalette.TextPrimary,
                fontSize = 15.sp,
                fontWeight = FontWeight.Bold,
                maxLines = 1,
                softWrap = false
            )
            StatusPill(
                text = state.connectionMode.badge,
                color = connColor,
                pulsing = state.connectionMode == ConnectionMode.LIVE_WS
            )
            if (state.haltedSessionCount > 0) {
                StatusPill(text = "HALTED", color = MonitorPalette.Crimson, pulsing = true)
            }
        }

        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(3.dp)
        ) {
            if (canToggleDesktopPreview) {
                Row(
                    modifier = Modifier
                        .clip(RoundedCornerShape(7.dp))
                        .background(MonitorPalette.Cyan.copy(alpha = 0.14f))
                        .border(1.dp, MonitorPalette.Cyan.copy(alpha = 0.55f), RoundedCornerShape(7.dp))
                        .clickable { onCycleLayoutPreference() }
                        .padding(horizontal = 6.dp, vertical = 4.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(3.dp)
                ) {
                    Icon(Icons.Default.DesktopWindows, contentDescription = "Switch to Desktop 3-Pane", tint = MonitorPalette.Cyan, modifier = Modifier.size(12.dp))
                    Text("3-Pane", color = MonitorPalette.Cyan, fontSize = 9.5.sp, fontWeight = FontWeight.Bold, fontFamily = FontFamily.Monospace)
                }
            }
            // Compact Architecture Dashboard trigger
            Row(
                modifier = Modifier
                    .clip(RoundedCornerShape(8.dp))
                    .background(MonitorPalette.Sky.copy(alpha = 0.14f))
                    .border(1.dp, MonitorPalette.Sky.copy(alpha = 0.55f), RoundedCornerShape(8.dp))
                    .clickable { onOpenArchitectureDashboard() }
                    .padding(horizontal = 6.dp, vertical = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(3.dp)
            ) {
                Icon(Icons.Default.AccountTree, contentDescription = "Architecture Dashboard", tint = MonitorPalette.Sky, modifier = Modifier.size(12.dp))
                Text("Arch", color = MonitorPalette.Sky, fontSize = 9.5.sp, fontWeight = FontWeight.Bold, fontFamily = FontFamily.Monospace)
            }

            // Compact Floating HUD toggle
            Row(
                modifier = Modifier
                    .clip(RoundedCornerShape(8.dp))
                    .background(if (isOverlayRunning) MonitorPalette.Emerald.copy(alpha = 0.16f) else MonitorPalette.SurfaceInset)
                    .border(
                        1.dp,
                        if (isOverlayRunning) MonitorPalette.Emerald.copy(alpha = 0.75f) else MonitorPalette.Border,
                        RoundedCornerShape(8.dp)
                    )
                    .clickable { onToggleHud() }
                    .padding(horizontal = 7.dp, vertical = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                Icon(
                    Icons.Default.Layers,
                    contentDescription = if (isOverlayRunning) "Stop Floating HUD" else "Launch Floating HUD",
                    tint = if (isOverlayRunning) MonitorPalette.Emerald else MonitorPalette.TextSecondary,
                    modifier = Modifier.size(13.dp)
                )
                Text(
                    if (isOverlayRunning) "HUD" else "HUD",
                    color = if (isOverlayRunning) MonitorPalette.Emerald else MonitorPalette.TextSecondary,
                    fontSize = 10.sp,
                    fontWeight = FontWeight.SemiBold,
                    fontFamily = FontFamily.Monospace
                )
            }

            IconButton(onClick = onRefresh, modifier = Modifier.size(30.dp)) {
                if (state.isRefreshing) {
                    CircularProgressIndicator(
                        modifier = Modifier.size(14.dp),
                        strokeWidth = 2.dp,
                        color = MonitorPalette.Cyan
                    )
                } else {
                    Icon(
                        Icons.Default.Refresh,
                        contentDescription = "Refresh",
                        tint = MonitorPalette.TextSecondary,
                        modifier = Modifier.size(17.dp)
                    )
                }
            }
            IconButton(onClick = onOpenSettings, modifier = Modifier.size(30.dp)) {
                Icon(
                    Icons.Default.Settings,
                    contentDescription = "Connection Settings",
                    tint = MonitorPalette.TextSecondary,
                    modifier = Modifier.size(17.dp)
                )
            }
        }
    }
}

/**
 * Compact Session Switcher & Dynamic Description Bar:
 * - Lets the user switch sessions in one tap (cascading Projects -> Parts -> Files everywhere).
 * - Continuously displays the live dynamic session description summarizing unique projects & progress.
 */
@Composable
private fun SessionSwitcherBar(
    sessions: List<SessionSummary>,
    selectedSessionId: String,
    selectedDetail: SessionDetail,
    sessionHierarchySummary: SessionHierarchySummary,
    lastSyncLabel: String,
    activeCount: Int,
    isSwitching: Boolean,
    onSelectSession: (String) -> Unit
) {
    val activeAccent = when {
        selectedDetail.isHalted || selectedDetail.isStalled -> MonitorPalette.Crimson
        selectedDetail.mapInfo.liveCapturing -> MonitorPalette.Amber
        selectedDetail.isRunning -> MonitorPalette.Emerald
        else -> MonitorPalette.Cyan
    }

    val dynamicDesc = sessionHierarchySummary.description.takeIf {
        it.isNotBlank() && sessionHierarchySummary.sessionId == selectedSessionId
    } ?: selectedDetail.description.takeIf { it.isNotBlank() }
        ?: sessions.firstOrNull { it.sessionId == selectedSessionId }?.description.orEmpty()

    val overallPctInt = when {
        sessionHierarchySummary.sessionId == selectedSessionId && sessionHierarchySummary.uniqueProjectsCount > 0 ->
            sessionHierarchySummary.overallPct.roundToInt()
        selectedDetail.overallCompletionPct > 0.0 -> selectedDetail.overallCompletionPct.roundToInt()
        else -> 0
    }

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(bottom = 7.dp),
        verticalArrangement = Arrangement.spacedBy(5.dp)
    ) {
        if (sessions.size <= 1) {
            val singleSess = sessions.firstOrNull()
            val sessTitle = singleSess?.name ?: selectedDetail.sessionName.ifBlank { "Primary Session" }
            val groupBadge = singleSess?.runningGroupCodes?.joinToString("/").orEmpty()
                .ifBlank { selectedDetail.runningGroupCodes.joinToString("/") }
            val projCount = maxOf(
                sessionHierarchySummary.takeIf { it.sessionId == selectedSessionId }?.uniqueProjectsCount ?: 0,
                selectedDetail.bundlesCount
            )

            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 14.dp)
                    .clip(RoundedCornerShape(9.dp))
                    .background(MonitorPalette.SurfaceInset)
                    .border(1.dp, activeAccent.copy(alpha = 0.30f), RoundedCornerShape(9.dp))
                    .padding(horizontal = 10.dp, vertical = 6.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    modifier = Modifier.weight(1f).padding(end = 8.dp)
                ) {
                    PulsingDot(
                        color = activeAccent,
                        active = selectedDetail.isRunning || selectedDetail.isHalted || selectedDetail.isStalled
                    )
                    Text(
                        sessTitle,
                        color = MonitorPalette.TextPrimary,
                        fontSize = 11.5.sp,
                        fontWeight = FontWeight.SemiBold,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                    if (groupBadge.isNotBlank()) {
                        MetaTag(groupBadge, activeAccent)
                    }
                    if (projCount > 0) {
                        MetaTag("${projCount}P · ${overallPctInt}%", pctAccentColor(overallPctInt.toDouble()))
                    }
                }
                Text(
                    lastSyncLabel.ifBlank {
                        if (activeCount > 0) "${activeCount}S" else selectedDetail.status
                    },
                    color = MonitorPalette.TextMuted,
                    fontSize = 9.5.sp,
                    fontFamily = FontFamily.Monospace
                )
            }
        } else {
            LazyRow(
                modifier = Modifier.fillMaxWidth(),
                contentPadding = PaddingValues(horizontal = 14.dp),
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                items(sessions, key = { it.sessionId }) { sess ->
                    val selected = sess.sessionId == selectedSessionId
                    val isUrgent = sess.isHalted || sess.isStalled
                    val accent = when {
                        isUrgent -> MonitorPalette.Crimson
                        sess.isRunning -> MonitorPalette.Emerald
                        else -> MonitorPalette.TextMuted
                    }
                    val borderCol by animateColorAsState(
                        targetValue = when {
                            selected && isUrgent -> MonitorPalette.Crimson
                            selected -> MonitorPalette.Cyan
                            isUrgent -> MonitorPalette.Crimson.copy(alpha = 0.65f)
                            else -> MonitorPalette.Border
                        },
                        label = "sessionBorder"
                    )
                    val sessPct = sess.overallCompletionPct.roundToInt()
                    Row(
                        modifier = Modifier
                            .clip(RoundedCornerShape(9.dp))
                            .background(
                                if (selected) {
                                    if (isUrgent) MonitorPalette.CrimsonSurface else MonitorPalette.SurfaceElevated
                                } else {
                                    MonitorPalette.SurfaceInset
                                }
                            )
                            .border(if (selected || isUrgent) 1.2.dp else 1.dp, borderCol, RoundedCornerShape(9.dp))
                            .clickable { onSelectSession(sess.sessionId) }
                            .padding(horizontal = 9.dp, vertical = 6.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(5.dp)
                    ) {
                        PulsingDot(color = accent, active = sess.isRunning || isUrgent)
                        Text(
                            sess.name,
                            color = if (selected) MonitorPalette.TextPrimary else MonitorPalette.TextSecondary,
                            fontSize = 11.sp,
                            fontWeight = if (selected) FontWeight.Bold else FontWeight.Medium,
                            maxLines = 1
                        )
                        if (sess.bundlesCount > 0 || sess.projectsCount > 0) {
                            Text(
                                "${sessPct}%",
                                color = pctAccentColor(sess.overallCompletionPct),
                                fontSize = 9.5.sp,
                                fontWeight = FontWeight.ExtraBold,
                                fontFamily = FontFamily.Monospace
                            )
                        }
                        val tag = when {
                            sess.isHalted -> "HALT"
                            sess.runningGroupCodes.isNotEmpty() -> sess.runningGroupCodes.joinToString("/")
                            else -> ""
                        }
                        if (tag.isNotBlank()) {
                            Text(
                                tag,
                                color = if (isUrgent) MonitorPalette.Crimson else MonitorPalette.Cyan,
                                fontSize = 9.5.sp,
                                fontWeight = FontWeight.ExtraBold,
                                fontFamily = FontFamily.Monospace
                            )
                        }
                    }
                }
            }
        }

        // Dynamic live session description strip (updates automatically as projects/progress change)
        if (dynamicDesc.isNotBlank() || isSwitching) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 14.dp)
                    .clip(RoundedCornerShape(7.dp))
                    .background(MonitorPalette.Cyan.copy(alpha = 0.08f))
                    .border(1.dp, MonitorPalette.Cyan.copy(alpha = 0.24f), RoundedCornerShape(7.dp))
                    .padding(horizontal = 9.dp, vertical = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                if (isSwitching) {
                    CircularProgressIndicator(
                        modifier = Modifier.size(10.dp),
                        strokeWidth = 1.6.dp,
                        color = MonitorPalette.Cyan
                    )
                }
                Text(
                    if (isSwitching) "Cascading session projects, parts & files..." else dynamicDesc,
                    color = MonitorPalette.TextPrimary.copy(alpha = 0.92f),
                    fontSize = 10.sp,
                    fontFamily = FontFamily.Monospace,
                    lineHeight = 13.5.sp,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis
                )
            }
        }
    }
}

@Composable
internal fun LiveSessionScreen(
    state: MonitorViewModel.MonitorUiState,
    sessionNotifications: List<NotificationRecord>,
    getCachedFrameBitmap: (String, Boolean) -> Bitmap?,
    loadFrameBitmap: suspend (String, String, Boolean) -> Bitmap?,
    loadFrameOcrLines: suspend (CapturedFramePreview) -> FrameOcrLinesResult?,
    onSelectCascadeProject: (String) -> Unit,
    onSelectCascadePart: (String) -> Unit,
    onOpenCaptures: () -> Unit,
    onOpenMapCaptures: () -> Unit,
    onOpenAlertMapTarget: (AlertMapTarget) -> Unit,
    onOpenAlertPartTarget: (AlertPartTarget) -> Unit,
    onOpenAlerts: () -> Unit,
    onOpenMapFiles: () -> Unit,
    onToggleSkipFile: (String, String, Int, Boolean, String, String, Int) -> Unit,
    onRetryContinueDag: (String?, String?, Boolean, Boolean) -> Unit = { _, _, _, _ -> },
    onDismissSkipBanner: () -> Unit
) {
    val detail = state.selectedSession
    val recentAlerts = remember(sessionNotifications) {
        sessionNotifications
            .sortedWith(compareByDescending<NotificationRecord> { it.priority.rank }.thenByDescending { it.timestampMs })
            .take(2)
    }

    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(horizontal = 14.dp, vertical = 10.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        if (state.skipActionBanner.isNotBlank()) {
            item(key = "skip_action_banner") {
                SkipActionFeedbackBanner(
                    message = state.skipActionBanner,
                    isError = state.skipActionIsError,
                    onDismiss = onDismissSkipBanner
                )
            }
        }

        // Offline / error hint banner if unreachable
        if (state.connectionMode == ConnectionMode.OFFLINE && !state.lastError.isNullOrBlank()) {
            item(key = "offline_banner") {
                Card(
                    colors = CardDefaults.cardColors(containerColor = MonitorPalette.CrimsonSurface),
                    border = BorderStroke(1.dp, MonitorPalette.Crimson.copy(alpha = 0.55f)),
                    shape = RoundedCornerShape(12.dp)
                ) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                        Text(
                            "Backend unreachable",
                            color = MonitorPalette.Crimson,
                            fontSize = 11.5.sp,
                            fontWeight = FontWeight.Bold
                        )
                        Text(
                            state.lastError,
                            color = MonitorPalette.TextSecondary,
                            fontSize = 11.sp,
                            fontFamily = FontFamily.Monospace
                        )
                    }
                }
            }
        }

        // 1. Severe Pipeline Halted Hero Banner OR Active Stall Alert Banner
        if (detail.isHalted || detail.status.equals("HALTED", ignoreCase = true) || detail.pinLockoutActive) {
            item(key = "halted_banner") {
                ActivePipelineHaltedCard(
                    detail = detail,
                    isRetryingContinueDag = state.retryingContinueDag,
                    retryContinueStillLocked = state.retryContinueStillLocked,
                    onRetryContinueDag = onRetryContinueDag,
                    onOpenAlerts = onOpenAlerts,
                    onOpenMapTarget = onOpenAlertMapTarget,
                    onOpenPartTarget = onOpenAlertPartTarget
                )
            }
        } else if (detail.isStalled) {
            item(key = "stall_banner") {
                ActiveStallCard(
                    detail = detail,
                    isRetryingContinueDag = state.retryingContinueDag,
                    retryContinueStillLocked = state.retryContinueStillLocked,
                    onRetryContinueDag = onRetryContinueDag,
                    onOpenAlerts = onOpenAlerts,
                    onOpenMapTarget = onOpenAlertMapTarget,
                    onOpenPartTarget = onOpenAlertPartTarget
                )
            }
        } else if (detail.resolutionBanner.isNotBlank() || detail.lastResolutionSummary.isNotBlank()) {
            item(key = "resolution_banner") {
                ResolutionNoteBanner(
                    summary = detail.resolutionBanner.ifBlank { detail.lastResolutionSummary },
                    timestampIso = detail.lastResolutionAtIso,
                    onOpenAlerts = onOpenAlerts
                )
            }
        }

        // 2. Real-Time Project Activity Hero Card (Map capture vs Part capture vs OCR vs Stitch)
        item(key = "activity_hero") {
            ProjectActivityHeroCard(
                detail = detail,
                isSkipping = state.skippingFileKey != null,
                onToggleSkipFile = onToggleSkipFile
            )
        }

        // 2a. Cascading Session -> Unique Projects -> Unique Parts -> Fine-Grained Progress Overview
        item(key = "session_cascade_overview") {
            LiveSessionCascadeSummaryCard(
                state = state,
                onSelectProject = onSelectCascadeProject,
                onSelectPart = onSelectCascadePart,
                onOpenExplorer = onOpenMapFiles
            )
        }

        // 2b. Live Image Capture Preview (streams `_map.md` or part thumbnails in real time!)
        item(key = "live_capture_preview") {
            LiveCapturePreviewCard(
                detail = detail,
                getCachedFrameBitmap = getCachedFrameBitmap,
                loadFrameBitmap = loadFrameBitmap,
                loadFrameOcrLines = loadFrameOcrLines,
                onOpenCaptures = onOpenCaptures,
                onOpenMapCaptures = onOpenMapCaptures
            )
        }

        // 2c. Compact Capture Health Strip (expandable on tap)
        item(key = "text_capture_health") {
            CompactCaptureHealthStrip(
                health = detail.textCaptureHealth,
                capturedFramesCount = detail.capturedFramesCount,
                mapFramesCount = detail.mapInfo.mapFramesCaptured
            )
        }

        // 3. Mapped File on Current Line (only shown when an actual code/part file is resolved)
        val hasMappedPartFile = detail.fileAtLine.fileName.isNotBlank() &&
            detail.fileAtLine.matchSource != "map_markdown" &&
            detail.activity.kind !in setOf("MAP_CAPTURE", "MAP_OCR")
        if (hasMappedPartFile) {
            item(key = "file_at_line") {
                MappedFileAtLineCard(
                    detail = detail,
                    isSkipping = state.skippingFileKey != null,
                    onOpenMapFiles = onOpenMapFiles,
                    onToggleSkipFile = onToggleSkipFile
                )
            }
        }

        // 4. Compact DAG Pipeline Progress Strip (G1..G5)
        if (detail.dagGroups.isNotEmpty()) {
            item(key = "dag_strip") {
                DagGroupsStripCard(groups = detail.dagGroups)
            }
        }

        // 5. Recent Alerts (compact pill when empty, preview list when alerts exist)
        item(key = "recent_alerts_preview") {
            RecentNotificationsPreviewCard(
                notifications = recentAlerts,
                totalCount = sessionNotifications.size,
                onOpenAlerts = onOpenAlerts
            )
        }
    }
}

internal fun resolveSessionAlertTargets(detail: SessionDetail): Pair<AlertMapTarget?, AlertPartTarget?> {
    val combined = listOf(detail.haltError, detail.rootCause, detail.stallReason, detail.activity.headline, detail.lineLabel)
        .filter { it.isNotBlank() }
        .joinToString(" ")
    val mapFile = detail.mapInfo.mapFileName.ifBlank {
        Regex("""([A-Za-z0-9_.\-]+_map\.md)""", RegexOption.IGNORE_CASE)
            .find(combined)?.groupValues?.getOrNull(1).orEmpty()
    }
    val scanPg = Regex("""Scanning\s+'[^']*_map\.md'\s*(\d+)\s*/\s*\d+""", RegexOption.IGNORE_CASE)
        .find(combined)?.groupValues?.getOrNull(1)?.toIntOrNull()
    val mapLn = if (detail.activity.kind in setOf("MAP_CAPTURE", "MAP_OCR")) {
        detail.activity.currentLine.takeIf { it > 0 } ?: scanPg
    } else {
        Regex("""\bMap\s+Ln\s*([\d,]+)""", RegexOption.IGNORE_CASE)
            .find(combined)?.groupValues?.getOrNull(1)?.replace(",", "")?.toIntOrNull() ?: scanPg
    }
    val mapPg = if (detail.activity.kind in setOf("MAP_CAPTURE", "MAP_OCR")) {
        detail.activity.currentPage.takeIf { it > 0 } ?: scanPg
    } else scanPg
    val bid = detail.bundleId.ifBlank { detail.mapInfo.bundleId }
    val mapTarget = if (mapFile.isNotBlank() || bid.isNotBlank()) {
        AlertMapTarget(
            bundleId = bid,
            bundleName = detail.projectName,
            mapFileName = mapFile,
            pageIndex = mapPg,
            lineNumber = mapLn
        )
    } else null

    val partLn = Regex("""\bfrontier\s+Ln\s*([\d,]+)""", RegexOption.IGNORE_CASE)
        .find(combined)?.groupValues?.getOrNull(1)?.replace(",", "")?.toIntOrNull()
        ?: Regex("""\bLn\s*([\d,]+)(?:\s*/\s*[\d,]+)?""", RegexOption.IGNORE_CASE)
            .find(combined)?.groupValues?.getOrNull(1)?.replace(",", "")?.toIntOrNull()
        ?: detail.activity.currentLine.takeIf { it > 0 }
    val partTarget = if (detail.projectId.isNotBlank() || detail.partFileName.isNotBlank()) {
        AlertPartTarget(
            bundleId = bid,
            projectId = detail.projectId,
            bundleName = detail.projectName,
            partNumber = detail.partNumber.takeIf { it > 0 },
            partFileName = detail.partFileName,
            lineNumber = partLn
        )
    } else null
    return mapTarget to partTarget
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun AlertCaptureJumpChips(
    mapTarget: AlertMapTarget?,
    partTarget: AlertPartTarget?,
    onOpenMapTarget: (AlertMapTarget) -> Unit,
    onOpenPartTarget: (AlertPartTarget) -> Unit
) {
    if (mapTarget == null && partTarget == null) return
    FlowRow(
        horizontalArrangement = Arrangement.spacedBy(6.dp),
        verticalArrangement = Arrangement.spacedBy(5.dp)
    ) {
        if (mapTarget != null) {
            val suffix = when {
                mapTarget.lineNumber != null && mapTarget.lineNumber > 0 -> " · L${fmtNum(mapTarget.lineNumber)}"
                mapTarget.pageIndex != null && mapTarget.pageIndex > 0 -> " · Pg ${mapTarget.pageIndex}"
                else -> ""
            }
            Row(
                modifier = Modifier
                    .clip(RoundedCornerShape(8.dp))
                    .background(MonitorPalette.Amber.copy(alpha = 0.16f))
                    .border(1.dp, MonitorPalette.Amber.copy(alpha = 0.65f), RoundedCornerShape(8.dp))
                    .clickable { onOpenMapTarget(mapTarget) }
                    .padding(horizontal = 8.dp, vertical = 5.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                Icon(Icons.Default.Map, contentDescription = null, tint = MonitorPalette.Amber, modifier = Modifier.size(12.dp))
                Text(
                    "Map Capture & OCR$suffix",
                    color = Color(0xFFFDE68A),
                    fontSize = 10.sp,
                    fontWeight = FontWeight.Bold,
                    fontFamily = FontFamily.Monospace
                )
            }
        }
        if (partTarget != null) {
            val suffix = if (partTarget.lineNumber != null && partTarget.lineNumber > 0) " · L${fmtNum(partTarget.lineNumber)}" else ""
            Row(
                modifier = Modifier
                    .clip(RoundedCornerShape(8.dp))
                    .background(MonitorPalette.Cyan.copy(alpha = 0.14f))
                    .border(1.dp, MonitorPalette.Cyan.copy(alpha = 0.6f), RoundedCornerShape(8.dp))
                    .clickable { onOpenPartTarget(partTarget) }
                    .padding(horizontal = 8.dp, vertical = 5.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                Icon(Icons.Default.Description, contentDescription = null, tint = MonitorPalette.Cyan, modifier = Modifier.size(12.dp))
                Text(
                    "Part Capture & OCR$suffix",
                    color = Color(0xFFBAE6FD),
                    fontSize = 10.sp,
                    fontWeight = FontWeight.Bold,
                    fontFamily = FontFamily.Monospace
                )
            }
        }
    }
}

private val PIN_ALERT_REGEX = Regex(
    """incorrect\s*p[i1]n|teams\s*pin|pin\s*(?:lockout|rejected|guard|entry)""",
    RegexOption.IGNORE_CASE
)

internal fun isPinRelatedSessionHalt(detail: SessionDetail): Boolean {
    if (detail.pinLockoutActive || detail.waitingForManualPinResolution) return true
    if (detail.stallSource in setOf("teams_incorrect_pin", "teams_pin_lockout")) return true
    return PIN_ALERT_REGEX.containsMatchIn(
        "${detail.haltError} ${detail.stallReason} ${detail.rootCause} ${detail.haltActionRequired}"
    )
}

internal fun isPinRelatedNotification(item: NotificationRecord): Boolean {
    return PIN_ALERT_REGEX.containsMatchIn(
        "${item.title} ${item.message} ${item.rootCause} ${item.actionRequired}"
    )
}

@Composable
internal fun RetryContinueDagActionRow(
    isPinHalt: Boolean,
    isRetrying: Boolean,
    stillLocked: Boolean,
    onContinueDag: () -> Unit,
    onForceContinueDag: () -> Unit,
    showAutoContinueHint: Boolean = true
) {
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        if (isPinHalt && showAutoContinueHint) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(8.dp))
                    .background(MonitorPalette.EmeraldSoft.copy(alpha = 0.45f))
                    .border(1.dp, MonitorPalette.Emerald.copy(alpha = 0.45f), RoundedCornerShape(8.dp))
                    .padding(horizontal = 9.dp, vertical = 6.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                Icon(
                    Icons.Default.CheckCircle,
                    contentDescription = null,
                    tint = MonitorPalette.Emerald,
                    modifier = Modifier.size(14.dp)
                )
                Text(
                    "Auto-continue watching (read-only): resumes automatically once Teams is unlocked on Pixel 8 — or tap below after entering the PIN.",
                    color = Color(0xFFA7F3D0),
                    fontSize = 10.sp,
                    lineHeight = 13.5.sp
                )
            }
        }
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Row(
                modifier = Modifier
                    .weight(1f)
                    .clip(RoundedCornerShape(9.dp))
                    .background(MonitorPalette.Emerald.copy(alpha = if (isRetrying) 0.16f else 0.28f))
                    .border(1.2.dp, MonitorPalette.Emerald.copy(alpha = 0.85f), RoundedCornerShape(9.dp))
                    .clickable(enabled = !isRetrying) { onContinueDag() }
                    .padding(horizontal = 10.dp, vertical = 8.dp),
                horizontalArrangement = Arrangement.Center,
                verticalAlignment = Alignment.CenterVertically
            ) {
                if (isRetrying) {
                    CircularProgressIndicator(
                        modifier = Modifier.size(13.dp),
                        strokeWidth = 1.8.dp,
                        color = Color(0xFFECFDF5)
                    )
                    Spacer(modifier = Modifier.width(6.dp))
                } else {
                    Icon(
                        Icons.Default.PlayArrow,
                        contentDescription = null,
                        tint = Color(0xFFECFDF5),
                        modifier = Modifier.size(15.dp)
                    )
                    Spacer(modifier = Modifier.width(4.dp))
                }
                Text(
                    when {
                        isRetrying -> "Continuing DAG..."
                        isPinHalt -> "PIN Resolved · Continue DAG"
                        else -> "Retry & Continue DAG"
                    },
                    color = Color(0xFFECFDF5),
                    fontSize = 11.sp,
                    fontWeight = FontWeight.ExtraBold,
                    fontFamily = FontFamily.Monospace,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
            }

            if (stillLocked) {
                Row(
                    modifier = Modifier
                        .clip(RoundedCornerShape(9.dp))
                        .background(MonitorPalette.Amber.copy(alpha = 0.22f))
                        .border(1.dp, MonitorPalette.Amber.copy(alpha = 0.8f), RoundedCornerShape(9.dp))
                        .clickable(enabled = !isRetrying) { onForceContinueDag() }
                        .padding(horizontal = 9.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    Icon(
                        Icons.Default.Replay,
                        contentDescription = null,
                        tint = Color(0xFFFEF3C7),
                        modifier = Modifier.size(13.dp)
                    )
                    Text(
                        "Force",
                        color = Color(0xFFFEF3C7),
                        fontSize = 10.5.sp,
                        fontWeight = FontWeight.ExtraBold,
                        fontFamily = FontFamily.Monospace
                    )
                }
            }
        }
    }
}

@Composable
internal fun ActivePipelineHaltedCard(
    detail: SessionDetail,
    isRetryingContinueDag: Boolean = false,
    retryContinueStillLocked: Boolean = false,
    onRetryContinueDag: (String?, String?, Boolean, Boolean) -> Unit = { _, _, _, _ -> },
    onOpenAlerts: () -> Unit,
    onOpenMapTarget: (AlertMapTarget) -> Unit,
    onOpenPartTarget: (AlertPartTarget) -> Unit
) {
    val isPinHalt = remember(detail) { isPinRelatedSessionHalt(detail) }
    val nodeLbl = detail.haltedNodeLabel.ifBlank { detail.activity.dagNodeLabel.ifBlank { "Pipeline" } }
    val errTxt = detail.haltError.ifBlank { detail.rootCause.ifBlank { detail.stallReason.ifBlank { "DAG flow halted unexpectedly" } } }
    val actionTxt = detail.haltActionRequired.ifBlank {
        if (isPinHalt) "Unlock Teams manually on Pixel 8 — pipeline auto-continues once editor returns, or tap PIN Resolved · Continue DAG"
        else "Repair & resume the DAG pipeline in Rehydrate"
    }
    val (mapTarget, partTarget) = remember(detail) { resolveSessionAlertTargets(detail) }

    Card(
        colors = CardDefaults.cardColors(containerColor = Color(0xFF3A0B12)),
        border = BorderStroke(2.dp, MonitorPalette.Crimson),
        shape = RoundedCornerShape(14.dp)
    ) {
        Column(
            modifier = Modifier.fillMaxWidth().padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(7.dp)
                ) {
                    Icon(Icons.Default.Warning, contentDescription = null, tint = MonitorPalette.Crimson, modifier = Modifier.size(19.dp))
                    Text(
                        "SEVERE · PIPELINE HALTED",
                        color = Color(0xFFFECACA),
                        fontSize = 12.sp,
                        fontWeight = FontWeight.ExtraBold,
                        fontFamily = FontFamily.Monospace
                    )
                }
                Text(
                    "ALERTS →",
                    color = Color(0xFFFCA5A5),
                    fontSize = 10.5.sp,
                    fontWeight = FontWeight.Bold,
                    fontFamily = FontFamily.Monospace,
                    modifier = Modifier.clickable { onOpenAlerts() }
                )
            }

            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                MetaTag("NODE: $nodeLbl", MonitorPalette.Crimson)
                if (detail.partLabel.isNotBlank()) {
                    MetaTag(detail.partLabel, MonitorPalette.Amber)
                }
            }

            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(8.dp))
                    .background(Color.Black.copy(alpha = 0.42f))
                    .border(1.dp, MonitorPalette.Crimson.copy(alpha = 0.55f), RoundedCornerShape(8.dp))
                    .padding(horizontal = 10.dp, vertical = 8.dp)
            ) {
                Text(
                    errTxt,
                    color = MonitorPalette.TextPrimary,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Bold,
                    fontFamily = FontFamily.Monospace,
                    lineHeight = 16.sp
                )
            }

            val ctxLine = listOfNotNull(
                detail.projectName.takeIf { it.isNotBlank() },
                detail.partFileName.takeIf { it.isNotBlank() },
                detail.lineLabel.takeIf { it.isNotBlank() }
            ).joinToString(" · ")
            if (ctxLine.isNotBlank()) {
                Text(
                    ctxLine,
                    color = Color(0xFFFCA5A5),
                    fontSize = 10.5.sp,
                    fontFamily = FontFamily.Monospace
                )
            }

            Text(
                "Action: $actionTxt",
                color = Color(0xFFFDE68A),
                fontSize = 11.sp,
                fontWeight = FontWeight.SemiBold
            )

            RetryContinueDagActionRow(
                isPinHalt = isPinHalt,
                isRetrying = isRetryingContinueDag,
                stillLocked = retryContinueStillLocked,
                onContinueDag = {
                    onRetryContinueDag(detail.sessionId, detail.projectId, isPinHalt, true)
                },
                onForceContinueDag = {
                    onRetryContinueDag(detail.sessionId, detail.projectId, true, false)
                },
                showAutoContinueHint = true
            )

            AlertCaptureJumpChips(
                mapTarget = mapTarget,
                partTarget = partTarget,
                onOpenMapTarget = onOpenMapTarget,
                onOpenPartTarget = onOpenPartTarget
            )
        }
    }
}

@Composable
internal fun ActiveStallCard(
    detail: SessionDetail,
    isRetryingContinueDag: Boolean = false,
    retryContinueStillLocked: Boolean = false,
    onRetryContinueDag: (String?, String?, Boolean, Boolean) -> Unit = { _, _, _, _ -> },
    onOpenAlerts: () -> Unit,
    onOpenMapTarget: (AlertMapTarget) -> Unit,
    onOpenPartTarget: (AlertPartTarget) -> Unit
) {
    val isPinHalt = remember(detail) { isPinRelatedSessionHalt(detail) }
    val (mapTarget, partTarget) = remember(detail) { resolveSessionAlertTargets(detail) }
    Card(
        colors = CardDefaults.cardColors(containerColor = MonitorPalette.CrimsonSurface),
        border = BorderStroke(1.5.dp, MonitorPalette.Crimson),
        shape = RoundedCornerShape(14.dp)
    ) {
        Column(
            modifier = Modifier.fillMaxWidth().padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Icon(Icons.Default.Warning, contentDescription = null, tint = MonitorPalette.Crimson, modifier = Modifier.size(18.dp))
                    Text(
                        "STALL DETECTED · ${formatShortDuration(detail.delaySeconds.toInt())}",
                        color = MonitorPalette.Crimson,
                        fontSize = 12.sp,
                        fontWeight = FontWeight.ExtraBold,
                        fontFamily = FontFamily.Monospace
                    )
                }
                Text(
                    "ALERTS →",
                    color = Color(0xFFFECACA),
                    fontSize = 10.5.sp,
                    fontWeight = FontWeight.Bold,
                    fontFamily = FontFamily.Monospace,
                    modifier = Modifier.clickable { onOpenAlerts() }
                )
            }

            if (detail.stallReason.isNotBlank()) {
                Text(
                    detail.stallReason,
                    color = MonitorPalette.TextPrimary,
                    fontSize = 12.5.sp,
                    fontWeight = FontWeight.Medium,
                    lineHeight = 17.sp
                )
            }

            if (detail.rootCause.isNotBlank() && !detail.stallReason.contains(detail.rootCause, ignoreCase = true)) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(8.dp))
                        .background(Color.Black.copy(alpha = 0.35f))
                        .padding(horizontal = 10.dp, vertical = 7.dp)
                ) {
                    Text(
                        "Root Cause: ${detail.rootCause}",
                        color = Color(0xFFFCA5A5),
                        fontSize = 11.sp,
                        fontFamily = FontFamily.Monospace
                    )
                }
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                if (detail.captureIdleSeconds > 0.0) {
                    MetaTag("Capture Idle ${detail.captureIdleSeconds.toInt()}s", MonitorPalette.Crimson)
                }
                if (detail.processIdleSeconds > 0.0) {
                    MetaTag("Step Idle ${detail.processIdleSeconds.toInt()}s", MonitorPalette.Amber)
                }
            }

            RetryContinueDagActionRow(
                isPinHalt = isPinHalt,
                isRetrying = isRetryingContinueDag,
                stillLocked = retryContinueStillLocked,
                onContinueDag = {
                    onRetryContinueDag(detail.sessionId, detail.projectId, isPinHalt, true)
                },
                onForceContinueDag = {
                    onRetryContinueDag(detail.sessionId, detail.projectId, true, false)
                },
                showAutoContinueHint = isPinHalt
            )

            AlertCaptureJumpChips(
                mapTarget = mapTarget,
                partTarget = partTarget,
                onOpenMapTarget = onOpenMapTarget,
                onOpenPartTarget = onOpenPartTarget
            )
        }
    }
}

@Composable
private fun ResolutionNoteBanner(summary: String, timestampIso: String, onOpenAlerts: () -> Unit) {
    Card(
        colors = CardDefaults.cardColors(containerColor = MonitorPalette.EmeraldSoft.copy(alpha = 0.45f)),
        border = BorderStroke(1.dp, MonitorPalette.Emerald.copy(alpha = 0.55f)),
        shape = RoundedCornerShape(12.dp),
        modifier = Modifier.fillMaxWidth().clickable { onOpenAlerts() }
    ) {
        Row(
            modifier = Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 9.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Icon(Icons.Default.CheckCircle, contentDescription = null, tint = MonitorPalette.Emerald, modifier = Modifier.size(16.dp))
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    "LAST RESOLVED${formatShortTime(timestampIso).let { if (it.isNotBlank()) " · $it" else "" }}",
                    color = MonitorPalette.Emerald,
                    fontSize = 9.5.sp,
                    fontWeight = FontWeight.Bold,
                    fontFamily = FontFamily.Monospace
                )
                Text(
                    summary,
                    color = Color(0xFFD1FAE5),
                    fontSize = 11.5.sp,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis
                )
            }
            Icon(Icons.Default.ChevronRight, contentDescription = null, tint = MonitorPalette.Emerald, modifier = Modifier.size(16.dp))
        }
    }
}

@Composable
private fun ProjectActivityHeroCard(
    detail: SessionDetail,
    isSkipping: Boolean = false,
    onToggleSkipFile: ((String, String, Int, Boolean, String, String, Int) -> Unit)? = null
) {
    val act = detail.activity
    val isHaltedHero = detail.isHalted || detail.status.equals("HALTED", ignoreCase = true) || act.kind == "HALTED"
    val accent = when {
        isHaltedHero -> MonitorPalette.Crimson
        act.kind in setOf("MAP_CAPTURE", "MAP_OCR") -> MonitorPalette.Cyan
        act.kind == "PART_CAPTURE" -> MonitorPalette.Emerald
        act.kind in setOf("PART_OCR", "PART_STITCH") -> MonitorPalette.Violet
        act.kind in setOf("PART_INIT", "RECOVERY") -> MonitorPalette.Amber
        act.kind in setOf("ANALYZER", "COMPLETED") -> MonitorPalette.Sky
        else -> MonitorPalette.TextSecondary
    }
    val progressFrac = when {
        act.kind == "COMPLETED" -> 1f
        act.totalLines > 0 && act.currentLine > 0 -> (act.currentLine.toFloat() / act.totalLines.toFloat()).coerceIn(0f, 1f)
        act.percent > 0 -> (act.percent / 100f).coerceIn(0f, 1f)
        else -> 0f
    }
    val animProgress by animateFloatAsState(targetValue = progressFrac, label = "actProgress")
    val displayPct = (progressFrac * 100f).toInt()

    Card(
        colors = CardDefaults.cardColors(containerColor = MonitorPalette.Surface),
        border = BorderStroke(1.dp, if (detail.isRunning) accent.copy(alpha = 0.42f) else MonitorPalette.Border),
        shape = RoundedCornerShape(14.dp)
    ) {
        Column(
            modifier = Modifier.fillMaxWidth().padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(9.dp)
        ) {
            // Row 1: Activity Pill + DAG Node
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                StatusPill(
                    text = if (isHaltedHero) "PIPELINE HALTED" else act.label.uppercase(),
                    color = accent,
                    pulsing = (detail.isRunning && !detail.isStalled) || isHaltedHero
                )
                if (act.dagNodeLabel.isNotBlank()) {
                    Text(
                        act.dagNodeLabel,
                        color = MonitorPalette.TextSecondary,
                        fontSize = 10.5.sp,
                        fontWeight = FontWeight.Medium,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
            }

            // Row 2: Project Name + Part + Subject Markdown File
            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Text(
                        detail.projectName.ifBlank { "No Active Project" },
                        color = MonitorPalette.TextPrimary,
                        fontSize = 17.sp,
                        fontWeight = FontWeight.Bold,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f, fill = false)
                    )
                    if (detail.partLabel.isNotBlank() && act.kind !in setOf("MAP_CAPTURE", "MAP_OCR")) {
                        MetaTag(detail.partLabel, MonitorPalette.Violet)
                    }
                }
                val subjectLine = act.subjectFile.ifBlank { detail.partFileName }
                if (subjectLine.isNotBlank()) {
                    Text(
                        subjectLine,
                        color = MonitorPalette.TextSecondary,
                        fontSize = 11.5.sp,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
            }

            // Row 3: Crisp Line Progress Block ("Line 7,184 of 21,781   33%")
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(10.dp))
                    .background(MonitorPalette.SurfaceInset)
                    .padding(horizontal = 12.dp, vertical = 10.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.Bottom
                ) {
                    Row(
                        modifier = Modifier.weight(1f).padding(end = 8.dp),
                        verticalAlignment = Alignment.Bottom,
                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        val lineTitle = when {
                            act.currentLine > 0 -> "Line ${fmtNum(act.currentLine)}"
                            act.totalLines > 0 -> "Line 0"
                            act.currentPage > 0 -> "Page ${act.currentPage}"
                            else -> detail.status
                        }
                        Text(
                            lineTitle,
                            color = accent,
                            fontSize = 21.sp,
                            fontWeight = FontWeight.ExtraBold,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            softWrap = false,
                            overflow = TextOverflow.Ellipsis
                        )
                        if (act.totalLines > 0) {
                            Text(
                                "of ${fmtNum(act.totalLines)}",
                                color = MonitorPalette.TextSecondary,
                                fontSize = 13.sp,
                                fontWeight = FontWeight.Medium,
                                fontFamily = FontFamily.Monospace,
                                maxLines = 1,
                                softWrap = false,
                                overflow = TextOverflow.Ellipsis,
                                modifier = Modifier.padding(bottom = 2.dp)
                            )
                        }
                    }
                    if (displayPct > 0 || detail.isRunning) {
                        Text(
                            "$displayPct%",
                            color = MonitorPalette.TextPrimary,
                            fontSize = 15.sp,
                            fontWeight = FontWeight.Bold,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            softWrap = false
                        )
                    }
                }

                LinearProgressIndicator(
                    progress = { animProgress },
                    modifier = Modifier.fillMaxWidth().height(5.dp).clip(RoundedCornerShape(3.dp)),
                    color = if (detail.isStalled) MonitorPalette.Crimson else accent,
                    trackColor = MonitorPalette.Border
                )

                val subMetrics = buildList {
                    if (act.currentPage > 0) {
                        add(if (act.totalPages > 0) "Pg ${act.currentPage}/${act.totalPages}" else "Pg ${act.currentPage}")
                    }
                    if (act.topLine > 0 && act.bottomLine >= act.topLine) {
                        add("Viewport Ln ${fmtNum(act.topLine)}–${fmtNum(act.bottomLine)}")
                    }
                    if (detail.capturedFramesCount > 0 && act.kind != "MAP_CAPTURE") {
                        add("${detail.capturedFramesCount} frames")
                    }
                    if (detail.verifiedLinesCount > 0) {
                        add("${fmtNum(detail.verifiedLinesCount)} OCR")
                    }
                }.joinToString(" · ")

                if (subMetrics.isNotBlank()) {
                    Text(
                        subMetrics,
                        color = MonitorPalette.TextSecondary,
                        fontSize = 10.5.sp,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
            }

            // Row 4: Live Capturing File Strip (Prominent filename from `_map.md` + 1-tap Skip File)
            val fal = detail.fileAtLine
            val showLiveFileStrip = fal.fileName.isNotBlank() && act.kind !in setOf("MAP_CAPTURE", "MAP_OCR")
            if (showLiveFileStrip) {
                val stripAccent = when {
                    fal.skipped -> MonitorPalette.Amber
                    detail.isRunning -> MonitorPalette.Emerald
                    else -> MonitorPalette.Cyan
                }
                val stripLabel = when {
                    fal.skipped -> "SKIPPED FILE"
                    act.kind == "PART_CAPTURE" && detail.isRunning -> "CAPTURING FILE"
                    detail.isRunning -> "PROCESSING FILE"
                    else -> "ACTIVE MAP FILE"
                }
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(11.dp))
                        .background(
                            if (fal.skipped) MonitorPalette.Amber.copy(alpha = 0.12f)
                            else stripAccent.copy(alpha = 0.11f)
                        )
                        .border(1.dp, stripAccent.copy(alpha = 0.55f), RoundedCornerShape(11.dp))
                        .padding(horizontal = 11.dp, vertical = 9.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(
                        modifier = Modifier.weight(1f).padding(end = 8.dp),
                        verticalArrangement = Arrangement.spacedBy(3.dp)
                    ) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(5.dp)
                        ) {
                            PulsingDot(color = stripAccent, active = detail.isRunning && !fal.skipped)
                            Text(
                                stripLabel,
                                color = stripAccent,
                                fontSize = 9.5.sp,
                                fontWeight = FontWeight.ExtraBold,
                                fontFamily = FontFamily.Monospace
                            )
                            if (fal.startLine > 0 && fal.endLine >= fal.startLine) {
                                Text(
                                    "· L${fmtNum(fal.startLine)}–${fmtNum(fal.endLine)}",
                                    color = MonitorPalette.TextMuted,
                                    fontSize = 9.5.sp,
                                    fontFamily = FontFamily.Monospace
                                )
                            }
                        }
                        Text(
                            fal.fileName,
                            color = if (fal.skipped) Color(0xFFFDE68A) else MonitorPalette.TextPrimary,
                            fontSize = 13.5.sp,
                            fontWeight = FontWeight.ExtraBold,
                            fontFamily = FontFamily.Monospace,
                            textDecoration = if (fal.skipped) TextDecoration.LineThrough else TextDecoration.None,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis
                        )
                    }

                    if (fal.canSkip && onToggleSkipFile != null) {
                        val btnColor = if (fal.skipped) MonitorPalette.Emerald else MonitorPalette.Amber
                        Row(
                            modifier = Modifier
                                .clip(RoundedCornerShape(8.dp))
                                .background(btnColor.copy(alpha = 0.18f))
                                .border(1.2.dp, btnColor, RoundedCornerShape(8.dp))
                                .clickable(enabled = !isSkipping) {
                                    onToggleSkipFile(
                                        fal.filePath.ifBlank { fal.fileName },
                                        fal.fileName,
                                        fal.fileNumber.takeIf { it > 0 } ?: fal.fileIndex,
                                        !fal.skipped,
                                        detail.projectId,
                                        detail.bundleId.ifBlank { detail.mapInfo.bundleId },
                                        detail.partNumber
                                    )
                                }
                                .padding(horizontal = 10.dp, vertical = 7.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(4.dp)
                        ) {
                            if (isSkipping) {
                                CircularProgressIndicator(
                                    modifier = Modifier.size(13.dp),
                                    strokeWidth = 2.dp,
                                    color = btnColor
                                )
                            } else {
                                Icon(
                                    imageVector = if (fal.skipped) Icons.Default.Replay else Icons.Default.SkipNext,
                                    contentDescription = if (fal.skipped) "Unskip File" else "Skip File",
                                    tint = btnColor,
                                    modifier = Modifier.size(15.dp)
                                )
                            }
                            Text(
                                if (fal.skipped) "Unskip" else "Skip",
                                color = btnColor,
                                fontSize = 11.sp,
                                fontWeight = FontWeight.ExtraBold,
                                fontFamily = FontFamily.Monospace
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun MappedFileAtLineCard(
    detail: SessionDetail,
    isSkipping: Boolean = false,
    onOpenMapFiles: () -> Unit,
    onToggleSkipFile: (String, String, Int, Boolean, String, String, Int) -> Unit
) {
    val fal = detail.fileAtLine
    val typeAccent = if (fal.skipped) MonitorPalette.Amber else fileCategoryColor(fal.category)
    val isCapturingFile = detail.isRunning && detail.activity.kind == "PART_CAPTURE" && !fal.skipped
    val sourceBadge = when {
        fal.skipped -> "SKIPPED"
        isCapturingFile -> "CAPTURING"
        fal.matchSource in setOf("map_index", "map_nearest", "map_live_capture", "map_first_file") -> "FROM _MAP.MD"
        fal.matchSource == "map_markdown" -> "MAP DOCUMENT"
        fal.matchSource == "live_marker" -> "LIVE MARKER"
        fal.matchSource == "part_markdown" -> "PART MARKDOWN"
        else -> "UNMAPPED"
    }
    val cardBorderColor = when {
        fal.skipped -> MonitorPalette.Amber.copy(alpha = 0.75f)
        isCapturingFile -> MonitorPalette.Emerald.copy(alpha = 0.72f)
        else -> MonitorPalette.Border
    }

    Card(
        colors = CardDefaults.cardColors(
            containerColor = if (fal.skipped) Color(0xFF1F190D) else MonitorPalette.Surface
        ),
        border = BorderStroke(if (fal.skipped || isCapturingFile) 1.5.dp else 1.dp, cardBorderColor),
        shape = RoundedCornerShape(16.dp)
    ) {
        Column(
            modifier = Modifier.fillMaxWidth().padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    Icon(
                        fileCategoryIcon(fal.category),
                        contentDescription = null,
                        tint = typeAccent,
                        modifier = Modifier.size(16.dp)
                    )
                    Text(
                        when {
                            fal.skipped -> "SKIPPED FILE (FROM _MAP.MD)"
                            isCapturingFile -> "IMAGE CAPTURING FILE"
                            else -> "FILE ON CURRENT LINE"
                        },
                        color = if (fal.skipped) MonitorPalette.Amber else if (isCapturingFile) MonitorPalette.Emerald else MonitorPalette.TextMuted,
                        fontSize = 10.5.sp,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace,
                        letterSpacing = 0.6.sp
                    )
                }
                MetaTag(sourceBadge, if (isCapturingFile) MonitorPalette.Emerald else typeAccent)
            }

            if (fal.fileName.isBlank()) {
                Text(
                    "No mapped file resolved for this session yet.",
                    color = MonitorPalette.TextMuted,
                    fontSize = 12.sp
                )
            } else {
                // File Name + File Type Pill
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text(
                        fal.fileName,
                        color = if (fal.skipped) Color(0xFFFDE68A) else MonitorPalette.TextPrimary,
                        fontSize = 16.sp,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace,
                        textDecoration = if (fal.skipped) TextDecoration.LineThrough else TextDecoration.None,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis
                    )
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Box(
                            modifier = Modifier
                                .clip(RoundedCornerShape(7.dp))
                                .background(typeAccent.copy(alpha = 0.16f))
                                .border(1.dp, typeAccent.copy(alpha = 0.55f), RoundedCornerShape(7.dp))
                                .padding(horizontal = 9.dp, vertical = 4.dp)
                        ) {
                            Text(
                                fal.typeLabel.ifBlank { fal.fileType.ifBlank { "File" } },
                                color = typeAccent,
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold,
                                fontFamily = FontFamily.Monospace
                            )
                        }
                        if (fal.declaredBytes > 0) {
                            Text(
                                formatBytesCompact(fal.declaredBytes),
                                color = MonitorPalette.TextMuted,
                                fontSize = 11.sp,
                                fontFamily = FontFamily.Monospace
                            )
                        }
                        if (fal.declaredChars > 0) {
                            Text(
                                "${fmtNum(fal.declaredChars)} ch",
                                color = MonitorPalette.TextMuted,
                                fontSize = 10.5.sp,
                                fontFamily = FontFamily.Monospace
                            )
                        }
                    }
                    if (fal.filePath.isNotBlank() && fal.filePath != fal.fileName) {
                        Text(
                            fal.filePath,
                            color = MonitorPalette.TextSecondary,
                            fontSize = 11.sp,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                }

                // 3-Metric Telemetry Grid: Part Span | In-File Line | File Index
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    val spanVal = if (fal.startLine > 0 && fal.endLine >= fal.startLine) {
                        "Ln ${fmtNum(fal.startLine)}–${fmtNum(fal.endLine)}"
                    } else if (fal.startLine > 0) {
                        "Ln ${fmtNum(fal.startLine)}+"
                    } else {
                        "—"
                    }
                    val fileLnVal = when {
                        fal.fileLineOffset > 0 && fal.declaredLines > 0 ->
                            "Ln ${fmtNum(fal.fileLineOffset)}/${fmtNum(fal.declaredLines)}"
                        fal.fileLineOffset > 0 -> "Ln ${fmtNum(fal.fileLineOffset)}"
                        fal.declaredLines > 0 -> "${fmtNum(fal.declaredLines)} lines"
                        else -> "—"
                    }
                    val idxVal = when {
                        fal.fileIndex > 0 && fal.totalFilesInPart > 0 -> "${fal.fileIndex} of ${fal.totalFilesInPart}"
                        fal.totalFilesInPart > 0 -> "${fal.totalFilesInPart} in part"
                        else -> "—"
                    }
                    CompactStatTile("PART SPAN", spanVal, Modifier.weight(1f))
                    CompactStatTile("FILE LINE", fileLnVal, Modifier.weight(1f))
                    CompactStatTile("MAP FILE #", idxVal, Modifier.weight(1f))
                }

                // Data-driven Skip / Unskip button using `_map.md` begin/end line attributes
                if (fal.canSkip) {
                    val actionAccent = if (fal.skipped) MonitorPalette.Emerald else MonitorPalette.Amber
                    val actionTitle = if (fal.skipped) {
                        "Restore File (Unskip on Web UI & Capture)"
                    } else if (fal.allRemainingSkipped) {
                        "Skip File → Complete Part & Advance"
                    } else if (fal.nextFileName.isNotBlank() && fal.nextStartLine > 0) {
                        "Skip File → Jump to ${fal.nextFileName} (L${fmtNum(fal.nextStartLine)})"
                    } else {
                        "Skip File via _map.md Start/End Markers"
                    }
                    val actionSub = if (fal.skipped) {
                        fal.skipReason.ifBlank { "Flagged as SKIPPED — tap to include back in capture" }
                    } else {
                        "Highlights SKIPPED on Web UI & skips L${fmtNum(fal.startLine)}–L${fmtNum(fal.endLine)} cleanly"
                    }
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(10.dp))
                            .background(actionAccent.copy(alpha = 0.15f))
                            .border(1.2.dp, actionAccent.copy(alpha = 0.72f), RoundedCornerShape(10.dp))
                            .clickable(enabled = !isSkipping) {
                                onToggleSkipFile(
                                    fal.filePath.ifBlank { fal.fileName },
                                    fal.fileName,
                                    fal.fileNumber.takeIf { it > 0 } ?: fal.fileIndex,
                                    !fal.skipped,
                                    detail.projectId,
                                    detail.bundleId.ifBlank { detail.mapInfo.bundleId },
                                    detail.partNumber
                                )
                            }
                            .padding(horizontal = 12.dp, vertical = 10.dp),
                        horizontalArrangement = Arrangement.spacedBy(9.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        if (isSkipping) {
                            CircularProgressIndicator(
                                modifier = Modifier.size(18.dp),
                                strokeWidth = 2.dp,
                                color = actionAccent
                            )
                        } else {
                            Icon(
                                imageVector = if (fal.skipped) Icons.Default.Replay else Icons.Default.SkipNext,
                                contentDescription = actionTitle,
                                tint = actionAccent,
                                modifier = Modifier.size(20.dp)
                            )
                        }
                        Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                            Text(
                                actionTitle,
                                color = if (fal.skipped) Color(0xFFD1FAE5) else Color(0xFFFEF3C7),
                                fontSize = 12.sp,
                                fontWeight = FontWeight.ExtraBold,
                                fontFamily = FontFamily.Monospace,
                                maxLines = 2,
                                overflow = TextOverflow.Ellipsis
                            )
                            Text(
                                actionSub,
                                color = MonitorPalette.TextSecondary,
                                fontSize = 10.sp,
                                maxLines = 2,
                                overflow = TextOverflow.Ellipsis
                            )
                        }
                    }
                }
            }

            if (detail.mappedFilesTotal > 0) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(8.dp))
                        .background(MonitorPalette.SurfaceInset)
                        .clickable { onOpenMapFiles() }
                        .padding(horizontal = 10.dp, vertical = 8.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    val skipNote = if (detail.skippedFilesCount > 0) " (${detail.skippedFilesCount} skipped)" else ""
                    Text(
                        "Inspect all ${detail.mappedFilesTotal} mapped files in ${detail.partLabel.ifBlank { "part" }}$skipNote",
                        color = MonitorPalette.Cyan,
                        fontSize = 11.5.sp,
                        fontWeight = FontWeight.SemiBold
                    )
                    Icon(Icons.Default.ChevronRight, contentDescription = null, tint = MonitorPalette.Cyan, modifier = Modifier.size(16.dp))
                }
            }
        }
    }
}

@Composable
private fun DagGroupsStripCard(groups: List<DagGroupStatus>) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(MonitorPalette.Surface)
            .border(1.dp, MonitorPalette.Border, RoundedCornerShape(12.dp))
            .padding(horizontal = 8.dp, vertical = 8.dp),
        horizontalArrangement = Arrangement.spacedBy(5.dp)
    ) {
        for (g in groups) {
            val col = when (g.status.lowercase()) {
                "active", "running" -> MonitorPalette.Emerald
                "completed", "done" -> MonitorPalette.Sky
                "error", "failed" -> MonitorPalette.Crimson
                else -> MonitorPalette.TextMuted
            }
            val isLive = g.status.lowercase() in setOf("active", "running")
            Column(
                modifier = Modifier
                    .weight(1f)
                    .clip(RoundedCornerShape(8.dp))
                    .background(if (isLive) col.copy(alpha = 0.14f) else MonitorPalette.SurfaceInset)
                    .border(
                        1.dp,
                        if (isLive) col.copy(alpha = 0.7f) else Color.Transparent,
                        RoundedCornerShape(8.dp)
                    )
                    .padding(vertical = 6.dp, horizontal = 3.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(1.dp)
            ) {
                Text(
                    g.code,
                    color = col,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold,
                    fontFamily = FontFamily.Monospace
                )
                Text(
                    g.label,
                    color = if (isLive) MonitorPalette.TextPrimary else MonitorPalette.TextMuted,
                    fontSize = 8.5.sp,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
            }
        }
    }
}

@Composable
private fun RecentNotificationsPreviewCard(
    notifications: List<NotificationRecord>,
    totalCount: Int,
    onOpenAlerts: () -> Unit
) {
    if (notifications.isEmpty()) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(12.dp))
                .background(MonitorPalette.Surface)
                .border(1.dp, MonitorPalette.Border, RoundedCornerShape(12.dp))
                .clickable { onOpenAlerts() }
                .padding(horizontal = 12.dp, vertical = 10.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                "All clear · No alerts",
                color = MonitorPalette.TextSecondary,
                fontSize = 11.5.sp
            )
            Text(
                "Alerts →",
                color = MonitorPalette.TextMuted,
                fontSize = 11.sp,
                fontWeight = FontWeight.Medium
            )
        }
        return
    }

    Card(
        colors = CardDefaults.cardColors(containerColor = MonitorPalette.Surface),
        border = BorderStroke(1.dp, MonitorPalette.Border),
        shape = RoundedCornerShape(12.dp)
    ) {
        Column(
            modifier = Modifier.fillMaxWidth().padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(7.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth().clickable { onOpenAlerts() },
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    "Recent alerts ($totalCount)",
                    color = MonitorPalette.TextSecondary,
                    fontSize = 11.5.sp,
                    fontWeight = FontWeight.SemiBold
                )
                Text(
                    "See all →",
                    color = MonitorPalette.Cyan,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Medium
                )
            }
            for (n in notifications) {
                val col = notificationAccent(n.eventKind)
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(8.dp))
                        .background(MonitorPalette.SurfaceInset)
                        .clickable { onOpenAlerts() }
                        .padding(horizontal = 10.dp, vertical = 7.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.Top
                ) {
                    Box(
                        modifier = Modifier
                            .padding(top = 5.dp)
                            .size(6.dp)
                            .clip(CircleShape)
                            .background(col)
                    )
                    Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(1.dp)) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween
                        ) {
                            Text(
                                n.title,
                                color = MonitorPalette.TextPrimary,
                                fontSize = 11.5.sp,
                                fontWeight = FontWeight.SemiBold,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                                modifier = Modifier.weight(1f)
                            )
                            Text(
                                formatShortTime(n.timestampIso),
                                color = MonitorPalette.TextMuted,
                                fontSize = 9.5.sp,
                                fontFamily = FontFamily.Monospace
                            )
                        }
                        Text(
                            n.message,
                            color = MonitorPalette.TextSecondary,
                            fontSize = 10.5.sp,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
internal fun AlertsFeedScreen(
    selectedSession: SessionDetail,
    allNotifications: List<NotificationRecord>,
    sessionNotifications: List<NotificationRecord>,
    scopeAllSessions: Boolean,
    activeFilter: String,
    priorityFilter: AlertPriorityFilter,
    sortOrder: AlertSortOrder,
    lastClearedAlert: NotificationRecord?,
    actionBanner: String,
    onToggleScopeAllSessions: (Boolean) -> Unit,
    onSelectFilter: (String) -> Unit,
    onSelectPriorityFilter: (AlertPriorityFilter) -> Unit,
    onCycleSortOrder: () -> Unit,
    onDismissAlertBySwipe: (NotificationRecord) -> Unit,
    onEscalateAlertBySwipe: (NotificationRecord) -> Unit,
    onUndoLastCleared: () -> Unit,
    onDismissBanner: () -> Unit,
    onOpenAlertMapTarget: (AlertMapTarget, String?) -> Unit,
    onOpenAlertPartTarget: (AlertPartTarget, String?) -> Unit,
    isRetryingContinueDag: Boolean = false,
    retryContinueStillLocked: Boolean = false,
    onRetryContinueDag: (String?, String?, Boolean, Boolean) -> Unit = { _, _, _, _ -> },
    onJumpToSession: (String) -> Unit,
    onClearVisibleAlerts: (List<NotificationRecord>) -> Unit
) {
    val scopedBase = if (scopeAllSessions) allNotifications else sessionNotifications

    val filteredAndSorted = remember(scopedBase, activeFilter, priorityFilter, sortOrder) {
        val byKind = when (activeFilter) {
            "stall" -> scopedBase.filter { it.eventKind in setOf("stall", "pipeline_halted") }
            "resolved" -> scopedBase.filter { it.eventKind in setOf("recovered", "issue_resolved", "resumed", "auto_recovering") }
            "milestone" -> scopedBase.filter { it.eventKind in setOf("milestone", "bundle_complete", "status_test") }
            else -> scopedBase
        }
        val byPriority = byKind.filter { priorityFilter.matches(it.priority) }
        when (sortOrder) {
            AlertSortOrder.PRIORITY_DESC -> byPriority.sortedWith(
                compareByDescending<NotificationRecord> { it.priority.rank }.thenByDescending { it.timestampMs }
            )
            AlertSortOrder.PRIORITY_ASC -> byPriority.sortedWith(
                compareBy<NotificationRecord> { it.priority.rank }.thenByDescending { it.timestampMs }
            )
            AlertSortOrder.NEWEST -> byPriority.sortedByDescending { it.timestampMs }
            AlertSortOrder.OLDEST -> byPriority.sortedBy { it.timestampMs }
        }
    }

    val highPlusCount = remember(scopedBase) {
        scopedBase.count { it.priority.rank >= AlertPriority.HIGH.rank }
    }

    Column(modifier = Modifier.fillMaxSize()) {
        // 1. Contextual Session Scope + Priority Sort + Clear Visible bar
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 14.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(5.dp),
                modifier = Modifier.weight(1f)
            ) {
                AlertTogglePill(
                    label = "${selectedSession.sessionName.ifBlank { "Session" }} (${sessionNotifications.size})",
                    selected = !scopeAllSessions,
                    accent = MonitorPalette.Cyan,
                    onClick = { onToggleScopeAllSessions(false) }
                )
                AlertTogglePill(
                    label = "All (${allNotifications.size})",
                    selected = scopeAllSessions,
                    accent = MonitorPalette.Violet,
                    onClick = { onToggleScopeAllSessions(true) }
                )
            }

            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                Row(
                    modifier = Modifier
                        .clip(RoundedCornerShape(8.dp))
                        .background(MonitorPalette.Surface)
                        .border(1.dp, MonitorPalette.Amber.copy(alpha = 0.55f), RoundedCornerShape(8.dp))
                        .clickable { onCycleSortOrder() }
                        .padding(horizontal = 8.dp, vertical = 5.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    Icon(
                        Icons.Default.SwapVert,
                        contentDescription = "Sort Alerts",
                        tint = MonitorPalette.Amber,
                        modifier = Modifier.size(13.dp)
                    )
                    Text(
                        sortOrder.label,
                        color = MonitorPalette.Amber,
                        fontSize = 10.sp,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace
                    )
                }

                if (filteredAndSorted.isNotEmpty()) {
                    IconButton(
                        onClick = { onClearVisibleAlerts(filteredAndSorted) },
                        modifier = Modifier.size(30.dp)
                    ) {
                        Icon(
                            Icons.Default.DeleteSweep,
                            contentDescription = "Clear Visible Alerts",
                            tint = MonitorPalette.TextMuted,
                            modifier = Modifier.size(18.dp)
                        )
                    }
                }
            }
        }

        // 2. Priority Filter Chips Row
        LazyRow(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 14.dp),
            horizontalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            items(AlertPriorityFilter.entries) { pf ->
                val sel = priorityFilter == pf
                val priAccent = when (pf) {
                    AlertPriorityFilter.CRITICAL -> MonitorPalette.Crimson
                    AlertPriorityFilter.HIGH, AlertPriorityFilter.HIGH_PLUS -> MonitorPalette.Amber
                    AlertPriorityFilter.NORMAL -> MonitorPalette.Sky
                    AlertPriorityFilter.LOW -> MonitorPalette.TextSecondary
                    AlertPriorityFilter.ALL -> MonitorPalette.Cyan
                }
                val lbl = if (pf == AlertPriorityFilter.HIGH_PLUS && highPlusCount > 0) {
                    "${pf.label} ($highPlusCount)"
                } else {
                    pf.label
                }
                AlertTogglePill(
                    label = lbl,
                    selected = sel,
                    accent = priAccent,
                    onClick = { onSelectPriorityFilter(pf) }
                )
            }
        }

        // 3. Category Filter Chips Row
        LazyRow(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 14.dp, vertical = 6.dp),
            horizontalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            val filters = listOf(
                "all" to "All (${scopedBase.size})",
                "stall" to "Stalls",
                "resolved" to "Resolved",
                "milestone" to "Milestones"
            )
            items(filters) { (key, label) ->
                AlertTogglePill(
                    label = label,
                    selected = activeFilter == key,
                    accent = MonitorPalette.Cyan,
                    onClick = { onSelectFilter(key) }
                )
            }
        }

        // Swipe gesture cue or inline action/undo banner
        if (actionBanner.isNotBlank()) {
            val isEscalate = actionBanner.contains("Escalated", ignoreCase = true)
            val bAccent = if (isEscalate) MonitorPalette.Amber else MonitorPalette.Emerald
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 14.dp)
                    .padding(bottom = 6.dp)
                    .clip(RoundedCornerShape(9.dp))
                    .background(bAccent.copy(alpha = 0.14f))
                    .border(1.dp, bAccent.copy(alpha = 0.55f), RoundedCornerShape(9.dp))
                    .padding(horizontal = 10.dp, vertical = 6.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    actionBanner,
                    color = MonitorPalette.TextPrimary,
                    fontSize = 10.5.sp,
                    fontWeight = FontWeight.SemiBold,
                    fontFamily = FontFamily.Monospace,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f)
                )
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    if (lastClearedAlert != null) {
                        Row(
                            modifier = Modifier
                                .clip(RoundedCornerShape(6.dp))
                                .background(MonitorPalette.Cyan.copy(alpha = 0.2f))
                                .clickable { onUndoLastCleared() }
                                .padding(horizontal = 7.dp, vertical = 3.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(3.dp)
                        ) {
                            Icon(Icons.AutoMirrored.Filled.Undo, contentDescription = "Undo clear", tint = MonitorPalette.Cyan, modifier = Modifier.size(12.dp))
                            Text("UNDO", color = MonitorPalette.Cyan, fontSize = 9.5.sp, fontWeight = FontWeight.ExtraBold, fontFamily = FontFamily.Monospace)
                        }
                    }
                    Text(
                        "✕",
                        color = MonitorPalette.TextMuted,
                        fontSize = 11.sp,
                        modifier = Modifier.clickable { onDismissBanner() }.padding(horizontal = 4.dp)
                    )
                }
            }
        }

        if (filteredAndSorted.isEmpty()) {
            Box(
                modifier = Modifier.fillMaxSize().padding(28.dp),
                contentAlignment = Alignment.Center
            ) {
                Column(
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Icon(
                        Icons.Default.Notifications,
                        contentDescription = null,
                        tint = MonitorPalette.TextMuted,
                        modifier = Modifier.size(34.dp)
                    )
                    Text(
                        if (!scopeAllSessions && allNotifications.isNotEmpty()) {
                            "No alerts matching filter for ${selectedSession.sessionName}"
                        } else {
                            "No alerts in this filter"
                        },
                        color = MonitorPalette.TextPrimary,
                        fontSize = 13.5.sp,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        "Swipe left on any alert to clear it, or swipe right to escalate it to High priority.",
                        color = MonitorPalette.TextMuted,
                        fontSize = 11.5.sp
                    )
                    if (!scopeAllSessions && allNotifications.isNotEmpty()) {
                        OutlinedButton(
                            onClick = { onToggleScopeAllSessions(true) },
                            border = BorderStroke(1.dp, MonitorPalette.Violet)
                        ) {
                            Text("Show All Sessions (${allNotifications.size})", color = MonitorPalette.Violet, fontSize = 11.sp)
                        }
                    }
                }
            }
        } else {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(start = 14.dp, end = 14.dp, bottom = 16.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                items(filteredAndSorted, key = { it.id }) { item ->
                    val currentItem by rememberUpdatedState(item)
                    val dismissState = rememberSwipeToDismissBoxState(
                        confirmValueChange = { targetValue ->
                            when (targetValue) {
                                SwipeToDismissBoxValue.EndToStart -> {
                                    // Swipe LEFT -> clear / dismiss alert persistently
                                    onDismissAlertBySwipe(currentItem)
                                    true
                                }
                                SwipeToDismissBoxValue.StartToEnd -> {
                                    // Swipe RIGHT -> escalate alert to HIGH (or CRITICAL) and spring card back!
                                    onEscalateAlertBySwipe(currentItem)
                                    false
                                }
                                SwipeToDismissBoxValue.Settled -> false
                            }
                        }
                    )

                    SwipeToDismissBox(
                        state = dismissState,
                        modifier = Modifier.animateItem(),
                        enableDismissFromStartToEnd = true,
                        enableDismissFromEndToStart = true,
                        backgroundContent = {
                            val dir = dismissState.dismissDirection
                            val isSwipeRightEscalate = dir == SwipeToDismissBoxValue.StartToEnd
                            val isSwipeLeftClear = dir == SwipeToDismissBoxValue.EndToStart
                            val nextPri = item.priority.escalated()
                            val bgCol = when {
                                isSwipeLeftClear -> MonitorPalette.Crimson.copy(alpha = 0.28f)
                                isSwipeRightEscalate -> if (nextPri == AlertPriority.CRITICAL) {
                                    MonitorPalette.Crimson.copy(alpha = 0.28f)
                                } else {
                                    MonitorPalette.Amber.copy(alpha = 0.28f)
                                }
                                else -> MonitorPalette.SurfaceInset
                            }
                            val borderCol = when {
                                isSwipeLeftClear -> MonitorPalette.Crimson
                                isSwipeRightEscalate -> if (nextPri == AlertPriority.CRITICAL) MonitorPalette.Crimson else MonitorPalette.Amber
                                else -> Color.Transparent
                            }
                            Box(
                                modifier = Modifier
                                    .fillMaxSize()
                                    .clip(RoundedCornerShape(14.dp))
                                    .background(bgCol)
                                    .border(1.5.dp, borderCol, RoundedCornerShape(14.dp))
                                    .padding(horizontal = 18.dp),
                                contentAlignment = if (isSwipeRightEscalate) Alignment.CenterStart else Alignment.CenterEnd
                            ) {
                                if (isSwipeRightEscalate) {
                                    Row(
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                                    ) {
                                        Icon(
                                            Icons.Default.PriorityHigh,
                                            contentDescription = "Escalate Priority",
                                            tint = if (nextPri == AlertPriority.CRITICAL) MonitorPalette.Crimson else MonitorPalette.Amber,
                                            modifier = Modifier.size(22.dp)
                                        )
                                        Column {
                                            Text(
                                                "ESCALATE → ${nextPri.label}",
                                                color = if (nextPri == AlertPriority.CRITICAL) Color(0xFFFECACA) else Color(0xFFFDE68A),
                                                fontSize = 12.sp,
                                                fontWeight = FontWeight.ExtraBold,
                                                fontFamily = FontFamily.Monospace
                                            )
                                            Text(
                                                "Release to mark ${nextPri.label} priority",
                                                color = MonitorPalette.TextSecondary,
                                                fontSize = 9.5.sp,
                                                fontFamily = FontFamily.Monospace
                                            )
                                        }
                                    }
                                } else if (isSwipeLeftClear) {
                                    Row(
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                                    ) {
                                        Column(horizontalAlignment = Alignment.End) {
                                            Text(
                                                "CLEAR ALERT",
                                                color = Color(0xFFFECACA),
                                                fontSize = 12.sp,
                                                fontWeight = FontWeight.ExtraBold,
                                                fontFamily = FontFamily.Monospace
                                            )
                                            Text(
                                                "Release to dismiss",
                                                color = MonitorPalette.TextSecondary,
                                                fontSize = 9.5.sp,
                                                fontFamily = FontFamily.Monospace
                                            )
                                        }
                                        Icon(
                                            Icons.Default.Delete,
                                            contentDescription = "Clear Alert",
                                            tint = MonitorPalette.Crimson,
                                            modifier = Modifier.size(22.dp)
                                        )
                                    }
                                }
                            }
                        }
                    ) {
                        NotificationDetailCard(
                            item = item,
                            showSessionSwitch = scopeAllSessions,
                            isRetryingContinueDag = isRetryingContinueDag,
                            retryContinueStillLocked = retryContinueStillLocked,
                            onRetryContinueDag = onRetryContinueDag,
                            onOpenMapTarget = { tgt -> onOpenAlertMapTarget(tgt, item.sessionId) },
                            onOpenPartTarget = { tgt -> onOpenAlertPartTarget(tgt, item.sessionId) },
                            onJumpToSession = onJumpToSession
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun AlertTogglePill(
    label: String,
    selected: Boolean,
    accent: Color,
    onClick: () -> Unit
) {
    Box(
        modifier = Modifier
            .clip(RoundedCornerShape(8.dp))
            .background(if (selected) accent.copy(alpha = 0.20f) else MonitorPalette.Surface)
            .border(
                if (selected) 1.3.dp else 1.dp,
                if (selected) accent else MonitorPalette.Border,
                RoundedCornerShape(8.dp)
            )
            .clickable { onClick() }
            .padding(horizontal = 9.dp, vertical = 5.dp)
    ) {
        Text(
            label,
            color = if (selected) accent else MonitorPalette.TextSecondary,
            fontSize = 10.sp,
            fontWeight = if (selected) FontWeight.ExtraBold else FontWeight.SemiBold,
            fontFamily = FontFamily.Monospace,
            maxLines = 1,
            softWrap = false
        )
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun NotificationDetailCard(
    item: NotificationRecord,
    showSessionSwitch: Boolean = true,
    isRetryingContinueDag: Boolean = false,
    retryContinueStillLocked: Boolean = false,
    onRetryContinueDag: (String?, String?, Boolean, Boolean) -> Unit = { _, _, _, _ -> },
    onOpenMapTarget: (AlertMapTarget) -> Unit,
    onOpenPartTarget: (AlertPartTarget) -> Unit,
    onJumpToSession: (String) -> Unit
) {
    val itemIsPin = remember(item) { isPinRelatedNotification(item) }
    val showRetryAction = item.eventKind in setOf("stall", "pipeline_halted") || itemIsPin
    val accent = notificationAccent(item.eventKind)
    val priAccent = alertPriorityColor(item.priority)
    val kindLabel = when (item.eventKind) {
        "pipeline_halted" -> "⛔ SEVERE · PIPELINE HALTED"
        "stall" -> "STALL ALERT"
        "recovered" -> "STALL RESOLVED"
        "issue_resolved" -> "ISSUE RESOLVED"
        "auto_recovering" -> "AUTO-RECOVERING"
        "resumed" -> "RESUMED"
        "bundle_complete" -> "BUNDLE COMPLETE"
        "milestone" -> "MILESTONE"
        else -> item.eventKind.uppercase()
    }
    val priorityBadgeText = when (item.priority) {
        AlertPriority.CRITICAL -> if (item.isEscalated) "⬆ CRITICAL" else "⛔ CRITICAL"
        AlertPriority.HIGH -> "⬆ HIGH"
        AlertPriority.NORMAL -> "● NORMAL"
        AlertPriority.LOW -> "○ LOW"
    }

    val cardBg = when {
        item.priority == AlertPriority.CRITICAL || item.eventKind == "pipeline_halted" ->
            MonitorPalette.CrimsonSurface.copy(alpha = 0.92f)
        item.priority == AlertPriority.HIGH ->
            Color(0xFF241B0D)
        item.eventKind == "stall" ->
            MonitorPalette.CrimsonSurface.copy(alpha = 0.72f)
        else -> MonitorPalette.Surface
    }
    val cardBorderCol = when {
        item.priority == AlertPriority.CRITICAL -> MonitorPalette.Crimson
        item.priority == AlertPriority.HIGH -> MonitorPalette.Amber
        else -> accent.copy(alpha = 0.48f)
    }
    val cardBorderWidth = if (item.priority.rank >= AlertPriority.HIGH.rank) 1.5.dp else 1.dp

    Card(
        colors = CardDefaults.cardColors(containerColor = cardBg),
        border = BorderStroke(cardBorderWidth, cardBorderCol),
        shape = RoundedCornerShape(14.dp)
    ) {
        Column(
            modifier = Modifier.fillMaxWidth().padding(13.dp),
            verticalArrangement = Arrangement.spacedBy(7.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.Top
            ) {
                FlowRow(
                    modifier = Modifier.weight(1f).padding(end = 6.dp),
                    horizontalArrangement = Arrangement.spacedBy(5.dp),
                    verticalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    MetaTag(priorityBadgeText, priAccent)
                    MetaTag(kindLabel, accent)
                    if (item.delaySeconds > 0) {
                        MetaTag("${formatShortDuration(item.delaySeconds)} delay", MonitorPalette.Crimson)
                    } else if (item.downtimeSeconds > 0) {
                        MetaTag("downtime ${formatShortDuration(item.downtimeSeconds)}", MonitorPalette.Emerald)
                    }
                }
                Text(
                    formatShortTime(item.timestampIso),
                    color = MonitorPalette.TextMuted,
                    fontSize = 10.sp,
                    fontFamily = FontFamily.Monospace
                )
            }

            Text(
                item.title.ifBlank { kindLabel },
                color = MonitorPalette.TextPrimary,
                fontSize = 14.sp,
                fontWeight = FontWeight.Bold
            )

            if (item.message.isNotBlank()) {
                Text(
                    item.message,
                    color = MonitorPalette.TextSecondary,
                    fontSize = 12.sp,
                    lineHeight = 17.sp
                )
            }

            if (item.rootCause.isNotBlank()) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(8.dp))
                        .background(MonitorPalette.SurfaceInset)
                        .border(1.dp, MonitorPalette.Border, RoundedCornerShape(8.dp))
                        .padding(horizontal = 10.dp, vertical = 7.dp)
                ) {
                    Text(
                        "Cause: ${item.rootCause}",
                        color = Color(0xFFFCA5A5),
                        fontSize = 11.sp,
                        fontFamily = FontFamily.Monospace
                    )
                }
            }

            if (item.actionRequired.isNotBlank()) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(8.dp))
                        .background(MonitorPalette.Amber.copy(alpha = 0.14f))
                        .border(1.dp, MonitorPalette.Amber.copy(alpha = 0.5f), RoundedCornerShape(8.dp))
                        .padding(horizontal = 10.dp, vertical = 7.dp)
                ) {
                    Text(
                        "Action: ${item.actionRequired}",
                        color = Color(0xFFFDE68A),
                        fontSize = 11.sp,
                        fontWeight = FontWeight.SemiBold,
                        fontFamily = FontFamily.Monospace
                    )
                }
            }

            if (item.resolutionSummary.isNotBlank() && item.resolutionSummary != item.message) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(8.dp))
                        .background(MonitorPalette.EmeraldSoft.copy(alpha = 0.4f))
                        .border(1.dp, MonitorPalette.Emerald.copy(alpha = 0.4f), RoundedCornerShape(8.dp))
                        .padding(horizontal = 10.dp, vertical = 7.dp)
                ) {
                    Text(
                        "Resolution: ${item.resolutionSummary}",
                        color = Color(0xFFD1FAE5),
                        fontSize = 11.sp,
                        fontFamily = FontFamily.Monospace
                    )
                }
            }

            val metaLine = listOfNotNull(
                item.projectName.takeIf { it.isNotBlank() },
                item.partLabel.takeIf { it.isNotBlank() },
                item.fileName.takeIf { it.isNotBlank() }?.let {
                    if (item.fileType.isNotBlank()) "$it (${item.fileType})" else it
                },
                item.lineLabel.takeIf { it.isNotBlank() },
                item.dagNode.takeIf { it.isNotBlank() }
            ).joinToString(" · ")

            if (metaLine.isNotBlank()) {
                Text(
                    metaLine,
                    color = MonitorPalette.TextMuted,
                    fontSize = 10.5.sp,
                    fontFamily = FontFamily.Monospace,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis
                )
            }
            AlertCaptureJumpChips(
                mapTarget = item.resolvedMapTarget,
                partTarget = item.resolvedPartTarget,
                onOpenMapTarget = onOpenMapTarget,
                onOpenPartTarget = onOpenPartTarget
            )
            if (showRetryAction) {
                RetryContinueDagActionRow(
                    isPinHalt = itemIsPin,
                    isRetrying = isRetryingContinueDag,
                    stillLocked = retryContinueStillLocked,
                    onContinueDag = {
                        onRetryContinueDag(item.sessionId, item.projectId, itemIsPin, true)
                    },
                    onForceContinueDag = {
                        onRetryContinueDag(item.sessionId, item.projectId, true, false)
                    },
                    showAutoContinueHint = itemIsPin
                )
            }
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    item.sessionName,
                    color = MonitorPalette.TextSecondary,
                    fontSize = 10.sp,
                    fontFamily = FontFamily.Monospace
                )
                if (showSessionSwitch) {
                    Text(
                        "Switch to Session →",
                        color = MonitorPalette.Cyan,
                        fontSize = 10.5.sp,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace,
                        modifier = Modifier.clickable { onJumpToSession(item.sessionId) }
                    )
                } else {
                    Text(
                        if (item.isEscalated) "Escalated · ← Clear" else "← Clear · Escalate →",
                        color = MonitorPalette.TextMuted,
                        fontSize = 9.5.sp,
                        fontFamily = FontFamily.Monospace
                    )
                }
            }
        }
    }
}

private fun alertPriorityColor(priority: AlertPriority): Color = when (priority) {
    AlertPriority.CRITICAL -> MonitorPalette.Crimson
    AlertPriority.HIGH -> MonitorPalette.Amber
    AlertPriority.NORMAL -> MonitorPalette.Sky
    AlertPriority.LOW -> MonitorPalette.TextSecondary
}

private fun pctAccentColor(pct: Double): Color = when {
    pct >= 99.5 -> MonitorPalette.Emerald
    pct > 0.0 -> MonitorPalette.Cyan
    else -> MonitorPalette.TextMuted
}

private fun fmtPctLabel(pct: Double): String = "${pct.coerceIn(0.0, 100.0).roundToInt()}%"

@Composable
private fun ThreePhaseProgressGrid(
    phases: HierarchyPhases,
    compact: Boolean = false
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(if (compact) 5.dp else 7.dp)
    ) {
        PhaseProgressBarCell(
            label = if (compact) "Cap" else "Capture",
            metric = phases.imageCapture,
            accent = MonitorPalette.Emerald,
            subLabel = when {
                compact -> ""
                phases.imageCapture.framesCount > 0 && phases.imageCapture.total > 0 ->
                    "${fmtNum(phases.imageCapture.framesCount)}fr · ${fmtNum(phases.imageCapture.completed)}/${fmtNum(phases.imageCapture.total)}L"
                phases.imageCapture.total > 0 ->
                    "${fmtNum(phases.imageCapture.completed)}/${fmtNum(phases.imageCapture.total)}"
                else -> ""
            },
            compact = compact,
            modifier = Modifier.weight(1f)
        )
        PhaseProgressBarCell(
            label = "OCR",
            metric = phases.ocrInspect,
            accent = MonitorPalette.Sky,
            subLabel = if (!compact && phases.ocrInspect.total > 0) {
                "${fmtNum(phases.ocrInspect.completed)}/${fmtNum(phases.ocrInspect.total)}"
            } else "",
            compact = compact,
            modifier = Modifier.weight(1f)
        )
        PhaseProgressBarCell(
            label = if (compact) "SBX" else "Sandbox",
            metric = phases.sandboxIde,
            accent = MonitorPalette.Violet,
            subLabel = if (!compact && phases.sandboxIde.total > 0) {
                if (phases.sandboxIde.recreated > 0) {
                    "${fmtNum(phases.sandboxIde.completed)}/${fmtNum(phases.sandboxIde.total)} ok"
                } else {
                    "${fmtNum(phases.sandboxIde.completed)}/${fmtNum(phases.sandboxIde.total)}"
                }
            } else "",
            compact = compact,
            modifier = Modifier.weight(1f)
        )
    }
}

@Composable
private fun PhaseProgressBarCell(
    label: String,
    metric: PhaseProgressMetric,
    accent: Color,
    subLabel: String,
    compact: Boolean,
    modifier: Modifier = Modifier
) {
    val pctFrac = (metric.pct / 100.0).toFloat().coerceIn(0f, 1f)
    val animFrac by animateFloatAsState(targetValue = pctFrac, label = "phaseFrac_$label")
    Column(
        modifier = modifier
            .clip(RoundedCornerShape(if (compact) 6.dp else 8.dp))
            .background(MonitorPalette.SurfaceInset)
            .border(1.dp, accent.copy(alpha = if (metric.pct > 0.0) 0.35f else 0.16f), RoundedCornerShape(if (compact) 6.dp else 8.dp))
            .padding(horizontal = if (compact) 6.dp else 8.dp, vertical = if (compact) 4.dp else 6.dp),
        verticalArrangement = Arrangement.spacedBy(if (compact) 3.dp else 4.dp)
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                label,
                color = accent,
                fontSize = if (compact) 8.5.sp else 9.5.sp,
                fontWeight = FontWeight.Bold,
                fontFamily = FontFamily.Monospace,
                maxLines = 1
            )
            Text(
                fmtPctLabel(metric.pct),
                color = MonitorPalette.TextPrimary,
                fontSize = if (compact) 9.sp else 10.sp,
                fontWeight = FontWeight.ExtraBold,
                fontFamily = FontFamily.Monospace,
                maxLines = 1
            )
        }
        LinearProgressIndicator(
            progress = { animFrac },
            modifier = Modifier
                .fillMaxWidth()
                .height(if (compact) 3.dp else 4.dp)
                .clip(RoundedCornerShape(2.dp)),
            color = accent,
            trackColor = MonitorPalette.Border
        )
        if (subLabel.isNotBlank()) {
            Text(
                subLabel,
                color = MonitorPalette.TextMuted,
                fontSize = 8.5.sp,
                fontFamily = FontFamily.Monospace,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
        }
    }
}

/**
 * Compact Cascading Session -> Unique Projects -> Unique Parts Overview shown directly
 * on the Live tab so switching sessions immediately reflects that session's unique projects,
 * parts, dynamic description, and 3-phase progress without leaving the Live dashboard.
 */
@Composable
private fun LiveSessionCascadeSummaryCard(
    state: MonitorViewModel.MonitorUiState,
    onSelectProject: (String) -> Unit,
    onSelectPart: (String) -> Unit,
    onOpenExplorer: () -> Unit
) {
    val tree = state.projectsTree
    val ss = tree.sessionSummary
    val bundles = tree.bundles
    val selectedBundle = bundles.firstOrNull { it.bundleId == state.selectedBundleId } ?: bundles.firstOrNull()
    val selectedPart = selectedBundle?.parts?.firstOrNull { it.stableKey == state.selectedPartKey }
        ?: selectedBundle?.parts?.firstOrNull()

    val effectivePhases = if (ss.sessionId == state.selectedSessionId && bundles.isNotEmpty()) {
        ss.phases
    } else {
        HierarchyPhases(
            imageCapture = PhaseProgressMetric(pct = state.selectedSession.capturePct),
            ocrInspect = PhaseProgressMetric(pct = state.selectedSession.ocrPct),
            sandboxIde = PhaseProgressMetric(pct = state.selectedSession.sandboxPct)
        )
    }
    val effectiveOverall = if (ss.sessionId == state.selectedSessionId && bundles.isNotEmpty()) {
        ss.overallPct
    } else {
        state.selectedSession.overallCompletionPct
    }

    Card(
        colors = CardDefaults.cardColors(containerColor = MonitorPalette.Surface),
        border = BorderStroke(1.dp, MonitorPalette.Border),
        shape = RoundedCornerShape(14.dp)
    ) {
        Column(
            modifier = Modifier.fillMaxWidth().padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    Icon(Icons.Default.Layers, contentDescription = null, tint = MonitorPalette.Violet, modifier = Modifier.size(15.dp))
                    Text(
                        "SESSION PROGRESS CASCADE",
                        color = MonitorPalette.TextSecondary,
                        fontSize = 10.sp,
                        fontWeight = FontWeight.ExtraBold,
                        fontFamily = FontFamily.Monospace,
                        letterSpacing = 0.5.sp
                    )
                    MetaTag(fmtPctLabel(effectiveOverall), pctAccentColor(effectiveOverall))
                }
                Row(
                    modifier = Modifier
                        .clip(RoundedCornerShape(7.dp))
                        .background(MonitorPalette.Cyan.copy(alpha = 0.12f))
                        .border(1.dp, MonitorPalette.Cyan.copy(alpha = 0.42f), RoundedCornerShape(7.dp))
                        .clickable { onOpenExplorer() }
                        .padding(horizontal = 8.dp, vertical = 4.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(2.dp)
                ) {
                    Text(
                        "Drill Down",
                        color = MonitorPalette.Cyan,
                        fontSize = 9.5.sp,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace
                    )
                    Icon(Icons.Default.ChevronRight, contentDescription = null, tint = MonitorPalette.Cyan, modifier = Modifier.size(12.dp))
                }
            }

            ThreePhaseProgressGrid(phases = effectivePhases, compact = false)

            // Unique Projects selector row scoped strictly to selected session
            if (bundles.isNotEmpty()) {
                Column(verticalArrangement = Arrangement.spacedBy(5.dp)) {
                    Text(
                        "PROJECTS IN SESSION (${bundles.size})",
                        color = MonitorPalette.TextMuted,
                        fontSize = 9.sp,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace
                    )
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        items(bundles, key = { it.bundleId }) { b ->
                            val isSel = selectedBundle?.bundleId == b.bundleId
                            Row(
                                modifier = Modifier
                                    .clip(RoundedCornerShape(8.dp))
                                    .background(if (isSel) MonitorPalette.Cyan.copy(alpha = 0.16f) else MonitorPalette.SurfaceInset)
                                    .border(
                                        if (isSel) 1.2.dp else 1.dp,
                                        if (isSel) MonitorPalette.Cyan else MonitorPalette.Border,
                                        RoundedCornerShape(8.dp)
                                    )
                                    .clickable { onSelectProject(b.bundleId) }
                                    .padding(horizontal = 8.dp, vertical = 5.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(5.dp)
                            ) {
                                if (b.isActiveInSession) {
                                    Box(modifier = Modifier.size(6.dp).clip(CircleShape).background(MonitorPalette.Emerald))
                                }
                                Text(
                                    b.bundleName,
                                    color = if (isSel) MonitorPalette.TextPrimary else MonitorPalette.TextSecondary,
                                    fontSize = 10.5.sp,
                                    fontWeight = if (isSel) FontWeight.Bold else FontWeight.Medium,
                                    fontFamily = FontFamily.Monospace,
                                    maxLines = 1
                                )
                                Text(
                                    fmtPctLabel(b.overallPct),
                                    color = pctAccentColor(b.overallPct),
                                    fontSize = 9.5.sp,
                                    fontWeight = FontWeight.ExtraBold,
                                    fontFamily = FontFamily.Monospace
                                )
                            }
                        }
                    }
                }

                // Cascaded Unique Parts of selected Project
                if (selectedBundle != null && selectedBundle.parts.isNotEmpty()) {
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        items(selectedBundle.parts, key = { it.stableKey }) { pt ->
                            val isSelPt = selectedPart?.stableKey == pt.stableKey
                            Row(
                                modifier = Modifier
                                    .clip(RoundedCornerShape(7.dp))
                                    .background(if (isSelPt) MonitorPalette.Violet.copy(alpha = 0.18f) else MonitorPalette.SurfaceInset)
                                    .border(
                                        1.dp,
                                        if (isSelPt) MonitorPalette.Violet else MonitorPalette.Border,
                                        RoundedCornerShape(7.dp)
                                    )
                                    .clickable { onSelectPart(pt.stableKey) }
                                    .padding(horizontal = 7.dp, vertical = 4.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(4.dp)
                            ) {
                                Text(
                                    "Pt ${pt.partNumber}/${pt.totalParts}",
                                    color = if (isSelPt) Color(0xFFEDE9FE) else MonitorPalette.TextSecondary,
                                    fontSize = 9.5.sp,
                                    fontWeight = FontWeight.Bold,
                                    fontFamily = FontFamily.Monospace
                                )
                                Text(
                                    "${pt.filesCount}f · ${fmtPctLabel(pt.overallPct)}",
                                    color = pctAccentColor(pt.overallPct),
                                    fontSize = 9.sp,
                                    fontFamily = FontFamily.Monospace
                                )
                            }
                        }
                    }
                }

                if (selectedPart != null) {
                    val partMeta = buildString {
                        append(selectedPart.partFileName.ifBlank { "Part ${selectedPart.partNumber}" })
                        append(" · ${selectedPart.matchedFilesCount}/${selectedPart.filesCount} matched")
                        if (selectedPart.skippedFilesCount > 0) append(" · ${selectedPart.skippedFilesCount} skip")
                        if (selectedPart.declaredBytes > 0) append(" · ${formatBytesCompact(selectedPart.declaredBytes)}")
                    }
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(8.dp))
                            .background(MonitorPalette.SurfaceInset)
                            .clickable { onOpenExplorer() }
                            .padding(horizontal = 9.dp, vertical = 6.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            partMeta,
                            color = MonitorPalette.TextSecondary,
                            fontSize = 10.sp,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f).padding(end = 6.dp)
                        )
                        Text(
                            "Files →",
                            color = MonitorPalette.Cyan,
                            fontSize = 9.5.sp,
                            fontWeight = FontWeight.Bold,
                            fontFamily = FontFamily.Monospace
                        )
                    }
                }
            } else if (!state.isLoadingProjectsTree) {
                Text(
                    "No projects in ${state.selectedSession.sessionName.ifBlank { "this session" }} yet.",
                    color = MonitorPalette.TextMuted,
                    fontSize = 11.sp,
                    fontFamily = FontFamily.Monospace
                )
            }
        }
    }
}

/**
 * Full 4-Level Cascading Hierarchy Explorer (`Map` tab):
 *   Selected Session -> Unique Projects in Session -> Unique Parts in Project -> Unique Files in Part
 * Displays fine-grained attributes, 3-phase progress bars (`Capture / OCR / Sandbox`),
 * dynamic session description, `_map.md` inspection, 1-tap Capture Jump, and 1-tap File Skip/Unskip.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun ProjectsBrowserScreen(
    state: MonitorViewModel.MonitorUiState,
    onRefreshTree: () -> Unit,
    onSelectProject: (String) -> Unit,
    onSelectPart: (String) -> Unit,
    onToggleFileExpanded: (String) -> Unit,
    onSelectFileStatusFilter: (String) -> Unit,
    onBrowseMapCaptures: (String, String, String) -> Unit,
    onBrowseMapAtLine: (String, String, String, Int?, Int?) -> Unit,
    onBrowsePartCaptures: (String, String, String, Int?) -> Unit,
    onToggleSkipFile: (String, String, Int, Boolean, String, String, Int) -> Unit,
    onDismissSkipBanner: () -> Unit
) {
    val tree = state.projectsTree
    val detail = state.selectedSession
    val ss = tree.sessionSummary
    var fileQuery by remember(state.selectedSessionId, state.selectedBundleId, state.selectedPartKey) { mutableStateOf("") }

    // Cascading selection resolution: Session -> Project -> Part -> Files
    val sessionBundles = tree.bundles
    val selectedBundle = remember(sessionBundles, state.selectedBundleId, tree.activeBundleId) {
        sessionBundles.firstOrNull { it.bundleId == state.selectedBundleId }
            ?: sessionBundles.firstOrNull { tree.activeBundleId.isNotBlank() && it.bundleId == tree.activeBundleId }
            ?: sessionBundles.firstOrNull { it.isActiveInSession }
            ?: sessionBundles.firstOrNull()
    }
    val projectParts = selectedBundle?.parts.orEmpty()
    val selectedPart = remember(projectParts, state.selectedPartKey, tree.activeProjectId) {
        projectParts.firstOrNull { it.stableKey == state.selectedPartKey }
            ?: projectParts.firstOrNull { tree.activeProjectId.isNotBlank() && it.projectId == tree.activeProjectId }
            ?: projectParts.firstOrNull { it.isActiveInSession }
            ?: projectParts.firstOrNull()
    }

    val rawPartFiles = selectedPart?.files.orEmpty()
    val normQ = fileQuery.trim().lowercase()
    val filteredFiles = remember(rawPartFiles, normQ, state.fileStatusFilter) {
        rawPartFiles.filter { f ->
            val stOk = when (state.fileStatusFilter) {
                "matched" -> !f.skipped && f.verificationStatus in setOf("matched", "verified")
                "mismatch" -> !f.skipped && (f.verificationStatus == "mismatch" || f.mismatchReasons.isNotEmpty())
                "pending" -> !f.skipped && f.verificationStatus !in setOf("matched", "verified", "mismatch") && f.mismatchReasons.isEmpty()
                "skipped" -> f.skipped
                else -> true
            }
            if (!stOk) return@filter false
            if (normQ.isBlank()) return@filter true
            f.fileName.lowercase().contains(normQ) ||
                f.filePath.lowercase().contains(normQ) ||
                f.dirPath.lowercase().contains(normQ) ||
                f.typeLabel.lowercase().contains(normQ) ||
                f.tuningProfile.lowercase().contains(normQ)
        }
    }

    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(14.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        if (state.skipActionBanner.isNotBlank()) {
            item(key = "tree_skip_banner") {
                SkipActionFeedbackBanner(
                    message = state.skipActionBanner,
                    isError = state.skipActionIsError,
                    onDismiss = onDismissSkipBanner
                )
            }
        }

        // LEVEL 1: Selected Session Fine-Grained Attributes & Progress Card
        item(key = "level1_session_card") {
            SessionFineGrainedCard(
                detail = detail,
                summary = ss,
                isLoading = state.isLoadingProjectsTree,
                onRefresh = onRefreshTree
            )
        }

        if (!state.projectsTreeError.isNullOrBlank() && sessionBundles.isEmpty()) {
            item(key = "tree_err") {
                Card(
                    colors = CardDefaults.cardColors(containerColor = MonitorPalette.CrimsonSurface),
                    border = BorderStroke(1.dp, MonitorPalette.Crimson.copy(alpha = 0.55f)),
                    shape = RoundedCornerShape(12.dp)
                ) {
                    Text(
                        state.projectsTreeError,
                        color = MonitorPalette.TextPrimary,
                        fontSize = 11.5.sp,
                        fontFamily = FontFamily.Monospace,
                        modifier = Modifier.padding(12.dp)
                    )
                }
            }
        }

        if (sessionBundles.isEmpty()) {
            item(key = "tree_empty") {
                Box(
                    modifier = Modifier.fillMaxWidth().padding(vertical = 28.dp),
                    contentAlignment = Alignment.Center
                ) {
                    Column(
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        if (state.isLoadingProjectsTree) {
                            CircularProgressIndicator(color = MonitorPalette.Cyan, strokeWidth = 2.dp)
                            Text("Loading unique projects for ${detail.sessionName}...", color = MonitorPalette.TextSecondary, fontSize = 12.sp)
                        } else {
                            Icon(Icons.Default.FolderOpen, contentDescription = null, tint = MonitorPalette.TextMuted, modifier = Modifier.size(34.dp))
                            Text(
                                "No projects in ${detail.sessionName.ifBlank { "this session" }}",
                                color = MonitorPalette.TextPrimary,
                                fontSize = 13.sp,
                                fontWeight = FontWeight.SemiBold
                            )
                            Text(
                                "Projects created in this session cascade automatically into parts and files here.",
                                color = MonitorPalette.TextMuted,
                                fontSize = 11.sp
                            )
                        }
                    }
                }
            }
        } else {
            // LEVEL 2: Unique Projects in Session (Selector + Fine-Grained Project Card)
            item(key = "level2_projects_selector") {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    CascadeLevelHeader(
                        stepTag = "L2 · PROJECTS",
                        title = "Unique Projects in Session (${sessionBundles.size})",
                        accent = MonitorPalette.Cyan
                    )
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                        items(sessionBundles, key = { it.bundleId }) { bundle ->
                            val isSel = selectedBundle?.bundleId == bundle.bundleId
                            Column(
                                modifier = Modifier
                                    .widthIn(min = 136.dp, max = 210.dp)
                                    .clip(RoundedCornerShape(11.dp))
                                    .background(if (isSel) MonitorPalette.Cyan.copy(alpha = 0.16f) else MonitorPalette.Surface)
                                    .border(
                                        if (isSel) 1.5.dp else 1.dp,
                                        if (isSel) MonitorPalette.Cyan else MonitorPalette.Border,
                                        RoundedCornerShape(11.dp)
                                    )
                                    .clickable { onSelectProject(bundle.bundleId) }
                                    .padding(horizontal = 10.dp, vertical = 8.dp),
                                verticalArrangement = Arrangement.spacedBy(4.dp)
                            ) {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Row(
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.spacedBy(5.dp),
                                        modifier = Modifier.weight(1f).padding(end = 6.dp)
                                    ) {
                                        if (bundle.isActiveInSession) {
                                            Box(modifier = Modifier.size(6.dp).clip(CircleShape).background(MonitorPalette.Emerald))
                                        }
                                        Text(
                                            bundle.bundleName,
                                            color = MonitorPalette.TextPrimary,
                                            fontSize = 11.5.sp,
                                            fontWeight = FontWeight.ExtraBold,
                                            fontFamily = FontFamily.Monospace,
                                            maxLines = 1,
                                            overflow = TextOverflow.Ellipsis
                                        )
                                    }
                                    Text(
                                        fmtPctLabel(bundle.overallPct),
                                        color = pctAccentColor(bundle.overallPct),
                                        fontSize = 10.5.sp,
                                        fontWeight = FontWeight.ExtraBold,
                                        fontFamily = FontFamily.Monospace
                                    )
                                }
                                Text(
                                    "${bundle.totalParts} pt · ${fmtNum(bundle.totalFiles)}f · ${fmtNum(bundle.totalCaptures)} cap",
                                    color = MonitorPalette.TextSecondary,
                                    fontSize = 9.5.sp,
                                    fontFamily = FontFamily.Monospace,
                                    maxLines = 1
                                )
                            }
                        }
                    }
                }
            }

            if (selectedBundle != null) {
                item(key = "level2_project_detail_${selectedBundle.bundleId}") {
                    ProjectFineGrainedCard(
                        bundle = selectedBundle,
                        onBrowseMapCaptures = onBrowseMapCaptures,
                        onBrowseMapAtLine = onBrowseMapAtLine
                    )
                }

                // LEVEL 3: Unique Parts in Selected Project
                item(key = "level3_parts_selector_${selectedBundle.bundleId}") {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        CascadeLevelHeader(
                            stepTag = "L3 · PARTS",
                            title = "Unique Parts in ${selectedBundle.bundleName} (${projectParts.size})",
                            accent = MonitorPalette.Violet
                        )
                        if (projectParts.isEmpty()) {
                            Text(
                                "No parts hydrated for ${selectedBundle.bundleName} yet.",
                                color = MonitorPalette.TextMuted,
                                fontSize = 11.sp,
                                fontFamily = FontFamily.Monospace
                            )
                        } else {
                            LazyRow(horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                                items(projectParts, key = { it.stableKey }) { pt ->
                                    val isSel = selectedPart?.stableKey == pt.stableKey
                                    Column(
                                        modifier = Modifier
                                            .widthIn(min = 122.dp, max = 195.dp)
                                            .clip(RoundedCornerShape(10.dp))
                                            .background(if (isSel) MonitorPalette.Violet.copy(alpha = 0.18f) else MonitorPalette.Surface)
                                            .border(
                                                if (isSel) 1.5.dp else 1.dp,
                                                if (isSel) MonitorPalette.Violet else MonitorPalette.Border,
                                                RoundedCornerShape(10.dp)
                                            )
                                            .clickable { onSelectPart(pt.stableKey) }
                                            .padding(horizontal = 10.dp, vertical = 7.dp),
                                        verticalArrangement = Arrangement.spacedBy(3.dp)
                                    ) {
                                        Row(
                                            modifier = Modifier.fillMaxWidth(),
                                            horizontalArrangement = Arrangement.SpaceBetween,
                                            verticalAlignment = Alignment.CenterVertically
                                        ) {
                                            Row(
                                                verticalAlignment = Alignment.CenterVertically,
                                                horizontalArrangement = Arrangement.spacedBy(4.dp)
                                            ) {
                                                if (pt.isActiveInSession) {
                                                    Box(modifier = Modifier.size(6.dp).clip(CircleShape).background(MonitorPalette.Emerald))
                                                }
                                                Text(
                                                    "Part ${pt.partNumber}/${pt.totalParts}",
                                                    color = MonitorPalette.TextPrimary,
                                                    fontSize = 11.sp,
                                                    fontWeight = FontWeight.ExtraBold,
                                                    fontFamily = FontFamily.Monospace
                                                )
                                            }
                                            Text(
                                                fmtPctLabel(pt.overallPct),
                                                color = pctAccentColor(pt.overallPct),
                                                fontSize = 10.sp,
                                                fontWeight = FontWeight.ExtraBold,
                                                fontFamily = FontFamily.Monospace
                                            )
                                        }
                                        Text(
                                            "${pt.filesCount}f · ${fmtNum(pt.frameCount)} cap · ${pt.status.uppercase()}",
                                            color = MonitorPalette.TextSecondary,
                                            fontSize = 9.sp,
                                            fontFamily = FontFamily.Monospace,
                                            maxLines = 1,
                                            overflow = TextOverflow.Ellipsis
                                        )
                                    }
                                }
                            }
                        }
                    }
                }

                if (selectedPart != null) {
                    item(key = "level3_part_detail_${selectedPart.stableKey}") {
                        PartFineGrainedCard(
                            bundle = selectedBundle,
                            part = selectedPart,
                            onBrowsePartCaptures = onBrowsePartCaptures
                        )
                    }

                    // LEVEL 4: Unique Files in Selected Part (Search + Filter + Fine-Grained File Cards)
                    item(key = "level4_files_header_${selectedPart.stableKey}") {
                        Column(verticalArrangement = Arrangement.spacedBy(7.dp)) {
                            CascadeLevelHeader(
                                stepTag = "L4 · FILES",
                                title = "Unique Files in Pt ${selectedPart.partNumber} (${filteredFiles.size}/${rawPartFiles.size})",
                                accent = MonitorPalette.Emerald
                            )
                            OutlinedTextField(
                                value = fileQuery,
                                onValueChange = { fileQuery = it },
                                placeholder = { Text("Filter files by name, dir, type, or profile...", fontSize = 11.5.sp, color = MonitorPalette.TextMuted) },
                                leadingIcon = { Icon(Icons.Default.Search, contentDescription = null, tint = MonitorPalette.TextMuted, modifier = Modifier.size(16.dp)) },
                                singleLine = true,
                                shape = RoundedCornerShape(10.dp),
                                modifier = Modifier.fillMaxWidth(),
                                colors = OutlinedTextFieldDefaults.colors(
                                    focusedContainerColor = MonitorPalette.Surface,
                                    unfocusedContainerColor = MonitorPalette.Surface,
                                    focusedBorderColor = MonitorPalette.Emerald,
                                    unfocusedBorderColor = MonitorPalette.Border,
                                    focusedTextColor = MonitorPalette.TextPrimary,
                                    unfocusedTextColor = MonitorPalette.TextPrimary
                                )
                            )
                            val filterChips = listOf(
                                Triple("all", "All (${rawPartFiles.size})", MonitorPalette.Cyan),
                                Triple("matched", "Matched (${selectedPart.matchedFilesCount})", MonitorPalette.Emerald),
                                Triple("mismatch", "Mismatch (${selectedPart.mismatchFilesCount})", MonitorPalette.Crimson),
                                Triple("pending", "Pending", MonitorPalette.TextSecondary),
                                Triple("skipped", "Skipped (${selectedPart.skippedFilesCount})", MonitorPalette.Amber)
                            )
                            LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                items(filterChips, key = { it.first }) { (key, lbl, accent) ->
                                    AlertTogglePill(
                                        label = lbl,
                                        selected = state.fileStatusFilter == key,
                                        accent = accent,
                                        onClick = { onSelectFileStatusFilter(key) }
                                    )
                                }
                            }
                        }
                    }

                    if (filteredFiles.isEmpty()) {
                        item(key = "level4_files_empty") {
                            Box(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clip(RoundedCornerShape(10.dp))
                                    .background(MonitorPalette.Surface)
                                    .border(1.dp, MonitorPalette.Border, RoundedCornerShape(10.dp))
                                    .padding(16.dp),
                                contentAlignment = Alignment.Center
                            ) {
                                Text(
                                    if (rawPartFiles.isEmpty()) "No indexed files in this part yet."
                                    else "No files match the current search/filter.",
                                    color = MonitorPalette.TextMuted,
                                    fontSize = 11.sp,
                                    fontFamily = FontFamily.Monospace
                                )
                            }
                        }
                    } else {
                        items(filteredFiles, key = { "${selectedPart.stableKey}|${it.stableKey}" }) { file ->
                            val expKey = "${selectedPart.stableKey}|${file.stableKey}"
                            val rowSkipKey = "${selectedPart.projectId}|${selectedPart.partNumber}|${file.filePath.lowercase()}|${file.fileNumber}"
                            FineGrainedFileCard(
                                bundle = selectedBundle,
                                part = selectedPart,
                                file = file,
                                activeLine = detail.activity.currentLine,
                                isExpanded = state.expandedFileKey == expKey,
                                isSkippingAny = state.skippingFileKey != null,
                                isSkippingThis = state.skippingFileKey == rowSkipKey,
                                onToggleExpand = { onToggleFileExpanded(expKey) },
                                onBrowsePartCaptures = onBrowsePartCaptures,
                                onToggleSkipFile = onToggleSkipFile
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun CascadeLevelHeader(
    stepTag: String,
    title: String,
    accent: Color
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(7.dp)
    ) {
        MetaTag(stepTag, accent)
        Text(
            title,
            color = MonitorPalette.TextPrimary,
            fontSize = 12.sp,
            fontWeight = FontWeight.Bold,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis
        )
    }
}

@Composable
private fun SessionFineGrainedCard(
    detail: SessionDetail,
    summary: SessionHierarchySummary,
    isLoading: Boolean,
    onRefresh: () -> Unit
) {
    val effName = summary.sessionName.ifBlank { detail.sessionName.ifBlank { "Primary Session" } }
    val effDesc = summary.description.ifBlank { detail.description.ifBlank { "Standby · Waiting for projects" } }
    val effDb = summary.dbName.ifBlank { detail.dbName }.removePrefix("rehydrate_sess_").removePrefix("rehydrate_sess_")
    val effBackend = summary.dbBackend.ifBlank { detail.dbBackend }.uppercase()
    val effDev = if ((summary.deviceModel.ifBlank { detail.deviceModel }).contains("10")) "Pixel 10" else "Pixel 8"

    Card(
        colors = CardDefaults.cardColors(containerColor = MonitorPalette.Surface),
        border = BorderStroke(1.2.dp, MonitorPalette.Cyan.copy(alpha = 0.50f)),
        shape = RoundedCornerShape(14.dp)
    ) {
        Column(
            modifier = Modifier.fillMaxWidth().padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(9.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    modifier = Modifier.weight(1f).padding(end = 8.dp)
                ) {
                    MetaTag("L1 · SESSION", MonitorPalette.Cyan)
                    Text(
                        effName,
                        color = MonitorPalette.TextPrimary,
                        fontSize = 13.5.sp,
                        fontWeight = FontWeight.ExtraBold,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    MetaTag(fmtPctLabel(summary.overallPct), pctAccentColor(summary.overallPct))
                    Box(
                        modifier = Modifier
                            .size(28.dp)
                            .clip(RoundedCornerShape(8.dp))
                            .background(MonitorPalette.SurfaceInset)
                            .border(1.dp, MonitorPalette.Border, RoundedCornerShape(8.dp))
                            .clickable { onRefresh() },
                        contentAlignment = Alignment.Center
                    ) {
                        if (isLoading) {
                            CircularProgressIndicator(modifier = Modifier.size(13.dp), strokeWidth = 1.8.dp, color = MonitorPalette.Cyan)
                        } else {
                            Icon(Icons.Default.Refresh, contentDescription = "Refresh hierarchy", tint = MonitorPalette.Cyan, modifier = Modifier.size(15.dp))
                        }
                    }
                }
            }

            // Dynamic Session Description Box
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(8.dp))
                    .background(MonitorPalette.Cyan.copy(alpha = 0.08f))
                    .border(1.dp, MonitorPalette.Cyan.copy(alpha = 0.28f), RoundedCornerShape(8.dp))
                    .padding(horizontal = 9.dp, vertical = 6.dp)
            ) {
                Text(
                    effDesc,
                    color = MonitorPalette.TextPrimary,
                    fontSize = 10.5.sp,
                    fontFamily = FontFamily.Monospace,
                    lineHeight = 14.5.sp
                )
            }

            // Session Identity & Infra Attributes
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(5.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                MetaTag("ID: ${detail.sessionId}", MonitorPalette.TextSecondary)
                if (effDb.isNotBlank()) MetaTag("$effBackend·$effDb", MonitorPalette.Violet)
                MetaTag(effDev, MonitorPalette.Sky)
                if (summary.runningGroupCodes.isNotEmpty()) {
                    MetaTag(summary.runningGroupCodes.joinToString("/"), MonitorPalette.Emerald)
                }
            }

            // Session 3-Phase Progress
            ThreePhaseProgressGrid(phases = summary.phases, compact = false)

            // Fine-Grained Session Totals Grid
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                CompactStatTile("PROJECTS", "${summary.uniqueProjectsCount}", Modifier.weight(1f))
                CompactStatTile("PARTS", "${summary.completedParts}/${summary.totalParts}", Modifier.weight(1f))
                CompactStatTile("FILES", "${summary.matchedFilesCount}/${summary.totalFiles}", Modifier.weight(1f))
                CompactStatTile(
                    "DATA",
                    if (summary.totalBytes > 0) formatBytesCompact(summary.totalBytes) else "${fmtNum(summary.totalLines)}L",
                    Modifier.weight(1f)
                )
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ProjectFineGrainedCard(
    bundle: ProjectBundleNode,
    onBrowseMapCaptures: (String, String, String) -> Unit,
    onBrowseMapAtLine: (String, String, String, Int?, Int?) -> Unit
) {
    var mapJumpLineInput by remember(bundle.bundleId) { mutableStateOf("") }
    Card(
        colors = CardDefaults.cardColors(containerColor = MonitorPalette.Surface),
        border = BorderStroke(
            if (bundle.isActiveInSession) 1.3.dp else 1.dp,
            if (bundle.isActiveInSession) MonitorPalette.Cyan.copy(alpha = 0.65f) else MonitorPalette.Border
        ),
        shape = RoundedCornerShape(14.dp)
    ) {
        Column(
            modifier = Modifier.fillMaxWidth().padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(9.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column(modifier = Modifier.weight(1f).padding(end = 8.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text(
                            bundle.bundleName,
                            color = MonitorPalette.TextPrimary,
                            fontSize = 14.sp,
                            fontWeight = FontWeight.ExtraBold,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f, fill = false)
                        )
                        if (bundle.isActiveInSession) MetaTag("ACTIVE", MonitorPalette.Emerald)
                    }
                    Text(
                        bundle.bundleId,
                        color = MonitorPalette.TextMuted,
                        fontSize = 9.5.sp,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
                MetaTag(fmtPctLabel(bundle.overallPct), pctAccentColor(bundle.overallPct))
            }

            ThreePhaseProgressGrid(phases = bundle.phases, compact = false)

            // Fine-grained Project Attributes
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                CompactStatTile("PARTS", "${bundle.completedParts}/${bundle.totalParts} (${bundle.createdParts} init)", Modifier.weight(1f))
                CompactStatTile("FILES OK", "${bundle.matchedFilesCount}/${bundle.totalFiles}", Modifier.weight(1f))
                CompactStatTile("LINES", "${fmtNum(bundle.verifiedLinesCount)}/${fmtNum(bundle.totalLines)}", Modifier.weight(1f))
            }
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                CompactStatTile("SIZE", formatBytesCompact(bundle.totalBytes).ifBlank { "—" }, Modifier.weight(1f))
                CompactStatTile("CAPTURES", "${fmtNum(bundle.totalPartFrames)}p + ${fmtNum(bundle.mapFramesCount)}m", Modifier.weight(1f))
                CompactStatTile(
                    "ISSUES/SKIP",
                    "${bundle.mismatchFilesCount} err · ${bundle.skippedFilesCount} sk",
                    Modifier.weight(1f)
                )
            }

            // Per-File-Type Distribution Chips
            if (bundle.fileTypesSummary.isNotEmpty()) {
                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(5.dp),
                    verticalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    bundle.fileTypesSummary.forEach { (extKey, count) ->
                        MetaTag("$extKey ×$count", MonitorPalette.Sky)
                    }
                }
            }

            // Interactive `_map.md` Attributes & Capture Jump Row
            val mf = bundle.mapFile
            val mapTitle = mf.mapFileName.ifBlank { "${bundle.bundleName}_map.md" }
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(10.dp))
                    .background(MonitorPalette.Amber.copy(alpha = 0.11f))
                    .border(1.dp, MonitorPalette.Amber.copy(alpha = 0.48f), RoundedCornerShape(10.dp))
                    .clickable {
                        onBrowseMapCaptures(
                            mf.bundleId.ifBlank { bundle.bundleId },
                            mapTitle,
                            mapTitle
                        )
                    }
                    .padding(horizontal = 10.dp, vertical = 8.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    modifier = Modifier.weight(1f).padding(end = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(7.dp)
                ) {
                    Icon(Icons.Default.Map, contentDescription = null, tint = MonitorPalette.Amber, modifier = Modifier.size(16.dp))
                    Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        Text(
                            mapTitle,
                            color = Color(0xFFFEF3C7),
                            fontSize = 11.5.sp,
                            fontWeight = FontWeight.Bold,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                        Text(
                            buildString {
                                append("${fmtNum(mf.mapFramesCount)} map cap")
                                if (mf.mapEofTotalLines > 0) append(" · ${fmtNum(mf.mapEofTotalLines)}L")
                                if (mf.auditPassed == true) append(" · Audit 100% ✔")
                                else if (mf.auditPct > 0) append(" · Audit ${mf.auditPct}%")
                            },
                            color = MonitorPalette.Amber,
                            fontSize = 9.5.sp,
                            fontFamily = FontFamily.Monospace
                        )
                    }
                }
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(3.dp)) {
                    Icon(Icons.Default.PhotoLibrary, contentDescription = null, tint = MonitorPalette.Amber, modifier = Modifier.size(13.dp))
                    Text("View", color = MonitorPalette.Amber, fontSize = 10.sp, fontWeight = FontWeight.ExtraBold, fontFamily = FontFamily.Monospace)
                }
            }

            // Jump straight to a `_map.md` line capture + OCR viewer
            val triggerMapLineJump: () -> Unit = {
                val parsedLn = mapJumpLineInput.trim().replace(",", "").toIntOrNull()
                if (parsedLn != null && parsedLn > 0) {
                    onBrowseMapAtLine(
                        mf.bundleId.ifBlank { bundle.bundleId },
                        mapTitle,
                        "$mapTitle · L${fmtNum(parsedLn)}",
                        parsedLn,
                        null
                    )
                }
            }
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                OutlinedTextField(
                    value = mapJumpLineInput,
                    onValueChange = { next -> mapJumpLineInput = next.filter { it.isDigit() } },
                    placeholder = {
                        Text(
                            if (mf.mapEofTotalLines > 0) "Open map at line # (1–${fmtNum(mf.mapEofTotalLines)})"
                            else "Open map at line #",
                            fontSize = 10.sp,
                            fontFamily = FontFamily.Monospace,
                            color = MonitorPalette.TextMuted
                        )
                    },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(
                        keyboardType = KeyboardType.Number,
                        imeAction = ImeAction.Go
                    ),
                    keyboardActions = KeyboardActions(onGo = { triggerMapLineJump() }),
                    textStyle = LocalTextStyle.current.copy(
                        fontSize = 11.sp,
                        fontFamily = FontFamily.Monospace,
                        color = MonitorPalette.TextPrimary
                    ),
                    colors = OutlinedTextFieldDefaults.colors(
                        focusedBorderColor = MonitorPalette.Amber,
                        unfocusedBorderColor = MonitorPalette.BorderBright,
                        focusedContainerColor = MonitorPalette.SurfaceInset,
                        unfocusedContainerColor = MonitorPalette.SurfaceInset
                    ),
                    modifier = Modifier.weight(1f).heightIn(min = 42.dp)
                )
                val validJumpLn = mapJumpLineInput.trim().toIntOrNull()?.let { it > 0 } == true
                Box(
                    modifier = Modifier
                        .clip(RoundedCornerShape(8.dp))
                        .background(if (validJumpLn) MonitorPalette.Amber.copy(alpha = 0.22f) else MonitorPalette.SurfaceInset)
                        .border(1.dp, if (validJumpLn) MonitorPalette.Amber else MonitorPalette.Border, RoundedCornerShape(8.dp))
                        .clickable(enabled = validJumpLn) { triggerMapLineJump() }
                        .padding(horizontal = 11.dp, vertical = 10.dp),
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        "Go L#",
                        color = if (validJumpLn) Color(0xFFFDE68A) else MonitorPalette.TextMuted,
                        fontSize = 10.5.sp,
                        fontWeight = FontWeight.ExtraBold,
                        fontFamily = FontFamily.Monospace
                    )
                }
            }
        }
    }
}

@Composable
private fun PartFineGrainedCard(
    bundle: ProjectBundleNode,
    part: ProjectPartNode,
    onBrowsePartCaptures: (String, String, String, Int?) -> Unit
) {
    val statusCol = when (part.status.lowercase()) {
        "completed", "done" -> MonitorPalette.Emerald
        "active", "running", "capturing" -> MonitorPalette.Cyan
        "queued" -> MonitorPalette.Amber
        else -> MonitorPalette.TextSecondary
    }
    Card(
        colors = CardDefaults.cardColors(containerColor = MonitorPalette.SurfaceElevated),
        border = BorderStroke(
            if (part.isActiveInSession) 1.3.dp else 1.dp,
            if (part.isActiveInSession) MonitorPalette.Violet.copy(alpha = 0.72f) else MonitorPalette.Border
        ),
        shape = RoundedCornerShape(13.dp)
    ) {
        Column(
            modifier = Modifier.fillMaxWidth().padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column(modifier = Modifier.weight(1f).padding(end = 8.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                        Text(
                            part.partFileName.ifBlank { "Part ${part.partNumber}/${part.totalParts}" },
                            color = MonitorPalette.TextPrimary,
                            fontSize = 12.5.sp,
                            fontWeight = FontWeight.ExtraBold,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f, fill = false)
                        )
                        MetaTag(part.status.uppercase(), statusCol)
                    }
                    Text(
                        "Part ${part.partNumber} of ${part.totalParts} · ${part.directoriesCount} dirs · ${part.filesCount} unique files",
                        color = MonitorPalette.TextSecondary,
                        fontSize = 9.5.sp,
                        fontFamily = FontFamily.Monospace
                    )
                }
                if (part.projectId.isNotBlank()) {
                    Row(
                        modifier = Modifier
                            .clip(RoundedCornerShape(8.dp))
                            .background(MonitorPalette.Cyan.copy(alpha = 0.16f))
                            .border(1.dp, MonitorPalette.Cyan.copy(alpha = 0.55f), RoundedCornerShape(8.dp))
                            .clickable {
                                onBrowsePartCaptures(
                                    part.projectId,
                                    bundle.bundleId,
                                    part.partFileName.ifBlank { "Part ${part.partNumber}" },
                                    null
                                )
                            }
                            .padding(horizontal = 8.dp, vertical = 5.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        Icon(Icons.Default.PhotoLibrary, contentDescription = null, tint = MonitorPalette.Cyan, modifier = Modifier.size(13.dp))
                        Text(
                            "${part.frameCount} cap",
                            color = MonitorPalette.Cyan,
                            fontSize = 9.5.sp,
                            fontWeight = FontWeight.ExtraBold,
                            fontFamily = FontFamily.Monospace
                        )
                    }
                }
            }

            ThreePhaseProgressGrid(phases = part.phases, compact = false)

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                CompactStatTile("LINES", "${fmtNum(part.verifiedLinesCount)}/${fmtNum(part.targetTotalLines)}", Modifier.weight(1f))
                CompactStatTile("SIZE", formatBytesCompact(part.declaredBytes).ifBlank { "—" }, Modifier.weight(1f))
                CompactStatTile("MATCHED", "${part.matchedFilesCount}/${part.filesCount}", Modifier.weight(1f))
                CompactStatTile("ERR/SKIP", "${part.mismatchFilesCount}/${part.skippedFilesCount}", Modifier.weight(1f))
            }
        }
    }
}

@Composable
private fun FineGrainedFileCard(
    bundle: ProjectBundleNode,
    part: ProjectPartNode,
    file: MappedPartFile,
    activeLine: Int,
    isExpanded: Boolean,
    isSkippingAny: Boolean,
    isSkippingThis: Boolean,
    onToggleExpand: () -> Unit,
    onBrowsePartCaptures: (String, String, String, Int?) -> Unit,
    onToggleSkipFile: (String, String, Int, Boolean, String, String, Int) -> Unit
) {
    val isMasterAutoSkip = file.skipped && file.autoSkippedMaster
    val typeColor = when {
        isMasterAutoSkip -> MonitorPalette.Cyan
        file.skipped -> MonitorPalette.Amber
        else -> fileCategoryColor(file.category)
    }
    val statusBadge = when {
        isMasterAutoSkip -> "MASTER ✔" to MonitorPalette.Cyan
        file.skipped -> "SKIPPED" to MonitorPalette.Amber
        file.isActive -> (if (activeLine > 0) "LIVE L${fmtNum(activeLine)}" else "LIVE") to MonitorPalette.Emerald
        file.verificationStatus in setOf("matched", "verified") -> "MATCHED" to MonitorPalette.Emerald
        file.verificationStatus == "mismatch" || file.mismatchReasons.isNotEmpty() -> "MISMATCH" to MonitorPalette.Crimson
        else -> "PENDING" to MonitorPalette.TextMuted
    }
    val cardBg = when {
        isMasterAutoSkip -> Color(0xFF0A1F24)
        file.skipped -> Color(0xFF221A0E)
        file.isActive -> MonitorPalette.EmeraldSoft.copy(alpha = 0.36f)
        statusBadge.first == "MISMATCH" -> MonitorPalette.CrimsonSurface.copy(alpha = 0.55f)
        else -> MonitorPalette.Surface
    }
    val cardBorder = when {
        isMasterAutoSkip -> MonitorPalette.Cyan.copy(alpha = 0.62f)
        file.skipped -> MonitorPalette.Amber.copy(alpha = 0.70f)
        file.isActive -> MonitorPalette.Emerald
        statusBadge.first == "MISMATCH" -> MonitorPalette.Crimson.copy(alpha = 0.72f)
        isExpanded -> MonitorPalette.Cyan.copy(alpha = 0.65f)
        else -> MonitorPalette.Border
    }

    Card(
        colors = CardDefaults.cardColors(containerColor = cardBg),
        border = BorderStroke(if (file.isActive || isExpanded) 1.3.dp else 1.dp, cardBorder),
        shape = RoundedCornerShape(11.dp)
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .clickable { onToggleExpand() }
                .padding(horizontal = 10.dp, vertical = 9.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            // Top Row: #Num + FileName + Overall % + Expand Icon
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    modifier = Modifier.weight(1f).padding(end = 6.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(5.dp)
                ) {
                    Text(
                        "#${file.fileNumber}",
                        color = MonitorPalette.TextMuted,
                        fontSize = 9.5.sp,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace
                    )
                    Text(
                        file.fileName,
                        color = when {
                            isMasterAutoSkip -> Color(0xFFA7F3D0)
                            file.skipped -> Color(0xFFFDE68A)
                            else -> MonitorPalette.TextPrimary
                        },
                        fontSize = 11.5.sp,
                        fontWeight = FontWeight.ExtraBold,
                        fontFamily = FontFamily.Monospace,
                        textDecoration = if (file.skipped && !isMasterAutoSkip) TextDecoration.LineThrough else TextDecoration.None,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f, fill = false)
                    )
                }
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                    MetaTag(statusBadge.first, statusBadge.second)
                    Text(
                        fmtPctLabel(file.overallPct),
                        color = pctAccentColor(file.overallPct),
                        fontSize = 10.sp,
                        fontWeight = FontWeight.ExtraBold,
                        fontFamily = FontFamily.Monospace
                    )
                    Icon(
                        imageVector = if (isExpanded) Icons.Default.ExpandMore else Icons.Default.ChevronRight,
                        contentDescription = null,
                        tint = MonitorPalette.TextMuted,
                        modifier = Modifier.size(15.dp)
                    )
                }
            }

            // Directory + Type + Span + Declared Size
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(5.dp)
            ) {
                MetaTag(file.extension.ifBlank { file.fileType }, typeColor)
                val metaText = buildString {
                    if (file.startLine > 0 && file.endLine >= file.startLine) append("L${fmtNum(file.startLine)}–${fmtNum(file.endLine)}")
                    if (file.declaredLines > 0) {
                        if (isNotEmpty()) append(" · ")
                        append("${fmtNum(file.declaredLines)}L")
                    }
                    if (file.declaredBytes > 0) {
                        if (isNotEmpty()) append(" · ")
                        append(formatBytesCompact(file.declaredBytes))
                    }
                    if (file.dirPath.isNotBlank()) {
                        if (isNotEmpty()) append(" · ")
                        append(file.dirPath)
                    }
                }
                if (metaText.isNotBlank()) {
                    Text(
                        metaText,
                        color = MonitorPalette.TextSecondary,
                        fontSize = 9.sp,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f)
                    )
                }
            }

            // Always-visible compact 3-phase fine-grained progress bars per file
            ThreePhaseProgressGrid(phases = file.phases, compact = true)

            // Expanded Fine-Grained Attributes & Actions Drawer
            if (isExpanded) {
                HorizontalDivider(color = MonitorPalette.Border)
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    if (file.filePath.isNotBlank()) {
                        Text(
                            file.filePath,
                            color = MonitorPalette.TextSecondary,
                            fontSize = 9.5.sp,
                            fontFamily = FontFamily.Monospace
                        )
                    }
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(5.dp)
                    ) {
                        CompactStatTile(
                            "LINES (OCR/MAP)",
                            "${fmtNum(file.ocrLines)} / ${fmtNum(file.declaredLines)}",
                            Modifier.weight(1f)
                        )
                        CompactStatTile(
                            "BYTES (OCR/MAP)",
                            "${if (file.ocrBytes > 0) fmtNum(file.ocrBytes) else "—"} / ${fmtNum(file.declaredBytes)}",
                            Modifier.weight(1f)
                        )
                    }
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(5.dp)
                    ) {
                        CompactStatTile(
                            "SANDBOX (L / B)",
                            if (file.sandboxLines > 0 || file.sandboxBytes > 0) {
                                "${fmtNum(file.sandboxLines)}L · ${fmtNum(file.sandboxBytes)}B"
                            } else "Not recreated",
                            Modifier.weight(1f)
                        )
                        CompactStatTile(
                            "ACCURACY / PROFILE",
                            "${fmtPctLabel(file.accuracyPct)} · ${file.tuningProfile.ifBlank { file.category }}",
                            Modifier.weight(1f)
                        )
                    }
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(5.dp)
                    ) {
                        MetaTag(
                            if (file.markersPaired) "MARKERS ✔" else "MARKERS —",
                            if (file.markersPaired) MonitorPalette.Emerald else MonitorPalette.TextMuted
                        )
                        if (file.syntaxValid != null) {
                            MetaTag(
                                if (file.syntaxValid) "SYNTAX ✔" else "SYNTAX ✘",
                                if (file.syntaxValid) MonitorPalette.Emerald else MonitorPalette.Crimson
                            )
                        }
                        if (file.declaredChars > 0) {
                            MetaTag("${fmtNum(file.declaredChars)} ch", MonitorPalette.Sky)
                        }
                    }

                    if (file.mismatchReasons.isNotEmpty()) {
                        Box(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(7.dp))
                                .background(MonitorPalette.CrimsonSurface)
                                .border(1.dp, MonitorPalette.Crimson.copy(alpha = 0.55f), RoundedCornerShape(7.dp))
                                .padding(horizontal = 8.dp, vertical = 5.dp)
                        ) {
                            Text(
                                file.mismatchReasons.joinToString("\n"),
                                color = Color(0xFFFECACA),
                                fontSize = 9.5.sp,
                                fontFamily = FontFamily.Monospace,
                                lineHeight = 13.sp
                            )
                        }
                    }

                    // Actions Row: Jump to Capture Line + Skip/Unskip
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(7.dp)
                    ) {
                        if (part.projectId.isNotBlank()) {
                            Row(
                                modifier = Modifier
                                    .weight(1f)
                                    .clip(RoundedCornerShape(8.dp))
                                    .background(MonitorPalette.Cyan.copy(alpha = 0.14f))
                                    .border(1.dp, MonitorPalette.Cyan.copy(alpha = 0.55f), RoundedCornerShape(8.dp))
                                    .clickable {
                                        onBrowsePartCaptures(
                                            part.projectId,
                                            bundle.bundleId,
                                            "${part.partFileName.ifBlank { "Pt ${part.partNumber}" }} · ${file.fileName}",
                                            file.startLine.takeIf { it > 0 }
                                        )
                                    }
                                    .padding(horizontal = 9.dp, vertical = 7.dp),
                                horizontalArrangement = Arrangement.Center,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Icon(Icons.Default.PhotoLibrary, contentDescription = null, tint = MonitorPalette.Cyan, modifier = Modifier.size(13.dp))
                                Spacer(Modifier.width(5.dp))
                                Text(
                                    if (file.startLine > 0) "Capture L${fmtNum(file.startLine)}" else "View Capture",
                                    color = MonitorPalette.Cyan,
                                    fontSize = 10.sp,
                                    fontWeight = FontWeight.ExtraBold,
                                    fontFamily = FontFamily.Monospace
                                )
                            }
                        }

                        val btnCol = if (file.skipped) MonitorPalette.Emerald else MonitorPalette.Amber
                        Row(
                            modifier = Modifier
                                .clip(RoundedCornerShape(8.dp))
                                .background(btnCol.copy(alpha = 0.16f))
                                .border(1.dp, btnCol.copy(alpha = 0.72f), RoundedCornerShape(8.dp))
                                .clickable(enabled = !isSkippingAny) {
                                    onToggleSkipFile(
                                        file.filePath.ifBlank { file.fileName },
                                        file.fileName,
                                        file.fileNumber.takeIf { it > 0 } ?: file.index,
                                        !file.skipped,
                                        part.projectId,
                                        part.bundleId.ifBlank { bundle.bundleId },
                                        part.partNumber
                                    )
                                }
                                .padding(horizontal = 10.dp, vertical = 7.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(4.dp)
                        ) {
                            if (isSkippingThis) {
                                CircularProgressIndicator(modifier = Modifier.size(11.dp), strokeWidth = 1.8.dp, color = btnCol)
                            } else {
                                Icon(
                                    imageVector = if (file.skipped) Icons.Default.Replay else Icons.Default.SkipNext,
                                    contentDescription = if (file.skipped) "Unskip ${file.fileName}" else "Skip ${file.fileName}",
                                    tint = btnCol,
                                    modifier = Modifier.size(13.dp)
                                )
                            }
                            Text(
                                if (file.skipped) "Unskip" else "Skip",
                                color = btnCol,
                                fontSize = 10.sp,
                                fontWeight = FontWeight.ExtraBold,
                                fontFamily = FontFamily.Monospace
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun SkipActionFeedbackBanner(
    message: String,
    isError: Boolean = false,
    onDismiss: () -> Unit
) {
    val accent = if (isError) MonitorPalette.Crimson else MonitorPalette.Amber
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(10.dp))
            .background(if (isError) MonitorPalette.CrimsonSurface else accent.copy(alpha = 0.14f))
            .border(1.2.dp, accent.copy(alpha = 0.72f), RoundedCornerShape(10.dp))
            .padding(horizontal = 11.dp, vertical = 8.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(
            message,
            color = if (isError) Color(0xFFFECACA) else Color(0xFFFEF3C7),
            fontSize = 11.sp,
            fontWeight = FontWeight.SemiBold,
            fontFamily = FontFamily.Monospace,
            modifier = Modifier.weight(1f).padding(end = 8.dp)
        )
        Text(
            "✕",
            color = MonitorPalette.TextSecondary,
            fontSize = 12.sp,
            fontWeight = FontWeight.Bold,
            modifier = Modifier.clickable { onDismiss() }.padding(horizontal = 4.dp)
        )
    }
}

@Composable
private fun SettingsBottomSheet(
    state: MonitorViewModel.MonitorUiState,
    isOverlayRunning: Boolean,
    onDismiss: () -> Unit,
    onSaveHost: (String) -> Unit,
    onTestHost: (String) -> Unit,
    onToggleOverlayHud: () -> Unit
) {
    var hostInput by remember(state.customServerHost, state.discoveredBackendUrl) {
        mutableStateOf(
            state.customServerHost.ifBlank {
                state.discoveredBackendUrl.removePrefix("http://").removePrefix("https://")
            }
        )
    }

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        containerColor = MonitorPalette.Surface,
        contentColor = MonitorPalette.TextPrimary
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 20.dp)
                .padding(bottom = 28.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            Text(
                "Connection & Device Monitor",
                color = MonitorPalette.TextPrimary,
                fontSize = 16.sp,
                fontWeight = FontWeight.Bold
            )

            // Current Live Connection Info
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(10.dp))
                    .background(MonitorPalette.SurfaceInset)
                    .border(1.dp, MonitorPalette.Border, RoundedCornerShape(10.dp))
                    .padding(12.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                Text(
                    "ACTIVE ENDPOINT",
                    color = MonitorPalette.TextMuted,
                    fontSize = 10.sp,
                    fontWeight = FontWeight.Bold,
                    fontFamily = FontFamily.Monospace
                )
                Text(
                    state.activeEndpoint.ifBlank { "Auto-probing LAN + ADB reverse (127.0.0.1:8000)" },
                    color = MonitorPalette.Cyan,
                    fontSize = 12.sp,
                    fontFamily = FontFamily.Monospace
                )
                Text(
                    "Auto-discovered LAN: ${state.discoveredBackendUrl}",
                    color = MonitorPalette.TextSecondary,
                    fontSize = 11.sp,
                    fontFamily = FontFamily.Monospace
                )
                Text(
                    "Tailscale remote: http://${MonitorEventStore.DEFAULT_TAILSCALE_HOST}",
                    color = MonitorPalette.TextSecondary,
                    fontSize = 11.sp,
                    fontFamily = FontFamily.Monospace
                )
            }

            OutlinedTextField(
                value = hostInput,
                onValueChange = { hostInput = it },
                label = { Text("Rehydrate Server Host (IP:Port)", fontSize = 12.sp) },
                placeholder = { Text(MonitorEventStore.DEFAULT_LAN_HOST) },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
                colors = OutlinedTextFieldDefaults.colors(
                    focusedBorderColor = MonitorPalette.Cyan,
                    unfocusedBorderColor = MonitorPalette.BorderBright,
                    focusedTextColor = MonitorPalette.TextPrimary,
                    unfocusedTextColor = MonitorPalette.TextPrimary
                )
            )

            state.hostTestResult?.let { msg ->
                Text(
                    msg,
                    color = if (msg.contains("✔")) MonitorPalette.Emerald else MonitorPalette.Amber,
                    fontSize = 11.5.sp,
                    fontFamily = FontFamily.Monospace
                )
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                OutlinedButton(
                    onClick = { onTestHost(hostInput) },
                    modifier = Modifier.weight(1f),
                    border = BorderStroke(1.dp, MonitorPalette.BorderBright)
                ) {
                    Text("Test", color = MonitorPalette.TextPrimary)
                }
                Button(
                    onClick = {
                        onSaveHost(hostInput)
                        onDismiss()
                    },
                    modifier = Modifier.weight(1f),
                    colors = ButtonDefaults.buttonColors(containerColor = MonitorPalette.Cyan, contentColor = Color.Black)
                ) {
                    Text("Save & Sync", fontWeight = FontWeight.Bold)
                }
            }

            HorizontalDivider(color = MonitorPalette.Border)

            // Compact Pixel 8 Phone Floating Overlay HUD toggle (preserved cleanly without cluttering main UI)
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column(modifier = Modifier.weight(1f).padding(end = 12.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        Icon(Icons.Default.Layers, contentDescription = null, tint = MonitorPalette.TextSecondary, modifier = Modifier.size(16.dp))
                        Text("Floating Phone HUD Overlay", color = MonitorPalette.TextPrimary, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                    }
                    Text(
                        "Optional floating status pill (used on primary Pixel 8 capture phone).",
                        color = MonitorPalette.TextMuted,
                        fontSize = 11.sp
                    )
                }
                Switch(
                    checked = isOverlayRunning,
                    onCheckedChange = { onToggleOverlayHud() }
                )
            }
        }
    }
}

@Composable
private fun CompactStatTile(label: String, value: String, modifier: Modifier = Modifier) {
    Column(
        modifier = modifier
            .clip(RoundedCornerShape(9.dp))
            .background(MonitorPalette.SurfaceInset)
            .border(1.dp, MonitorPalette.Border, RoundedCornerShape(9.dp))
            .padding(horizontal = 9.dp, vertical = 7.dp),
        verticalArrangement = Arrangement.spacedBy(2.dp)
    ) {
        Text(
            label,
            color = MonitorPalette.TextMuted,
            fontSize = 9.sp,
            fontWeight = FontWeight.Bold,
            fontFamily = FontFamily.Monospace
        )
        Text(
            value,
            color = MonitorPalette.TextPrimary,
            fontSize = 11.5.sp,
            fontWeight = FontWeight.Bold,
            fontFamily = FontFamily.Monospace,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis
        )
    }
}

@Composable
internal fun StatusPill(text: String, color: Color, pulsing: Boolean) {
    Row(
        modifier = Modifier
            .clip(RoundedCornerShape(8.dp))
            .background(color.copy(alpha = 0.14f))
            .border(1.dp, color.copy(alpha = 0.45f), RoundedCornerShape(8.dp))
            .padding(horizontal = 8.dp, vertical = 3.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(5.dp)
    ) {
        PulsingDot(color = color, active = pulsing)
        Text(
            text,
            color = color,
            fontSize = 9.5.sp,
            fontWeight = FontWeight.ExtraBold,
            fontFamily = FontFamily.Monospace,
            maxLines = 1,
            softWrap = false
        )
    }
}

@Composable
internal fun MetaTag(text: String, color: Color) {
    Box(
        modifier = Modifier
            .clip(RoundedCornerShape(6.dp))
            .background(color.copy(alpha = 0.14f))
            .border(1.dp, color.copy(alpha = 0.40f), RoundedCornerShape(6.dp))
            .padding(horizontal = 7.dp, vertical = 3.dp)
    ) {
        Text(
            text,
            color = color,
            fontSize = 9.5.sp,
            fontWeight = FontWeight.Bold,
            fontFamily = FontFamily.Monospace,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis
        )
    }
}

@Composable
private fun PulsingDot(color: Color, active: Boolean) {
    val alpha by rememberInfiniteTransition(label = "dotPulse").animateFloat(
        initialValue = 0.35f,
        targetValue = 1.0f,
        animationSpec = infiniteRepeatable(tween(750, easing = LinearEasing), RepeatMode.Reverse),
        label = "dotAlpha"
    )
    Box(
        modifier = Modifier
            .size(7.dp)
            .clip(CircleShape)
            .background(if (active) color.copy(alpha = alpha) else color)
    )
}

private fun fileCategoryColor(category: String): Color = when (category.lowercase()) {
    "code" -> MonitorPalette.Violet
    "docs" -> MonitorPalette.Cyan
    "config" -> MonitorPalette.Amber
    "data" -> MonitorPalette.Emerald
    "style" -> Color(0xFFF472B6)
    "markup" -> Color(0xFFFB923C)
    "script" -> MonitorPalette.Sky
    else -> MonitorPalette.TextSecondary
}

private fun fileCategoryIcon(category: String): ImageVector = when (category.lowercase()) {
    "code", "script" -> Icons.Default.Code
    "docs", "markup" -> Icons.Default.Description
    else -> Icons.Default.FolderOpen
}

private fun notificationAccent(kind: String): Color = when (kind.lowercase()) {
    "stall", "pipeline_halted" -> MonitorPalette.Crimson
    "recovered", "issue_resolved", "bundle_complete" -> MonitorPalette.Emerald
    "auto_recovering" -> MonitorPalette.Amber
    else -> MonitorPalette.Sky
}

internal fun fmtNum(n: Int): String = NumberFormat.getIntegerInstance(Locale.US).format(n)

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

private fun formatShortTime(iso: String): String {
    if (iso.isBlank()) return ""
    val tPart = iso.substringAfter("T", iso)
    return tPart.take(8)
}

private fun formatBytesCompact(bytes: Int): String {
    if (bytes <= 0) return ""
    if (bytes < 1024) return "${bytes} B"
    val kb = bytes / 1024.0
    if (kb < 1024.0) return String.format(Locale.US, "%.1f KB", kb)
    return String.format(Locale.US, "%.2f MB", kb / 1024.0)
}
