package com.rehydrate.app.monitor

import android.graphics.Bitmap
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AccountTree
import androidx.compose.material.icons.filled.Code
import androidx.compose.material.icons.filled.Description
import androidx.compose.material.icons.filled.DesktopWindows
import androidx.compose.material.icons.filled.FolderOpen
import androidx.compose.material.icons.filled.Layers
import androidx.compose.material.icons.filled.Map
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material.icons.filled.PhotoLibrary
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Replay
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.SkipNext
import androidx.compose.material.icons.filled.Splitscreen
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.rehydrate.app.R
import kotlin.math.roundToInt

internal enum class DesktopCenterMode(val label: String) {
    SPLIT("Split"),
    CAPTURES("Capture"),
    LIVE_DAG("Live & DAG")
}

internal enum class DesktopRightTab(val label: String) {
    OCR("OCR"),
    ALERTS("Alerts")
}

internal enum class DisplayLayoutPreference(val shortLabel: String) {
    AUTO("AUTO"),
    DESKTOP("DESKTOP"),
    PHONE("PHONE");

    fun next(): DisplayLayoutPreference = when (this) {
        AUTO -> DESKTOP
        DESKTOP -> PHONE
        PHONE -> AUTO
    }
}

/**
 * Web-UI-inspired 3-Pane Simultaneous Desktop Studio Workbench tailored for 1080p
 * Android Desktop Mode (both floating freeform windows and maximized 1920x1080 displays).
 *
 * Maximizes usable viewport area:
 *  - Single-row 40dp Studio Command Navbar (brand, session switcher, pane toggles,
 *    stall badge, line progress, display mode, HUD, refresh, settings)
 *  - Left Pane (~24%): Compact Web-UI-style Projects, `_map.md` (View + Go L#), Parts & Files Explorer
 *  - Center Pane (flexible weight 1f): Simultaneous Split Studio (slim Live Pipeline + G1-G5 DAG strip
 *    above full-height Capture CoverFlow), or dedicated Capture / Live & DAG views
 *  - Right Pane (~27%): Live Side-by-Side OCR Inspector synced to the centered capture image
 *    AND Alerts Feed with 1-tap Map/Part OCR jump links
 */
@Composable
internal fun DesktopWorkbenchScreen(
    state: MonitorViewModel.MonitorUiState,
    sessionNotifications: List<NotificationRecord>,
    isOverlayRunning: Boolean,
    viewportWidth: Dp,
    resolutionTag: String,
    layoutPreference: DisplayLayoutPreference,
    onCycleLayoutPreference: () -> Unit,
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
    onClearLocalAlerts: () -> Unit,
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
    onFollowLiveCaptures: () -> Unit,
    onJumpMiniMapIndex: (Int) -> Unit,
    onRefreshProjectsTree: () -> Unit,
    getCachedFrameBitmap: (String, Boolean) -> Bitmap?,
    loadFrameBitmap: suspend (String, String, Boolean) -> Bitmap?,
    loadFrameOcrLines: suspend (CapturedFramePreview) -> FrameOcrLinesResult?,
    onToggleSkipFile: (String, String, Int, Boolean, String, String, Int) -> Unit,
    onRetryContinueDag: (String?, String?, Boolean, Boolean) -> Unit = { _, _, _, _ -> },
    onDismissSkipBanner: () -> Unit,
    onToggleOverlayHud: () -> Unit,
    onOpenArchitectureDashboard: () -> Unit,
    onOpenSettings: () -> Unit
) {
    val detail = state.selectedSession
    var showLeftExplorer by remember { mutableStateOf(true) }
    var showRightInspector by remember { mutableStateOf(true) }
    var centerMode by remember { mutableStateOf(DesktopCenterMode.SPLIT) }
    var rightTab by remember { mutableStateOf(DesktopRightTab.OCR) }

    var focusedFrame by remember { mutableStateOf<CapturedFramePreview?>(null) }
    var highlightLine by remember { mutableStateOf<Int?>(null) }

    LaunchedEffect(state.recentCaptures.frames, state.recentCaptures.focusIndexInWindow) {
        val frames = state.recentCaptures.frames
        if (frames.isNotEmpty()) {
            val idx = state.recentCaptures.focusIndexInWindow.coerceIn(0, frames.lastIndex)
            if (focusedFrame == null || frames.none { it.frameId == focusedFrame?.frameId }) {
                focusedFrame = frames[idx]
            }
        }
    }

    LaunchedEffect(state.pendingLightboxOpenNonce, state.isLoadingCaptures, state.recentCaptures.frames.size) {
        if (state.pendingLightboxOpenNonce != 0L && !state.isLoadingCaptures && state.recentCaptures.frames.isNotEmpty()) {
            val frames = state.recentCaptures.frames
            val idx = state.recentCaptures.focusIndexInWindow.coerceIn(0, frames.lastIndex)
            focusedFrame = frames[idx]
            highlightLine = state.pendingLightboxAnchorLine
            showRightInspector = true
            rightTab = DesktopRightTab.OCR
            if (centerMode == DesktopCenterMode.LIVE_DAG) {
                centerMode = DesktopCenterMode.SPLIT
            }
            onConsumePendingLightboxOpen()
        }
    }

    val sessionHighPriorityCount = remember(sessionNotifications) {
        sessionNotifications.count {
            it.priority.rank >= AlertPriority.HIGH.rank || it.eventKind in setOf("stall", "pipeline_halted")
        }
    }
    val hasCriticalAlert = detail.isHalted || detail.isStalled || sessionHighPriorityCount > 0

    // Responsive pane widths tuned for both floating (~900dp) and maximized 1080p (1396–1592dp) windows
    val leftPaneWidth = (viewportWidth * 0.24f).coerceIn(235.dp, 345.dp)
    val rightPaneWidth = (viewportWidth * 0.27f).coerceIn(260.dp, 400.dp)

    val handleDesktopOpenAlertMap: (AlertMapTarget, String?) -> Unit = { tgt, sid ->
        highlightLine = tgt.lineNumber ?: tgt.pageIndex
        showRightInspector = true
        rightTab = DesktopRightTab.OCR
        if (centerMode == DesktopCenterMode.LIVE_DAG) centerMode = DesktopCenterMode.SPLIT
        onOpenAlertMapTarget(tgt, sid)
    }
    val handleDesktopOpenAlertPart: (AlertPartTarget, String?) -> Unit = { tgt, sid ->
        highlightLine = tgt.lineNumber
        showRightInspector = true
        rightTab = DesktopRightTab.OCR
        if (centerMode == DesktopCenterMode.LIVE_DAG) centerMode = DesktopCenterMode.SPLIT
        onOpenAlertPartTarget(tgt, sid)
    }
    val handleDesktopBrowseMap: (String, String, String) -> Unit = { bid, mfn, lbl ->
        highlightLine = null
        showRightInspector = true
        rightTab = DesktopRightTab.OCR
        if (centerMode == DesktopCenterMode.LIVE_DAG) centerMode = DesktopCenterMode.SPLIT
        onBrowseMapCaptures(bid, mfn, lbl)
    }
    val handleDesktopBrowseMapAtLine: (String, String, String, Int?, Int?) -> Unit = { bid, mfn, lbl, ln, pg ->
        highlightLine = ln ?: pg
        showRightInspector = true
        rightTab = DesktopRightTab.OCR
        if (centerMode == DesktopCenterMode.LIVE_DAG) centerMode = DesktopCenterMode.SPLIT
        onBrowseMapAtLine(bid, mfn, lbl, ln, pg)
    }
    val handleDesktopBrowsePart: (String, String, String, Int?) -> Unit = { pid, bid, lbl, ln ->
        highlightLine = ln
        showRightInspector = true
        rightTab = DesktopRightTab.OCR
        if (centerMode == DesktopCenterMode.LIVE_DAG) centerMode = DesktopCenterMode.SPLIT
        onBrowsePartCaptures(pid, bid, lbl, ln)
    }
    val handleDesktopJumpLine: (Int) -> Unit = { ln ->
        highlightLine = ln
        showRightInspector = true
        rightTab = DesktopRightTab.OCR
        onJumpCapturesToLine(ln)
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(MonitorPalette.Canvas)
            .systemBarsPadding()
    ) {
        // 1. Unified 40dp Web-UI-Style Studio Command Navbar
        DesktopStudioNavbar(
            state = state,
            detail = detail,
            isOverlayRunning = isOverlayRunning,
            resolutionTag = resolutionTag,
            layoutPreference = layoutPreference,
            showLeftExplorer = showLeftExplorer,
            showRightInspector = showRightInspector,
            rightTab = rightTab,
            alertCount = sessionNotifications.size,
            hasCriticalAlert = hasCriticalAlert,
            onSelectSession = onSelectSession,
            onToggleLeftExplorer = { showLeftExplorer = !showLeftExplorer },
            onToggleRightInspector = { showRightInspector = !showRightInspector },
            onOpenAlertsPane = {
                showRightInspector = true
                rightTab = DesktopRightTab.ALERTS
            },
            onCycleLayoutPreference = onCycleLayoutPreference,
            onToggleHud = onToggleOverlayHud,
            onOpenArchitectureDashboard = onOpenArchitectureDashboard,
            onRefresh = onRefresh,
            onOpenSettings = onOpenSettings
        )

        HorizontalDivider(color = MonitorPalette.Border, thickness = 1.dp)

        // 2. Simultaneous 3-Pane Desktop Workbench (Edge-to-Edge 1080p Utilization)
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .weight(1f)
                .padding(5.dp),
            horizontalArrangement = Arrangement.spacedBy(5.dp)
        ) {
            // LEFT PANE: Compact Web-UI-Style Explorer (Projects -> _map.md -> Parts -> Files)
            if (showLeftExplorer) {
                StudioWorkbenchPane(
                    title = "PROJECTS & FILES",
                    badge = "${state.projectsTree.bundles.size}",
                    accent = MonitorPalette.Violet,
                    icon = Icons.Default.FolderOpen,
                    headerTrailing = {
                        IconButton(onClick = onRefreshProjectsTree, modifier = Modifier.size(22.dp)) {
                            if (state.isLoadingProjectsTree) {
                                CircularProgressIndicator(modifier = Modifier.size(11.dp), strokeWidth = 1.8.dp, color = MonitorPalette.Violet)
                            } else {
                                Icon(Icons.Default.Refresh, contentDescription = "Refresh Explorer", tint = MonitorPalette.TextSecondary, modifier = Modifier.size(13.dp))
                            }
                        }
                    },
                    modifier = Modifier
                        .width(leftPaneWidth)
                        .fillMaxHeight()
                ) {
                    DesktopExplorerPane(
                        state = state,
                        onSelectProject = onSelectCascadeProject,
                        onSelectPart = onSelectCascadePart,
                        onSelectFileStatusFilter = onSelectFileStatusFilter,
                        onBrowseMapCaptures = handleDesktopBrowseMap,
                        onBrowseMapAtLine = handleDesktopBrowseMapAtLine,
                        onBrowsePartCaptures = handleDesktopBrowsePart,
                        onToggleSkipFile = onToggleSkipFile
                    )
                }
            }

            // CENTER PANE: Live Pipeline / DAG Dock + Full-Height Visual Captures Stage
            StudioWorkbenchPane(
                title = when (centerMode) {
                    DesktopCenterMode.SPLIT -> "LIVE STUDIO"
                    DesktopCenterMode.CAPTURES -> "CAPTURES"
                    DesktopCenterMode.LIVE_DAG -> "LIVE & DAG"
                },
                badge = detail.partLabel.ifBlank { detail.status },
                accent = if (detail.isHalted || detail.isStalled) MonitorPalette.Crimson else MonitorPalette.Emerald,
                icon = if (centerMode == DesktopCenterMode.CAPTURES) Icons.Default.PhotoLibrary else Icons.Default.Splitscreen,
                headerTrailing = {
                    Row(horizontalArrangement = Arrangement.spacedBy(3.dp), verticalAlignment = Alignment.CenterVertically) {
                        DesktopCenterMode.entries.forEach { m ->
                            val sel = (centerMode == m)
                            Box(
                                modifier = Modifier
                                    .clip(RoundedCornerShape(5.dp))
                                    .background(if (sel) MonitorPalette.Cyan.copy(alpha = 0.22f) else MonitorPalette.SurfaceInset)
                                    .border(1.dp, if (sel) MonitorPalette.Cyan else MonitorPalette.Border, RoundedCornerShape(5.dp))
                                    .clickable { centerMode = m }
                                    .padding(horizontal = 6.dp, vertical = 2.dp)
                            ) {
                                Text(
                                    m.label,
                                    color = if (sel) MonitorPalette.Cyan else MonitorPalette.TextSecondary,
                                    fontSize = 9.sp,
                                    fontWeight = if (sel) FontWeight.ExtraBold else FontWeight.Medium,
                                    fontFamily = FontFamily.Monospace,
                                    maxLines = 1,
                                    softWrap = false
                                )
                            }
                        }
                    }
                },
                modifier = Modifier
                    .weight(1f)
                    .fillMaxHeight()
            ) {
                when (centerMode) {
                    DesktopCenterMode.LIVE_DAG -> {
                        LiveSessionScreen(
                            state = state,
                            sessionNotifications = sessionNotifications,
                            getCachedFrameBitmap = getCachedFrameBitmap,
                            loadFrameBitmap = loadFrameBitmap,
                            loadFrameOcrLines = loadFrameOcrLines,
                            onSelectCascadeProject = onSelectCascadeProject,
                            onSelectCascadePart = onSelectCascadePart,
                            onOpenCaptures = { centerMode = DesktopCenterMode.CAPTURES },
                            onOpenMapCaptures = {
                                val bid = detail.bundleId.ifBlank { detail.mapInfo.bundleId }
                                val mfn = detail.mapInfo.mapFileName.ifBlank { "${detail.projectName}_map.md" }
                                handleDesktopBrowseMap(bid, mfn, mfn)
                            },
                            onOpenAlertMapTarget = { tgt -> handleDesktopOpenAlertMap(tgt, state.selectedSessionId) },
                            onOpenAlertPartTarget = { tgt -> handleDesktopOpenAlertPart(tgt, state.selectedSessionId) },
                            onOpenAlerts = {
                                showRightInspector = true
                                rightTab = DesktopRightTab.ALERTS
                            },
                            onOpenMapFiles = { showLeftExplorer = true },
                            onToggleSkipFile = onToggleSkipFile,
                            onRetryContinueDag = onRetryContinueDag,
                            onDismissSkipBanner = onDismissSkipBanner
                        )
                    }

                    DesktopCenterMode.CAPTURES -> {
                        PageFlowCapturesScreen(
                            state = state,
                            onRefreshNow = onRefreshCaptures,
                            onTogglePollPaused = onToggleCapturesPollPaused,
                            onBrowseMapCaptures = handleDesktopBrowseMap,
                            onBrowsePartCaptures = handleDesktopBrowsePart,
                            onFollowLiveCaptures = onFollowLiveCaptures,
                            onJumpMiniMapIndex = onJumpMiniMapIndex,
                            onJumpCapturesToLine = handleDesktopJumpLine,
                            onConsumePendingLightboxOpen = onConsumePendingLightboxOpen,
                            loadFrameOcrLines = loadFrameOcrLines,
                            onOpenProjectsBrowser = { showLeftExplorer = true },
                            onToggleSkipFile = onToggleSkipFile,
                            onDismissSkipBanner = onDismissSkipBanner,
                            getCachedFrameBitmap = getCachedFrameBitmap,
                            loadFrameBitmap = loadFrameBitmap,
                            suppressAutoLightbox = true,
                            compactDesktopChrome = true,
                            onFocusedFrameChanged = { f -> focusedFrame = f }
                        )
                    }

                    DesktopCenterMode.SPLIT -> {
                        Column(modifier = Modifier.fillMaxSize()) {
                            // Ultra-slim Live Pipeline & G1-G5 DAG Strip (~60–90dp max)
                            DesktopCompactPipelineDock(
                                detail = detail,
                                isRetryingContinueDag = state.retryingContinueDag,
                                retryContinueStillLocked = state.retryContinueStillLocked,
                                onRetryContinueDag = onRetryContinueDag,
                                onOpenAlerts = {
                                    showRightInspector = true
                                    rightTab = DesktopRightTab.ALERTS
                                },
                                onOpenAlertMapTarget = { tgt -> handleDesktopOpenAlertMap(tgt, state.selectedSessionId) },
                                onOpenAlertPartTarget = { tgt -> handleDesktopOpenAlertPart(tgt, state.selectedSessionId) }
                            )
                            HorizontalDivider(color = MonitorPalette.Border, thickness = 1.dp)
                            // Visual Capture CoverFlow Stage gets ~78-85% of Center Pane height!
                            Box(modifier = Modifier.fillMaxWidth().weight(1f)) {
                                PageFlowCapturesScreen(
                                    state = state,
                                    onRefreshNow = onRefreshCaptures,
                                    onTogglePollPaused = onToggleCapturesPollPaused,
                                    onBrowseMapCaptures = handleDesktopBrowseMap,
                                    onBrowsePartCaptures = handleDesktopBrowsePart,
                                    onFollowLiveCaptures = onFollowLiveCaptures,
                                    onJumpMiniMapIndex = onJumpMiniMapIndex,
                                    onJumpCapturesToLine = handleDesktopJumpLine,
                                    onConsumePendingLightboxOpen = onConsumePendingLightboxOpen,
                                    loadFrameOcrLines = loadFrameOcrLines,
                                    onOpenProjectsBrowser = { showLeftExplorer = true },
                                    onToggleSkipFile = onToggleSkipFile,
                                    onDismissSkipBanner = onDismissSkipBanner,
                                    getCachedFrameBitmap = getCachedFrameBitmap,
                                    loadFrameBitmap = loadFrameBitmap,
                                    suppressAutoLightbox = true,
                                    compactDesktopChrome = true,
                                    onFocusedFrameChanged = { f -> focusedFrame = f }
                                )
                            }
                        }
                    }
                }
            }

            // RIGHT PANE: Side-by-Side Live OCR Inspector & Alerts Feed
            if (showRightInspector) {
                StudioWorkbenchPane(
                    title = if (rightTab == DesktopRightTab.OCR) "OCR" else "ALERTS",
                    badge = if (rightTab == DesktopRightTab.OCR) {
                        focusedFrame?.let { f -> "Pg ${f.pageIndex}" } ?: ""
                    } else {
                        "${sessionNotifications.size}"
                    },
                    accent = if (rightTab == DesktopRightTab.ALERTS && hasCriticalAlert) MonitorPalette.Crimson else MonitorPalette.Sky,
                    icon = if (rightTab == DesktopRightTab.OCR) Icons.Default.Code else Icons.Default.Notifications,
                    headerTrailing = {
                        Row(horizontalArrangement = Arrangement.spacedBy(3.dp), verticalAlignment = Alignment.CenterVertically) {
                            DesktopRightTab.entries.forEach { tab ->
                                val sel = (rightTab == tab)
                                val pillAccent = if (tab == DesktopRightTab.ALERTS && hasCriticalAlert) MonitorPalette.Crimson else MonitorPalette.Sky
                                Box(
                                    modifier = Modifier
                                        .clip(RoundedCornerShape(5.dp))
                                        .background(if (sel) pillAccent.copy(alpha = 0.22f) else MonitorPalette.SurfaceInset)
                                        .border(1.dp, if (sel) pillAccent else MonitorPalette.Border, RoundedCornerShape(5.dp))
                                        .clickable { rightTab = tab }
                                        .padding(horizontal = 6.dp, vertical = 2.dp)
                                ) {
                                    Text(
                                        if (tab == DesktopRightTab.ALERTS && sessionNotifications.isNotEmpty()) "${tab.label} (${sessionNotifications.size})" else tab.label,
                                        color = if (sel) pillAccent else MonitorPalette.TextSecondary,
                                        fontSize = 9.sp,
                                        fontWeight = if (sel) FontWeight.ExtraBold else FontWeight.Medium,
                                        fontFamily = FontFamily.Monospace,
                                        maxLines = 1,
                                        softWrap = false
                                    )
                                }
                            }
                        }
                    },
                    modifier = Modifier
                        .width(rightPaneWidth)
                        .fillMaxHeight()
                ) {
                    when (rightTab) {
                        DesktopRightTab.OCR -> DesktopInlineOcrInspectorPane(
                            frame = focusedFrame,
                            highlightLine = highlightLine ?: state.captureTarget.anchorLine,
                            loadFrameOcrLines = loadFrameOcrLines
                        )

                        DesktopRightTab.ALERTS -> AlertsFeedScreen(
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
                            onOpenAlertMapTarget = handleDesktopOpenAlertMap,
                            onOpenAlertPartTarget = handleDesktopOpenAlertPart,
                            isRetryingContinueDag = state.retryingContinueDag,
                            retryContinueStillLocked = state.retryContinueStillLocked,
                            onRetryContinueDag = onRetryContinueDag,
                            onJumpToSession = onSelectSession,
                            onClearVisibleAlerts = { visible ->
                                if (visible.isNotEmpty()) onClearSessionAlerts(visible)
                                else onClearLocalAlerts()
                            }
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun DesktopStudioNavbar(
    state: MonitorViewModel.MonitorUiState,
    detail: SessionDetail,
    isOverlayRunning: Boolean,
    resolutionTag: String,
    layoutPreference: DisplayLayoutPreference,
    showLeftExplorer: Boolean,
    showRightInspector: Boolean,
    rightTab: DesktopRightTab,
    alertCount: Int,
    hasCriticalAlert: Boolean,
    onSelectSession: (String) -> Unit,
    onToggleLeftExplorer: () -> Unit,
    onToggleRightInspector: () -> Unit,
    onOpenAlertsPane: () -> Unit,
    onCycleLayoutPreference: () -> Unit,
    onToggleHud: () -> Unit,
    onOpenArchitectureDashboard: () -> Unit,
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
            .height(40.dp)
            .background(Color(0xFF0D1117))
            .padding(horizontal = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp)
    ) {
        // Brand Badge + Connection Pill (fixed intrinsic width — never squished!)
        Box(
            modifier = Modifier
                .size(22.dp)
                .clip(RoundedCornerShape(6.dp))
                .background(Brush.linearGradient(listOf(Color(0xFF15294A), Color(0xFF0A1222))))
                .border(1.dp, MonitorPalette.Cyan.copy(alpha = 0.7f), RoundedCornerShape(6.dp)),
            contentAlignment = Alignment.Center
        ) {
            Image(
                painter = painterResource(id = R.drawable.ic_launcher_foreground),
                contentDescription = "Rehydrate",
                modifier = Modifier.size(24.dp)
            )
        }
        Text(
            "Rehydrate",
            color = MonitorPalette.TextPrimary,
            fontSize = 12.5.sp,
            fontWeight = FontWeight.ExtraBold,
            maxLines = 1,
            softWrap = false
        )
        StatusPill(
            text = state.connectionMode.badge,
            color = connColor,
            pulsing = state.connectionMode == ConnectionMode.LIVE_WS
        )

        // Scrollable middle strip: Session selector pills + Pane Toggles (never overflows narrow floating windows!)
        LazyRow(
            modifier = Modifier.weight(1f),
            horizontalArrangement = Arrangement.spacedBy(5.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            items(state.sessions, key = { it.sessionId }) { sess ->
                val selected = sess.sessionId == state.selectedSessionId
                val accent = when {
                    sess.isHalted || sess.isStalled -> MonitorPalette.Crimson
                    sess.isRunning -> MonitorPalette.Emerald
                    else -> MonitorPalette.Cyan
                }
                Row(
                    modifier = Modifier
                        .clip(RoundedCornerShape(6.dp))
                        .background(if (selected) accent.copy(alpha = 0.16f) else MonitorPalette.SurfaceInset)
                        .border(1.dp, if (selected) accent else MonitorPalette.Border, RoundedCornerShape(6.dp))
                        .clickable { onSelectSession(sess.sessionId) }
                        .padding(horizontal = 6.dp, vertical = 3.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    Box(modifier = Modifier.size(5.dp).clip(CircleShape).background(accent))
                    Text(
                        "${sess.name} ${sess.overallCompletionPct.roundToInt()}%",
                        color = if (selected) MonitorPalette.TextPrimary else MonitorPalette.TextSecondary,
                        fontSize = 9.5.sp,
                        fontWeight = if (selected) FontWeight.Bold else FontWeight.Medium,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 1,
                        softWrap = false
                    )
                }
            }

            item(key = "toggle_explorer") {
                NavbarPanePill(
                    label = "Explorer",
                    icon = Icons.Default.FolderOpen,
                    active = showLeftExplorer,
                    accent = MonitorPalette.Violet,
                    onClick = onToggleLeftExplorer
                )
            }
            item(key = "toggle_right") {
                NavbarPanePill(
                    label = if (rightTab == DesktopRightTab.OCR) "OCR" else "Alerts",
                    icon = if (rightTab == DesktopRightTab.OCR) Icons.Default.Code else Icons.Default.Notifications,
                    active = showRightInspector,
                    accent = MonitorPalette.Sky,
                    onClick = onToggleRightInspector
                )
            }
        }

        // Right Status & Quick Actions (compact, never wraps)
        if (hasCriticalAlert || alertCount > 0) {
            Row(
                modifier = Modifier
                    .clip(RoundedCornerShape(6.dp))
                    .background(if (hasCriticalAlert) MonitorPalette.Crimson.copy(alpha = 0.24f) else MonitorPalette.SurfaceInset)
                    .border(1.dp, if (hasCriticalAlert) MonitorPalette.Crimson else MonitorPalette.BorderBright, RoundedCornerShape(6.dp))
                    .clickable { onOpenAlertsPane() }
                    .padding(horizontal = 6.dp, vertical = 3.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(3.dp)
            ) {
                Icon(
                    if (hasCriticalAlert) Icons.Default.Warning else Icons.Default.Notifications,
                    contentDescription = "Alerts",
                    tint = if (hasCriticalAlert) Color(0xFFFCA5A5) else MonitorPalette.Sky,
                    modifier = Modifier.size(11.dp)
                )
                Text(
                    when {
                        detail.isHalted -> "HALT ($alertCount)"
                        detail.isStalled -> "STALL ($alertCount)"
                        else -> "$alertCount"
                    },
                    color = if (hasCriticalAlert) Color(0xFFFECACA) else MonitorPalette.TextSecondary,
                    fontSize = 9.5.sp,
                    fontWeight = FontWeight.ExtraBold,
                    fontFamily = FontFamily.Monospace,
                    maxLines = 1,
                    softWrap = false
                )
            }
        }

        if (detail.lineLabel.isNotBlank()) {
            Box(
                modifier = Modifier
                    .clip(RoundedCornerShape(6.dp))
                    .background(MonitorPalette.Emerald.copy(alpha = 0.12f))
                    .border(1.dp, MonitorPalette.Emerald.copy(alpha = 0.4f), RoundedCornerShape(6.dp))
                    .padding(horizontal = 6.dp, vertical = 3.dp)
            ) {
                Text(
                    detail.lineLabel,
                    color = MonitorPalette.Emerald,
                    fontSize = 9.5.sp,
                    fontWeight = FontWeight.Bold,
                    fontFamily = FontFamily.Monospace,
                    maxLines = 1,
                    softWrap = false
                )
            }
        }

        Row(
            modifier = Modifier
                .clip(RoundedCornerShape(6.dp))
                .background(MonitorPalette.Cyan.copy(alpha = 0.12f))
                .border(1.dp, MonitorPalette.Cyan.copy(alpha = 0.45f), RoundedCornerShape(6.dp))
                .clickable { onCycleLayoutPreference() }
                .padding(horizontal = 6.dp, vertical = 3.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(3.dp)
        ) {
            Icon(Icons.Default.DesktopWindows, contentDescription = "Layout Mode", tint = MonitorPalette.Cyan, modifier = Modifier.size(11.dp))
            Text(
                if (layoutPreference == DisplayLayoutPreference.AUTO) resolutionTag else layoutPreference.shortLabel,
                color = MonitorPalette.Cyan,
                fontSize = 9.sp,
                fontWeight = FontWeight.Bold,
                fontFamily = FontFamily.Monospace,
                maxLines = 1,
                softWrap = false
            )
        }

        Row(
            modifier = Modifier
                .clip(RoundedCornerShape(6.dp))
                .background(MonitorPalette.Sky.copy(alpha = 0.14f))
                .border(1.dp, MonitorPalette.Sky.copy(alpha = 0.55f), RoundedCornerShape(6.dp))
                .clickable { onOpenArchitectureDashboard() }
                .padding(horizontal = 6.dp, vertical = 3.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(3.dp)
        ) {
            Icon(Icons.Default.AccountTree, contentDescription = "Architecture Dashboard", tint = MonitorPalette.Sky, modifier = Modifier.size(11.dp))
            Text("Arch", color = MonitorPalette.Sky, fontSize = 9.sp, fontWeight = FontWeight.ExtraBold, fontFamily = FontFamily.Monospace, maxLines = 1, softWrap = false)
        }

        Row(
            modifier = Modifier
                .clip(RoundedCornerShape(6.dp))
                .background(if (isOverlayRunning) MonitorPalette.Emerald.copy(alpha = 0.16f) else MonitorPalette.SurfaceInset)
                .border(1.dp, if (isOverlayRunning) MonitorPalette.Emerald else MonitorPalette.Border, RoundedCornerShape(6.dp))
                .clickable { onToggleHud() }
                .padding(horizontal = 5.dp, vertical = 3.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(2.dp)
        ) {
            Icon(Icons.Default.Layers, contentDescription = "HUD", tint = if (isOverlayRunning) MonitorPalette.Emerald else MonitorPalette.TextSecondary, modifier = Modifier.size(11.dp))
            Text("HUD", color = if (isOverlayRunning) MonitorPalette.Emerald else MonitorPalette.TextSecondary, fontSize = 9.sp, fontWeight = FontWeight.Bold, fontFamily = FontFamily.Monospace, maxLines = 1, softWrap = false)
        }

        IconButton(onClick = onRefresh, modifier = Modifier.size(24.dp)) {
            if (state.isRefreshing) {
                CircularProgressIndicator(modifier = Modifier.size(11.dp), strokeWidth = 1.8.dp, color = MonitorPalette.Cyan)
            } else {
                Icon(Icons.Default.Refresh, contentDescription = "Refresh", tint = MonitorPalette.TextSecondary, modifier = Modifier.size(14.dp))
            }
        }
        IconButton(onClick = onOpenSettings, modifier = Modifier.size(24.dp)) {
            Icon(Icons.Default.Settings, contentDescription = "Settings", tint = MonitorPalette.TextSecondary, modifier = Modifier.size(14.dp))
        }
    }
}

@Composable
private fun NavbarPanePill(
    label: String,
    icon: ImageVector,
    active: Boolean,
    accent: Color,
    onClick: () -> Unit
) {
    Row(
        modifier = Modifier
            .clip(RoundedCornerShape(6.dp))
            .background(if (active) accent.copy(alpha = 0.18f) else MonitorPalette.SurfaceInset)
            .border(1.dp, if (active) accent.copy(alpha = 0.65f) else MonitorPalette.Border, RoundedCornerShape(6.dp))
            .clickable { onClick() }
            .padding(horizontal = 6.dp, vertical = 3.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(3.dp)
    ) {
        Icon(icon, contentDescription = null, tint = if (active) accent else MonitorPalette.TextMuted, modifier = Modifier.size(11.dp))
        Text(
            label,
            color = if (active) accent else MonitorPalette.TextSecondary,
            fontSize = 9.5.sp,
            fontWeight = if (active) FontWeight.Bold else FontWeight.Medium,
            fontFamily = FontFamily.Monospace,
            maxLines = 1,
            softWrap = false
        )
    }
}

/**
 * Framed Web-UI-style Studio Pane with a strictly fixed 32dp header so headers can NEVER wrap
 * or steal height from the pane body.
 */
@Composable
private fun StudioWorkbenchPane(
    title: String,
    badge: String,
    accent: Color,
    icon: ImageVector,
    modifier: Modifier = Modifier,
    headerTrailing: @Composable RowScope.() -> Unit = {},
    content: @Composable BoxScope.() -> Unit
) {
    Column(
        modifier = modifier
            .clip(RoundedCornerShape(9.dp))
            .background(MonitorPalette.Surface)
            .border(1.dp, MonitorPalette.Border, RoundedCornerShape(9.dp))
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .height(32.dp)
                .background(Color(0xFF0D131F))
                .padding(horizontal = 8.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(5.dp),
                modifier = Modifier.weight(1f).padding(end = 6.dp)
            ) {
                Icon(icon, contentDescription = null, tint = accent, modifier = Modifier.size(12.dp))
                Text(
                    title,
                    color = MonitorPalette.TextPrimary,
                    fontSize = 10.sp,
                    fontWeight = FontWeight.ExtraBold,
                    fontFamily = FontFamily.Monospace,
                    maxLines = 1,
                    softWrap = false,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f, fill = false)
                )
                if (badge.isNotBlank()) {
                    Box(
                        modifier = Modifier
                            .clip(RoundedCornerShape(4.dp))
                            .background(accent.copy(alpha = 0.16f))
                            .border(1.dp, accent.copy(alpha = 0.4f), RoundedCornerShape(4.dp))
                            .padding(horizontal = 4.dp, vertical = 1.dp)
                    ) {
                        Text(
                            badge,
                            color = accent,
                            fontSize = 8.5.sp,
                            fontWeight = FontWeight.Bold,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            softWrap = false
                        )
                    }
                }
            }
            Row(verticalAlignment = Alignment.CenterVertically, content = headerTrailing)
        }
        HorizontalDivider(color = MonitorPalette.Border, thickness = 1.dp)
        Box(modifier = Modifier.fillMaxWidth().weight(1f), content = content)
    }
}

/**
 * Compact Web-UI-style Explorer Sidebar Pane built specifically for Desktop 3-Pane width (235-345dp):
 * avoids cramped 4-column phone stat grids and keeps Bundles, `_map.md` + `Go L#`, Parts, and Files
 * razor-sharp with zero text wrapping glitches.
 */
@Composable
private fun DesktopExplorerPane(
    state: MonitorViewModel.MonitorUiState,
    onSelectProject: (String) -> Unit,
    onSelectPart: (String) -> Unit,
    onSelectFileStatusFilter: (String) -> Unit,
    onBrowseMapCaptures: (String, String, String) -> Unit,
    onBrowseMapAtLine: (String, String, String, Int?, Int?) -> Unit,
    onBrowsePartCaptures: (String, String, String, Int?) -> Unit,
    onToggleSkipFile: (String, String, Int, Boolean, String, String, Int) -> Unit
) {
    val tree = state.projectsTree
    val bundles = tree.bundles
    val selectedBundle = remember(bundles, state.selectedBundleId, tree.activeBundleId) {
        bundles.firstOrNull { it.bundleId == state.selectedBundleId }
            ?: bundles.firstOrNull { tree.activeBundleId.isNotBlank() && it.bundleId == tree.activeBundleId }
            ?: bundles.firstOrNull { it.isActiveInSession }
            ?: bundles.firstOrNull()
    }
    val parts = selectedBundle?.parts.orEmpty()
    val selectedPart = remember(parts, state.selectedPartKey, tree.activeProjectId) {
        parts.firstOrNull { it.stableKey == state.selectedPartKey }
            ?: parts.firstOrNull { tree.activeProjectId.isNotBlank() && it.projectId == tree.activeProjectId }
            ?: parts.firstOrNull { it.isActiveInSession }
            ?: parts.firstOrNull()
    }

    var mapLineInput by remember(selectedBundle?.bundleId) { mutableStateOf("") }
    var fileQuery by remember(selectedPart?.stableKey) { mutableStateOf("") }

    val filteredFiles = remember(selectedPart?.files, fileQuery, state.fileStatusFilter) {
        val raw = selectedPart?.files.orEmpty()
        val byStatus = when (state.fileStatusFilter) {
            "matched" -> raw.filter { it.verificationStatus.equals("matched", ignoreCase = true) || it.accuracyPct >= 99.5 }
            "mismatch" -> raw.filter { it.mismatchReasons.isNotEmpty() || it.verificationStatus.equals("mismatch", ignoreCase = true) }
            "skipped" -> raw.filter { it.skipped }
            else -> raw
        }
        val q = fileQuery.trim().lowercase()
        if (q.isEmpty()) byStatus
        else byStatus.filter {
            it.fileName.lowercase().contains(q) || it.filePath.lowercase().contains(q) || it.startLine.toString().contains(q)
        }
    }

    LazyColumn(
        modifier = Modifier.fillMaxSize().background(MonitorPalette.SurfaceInset),
        contentPadding = PaddingValues(6.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp)
    ) {
        // 1. Compact Bundle Selector Cards
        if (bundles.isEmpty()) {
            item(key = "empty_bundles") {
                Text(
                    if (state.isLoadingProjectsTree) "Loading session projects..." else "No projects hydrated in this session yet.",
                    color = MonitorPalette.TextMuted,
                    fontSize = 10.sp,
                    fontFamily = FontFamily.Monospace,
                    modifier = Modifier.padding(8.dp)
                )
            }
        } else {
            item(key = "bundles_hdr") {
                Text(
                    "BUNDLES (${bundles.size})",
                    color = MonitorPalette.TextMuted,
                    fontSize = 9.sp,
                    fontWeight = FontWeight.ExtraBold,
                    fontFamily = FontFamily.Monospace
                )
            }
            items(bundles, key = { it.bundleId }) { b ->
                val isSel = selectedBundle?.bundleId == b.bundleId
                val accent = if (b.isActiveInSession) MonitorPalette.Emerald else MonitorPalette.Cyan
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(7.dp))
                        .background(if (isSel) accent.copy(alpha = 0.14f) else MonitorPalette.Surface)
                        .border(1.dp, if (isSel) accent else MonitorPalette.Border, RoundedCornerShape(7.dp))
                        .clickable { onSelectProject(b.bundleId) }
                        .padding(horizontal = 8.dp, vertical = 6.dp),
                    verticalArrangement = Arrangement.spacedBy(2.dp)
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            b.bundleName,
                            color = MonitorPalette.TextPrimary,
                            fontSize = 11.sp,
                            fontWeight = FontWeight.Bold,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f).padding(end = 6.dp)
                        )
                        Text(
                            "${b.overallPct.roundToInt()}%",
                            color = accent,
                            fontSize = 10.sp,
                            fontWeight = FontWeight.ExtraBold,
                            fontFamily = FontFamily.Monospace
                        )
                    }
                    Text(
                        "${b.completedParts}/${b.totalParts} pts · ${fmtNum(b.totalFiles)}f · ${fmtNum(b.totalPartFrames)}p + ${fmtNum(b.mapFramesCount)}m",
                        color = MonitorPalette.TextSecondary,
                        fontSize = 9.sp,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
            }
        }

        // 2. Selected Bundle's `_map.md` Card + Direct `Go L#` Line Jump
        if (selectedBundle != null) {
            item(key = "map_card_${selectedBundle.bundleId}") {
                val mf = selectedBundle.mapFile
                val mapTitle = mf.mapFileName.ifBlank { "${selectedBundle.bundleName}_map.md" }
                val triggerMapJump: () -> Unit = {
                    val ln = mapLineInput.trim().toIntOrNull()
                    if (ln != null && ln > 0) {
                        onBrowseMapAtLine(
                            mf.bundleId.ifBlank { selectedBundle.bundleId },
                            mapTitle,
                            "$mapTitle · L${fmtNum(ln)}",
                            ln,
                            null
                        )
                    }
                }
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(7.dp))
                        .background(MonitorPalette.Amber.copy(alpha = 0.10f))
                        .border(1.dp, MonitorPalette.Amber.copy(alpha = 0.5f), RoundedCornerShape(7.dp))
                        .padding(7.dp),
                    verticalArrangement = Arrangement.spacedBy(5.dp)
                ) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clickable {
                                onBrowseMapCaptures(
                                    mf.bundleId.ifBlank { selectedBundle.bundleId },
                                    mapTitle,
                                    mapTitle
                                )
                            },
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Row(
                            modifier = Modifier.weight(1f).padding(end = 6.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(5.dp)
                        ) {
                            Icon(Icons.Default.Map, contentDescription = null, tint = MonitorPalette.Amber, modifier = Modifier.size(13.dp))
                            Column {
                                Text(
                                    mapTitle,
                                    color = Color(0xFFFEF3C7),
                                    fontSize = 10.sp,
                                    fontWeight = FontWeight.Bold,
                                    fontFamily = FontFamily.Monospace,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis
                                )
                                Text(
                                    "${fmtNum(mf.mapFramesCount)} pg${if (mf.mapEofTotalLines > 0) " · ${fmtNum(mf.mapEofTotalLines)}L" else ""}",
                                    color = MonitorPalette.Amber,
                                    fontSize = 8.5.sp,
                                    fontFamily = FontFamily.Monospace
                                )
                            }
                        }
                        Text(
                            "View →",
                            color = MonitorPalette.Amber,
                            fontSize = 9.5.sp,
                            fontWeight = FontWeight.ExtraBold,
                            fontFamily = FontFamily.Monospace
                        )
                    }

                    // Slim 28dp Go-to-Line input for `_map.md`
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(5.dp)
                    ) {
                        CompactDarkInput(
                            value = mapLineInput,
                            onValueChange = { mapLineInput = it.filter { ch -> ch.isDigit() } },
                            placeholder = "Map line # (e.g. 1344)",
                            accent = MonitorPalette.Amber,
                            numericOnly = true,
                            onGo = triggerMapJump,
                            modifier = Modifier.weight(1f)
                        )
                        val canGo = mapLineInput.toIntOrNull()?.let { it > 0 } == true
                        Box(
                            modifier = Modifier
                                .clip(RoundedCornerShape(5.dp))
                                .background(if (canGo) MonitorPalette.Amber.copy(alpha = 0.25f) else MonitorPalette.Surface)
                                .border(1.dp, if (canGo) MonitorPalette.Amber else MonitorPalette.Border, RoundedCornerShape(5.dp))
                                .clickable(enabled = canGo) { triggerMapJump() }
                                .padding(horizontal = 7.dp, vertical = 5.dp)
                        ) {
                            Text(
                                "Go L#",
                                color = if (canGo) Color(0xFFFDE68A) else MonitorPalette.TextMuted,
                                fontSize = 9.sp,
                                fontWeight = FontWeight.ExtraBold,
                                fontFamily = FontFamily.Monospace
                            )
                        }
                    }
                }
            }

            // 3. Parts Selector Strip
            if (parts.isNotEmpty()) {
                item(key = "parts_strip_${selectedBundle.bundleId}") {
                    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(
                            "PARTS (${parts.size})",
                            color = MonitorPalette.TextMuted,
                            fontSize = 9.sp,
                            fontWeight = FontWeight.ExtraBold,
                            fontFamily = FontFamily.Monospace
                        )
                        LazyRow(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                            items(parts, key = { it.stableKey }) { pt ->
                                val sel = selectedPart?.stableKey == pt.stableKey
                                val pCol = if (pt.isActiveInSession) MonitorPalette.Emerald else MonitorPalette.Violet
                                Row(
                                    modifier = Modifier
                                        .clip(RoundedCornerShape(6.dp))
                                        .background(if (sel) pCol.copy(alpha = 0.22f) else MonitorPalette.Surface)
                                        .border(1.dp, if (sel) pCol else MonitorPalette.Border, RoundedCornerShape(6.dp))
                                        .clickable {
                                            onSelectPart(pt.stableKey)
                                            onBrowsePartCaptures(
                                                pt.projectId,
                                                selectedBundle.bundleId,
                                                pt.partFileName.ifBlank { "Part ${pt.partNumber}" },
                                                null
                                            )
                                        }
                                        .padding(horizontal = 7.dp, vertical = 4.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(4.dp)
                                ) {
                                    Text(
                                        "Pt ${pt.partNumber}",
                                        color = if (sel) pCol else MonitorPalette.TextPrimary,
                                        fontSize = 9.5.sp,
                                        fontWeight = FontWeight.Bold,
                                        fontFamily = FontFamily.Monospace
                                    )
                                    Text(
                                        "${pt.frameCount}f",
                                        color = MonitorPalette.TextMuted,
                                        fontSize = 8.5.sp,
                                        fontFamily = FontFamily.Monospace
                                    )
                                }
                            }
                        }
                    }
                }
            }

            // 4. Filterable Files List for Selected Part
            if (selectedPart != null) {
                item(key = "files_filter_${selectedPart.stableKey}") {
                    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text(
                                "FILES (${filteredFiles.size}/${selectedPart.files.size})",
                                color = MonitorPalette.TextMuted,
                                fontSize = 9.sp,
                                fontWeight = FontWeight.ExtraBold,
                                fontFamily = FontFamily.Monospace
                            )
                            Text(
                                "Pt ${selectedPart.partNumber} Captures →",
                                color = MonitorPalette.Cyan,
                                fontSize = 9.sp,
                                fontWeight = FontWeight.Bold,
                                fontFamily = FontFamily.Monospace,
                                modifier = Modifier.clickable {
                                    onBrowsePartCaptures(
                                        selectedPart.projectId,
                                        selectedBundle.bundleId,
                                        selectedPart.partFileName.ifBlank { "Part ${selectedPart.partNumber}" },
                                        null
                                    )
                                }
                            )
                        }
                        CompactDarkInput(
                            value = fileQuery,
                            onValueChange = { fileQuery = it },
                            placeholder = "Filter files or line #...",
                            accent = MonitorPalette.Cyan,
                            modifier = Modifier.fillMaxWidth()
                        )
                        Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                            listOf("all" to "All", "matched" to "OK", "mismatch" to "Err", "skipped" to "Skip").forEach { (k, lbl) ->
                                val sel = state.fileStatusFilter == k
                                Box(
                                    modifier = Modifier
                                        .clip(RoundedCornerShape(4.dp))
                                        .background(if (sel) MonitorPalette.Sky.copy(alpha = 0.22f) else MonitorPalette.Surface)
                                        .border(1.dp, if (sel) MonitorPalette.Sky else MonitorPalette.Border, RoundedCornerShape(4.dp))
                                        .clickable { onSelectFileStatusFilter(k) }
                                        .padding(horizontal = 6.dp, vertical = 2.dp)
                                ) {
                                    Text(lbl, color = if (sel) MonitorPalette.Sky else MonitorPalette.TextMuted, fontSize = 8.5.sp, fontWeight = FontWeight.Bold, fontFamily = FontFamily.Monospace)
                                }
                            }
                        }
                    }
                }

                items(filteredFiles.take(150), key = { it.stableKey }) { f ->
                    val statusCol = when {
                        f.skipped -> MonitorPalette.Amber
                        f.mismatchReasons.isNotEmpty() -> MonitorPalette.Crimson
                        f.accuracyPct >= 99.5 || f.verificationStatus.equals("matched", ignoreCase = true) -> MonitorPalette.Emerald
                        f.isActive -> MonitorPalette.Cyan
                        else -> MonitorPalette.TextMuted
                    }
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(6.dp))
                            .background(if (f.isActive) MonitorPalette.Cyan.copy(alpha = 0.12f) else MonitorPalette.Surface)
                            .border(1.dp, if (f.isActive) MonitorPalette.Cyan.copy(alpha = 0.55f) else MonitorPalette.Border, RoundedCornerShape(6.dp))
                            .clickable {
                                onBrowsePartCaptures(
                                    selectedPart.projectId,
                                    selectedBundle.bundleId,
                                    "${f.fileName} (L${f.startLine})",
                                    f.startLine.takeIf { it > 0 }
                                )
                            }
                            .padding(horizontal = 7.dp, vertical = 5.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Row(
                            modifier = Modifier.weight(1f).padding(end = 4.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(5.dp)
                        ) {
                            Box(modifier = Modifier.size(6.dp).clip(CircleShape).background(statusCol))
                            Column(modifier = Modifier.weight(1f)) {
                                Text(
                                    f.fileName,
                                    color = if (f.skipped) MonitorPalette.TextMuted else MonitorPalette.TextPrimary,
                                    fontSize = 10.sp,
                                    fontWeight = if (f.isActive) FontWeight.Bold else FontWeight.Medium,
                                    fontFamily = FontFamily.Monospace,
                                    textDecoration = if (f.skipped) TextDecoration.LineThrough else TextDecoration.None,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis
                                )
                                Text(
                                    "L${fmtNum(f.startLine)}–${fmtNum(f.endLine)} · ${f.declaredLines}L",
                                    color = MonitorPalette.TextMuted,
                                    fontSize = 8.5.sp,
                                    fontFamily = FontFamily.Monospace,
                                    maxLines = 1
                                )
                            }
                        }
                        IconButton(
                            onClick = {
                                onToggleSkipFile(
                                    f.filePath.ifBlank { f.fileName },
                                    f.fileName,
                                    f.fileNumber,
                                    !f.skipped,
                                    selectedPart.projectId,
                                    selectedBundle.bundleId,
                                    selectedPart.partNumber
                                )
                            },
                            modifier = Modifier.size(22.dp)
                        ) {
                            Icon(
                                imageVector = if (f.skipped) Icons.Default.Replay else Icons.Default.SkipNext,
                                contentDescription = if (f.skipped) "Unskip" else "Skip",
                                tint = if (f.skipped) MonitorPalette.Amber else MonitorPalette.TextMuted,
                                modifier = Modifier.size(13.dp)
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun CompactDarkInput(
    value: String,
    onValueChange: (String) -> Unit,
    placeholder: String,
    accent: Color,
    modifier: Modifier = Modifier,
    numericOnly: Boolean = false,
    onGo: (() -> Unit)? = null
) {
    Box(
        modifier = modifier
            .height(28.dp)
            .clip(RoundedCornerShape(5.dp))
            .background(MonitorPalette.SurfaceInset)
            .border(1.dp, MonitorPalette.BorderBright, RoundedCornerShape(5.dp))
            .padding(horizontal = 7.dp),
        contentAlignment = Alignment.CenterStart
    ) {
        if (value.isEmpty()) {
            Text(
                placeholder,
                color = MonitorPalette.TextMuted,
                fontSize = 9.5.sp,
                fontFamily = FontFamily.Monospace,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
        }
        BasicTextField(
            value = value,
            onValueChange = onValueChange,
            singleLine = true,
            cursorBrush = SolidColor(accent),
            textStyle = TextStyle(
                color = MonitorPalette.TextPrimary,
                fontSize = 10.sp,
                fontFamily = FontFamily.Monospace
            ),
            keyboardOptions = KeyboardOptions(
                keyboardType = if (numericOnly) KeyboardType.Number else KeyboardType.Text,
                imeAction = if (onGo != null) ImeAction.Go else ImeAction.Search
            ),
            keyboardActions = KeyboardActions(onGo = { onGo?.invoke() }),
            modifier = Modifier.fillMaxWidth()
        )
    }
}

@Composable
private fun DesktopCompactPipelineDock(
    detail: SessionDetail,
    isRetryingContinueDag: Boolean = false,
    retryContinueStillLocked: Boolean = false,
    onRetryContinueDag: (String?, String?, Boolean, Boolean) -> Unit = { _, _, _, _ -> },
    onOpenAlerts: () -> Unit,
    onOpenAlertMapTarget: (AlertMapTarget) -> Unit,
    onOpenAlertPartTarget: (AlertPartTarget) -> Unit
) {
    val act = detail.activity
    val isPinHalt = remember(detail) { isPinRelatedSessionHalt(detail) }
    val isUrgent = detail.isHalted || detail.isStalled || isPinHalt
    val accent = when {
        isUrgent -> MonitorPalette.Crimson
        detail.isRunning -> MonitorPalette.Emerald
        else -> MonitorPalette.Cyan
    }
    val (mapTarget, partTarget) = remember(detail) { resolveSessionAlertTargets(detail) }

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .background(if (isUrgent) MonitorPalette.CrimsonSurface.copy(alpha = 0.55f) else Color(0xFF0C121D))
            .padding(horizontal = 8.dp, vertical = 4.dp),
        verticalArrangement = Arrangement.spacedBy(3.dp)
    ) {
        // Row 1 (~22dp): Status pill + Headline + Inline Map/Part jump pills (when urgent) + Alerts/Pct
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
                StatusPill(
                    text = if (detail.isHalted) "HALTED" else if (detail.isStalled) "STALLED" else act.label.uppercase(),
                    color = accent,
                    pulsing = detail.isRunning || isUrgent
                )
                Text(
                    act.headline.ifBlank { "${detail.projectName} · ${detail.partLabel}" },
                    color = MonitorPalette.TextPrimary,
                    fontSize = 10.sp,
                    fontWeight = FontWeight.Bold,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
            }
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                if (isUrgent) {
                    Row(
                        modifier = Modifier
                            .clip(RoundedCornerShape(5.dp))
                            .background(MonitorPalette.Emerald.copy(alpha = if (isRetryingContinueDag) 0.16f else 0.28f))
                            .border(1.dp, MonitorPalette.Emerald.copy(alpha = 0.85f), RoundedCornerShape(5.dp))
                            .clickable(enabled = !isRetryingContinueDag) {
                                onRetryContinueDag(detail.sessionId, detail.projectId, isPinHalt, true)
                            }
                            .padding(horizontal = 6.dp, vertical = 2.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(3.dp)
                    ) {
                        Icon(Icons.Default.PlayArrow, contentDescription = null, tint = Color(0xFFECFDF5), modifier = Modifier.size(11.dp))
                        Text(
                            when {
                                isRetryingContinueDag -> "Continuing..."
                                isPinHalt -> "PIN Resolved · Continue"
                                else -> "Continue DAG"
                            },
                            color = Color(0xFFECFDF5),
                            fontSize = 8.5.sp,
                            fontWeight = FontWeight.ExtraBold,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            softWrap = false
                        )
                    }
                    if (retryContinueStillLocked) {
                        Row(
                            modifier = Modifier
                                .clip(RoundedCornerShape(5.dp))
                                .background(MonitorPalette.Amber.copy(alpha = 0.22f))
                                .border(1.dp, MonitorPalette.Amber.copy(alpha = 0.8f), RoundedCornerShape(5.dp))
                                .clickable(enabled = !isRetryingContinueDag) {
                                    onRetryContinueDag(detail.sessionId, detail.projectId, true, false)
                                }
                                .padding(horizontal = 5.dp, vertical = 2.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text(
                                "Force",
                                color = Color(0xFFFEF3C7),
                                fontSize = 8.5.sp,
                                fontWeight = FontWeight.ExtraBold,
                                fontFamily = FontFamily.Monospace,
                                maxLines = 1,
                                softWrap = false
                            )
                        }
                    }
                }
                if (isUrgent && mapTarget != null) {
                    Row(
                        modifier = Modifier
                            .clip(RoundedCornerShape(5.dp))
                            .background(MonitorPalette.Amber.copy(alpha = 0.20f))
                            .border(1.dp, MonitorPalette.Amber.copy(alpha = 0.75f), RoundedCornerShape(5.dp))
                            .clickable { onOpenAlertMapTarget(mapTarget) }
                            .padding(horizontal = 5.dp, vertical = 2.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(3.dp)
                    ) {
                        Icon(Icons.Default.Map, contentDescription = null, tint = MonitorPalette.Amber, modifier = Modifier.size(10.dp))
                        Text(
                            buildString {
                                append("Map")
                                mapTarget.lineNumber?.let { append(" L${fmtNum(it)}") }
                                    ?: mapTarget.pageIndex?.let { append(" P$it") }
                            },
                            color = Color(0xFFFDE68A),
                            fontSize = 8.5.sp,
                            fontWeight = FontWeight.ExtraBold,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            softWrap = false
                        )
                    }
                }
                if (isUrgent && partTarget != null) {
                    Row(
                        modifier = Modifier
                            .clip(RoundedCornerShape(5.dp))
                            .background(MonitorPalette.Cyan.copy(alpha = 0.18f))
                            .border(1.dp, MonitorPalette.Cyan.copy(alpha = 0.75f), RoundedCornerShape(5.dp))
                            .clickable { onOpenAlertPartTarget(partTarget) }
                            .padding(horizontal = 5.dp, vertical = 2.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(3.dp)
                    ) {
                        Icon(Icons.Default.Description, contentDescription = null, tint = MonitorPalette.Cyan, modifier = Modifier.size(10.dp))
                        Text(
                            buildString {
                                append("Part")
                                partTarget.lineNumber?.let { append(" L${fmtNum(it)}") }
                            },
                            color = Color(0xFFCFFAFE),
                            fontSize = 8.5.sp,
                            fontWeight = FontWeight.ExtraBold,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            softWrap = false
                        )
                    }
                }
                if (isUrgent) {
                    Text(
                        "ALERTS →",
                        color = Color(0xFFFCA5A5),
                        fontSize = 9.sp,
                        fontWeight = FontWeight.ExtraBold,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 1,
                        softWrap = false,
                        modifier = Modifier.clickable { onOpenAlerts() }
                    )
                } else if (act.percent > 0) {
                    Text(
                        "${act.percent}%",
                        color = accent,
                        fontSize = 9.5.sp,
                        fontWeight = FontWeight.ExtraBold,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 1,
                        softWrap = false
                    )
                }
            }
        }

        // Row 2 (~20dp): Ultra-Compact Horizontal G1-G5 DAG Flow Strip (plus concise stall reason inline at end)
        if (detail.dagGroups.isNotEmpty() || isUrgent) {
            val errTxt = if (isUrgent) detail.haltError.ifBlank { detail.stallReason.ifBlank { detail.rootCause } } else ""
            LazyRow(
                horizontalArrangement = Arrangement.spacedBy(4.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                items(detail.dagGroups, key = { it.id }) { grp ->
                    val gCol = when (grp.status.lowercase()) {
                        "running", "active" -> MonitorPalette.Emerald
                        "completed", "done" -> MonitorPalette.Cyan
                        "error", "failed", "halted" -> MonitorPalette.Crimson
                        else -> MonitorPalette.TextMuted
                    }
                    Row(
                        modifier = Modifier
                            .clip(RoundedCornerShape(4.dp))
                            .background(gCol.copy(alpha = if (grp.status.lowercase() in setOf("running", "active")) 0.20f else 0.10f))
                            .border(1.dp, gCol.copy(alpha = 0.55f), RoundedCornerShape(4.dp))
                            .padding(horizontal = 5.dp, vertical = 1.5.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(3.dp)
                    ) {
                        Text(grp.code, color = gCol, fontSize = 8.5.sp, fontWeight = FontWeight.ExtraBold, fontFamily = FontFamily.Monospace, maxLines = 1, softWrap = false)
                        Text(
                            grp.stage.ifBlank { grp.label }.take(22),
                            color = MonitorPalette.TextSecondary,
                            fontSize = 8.sp,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            softWrap = false
                        )
                    }
                }
                if (errTxt.isNotBlank()) {
                    item(key = "dock_err") {
                        Text(
                            "· $errTxt",
                            color = Color(0xFFFECACA),
                            fontSize = 8.5.sp,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            softWrap = false,
                            modifier = Modifier.clickable { onOpenAlerts() }
                        )
                    }
                }
            }
        }
    }
}

/**
 * Side-by-side live OCR text pane synced directly to the currently centered capture image in Desktop Mode.
 */
@Composable
private fun DesktopInlineOcrInspectorPane(
    frame: CapturedFramePreview?,
    highlightLine: Int?,
    loadFrameOcrLines: suspend (CapturedFramePreview) -> FrameOcrLinesResult?
) {
    var ocrResult by remember(frame?.frameId) { mutableStateOf<FrameOcrLinesResult?>(null) }
    var loading by remember(frame?.frameId) { mutableStateOf(false) }
    var searchQuery by remember { mutableStateOf("") }
    val listState = rememberLazyListState()

    LaunchedEffect(frame?.frameId) {
        if (frame == null) {
            ocrResult = null
            loading = false
            return@LaunchedEffect
        }
        loading = true
        ocrResult = loadFrameOcrLines(frame)
        loading = false
    }

    val filteredLines = remember(ocrResult, searchQuery) {
        val all = ocrResult?.lines.orEmpty()
        val q = searchQuery.trim().lowercase()
        if (q.isEmpty()) all
        else all.filter { it.lineNumber.toString().contains(q) || it.text.lowercase().contains(q) }
    }

    LaunchedEffect(filteredLines.size, highlightLine, frame?.frameId) {
        val tgt = highlightLine ?: return@LaunchedEffect
        if (tgt > 0 && searchQuery.isBlank() && filteredLines.isNotEmpty()) {
            val idx = filteredLines.indexOfFirst { it.lineNumber >= tgt }
            if (idx >= 0) {
                listState.scrollToItem((idx - 3).coerceAtLeast(0))
            }
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(MonitorPalette.SurfaceInset)
    ) {
        if (frame != null) {
            val accent = if (frame.isMapFrame) MonitorPalette.Amber else MonitorPalette.Cyan
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(MonitorPalette.Surface)
                    .padding(horizontal = 8.dp, vertical = 5.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column(modifier = Modifier.weight(1f).padding(end = 6.dp)) {
                    Text(
                        buildString {
                            append(if (frame.isMapFrame) "MAP Pg ${frame.pageIndex}" else "Part Pg ${frame.pageIndex}")
                            if (frame.topLine > 0 && frame.bottomLine >= frame.topLine) {
                                append(" · L${fmtNum(frame.topLine)}–L${fmtNum(frame.bottomLine)}")
                            }
                        },
                        color = accent,
                        fontSize = 10.sp,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                    Text(
                        frame.frameId,
                        color = MonitorPalette.TextMuted,
                        fontSize = 8.5.sp,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
                Text(
                    if (loading) "..." else "${filteredLines.size} ln",
                    color = MonitorPalette.TextSecondary,
                    fontSize = 9.sp,
                    fontFamily = FontFamily.Monospace,
                    maxLines = 1,
                    softWrap = false
                )
            }

            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 7.dp, vertical = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(5.dp)
            ) {
                Icon(Icons.Default.Search, contentDescription = null, tint = MonitorPalette.TextMuted, modifier = Modifier.size(13.dp))
                CompactDarkInput(
                    value = searchQuery,
                    onValueChange = { searchQuery = it },
                    placeholder = "Filter OCR lines by # or text...",
                    accent = accent,
                    modifier = Modifier.weight(1f)
                )
            }
            HorizontalDivider(color = MonitorPalette.Border, thickness = 1.dp)
        }

        when {
            frame == null -> Box(modifier = Modifier.fillMaxSize().padding(14.dp), contentAlignment = Alignment.Center) {
                Text(
                    "Select a map or part capture in the Center Pane to inspect OCR lines side-by-side.",
                    color = MonitorPalette.TextMuted,
                    fontSize = 10.sp,
                    fontFamily = FontFamily.Monospace
                )
            }

            loading -> Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(color = MonitorPalette.Sky, modifier = Modifier.size(20.dp), strokeWidth = 2.dp)
            }

            filteredLines.isEmpty() -> Box(modifier = Modifier.fillMaxSize().padding(14.dp), contentAlignment = Alignment.Center) {
                Text(
                    if (searchQuery.isNotBlank()) "No OCR lines match \"$searchQuery\"."
                    else "No OCR lines stored for this frame yet.",
                    color = MonitorPalette.TextMuted,
                    fontSize = 10.sp,
                    fontFamily = FontFamily.Monospace
                )
            }

            else -> LazyColumn(
                state = listState,
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(vertical = 3.dp)
            ) {
                items(filteredLines, key = { it.lineNumber }) { ln ->
                    val isTarget = highlightLine != null && ln.lineNumber == highlightLine
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .background(if (isTarget) MonitorPalette.Amber.copy(alpha = 0.24f) else Color.Transparent)
                            .padding(horizontal = 7.dp, vertical = 1.5.dp),
                        verticalAlignment = Alignment.Top
                    ) {
                        Text(
                            ln.lineNumber.toString().padStart(5, ' '),
                            color = if (isTarget) Color(0xFFFDE68A) else MonitorPalette.TextMuted,
                            fontSize = 9.5.sp,
                            fontWeight = if (isTarget) FontWeight.ExtraBold else FontWeight.Normal,
                            fontFamily = FontFamily.Monospace,
                            modifier = Modifier.width(38.dp)
                        )
                        Text(
                            ln.text.ifEmpty { " " },
                            color = if (isTarget) Color.White else MonitorPalette.TextPrimary,
                            fontSize = 10.sp,
                            fontFamily = FontFamily.Monospace,
                            lineHeight = 13.5.sp,
                            modifier = Modifier.weight(1f)
                        )
                    }
                }
            }
        }
    }
}
