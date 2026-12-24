package com.matrixcapture.app.monitor

import android.graphics.Bitmap
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Bolt
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.ChevronRight
import androidx.compose.material.icons.filled.Code
import androidx.compose.material.icons.filled.DeleteSweep
import androidx.compose.material.icons.filled.Description
import androidx.compose.material.icons.filled.ExpandMore
import androidx.compose.material.icons.filled.FolderOpen
import androidx.compose.material.icons.filled.Layers
import androidx.compose.material.icons.filled.Map
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material.icons.filled.PhotoLibrary
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.text.NumberFormat
import java.util.Locale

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
fun SmallFlingMonitorTheme(content: @Composable () -> Unit) {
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
fun SmallFlingMonitorApp(
    state: MonitorViewModel.MonitorUiState,
    isOverlayRunning: Boolean,
    onSelectTab: (MonitorTab) -> Unit,
    onSelectSession: (String) -> Unit,
    onSelectAlertFilter: (String) -> Unit,
    onRefresh: () -> Unit,
    onRefreshCaptures: () -> Unit,
    onToggleCapturesPollPaused: () -> Unit,
    onBrowseMapCaptures: (String, String, String) -> Unit,
    onBrowsePartCaptures: (String, String, String, Int?) -> Unit,
    onFollowLiveCaptures: () -> Unit,
    onJumpMiniMapIndex: (Int) -> Unit,
    onRefreshProjectsTree: () -> Unit,
    getCachedFrameBitmap: (String, Boolean) -> Bitmap?,
    loadFrameBitmap: suspend (String, String, Boolean) -> Bitmap?,
    onClearLocalAlerts: () -> Unit,
    onSaveCustomHost: (String) -> Unit,
    onTestCustomHost: (String) -> Unit,
    onToggleOverlayHud: () -> Unit
) {
    var showSettings by remember { mutableStateOf(false) }

    val stallCount = remember(state.notifications) {
        state.notifications.count { it.eventKind == "stall" || it.eventKind == "pipeline_halted" }
    }
    val hasCriticalAlert = state.haltedSessionCount > 0 || state.stalledSessionCount > 0 || stallCount > 0
    val textHealthAlert = state.selectedSession.textCaptureHealth.status == "not_capturing"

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
                    onToggleHud = onToggleOverlayHud,
                    onRefresh = onRefresh,
                    onOpenSettings = { showSettings = true }
                )
                SessionSwitcherBar(
                    sessions = state.sessions,
                    selectedSessionId = state.selectedSessionId,
                    activeCount = state.activeSessionCount,
                    runningCount = state.runningSessionCount,
                    stalledCount = state.stalledSessionCount,
                    onSelectSession = onSelectSession
                )
                HorizontalDivider(color = MonitorPalette.Border, thickness = 1.dp)
            }
        },
        bottomBar = {
            NavigationBar(
                containerColor = MonitorPalette.Surface,
                tonalElevation = 0.dp
            ) {
                NavigationBarItem(
                    selected = state.activeTab == MonitorTab.LIVE,
                    onClick = { onSelectTab(MonitorTab.LIVE) },
                    icon = { Icon(Icons.Default.Bolt, contentDescription = "Live Status") },
                    label = { Text("Live", fontSize = 11.sp, fontWeight = FontWeight.SemiBold) },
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
                                }
                            }
                        ) {
                            Icon(Icons.Default.PhotoLibrary, contentDescription = "Image Captures")
                        }
                    },
                    label = { Text("Captures", fontSize = 11.sp, fontWeight = FontWeight.SemiBold) },
                    colors = navItemColors()
                )
                NavigationBarItem(
                    selected = state.activeTab == MonitorTab.ALERTS,
                    onClick = { onSelectTab(MonitorTab.ALERTS) },
                    icon = {
                        BadgedBox(
                            badge = {
                                if (state.stalledSessionCount > 0 || state.haltedSessionCount > 0 || state.notifications.isNotEmpty()) {
                                    Badge(
                                        containerColor = if (hasCriticalAlert) {
                                            MonitorPalette.Crimson
                                        } else {
                                            MonitorPalette.Cyan
                                        },
                                        contentColor = if (hasCriticalAlert) Color.White else Color.Black
                                    ) {
                                        Text("${state.notifications.size.coerceAtMost(99)}", fontSize = 9.sp, fontWeight = FontWeight.Bold)
                                    }
                                }
                            }
                        ) {
                            Icon(Icons.Default.Notifications, contentDescription = "Alerts")
                        }
                    },
                    label = { Text("Alerts", fontSize = 11.sp, fontWeight = FontWeight.SemiBold) },
                    colors = navItemColors()
                )
                NavigationBarItem(
                    selected = state.activeTab == MonitorTab.MAP_FILES,
                    onClick = { onSelectTab(MonitorTab.MAP_FILES) },
                    icon = { Icon(Icons.Default.FolderOpen, contentDescription = "Projects & Map") },
                    label = {
                        val bCnt = state.projectsTree.bundles.size
                        Text(
                            if (bCnt > 0) "Projects ($bCnt)" else "Projects",
                            fontSize = 11.sp,
                            fontWeight = FontWeight.SemiBold
                        )
                    },
                    colors = navItemColors()
                )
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
                    onOpenCaptures = { onSelectTab(MonitorTab.CAPTURES) },
                    onOpenMapCaptures = {
                        val d = state.selectedSession
                        val bid = d.bundleId.ifBlank { d.mapInfo.bundleId }
                        val mfn = d.mapInfo.mapFileName.ifBlank { "${d.projectName}_map.md" }
                        onBrowseMapCaptures(bid, mfn, mfn)
                    },
                    onOpenAlerts = { onSelectTab(MonitorTab.ALERTS) },
                    onOpenMapFiles = { onSelectTab(MonitorTab.MAP_FILES) }
                )
                MonitorTab.CAPTURES -> PageFlowCapturesScreen(
                    state = state,
                    onRefreshNow = onRefreshCaptures,
                    onTogglePollPaused = onToggleCapturesPollPaused,
                    onBrowseMapCaptures = onBrowseMapCaptures,
                    onBrowsePartCaptures = onBrowsePartCaptures,
                    onFollowLiveCaptures = onFollowLiveCaptures,
                    onJumpMiniMapIndex = onJumpMiniMapIndex,
                    onOpenProjectsBrowser = { onSelectTab(MonitorTab.MAP_FILES) },
                    getCachedFrameBitmap = getCachedFrameBitmap,
                    loadFrameBitmap = loadFrameBitmap
                )
                MonitorTab.ALERTS -> AlertsFeedScreen(
                    notifications = state.notifications,
                    activeFilter = state.alertFilter,
                    onSelectFilter = onSelectAlertFilter,
                    onJumpToSession = { sid ->
                        onSelectSession(sid)
                        onSelectTab(MonitorTab.LIVE)
                    },
                    onClearLocal = onClearLocalAlerts
                )
                MonitorTab.MAP_FILES -> ProjectsBrowserScreen(
                    state = state,
                    onRefreshTree = onRefreshProjectsTree,
                    onBrowseMapCaptures = onBrowseMapCaptures,
                    onBrowsePartCaptures = onBrowsePartCaptures
                )
            }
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
    onToggleHud: () -> Unit,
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
            .padding(horizontal = 12.dp, vertical = 10.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(modifier = Modifier.weight(1f).padding(end = 4.dp)) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(5.dp)
            ) {
                Text(
                    "SMALL FLING MONITOR",
                    color = MonitorPalette.TextPrimary,
                    fontSize = 11.5.sp,
                    fontWeight = FontWeight.ExtraBold,
                    fontFamily = FontFamily.Monospace,
                    letterSpacing = 0.1.sp,
                    maxLines = 1,
                    softWrap = false
                )
                StatusPill(
                    text = state.connectionMode.badge,
                    color = connColor,
                    pulsing = state.connectionMode == ConnectionMode.LIVE_WS
                )
            }
            val subText = buildString {
                val nSess = maxOf(state.activeSessionCount, state.sessions.size)
                append("$nSess Session${if (nSess == 1) "" else "s"}")
                if (state.haltedSessionCount > 0) append(" · ⛔ ${state.haltedSessionCount} Halted")
                if (state.runningSessionCount > 0) append(" · ${state.runningSessionCount} Live")
                if (state.stalledSessionCount > state.haltedSessionCount) append(" · ${state.stalledSessionCount - state.haltedSessionCount} Stalled")
                if (state.lastSyncLabel.isNotBlank()) append(" · ${state.lastSyncLabel}")
            }
            Text(
                subText,
                color = if (state.haltedSessionCount > 0 || state.stalledSessionCount > 0) MonitorPalette.Crimson else MonitorPalette.TextSecondary,
                fontSize = 10.sp,
                fontFamily = FontFamily.Monospace,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
        }

        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            // One-tap refined Floating HUD toggle
            Row(
                modifier = Modifier
                    .clip(RoundedCornerShape(8.dp))
                    .background(if (isOverlayRunning) MonitorPalette.Emerald.copy(alpha = 0.18f) else MonitorPalette.SurfaceInset)
                    .border(
                        1.dp,
                        if (isOverlayRunning) MonitorPalette.Emerald else MonitorPalette.BorderBright,
                        RoundedCornerShape(8.dp)
                    )
                    .clickable { onToggleHud() }
                    .padding(horizontal = 8.dp, vertical = 5.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                Icon(
                    Icons.Default.Layers,
                    contentDescription = if (isOverlayRunning) "Stop Floating HUD" else "Launch Floating HUD",
                    tint = if (isOverlayRunning) MonitorPalette.Emerald else MonitorPalette.Cyan,
                    modifier = Modifier.size(14.dp)
                )
                Text(
                    if (isOverlayRunning) "HUD ON" else "HUD",
                    color = if (isOverlayRunning) MonitorPalette.Emerald else MonitorPalette.TextPrimary,
                    fontSize = 10.sp,
                    fontWeight = FontWeight.Bold,
                    fontFamily = FontFamily.Monospace
                )
            }

            IconButton(onClick = onRefresh, modifier = Modifier.size(34.dp)) {
                if (state.isRefreshing) {
                    CircularProgressIndicator(
                        modifier = Modifier.size(16.dp),
                        strokeWidth = 2.dp,
                        color = MonitorPalette.Cyan
                    )
                } else {
                    Icon(
                        Icons.Default.Refresh,
                        contentDescription = "Refresh",
                        tint = MonitorPalette.TextSecondary,
                        modifier = Modifier.size(19.dp)
                    )
                }
            }
            IconButton(onClick = onOpenSettings, modifier = Modifier.size(34.dp)) {
                Icon(
                    Icons.Default.Settings,
                    contentDescription = "Connection Settings",
                    tint = MonitorPalette.TextSecondary,
                    modifier = Modifier.size(19.dp)
                )
            }
        }
    }
}

@Composable
private fun SessionSwitcherBar(
    sessions: List<SessionSummary>,
    selectedSessionId: String,
    activeCount: Int,
    runningCount: Int,
    stalledCount: Int,
    onSelectSession: (String) -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(bottom = 10.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp)
    ) {
        if (sessions.isEmpty()) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp)
                    .clip(RoundedCornerShape(10.dp))
                    .background(MonitorPalette.SurfaceInset)
                    .border(1.dp, MonitorPalette.Border, RoundedCornerShape(10.dp))
                    .padding(horizontal = 12.dp, vertical = 8.dp)
            ) {
                Text(
                    "Waiting for Small-Fling server sessions ($activeCount active)...",
                    color = MonitorPalette.TextMuted,
                    fontSize = 11.sp,
                    fontFamily = FontFamily.Monospace
                )
            }
        } else {
            LazyRow(
                contentPadding = PaddingValues(horizontal = 16.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                items(sessions, key = { it.sessionId }) { sess ->
                    val selected = sess.sessionId == selectedSessionId
                    val isUrgent = sess.isHalted || sess.isStalled
                    val accent = when {
                        isUrgent -> MonitorPalette.Crimson
                        sess.isRunning -> MonitorPalette.Emerald
                        sess.status.equals("COMPLETED", ignoreCase = true) -> MonitorPalette.Sky
                        else -> MonitorPalette.TextMuted
                    }
                    val borderCol by animateColorAsState(
                        targetValue = when {
                            selected && isUrgent -> MonitorPalette.Crimson
                            selected -> MonitorPalette.Cyan
                            isUrgent -> MonitorPalette.Crimson.copy(alpha = 0.75f)
                            else -> MonitorPalette.Border
                        },
                        label = "sessionBorder"
                    )
                    val bgCol = if (selected) {
                        if (isUrgent) MonitorPalette.CrimsonSurface else MonitorPalette.SurfaceElevated
                    } else if (sess.isHalted) {
                        MonitorPalette.CrimsonSurface.copy(alpha = 0.55f)
                    } else {
                        MonitorPalette.SurfaceInset
                    }

                    Column(
                        modifier = Modifier
                            .widthIn(min = 148.dp, max = 220.dp)
                            .clip(RoundedCornerShape(12.dp))
                            .background(bgCol)
                            .border(if (selected || sess.isHalted) 1.5.dp else 1.dp, borderCol, RoundedCornerShape(12.dp))
                            .clickable { onSelectSession(sess.sessionId) }
                            .padding(horizontal = 11.dp, vertical = 8.dp),
                        verticalArrangement = Arrangement.spacedBy(3.dp)
                    ) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(6.dp)
                        ) {
                            PulsingDot(color = accent, active = sess.isRunning || isUrgent)
                            Text(
                                sess.name,
                                color = MonitorPalette.TextPrimary,
                                fontSize = 12.sp,
                                fontWeight = FontWeight.Bold,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                                modifier = Modifier.weight(1f, fill = false)
                            )
                            if (sess.isHalted) {
                                Text(
                                    "HALTED",
                                    color = MonitorPalette.Crimson,
                                    fontSize = 9.sp,
                                    fontWeight = FontWeight.ExtraBold,
                                    fontFamily = FontFamily.Monospace
                                )
                            } else if (sess.runningGroupCodes.isNotEmpty()) {
                                Text(
                                    sess.runningGroupCodes.joinToString("/"),
                                    color = if (sess.isStalled) MonitorPalette.Crimson else MonitorPalette.Cyan,
                                    fontSize = 9.5.sp,
                                    fontWeight = FontWeight.ExtraBold,
                                    fontFamily = FontFamily.Monospace
                                )
                            }
                        }
                        val projLbl = sess.projectName.ifBlank { "Standby" }
                        val lineBrief = when {
                            sess.isHalted -> "⛔ HALTED"
                            sess.currentLine > 0 && sess.totalLines > 0 ->
                                "Ln ${fmtNum(sess.currentLine)}/${fmtNum(sess.totalLines)}"
                            sess.isStalled -> "STALLED"
                            sess.isRunning -> sess.activityLabel
                            else -> sess.status
                        }
                        Text(
                            "$projLbl · $lineBrief",
                            color = if (isUrgent) Color(0xFFFCA5A5) else MonitorPalette.TextSecondary,
                            fontSize = 10.sp,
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

@Composable
private fun LiveSessionScreen(
    state: MonitorViewModel.MonitorUiState,
    onOpenCaptures: () -> Unit,
    onOpenMapCaptures: () -> Unit,
    onOpenAlerts: () -> Unit,
    onOpenMapFiles: () -> Unit
) {
    val detail = state.selectedSession
    val recentAlerts = remember(state.notifications) { state.notifications.take(2) }

    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        // Offline / error hint banner if unreachable
        if (state.connectionMode == ConnectionMode.OFFLINE && !state.lastError.isNullOrBlank()) {
            item(key = "offline_banner") {
                Card(
                    colors = CardDefaults.cardColors(containerColor = MonitorPalette.CrimsonSurface),
                    border = BorderStroke(1.dp, MonitorPalette.Crimson.copy(alpha = 0.55f)),
                    shape = RoundedCornerShape(12.dp)
                ) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(
                            "BACKEND UNREACHABLE",
                            color = MonitorPalette.Crimson,
                            fontSize = 10.sp,
                            fontWeight = FontWeight.Bold,
                            fontFamily = FontFamily.Monospace
                        )
                        Text(
                            state.lastError,
                            color = MonitorPalette.TextPrimary,
                            fontSize = 11.5.sp,
                            fontFamily = FontFamily.Monospace
                        )
                        Text(
                            "Tap Settings (⚙) to check host IP or ensure Small-Fling server is running on port 8000.",
                            color = MonitorPalette.TextSecondary,
                            fontSize = 11.sp
                        )
                    }
                }
            }
        }

        // 1. Severe Pipeline Halted Hero Banner OR Active Stall Alert Banner
        if (detail.isHalted || detail.status.equals("HALTED", ignoreCase = true)) {
            item(key = "halted_banner") {
                ActivePipelineHaltedCard(detail = detail, onOpenAlerts = onOpenAlerts)
            }
        } else if (detail.isStalled) {
            item(key = "stall_banner") {
                ActiveStallCard(detail = detail, onOpenAlerts = onOpenAlerts)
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
            ProjectActivityHeroCard(detail = detail)
        }

        // 2b. Live Text Capture Integrity (Line # + Word-Wrap) + On-Demand CoverFlow Launcher
        item(key = "text_capture_health") {
            TextCaptureHealthCard(
                health = detail.textCaptureHealth,
                capturedFramesCount = detail.capturedFramesCount,
                mapFramesCount = detail.mapInfo.mapFramesCaptured,
                onOpenCaptures = onOpenCaptures,
                onOpenMapCaptures = if (detail.mapInfo.mapFramesCaptured > 0) onOpenMapCaptures else null
            )
        }

        // 3. File on Current Line according to _map.md (File Name + File Type + Path + Line Offset)
        item(key = "file_at_line") {
            MappedFileAtLineCard(
                detail = detail,
                onOpenMapFiles = onOpenMapFiles
            )
        }

        // 4. DAG Group Pipeline Progress Track (G1..G5)
        if (detail.dagGroups.isNotEmpty()) {
            item(key = "dag_strip") {
                DagGroupsStripCard(groups = detail.dagGroups)
            }
        }

        // 5. Recent Notifications Preview
        item(key = "recent_alerts_preview") {
            RecentNotificationsPreviewCard(
                notifications = recentAlerts,
                totalCount = state.notifications.size,
                onOpenAlerts = onOpenAlerts
            )
        }
    }
}

@Composable
private fun ActivePipelineHaltedCard(detail: SessionDetail, onOpenAlerts: () -> Unit) {
    val nodeLbl = detail.haltedNodeLabel.ifBlank { detail.activity.dagNodeLabel.ifBlank { "Pipeline" } }
    val errTxt = detail.haltError.ifBlank { detail.rootCause.ifBlank { detail.stallReason.ifBlank { "DAG flow halted unexpectedly" } } }
    val actionTxt = detail.haltActionRequired.ifBlank { "Repair & resume the DAG pipeline in Small-Fling" }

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
        }
    }
}

@Composable
private fun ActiveStallCard(detail: SessionDetail, onOpenAlerts: () -> Unit) {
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
private fun ProjectActivityHeroCard(detail: SessionDetail) {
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
        border = BorderStroke(1.dp, if (detail.isRunning) accent.copy(alpha = 0.45f) else MonitorPalette.Border),
        shape = RoundedCornerShape(16.dp)
    ) {
        Column(
            modifier = Modifier.fillMaxWidth().padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            // Row 1: Activity Type Badge + DAG Node Pill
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
                    MetaTag(act.dagNodeLabel, MonitorPalette.Sky)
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
                        fontSize = 18.sp,
                        fontWeight = FontWeight.Bold,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f, fill = false)
                    )
                    if (detail.partLabel.isNotBlank()) {
                        MetaTag(detail.partLabel, MonitorPalette.Violet)
                    }
                }
                val subjectLine = act.subjectFile.ifBlank { detail.partFileName }
                if (subjectLine.isNotBlank()) {
                    Text(
                        subjectLine,
                        color = MonitorPalette.TextSecondary,
                        fontSize = 12.sp,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
            }

            // Row 3: Big Monospace Line Progress Block ("Line 232 of 3,434")
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(12.dp))
                    .background(MonitorPalette.SurfaceInset)
                    .border(1.dp, MonitorPalette.Border, RoundedCornerShape(12.dp))
                    .padding(horizontal = 14.dp, vertical = 12.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.Bottom
                ) {
                    Row(verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        val lineTitle = when {
                            act.currentLine > 0 -> "Line ${fmtNum(act.currentLine)}"
                            act.totalLines > 0 -> "Line 0"
                            act.currentPage > 0 -> "Page ${act.currentPage}"
                            else -> detail.status
                        }
                        Text(
                            lineTitle,
                            color = accent,
                            fontSize = 26.sp,
                            fontWeight = FontWeight.ExtraBold,
                            fontFamily = FontFamily.Monospace
                        )
                        if (act.totalLines > 0) {
                            Text(
                                "of ${fmtNum(act.totalLines)}",
                                color = MonitorPalette.TextSecondary,
                                fontSize = 15.sp,
                                fontWeight = FontWeight.SemiBold,
                                fontFamily = FontFamily.Monospace,
                                modifier = Modifier.padding(bottom = 3.dp)
                            )
                        }
                    }
                    if (displayPct > 0 || detail.isRunning) {
                        Text(
                            "$displayPct%",
                            color = MonitorPalette.TextPrimary,
                            fontSize = 16.sp,
                            fontWeight = FontWeight.ExtraBold,
                            fontFamily = FontFamily.Monospace
                        )
                    }
                }

                LinearProgressIndicator(
                    progress = { animProgress },
                    modifier = Modifier.fillMaxWidth().height(6.dp).clip(RoundedCornerShape(3.dp)),
                    color = if (detail.isStalled) MonitorPalette.Crimson else accent,
                    trackColor = MonitorPalette.Border
                )

                val subMetrics = buildList {
                    if (act.topLine > 0 && act.bottomLine >= act.topLine) {
                        add("Viewport Ln ${fmtNum(act.topLine)}–${fmtNum(act.bottomLine)}")
                    }
                    if (act.kind == "PART_OCR" && act.totalPages > 0) {
                        add("OCR Frame ${act.currentPage}/${act.totalPages}")
                    } else if (act.currentPage > 0) {
                        add(if (act.totalPages > 0) "Pg ${act.currentPage}/${act.totalPages}" else "Pg ${act.currentPage}")
                    }
                    if (detail.capturedFramesCount > 0 && act.kind != "MAP_CAPTURE") {
                        add("${detail.capturedFramesCount} frames")
                    }
                    if (detail.verifiedLinesCount > 0) {
                        add("${fmtNum(detail.verifiedLinesCount)} OCR lines")
                    }
                }.joinToString(" · ")

                if (subMetrics.isNotBlank()) {
                    Text(
                        subMetrics,
                        color = MonitorPalette.TextSecondary,
                        fontSize = 11.sp,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }

                if (act.stageDetail.isNotBlank()) {
                    Text(
                        act.stageDetail,
                        color = MonitorPalette.TextMuted,
                        fontSize = 11.sp,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis
                    )
                }
            }
        }
    }
}

@Composable
private fun MappedFileAtLineCard(
    detail: SessionDetail,
    onOpenMapFiles: () -> Unit
) {
    val fal = detail.fileAtLine
    val typeAccent = fileCategoryColor(fal.category)
    val sourceBadge = when (fal.matchSource) {
        "map_index", "map_nearest" -> "FROM _MAP.MD"
        "map_markdown" -> "MAP DOCUMENT"
        "live_marker" -> "LIVE MARKER"
        "part_markdown" -> "PART MARKDOWN"
        else -> "UNMAPPED"
    }

    Card(
        colors = CardDefaults.cardColors(containerColor = MonitorPalette.Surface),
        border = BorderStroke(1.dp, MonitorPalette.Border),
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
                        "FILE ON CURRENT LINE",
                        color = MonitorPalette.TextMuted,
                        fontSize = 10.5.sp,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace,
                        letterSpacing = 0.6.sp
                    )
                }
                MetaTag(sourceBadge, typeAccent)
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
                        color = MonitorPalette.TextPrimary,
                        fontSize = 16.sp,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace,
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
                    Text(
                        "Inspect all ${detail.mappedFilesTotal} mapped files in ${detail.partLabel.ifBlank { "part" }}",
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
    Card(
        colors = CardDefaults.cardColors(containerColor = MonitorPalette.Surface),
        border = BorderStroke(1.dp, MonitorPalette.Border),
        shape = RoundedCornerShape(14.dp)
    ) {
        Column(
            modifier = Modifier.fillMaxWidth().padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Text(
                "PIPELINE STAGE (G1 → G5)",
                color = MonitorPalette.TextMuted,
                fontSize = 10.sp,
                fontWeight = FontWeight.Bold,
                fontFamily = FontFamily.Monospace,
                letterSpacing = 0.6.sp
            )
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(6.dp)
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
                            .clip(RoundedCornerShape(9.dp))
                            .background(if (isLive) col.copy(alpha = 0.16f) else MonitorPalette.SurfaceInset)
                            .border(
                                if (isLive) 1.5.dp else 1.dp,
                                if (isLive) col else MonitorPalette.Border,
                                RoundedCornerShape(9.dp)
                            )
                            .padding(vertical = 7.dp, horizontal = 4.dp),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(2.dp)
                    ) {
                        Text(
                            g.code,
                            color = col,
                            fontSize = 11.5.sp,
                            fontWeight = FontWeight.ExtraBold,
                            fontFamily = FontFamily.Monospace
                        )
                        Text(
                            g.label,
                            color = if (isLive) MonitorPalette.TextPrimary else MonitorPalette.TextMuted,
                            fontSize = 9.sp,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                }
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
    Card(
        colors = CardDefaults.cardColors(containerColor = MonitorPalette.Surface),
        border = BorderStroke(1.dp, MonitorPalette.Border),
        shape = RoundedCornerShape(14.dp)
    ) {
        Column(
            modifier = Modifier.fillMaxWidth().padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth().clickable { onOpenAlerts() },
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    "RECENT NOTIFICATIONS ($totalCount)",
                    color = MonitorPalette.TextMuted,
                    fontSize = 10.sp,
                    fontWeight = FontWeight.Bold,
                    fontFamily = FontFamily.Monospace,
                    letterSpacing = 0.6.sp
                )
                Text(
                    "See all →",
                    color = MonitorPalette.Cyan,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.SemiBold
                )
            }
            if (notifications.isEmpty()) {
                Text(
                    "No stall alerts or status notifications yet.",
                    color = MonitorPalette.TextMuted,
                    fontSize = 12.sp
                )
            } else {
                for (n in notifications) {
                    val col = notificationAccent(n.eventKind)
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(9.dp))
                            .background(MonitorPalette.SurfaceInset)
                            .clickable { onOpenAlerts() }
                            .padding(horizontal = 10.dp, vertical = 8.dp),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.Top
                    ) {
                        Box(
                            modifier = Modifier
                                .padding(top = 4.dp)
                                .size(7.dp)
                                .clip(CircleShape)
                                .background(col)
                        )
                        Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Text(
                                    n.title,
                                    color = MonitorPalette.TextPrimary,
                                    fontSize = 12.sp,
                                    fontWeight = FontWeight.SemiBold,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis,
                                    modifier = Modifier.weight(1f)
                                )
                                Text(
                                    formatShortTime(n.timestampIso),
                                    color = MonitorPalette.TextMuted,
                                    fontSize = 10.sp,
                                    fontFamily = FontFamily.Monospace
                                )
                            }
                            Text(
                                n.message,
                                color = MonitorPalette.TextSecondary,
                                fontSize = 11.sp,
                                maxLines = 2,
                                overflow = TextOverflow.Ellipsis
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun AlertsFeedScreen(
    notifications: List<NotificationRecord>,
    activeFilter: String,
    onSelectFilter: (String) -> Unit,
    onJumpToSession: (String) -> Unit,
    onClearLocal: () -> Unit
) {
    val filtered = remember(notifications, activeFilter) {
        when (activeFilter) {
            "stall" -> notifications.filter { it.eventKind in setOf("stall", "pipeline_halted") }
            "resolved" -> notifications.filter { it.eventKind in setOf("recovered", "issue_resolved", "resumed", "auto_recovering") }
            "milestone" -> notifications.filter { it.eventKind in setOf("milestone", "bundle_complete", "status_test") }
            else -> notifications
        }
    }

    Column(modifier = Modifier.fillMaxSize()) {
        // Filter chips + Clear Local
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 10.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            LazyRow(
                modifier = Modifier.weight(1f),
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                val filters = listOf(
                    "all" to "All (${notifications.size})",
                    "stall" to "Stalls",
                    "resolved" to "Resolved",
                    "milestone" to "Milestones"
                )
                items(filters) { (key, label) ->
                    val sel = activeFilter == key
                    FilterChip(
                        selected = sel,
                        onClick = { onSelectFilter(key) },
                        label = { Text(label, fontSize = 11.sp, fontFamily = FontFamily.Monospace) },
                        colors = FilterChipDefaults.filterChipColors(
                            selectedContainerColor = MonitorPalette.Cyan.copy(alpha = 0.18f),
                            selectedLabelColor = MonitorPalette.Cyan,
                            containerColor = MonitorPalette.Surface,
                            labelColor = MonitorPalette.TextSecondary
                        ),
                        border = FilterChipDefaults.filterChipBorder(
                            enabled = true,
                            selected = sel,
                            borderColor = MonitorPalette.Border,
                            selectedBorderColor = MonitorPalette.Cyan
                        )
                    )
                }
            }
            if (notifications.isNotEmpty()) {
                IconButton(onClick = onClearLocal, modifier = Modifier.size(34.dp)) {
                    Icon(
                        Icons.Default.DeleteSweep,
                        contentDescription = "Clear Local Alert History",
                        tint = MonitorPalette.TextMuted,
                        modifier = Modifier.size(18.dp)
                    )
                }
            }
        }

        if (filtered.isEmpty()) {
            Box(
                modifier = Modifier.fillMaxSize().padding(32.dp),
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
                        modifier = Modifier.size(36.dp)
                    )
                    Text(
                        "No notifications in this filter",
                        color = MonitorPalette.TextPrimary,
                        fontSize = 14.sp,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        "Stall alerts, auto-resolutions, and milestones pushed to Pixel 10 will appear here in real time.",
                        color = MonitorPalette.TextMuted,
                        fontSize = 12.sp
                    )
                }
            }
        } else {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(start = 16.dp, end = 16.dp, bottom = 16.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                items(filtered, key = { it.id }) { item ->
                    NotificationDetailCard(item = item, onJumpToSession = onJumpToSession)
                }
            }
        }
    }
}

@Composable
private fun NotificationDetailCard(
    item: NotificationRecord,
    onJumpToSession: (String) -> Unit
) {
    val accent = notificationAccent(item.eventKind)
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

    Card(
        colors = CardDefaults.cardColors(
            containerColor = if (item.eventKind in setOf("stall", "pipeline_halted")) {
                MonitorPalette.CrimsonSurface.copy(alpha = if (item.eventKind == "pipeline_halted") 0.92f else 0.72f)
            } else {
                MonitorPalette.Surface
            }
        ),
        border = BorderStroke(if (item.eventKind == "pipeline_halted") 1.5.dp else 1.dp, accent.copy(alpha = if (item.eventKind == "pipeline_halted") 0.95f else 0.45f)),
        shape = RoundedCornerShape(14.dp)
    ) {
        Column(
            modifier = Modifier.fillMaxWidth().padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(7.dp)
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
                    fontSize = 10.5.sp,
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

            // Context footer (full-width metadata line + clean right-aligned session jump action)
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
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    item.sessionName,
                    color = MonitorPalette.TextSecondary,
                    fontSize = 10.5.sp,
                    fontFamily = FontFamily.Monospace
                )
                Text(
                    "Switch to Session →",
                    color = MonitorPalette.Cyan,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold,
                    fontFamily = FontFamily.Monospace,
                    modifier = Modifier.clickable { onJumpToSession(item.sessionId) }
                )
            }
        }
    }
}

/**
 * Strictly READ-ONLY Nested Projects -> (`_map.md` + Markdown Parts) -> Files Browser.
 * Tapping `_map.md`, any Part, or any nested File opens the CoverFlow Captures view directly
 * on that target/line without EVER modifying the Web UI session or capture/OCR process.
 */
@Composable
private fun ProjectsBrowserScreen(
    state: MonitorViewModel.MonitorUiState,
    onRefreshTree: () -> Unit,
    onBrowseMapCaptures: (String, String, String) -> Unit,
    onBrowsePartCaptures: (String, String, String, Int?) -> Unit
) {
    val tree = state.projectsTree
    val detail = state.selectedSession
    var query by remember { mutableStateOf("") }
    var expandedBundles by remember(tree.bundles.size, tree.activeBundleId) {
        val initial = buildSet {
            tree.bundles.firstOrNull { it.isActiveInSession }?.bundleId?.let { add(it) }
                ?: tree.bundles.firstOrNull()?.bundleId?.let { add(it) }
        }
        mutableStateOf(initial)
    }
    var expandedParts by remember(tree.activeProjectId) {
        mutableStateOf(if (tree.activeProjectId.isNotBlank()) setOf(tree.activeProjectId) else emptySet())
    }

    val normQuery = query.trim().lowercase()
    val filteredBundles = remember(tree.bundles, normQuery) {
        if (normQuery.isBlank()) tree.bundles
        else tree.bundles.mapNotNull { b ->
            val bundleMatches = b.bundleName.lowercase().contains(normQuery) ||
                b.mapFile.mapFileName.lowercase().contains(normQuery)
            val matchingParts = b.parts.mapNotNull { p ->
                val partMatches = p.partFileName.lowercase().contains(normQuery)
                val matchingFiles = p.files.filter { f ->
                    f.fileName.lowercase().contains(normQuery) ||
                        f.filePath.lowercase().contains(normQuery) ||
                        f.typeLabel.lowercase().contains(normQuery)
                }
                when {
                    partMatches || bundleMatches -> p
                    matchingFiles.isNotEmpty() -> p.copy(files = matchingFiles)
                    else -> null
                }
            }
            if (bundleMatches || matchingParts.isNotEmpty()) {
                b.copy(parts = if (bundleMatches && matchingParts.isEmpty()) b.parts else matchingParts)
            } else null
        }
    }

    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(14.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        // Read-Only Guarantee Header + Search + Refresh
        item(key = "tree_header") {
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
                        Column(modifier = Modifier.weight(1f)) {
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(6.dp)
                            ) {
                                Text(
                                    "PROJECTS · PARTS · FILES",
                                    color = MonitorPalette.Cyan,
                                    fontSize = 11.sp,
                                    fontWeight = FontWeight.ExtraBold,
                                    fontFamily = FontFamily.Monospace
                                )
                                MetaTag("READ-ONLY", MonitorPalette.Sky)
                            }
                            Text(
                                "Browse _map.md, parts & files without altering Web UI capture/OCR.",
                                color = MonitorPalette.TextSecondary,
                                fontSize = 10.5.sp
                            )
                        }
                        IconButton(onClick = onRefreshTree, modifier = Modifier.size(32.dp)) {
                            if (state.isLoadingProjectsTree) {
                                CircularProgressIndicator(
                                    modifier = Modifier.size(15.dp),
                                    strokeWidth = 2.dp,
                                    color = MonitorPalette.Cyan
                                )
                            } else {
                                Icon(Icons.Default.Refresh, contentDescription = "Refresh Projects Tree", tint = MonitorPalette.Cyan, modifier = Modifier.size(18.dp))
                            }
                        }
                    }

                    OutlinedTextField(
                        value = query,
                        onValueChange = { query = it },
                        placeholder = { Text("Filter projects, parts, or files...", fontSize = 12.sp, color = MonitorPalette.TextMuted) },
                        leadingIcon = { Icon(Icons.Default.Search, contentDescription = null, tint = MonitorPalette.TextMuted, modifier = Modifier.size(16.dp)) },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        colors = OutlinedTextFieldDefaults.colors(
                            focusedBorderColor = MonitorPalette.Cyan,
                            unfocusedBorderColor = MonitorPalette.BorderBright,
                            focusedTextColor = MonitorPalette.TextPrimary,
                            unfocusedTextColor = MonitorPalette.TextPrimary
                        )
                    )
                }
            }
        }

        if (!state.projectsTreeError.isNullOrBlank() && filteredBundles.isEmpty()) {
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

        if (filteredBundles.isEmpty()) {
            // Graceful fallback to active session's mapped files if tree hasn't loaded yet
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
                            Text("Loading nested projects & maps...", color = MonitorPalette.TextSecondary, fontSize = 12.sp)
                        } else {
                            Icon(Icons.Default.FolderOpen, contentDescription = null, tint = MonitorPalette.TextMuted, modifier = Modifier.size(34.dp))
                            Text(
                                if (normQuery.isNotBlank()) "No matches for \"$query\"" else "No projects found",
                                color = MonitorPalette.TextPrimary,
                                fontSize = 13.sp,
                                fontWeight = FontWeight.SemiBold
                            )
                            Text(
                                "Projects, _map.md captures, parts, and indexed files appear here.",
                                color = MonitorPalette.TextMuted,
                                fontSize = 11.sp
                            )
                        }
                    }
                }
            }
        } else {
            items(filteredBundles, key = { it.bundleId }) { bundle ->
                val isBundleExpanded = normQuery.isNotBlank() || bundle.bundleId in expandedBundles
                ProjectBundleAccordionCard(
                    bundle = bundle,
                    isExpanded = isBundleExpanded,
                    expandedParts = expandedParts,
                    forceExpandParts = normQuery.isNotBlank(),
                    activeLine = detail.activity.currentLine,
                    onToggleBundle = {
                        expandedBundles = if (bundle.bundleId in expandedBundles) {
                            expandedBundles - bundle.bundleId
                        } else {
                            expandedBundles + bundle.bundleId
                        }
                    },
                    onTogglePart = { pid ->
                        expandedParts = if (pid in expandedParts) expandedParts - pid else expandedParts + pid
                    },
                    onBrowseMapCaptures = onBrowseMapCaptures,
                    onBrowsePartCaptures = onBrowsePartCaptures
                )
            }
        }
    }
}

@Composable
private fun ProjectBundleAccordionCard(
    bundle: ProjectBundleNode,
    isExpanded: Boolean,
    expandedParts: Set<String>,
    forceExpandParts: Boolean,
    activeLine: Int,
    onToggleBundle: () -> Unit,
    onTogglePart: (String) -> Unit,
    onBrowseMapCaptures: (String, String, String) -> Unit,
    onBrowsePartCaptures: (String, String, String, Int?) -> Unit
) {
    Card(
        colors = CardDefaults.cardColors(containerColor = MonitorPalette.Surface),
        border = BorderStroke(
            if (bundle.isActiveInSession) 1.5.dp else 1.dp,
            if (bundle.isActiveInSession) MonitorPalette.Cyan.copy(alpha = 0.7f) else MonitorPalette.Border
        ),
        shape = RoundedCornerShape(14.dp)
    ) {
        Column(modifier = Modifier.fillMaxWidth()) {
            // Bundle Header Row
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .clickable { onToggleBundle() }
                    .padding(horizontal = 12.dp, vertical = 11.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    modifier = Modifier.weight(1f).padding(end = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    Icon(
                        imageVector = if (isExpanded) Icons.Default.ExpandMore else Icons.Default.ChevronRight,
                        contentDescription = null,
                        tint = if (bundle.isActiveInSession) MonitorPalette.Cyan else MonitorPalette.TextSecondary,
                        modifier = Modifier.size(18.dp)
                    )
                    Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(6.dp)
                        ) {
                            Text(
                                bundle.bundleName,
                                color = MonitorPalette.TextPrimary,
                                fontSize = 13.5.sp,
                                fontWeight = FontWeight.ExtraBold,
                                fontFamily = FontFamily.Monospace,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                            if (bundle.isActiveInSession) {
                                MetaTag("ACTIVE", MonitorPalette.Emerald)
                            }
                        }
                        Text(
                            "${bundle.totalParts} parts · ${fmtNum(bundle.totalFiles)} files · ${fmtNum(bundle.totalCaptures)} cap",
                            color = MonitorPalette.TextSecondary,
                            fontSize = 10.sp,
                            fontFamily = FontFamily.Monospace
                        )
                    }
                }
                MetaTag("${fmtNum(bundle.totalCaptures)} CAP", if (bundle.totalCaptures > 0) MonitorPalette.Emerald else MonitorPalette.TextMuted)
            }

            if (isExpanded) {
                HorizontalDivider(color = MonitorPalette.Border)
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(10.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    // 1. Nested `_map.md` Row (Tap to open CoverFlow on `_map.md` captures!)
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
                            .padding(horizontal = 10.dp, vertical = 9.dp),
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
                                        append("${fmtNum(mf.mapFramesCount)} map captures")
                                        if (mf.mapEofTotalLines > 0) append(" · ${fmtNum(mf.mapEofTotalLines)}L")
                                        if (mf.auditPassed == true) append(" · 100% ✔")
                                    },
                                    color = MonitorPalette.Amber,
                                    fontSize = 9.5.sp,
                                    fontFamily = FontFamily.Monospace
                                )
                            }
                        }
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(3.dp)
                        ) {
                            Icon(Icons.Default.PhotoLibrary, contentDescription = null, tint = MonitorPalette.Amber, modifier = Modifier.size(13.dp))
                            Text(
                                "View",
                                color = MonitorPalette.Amber,
                                fontSize = 10.sp,
                                fontWeight = FontWeight.ExtraBold,
                                fontFamily = FontFamily.Monospace
                            )
                        }
                    }

                    // 2. Nested Markdown Parts -> Nested Files
                    for (part in bundle.parts) {
                        val isPartExpanded = forceExpandParts || part.projectId in expandedParts
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(10.dp))
                                .background(
                                    if (part.isActiveInSession) MonitorPalette.SurfaceElevated else MonitorPalette.SurfaceInset
                                )
                                .border(
                                    1.dp,
                                    if (part.isActiveInSession) MonitorPalette.Cyan.copy(alpha = 0.55f) else MonitorPalette.Border,
                                    RoundedCornerShape(10.dp)
                                )
                        ) {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clickable { onTogglePart(part.projectId) }
                                    .padding(horizontal = 9.dp, vertical = 8.dp),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Row(
                                    modifier = Modifier.weight(1f).padding(end = 6.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(5.dp)
                                ) {
                                    Icon(
                                        imageVector = if (isPartExpanded) Icons.Default.ExpandMore else Icons.Default.ChevronRight,
                                        contentDescription = null,
                                        tint = MonitorPalette.TextSecondary,
                                        modifier = Modifier.size(16.dp)
                                    )
                                    Column(verticalArrangement = Arrangement.spacedBy(1.dp)) {
                                        Row(
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.spacedBy(5.dp)
                                        ) {
                                            Text(
                                                part.partFileName.ifBlank { "Part ${part.partNumber}/${part.totalParts}" },
                                                color = MonitorPalette.TextPrimary,
                                                fontSize = 11.5.sp,
                                                fontWeight = FontWeight.Bold,
                                                fontFamily = FontFamily.Monospace,
                                                maxLines = 1,
                                                overflow = TextOverflow.Ellipsis,
                                                modifier = Modifier.weight(1f, fill = false)
                                            )
                                            if (part.isActiveInSession) {
                                                Box(
                                                    modifier = Modifier
                                                        .size(6.dp)
                                                        .clip(CircleShape)
                                                        .background(MonitorPalette.Emerald)
                                                )
                                            }
                                        }
                                        Text(
                                            buildString {
                                                append("Pt ${part.partNumber}/${part.totalParts}")
                                                append(" · ${part.filesCount}f")
                                                if (part.targetTotalLines > 0) append(" · ${fmtNum(part.targetTotalLines)}L")
                                                append(" · ${fmtNum(part.frameCount)} cap")
                                            },
                                            color = MonitorPalette.TextSecondary,
                                            fontSize = 9.5.sp,
                                            fontFamily = FontFamily.Monospace
                                        )
                                    }
                                }

                                // Direct 1-tap jump to this part's CoverFlow captures
                                Row(
                                    modifier = Modifier
                                        .clip(RoundedCornerShape(7.dp))
                                        .background(
                                            if (part.frameCount > 0) MonitorPalette.Cyan.copy(alpha = 0.16f)
                                            else MonitorPalette.Surface
                                        )
                                        .border(
                                            1.dp,
                                            if (part.frameCount > 0) MonitorPalette.Cyan.copy(alpha = 0.55f) else MonitorPalette.Border,
                                            RoundedCornerShape(7.dp)
                                        )
                                        .clickable {
                                            onBrowsePartCaptures(
                                                part.projectId,
                                                bundle.bundleId,
                                                part.partFileName.ifBlank { "Part ${part.partNumber}" },
                                                null
                                            )
                                        }
                                        .padding(horizontal = 7.dp, vertical = 4.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(3.dp)
                                ) {
                                    Icon(
                                        Icons.Default.PhotoLibrary,
                                        contentDescription = "Browse part captures",
                                        tint = if (part.frameCount > 0) MonitorPalette.Cyan else MonitorPalette.TextMuted,
                                        modifier = Modifier.size(12.dp)
                                    )
                                    Text(
                                        "${part.frameCount}",
                                        color = if (part.frameCount > 0) MonitorPalette.Cyan else MonitorPalette.TextMuted,
                                        fontSize = 9.5.sp,
                                        fontWeight = FontWeight.ExtraBold,
                                        fontFamily = FontFamily.Monospace
                                    )
                                }
                            }

                            // Nested Files inside this Markdown Part
                            if (isPartExpanded) {
                                HorizontalDivider(color = MonitorPalette.Border)
                                if (part.files.isEmpty()) {
                                    Text(
                                        "No indexed files in this part yet.",
                                        color = MonitorPalette.TextMuted,
                                        fontSize = 10.sp,
                                        fontFamily = FontFamily.Monospace,
                                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp)
                                    )
                                } else {
                                    Column(
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .padding(horizontal = 8.dp, vertical = 6.dp),
                                        verticalArrangement = Arrangement.spacedBy(5.dp)
                                    ) {
                                        for (file in part.files) {
                                            val typeColor = fileCategoryColor(file.category)
                                            Row(
                                                modifier = Modifier
                                                    .fillMaxWidth()
                                                    .clip(RoundedCornerShape(8.dp))
                                                    .background(
                                                        if (file.isActive) MonitorPalette.EmeraldSoft.copy(alpha = 0.4f)
                                                        else MonitorPalette.Surface
                                                    )
                                                    .border(
                                                        1.dp,
                                                        if (file.isActive) MonitorPalette.Emerald else MonitorPalette.Border,
                                                        RoundedCornerShape(8.dp)
                                                    )
                                                    .clickable {
                                                        // Jump read-only CoverFlow directly to this file's capture line!
                                                        onBrowsePartCaptures(
                                                            part.projectId,
                                                            bundle.bundleId,
                                                            "${part.partFileName.ifBlank { "Pt ${part.partNumber}" }} · ${file.fileName}",
                                                            file.startLine.takeIf { it > 0 }
                                                        )
                                                    }
                                                    .padding(horizontal = 8.dp, vertical = 6.dp),
                                                horizontalArrangement = Arrangement.SpaceBetween,
                                                verticalAlignment = Alignment.CenterVertically
                                            ) {
                                                Column(
                                                    modifier = Modifier.weight(1f).padding(end = 6.dp),
                                                    verticalArrangement = Arrangement.spacedBy(2.dp)
                                                ) {
                                                    Row(
                                                        verticalAlignment = Alignment.CenterVertically,
                                                        horizontalArrangement = Arrangement.spacedBy(5.dp)
                                                    ) {
                                                        Text(
                                                            "#${file.index}",
                                                            color = MonitorPalette.TextMuted,
                                                            fontSize = 9.5.sp,
                                                            fontWeight = FontWeight.Bold,
                                                            fontFamily = FontFamily.Monospace
                                                        )
                                                        Text(
                                                            file.fileName,
                                                            color = MonitorPalette.TextPrimary,
                                                            fontSize = 11.sp,
                                                            fontWeight = FontWeight.Bold,
                                                            fontFamily = FontFamily.Monospace,
                                                            maxLines = 1,
                                                            overflow = TextOverflow.Ellipsis
                                                        )
                                                    }
                                                    Row(
                                                        verticalAlignment = Alignment.CenterVertically,
                                                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                                                    ) {
                                                        MetaTag(file.extension.ifBlank { file.fileType }, typeColor)
                                                        val span = buildString {
                                                            if (file.startLine > 0 && file.endLine >= file.startLine) {
                                                                append("Ln ${fmtNum(file.startLine)}–${fmtNum(file.endLine)}")
                                                            }
                                                            if (file.declaredBytes > 0) {
                                                                if (isNotEmpty()) append(" · ")
                                                                append(formatBytesCompact(file.declaredBytes))
                                                            }
                                                        }
                                                        if (span.isNotBlank()) {
                                                            Text(
                                                                span,
                                                                color = MonitorPalette.TextSecondary,
                                                                fontSize = 9.5.sp,
                                                                fontFamily = FontFamily.Monospace,
                                                                maxLines = 1,
                                                                overflow = TextOverflow.Ellipsis
                                                            )
                                                        }
                                                    }
                                                }
                                                if (file.isActive) {
                                                    MetaTag(
                                                        if (activeLine > 0) "LN ${fmtNum(activeLine)}" else "ACTIVE",
                                                        MonitorPalette.Emerald
                                                    )
                                                } else {
                                                    Icon(
                                                        Icons.Default.ChevronRight,
                                                        contentDescription = "Jump to file capture",
                                                        tint = MonitorPalette.TextMuted,
                                                        modifier = Modifier.size(15.dp)
                                                    )
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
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
            }

            OutlinedTextField(
                value = hostInput,
                onValueChange = { hostInput = it },
                label = { Text("Small-Fling Server Host (IP:Port)", fontSize = 12.sp) },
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
private fun StatusPill(text: String, color: Color, pulsing: Boolean) {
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
private fun MetaTag(text: String, color: Color) {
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

private fun fmtNum(n: Int): String = NumberFormat.getIntegerInstance(Locale.US).format(n)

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
