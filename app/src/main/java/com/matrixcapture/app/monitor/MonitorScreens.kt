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
import androidx.compose.material.icons.filled.FolderOpen
import androidx.compose.material.icons.filled.Layers
import androidx.compose.material.icons.filled.Map
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material.icons.filled.PhotoLibrary
import androidx.compose.material.icons.filled.Refresh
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
    getCachedFrameBitmap: (String, Boolean) -> Bitmap?,
    loadFrameBitmap: suspend (String, String, Boolean) -> Bitmap?,
    onClearLocalAlerts: () -> Unit,
    onSaveCustomHost: (String) -> Unit,
    onTestCustomHost: (String) -> Unit,
    onToggleOverlayHud: () -> Unit
) {
    var showSettings by remember { mutableStateOf(false) }

    val stallCount = remember(state.notifications) {
        state.notifications.count { it.eventKind == "stall" }
    }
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
                                if (state.stalledSessionCount > 0 || state.notifications.isNotEmpty()) {
                                    Badge(
                                        containerColor = if (state.stalledSessionCount > 0 || stallCount > 0) {
                                            MonitorPalette.Crimson
                                        } else {
                                            MonitorPalette.Cyan
                                        },
                                        contentColor = if (state.stalledSessionCount > 0 || stallCount > 0) Color.White else Color.Black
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
                    icon = { Icon(Icons.Default.Map, contentDescription = "Map Files") },
                    label = {
                        val cnt = state.selectedSession.mappedFilesTotal
                        Text(
                            if (cnt > 0) "Map ($cnt)" else "Map",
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
                    onOpenAlerts = { onSelectTab(MonitorTab.ALERTS) },
                    onOpenMapFiles = { onSelectTab(MonitorTab.MAP_FILES) }
                )
                MonitorTab.CAPTURES -> PageFlowCapturesScreen(
                    state = state,
                    onRefreshNow = onRefreshCaptures,
                    onTogglePollPaused = onToggleCapturesPollPaused,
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
                MonitorTab.MAP_FILES -> MapFilesScreen(
                    detail = state.selectedSession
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
            .padding(horizontal = 16.dp, vertical = 10.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(modifier = Modifier.weight(1f)) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                Text(
                    "SMALL FLING MONITOR",
                    color = MonitorPalette.TextPrimary,
                    fontSize = 12.5.sp,
                    fontWeight = FontWeight.ExtraBold,
                    fontFamily = FontFamily.Monospace,
                    letterSpacing = 0.4.sp,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    softWrap = false,
                    modifier = Modifier.weight(1f, fill = false)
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
                if (state.runningSessionCount > 0) append(" · ${state.runningSessionCount} Live")
                if (state.stalledSessionCount > 0) append(" · ${state.stalledSessionCount} Stalled")
                if (state.lastSyncLabel.isNotBlank()) append(" · ${state.lastSyncLabel}")
            }
            Text(
                subText,
                color = if (state.stalledSessionCount > 0) MonitorPalette.Crimson else MonitorPalette.TextSecondary,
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
                    val accent = when {
                        sess.isStalled -> MonitorPalette.Crimson
                        sess.isRunning -> MonitorPalette.Emerald
                        sess.status.equals("COMPLETED", ignoreCase = true) -> MonitorPalette.Sky
                        else -> MonitorPalette.TextMuted
                    }
                    val borderCol by animateColorAsState(
                        targetValue = when {
                            selected && sess.isStalled -> MonitorPalette.Crimson
                            selected -> MonitorPalette.Cyan
                            sess.isStalled -> MonitorPalette.Crimson.copy(alpha = 0.65f)
                            else -> MonitorPalette.Border
                        },
                        label = "sessionBorder"
                    )
                    val bgCol = if (selected) {
                        if (sess.isStalled) MonitorPalette.CrimsonSurface else MonitorPalette.SurfaceElevated
                    } else {
                        MonitorPalette.SurfaceInset
                    }

                    Column(
                        modifier = Modifier
                            .widthIn(min = 148.dp, max = 220.dp)
                            .clip(RoundedCornerShape(12.dp))
                            .background(bgCol)
                            .border(if (selected) 1.5.dp else 1.dp, borderCol, RoundedCornerShape(12.dp))
                            .clickable { onSelectSession(sess.sessionId) }
                            .padding(horizontal = 11.dp, vertical = 8.dp),
                        verticalArrangement = Arrangement.spacedBy(3.dp)
                    ) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(6.dp)
                        ) {
                            PulsingDot(color = accent, active = sess.isRunning || sess.isStalled)
                            Text(
                                sess.name,
                                color = MonitorPalette.TextPrimary,
                                fontSize = 12.sp,
                                fontWeight = FontWeight.Bold,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                                modifier = Modifier.weight(1f, fill = false)
                            )
                            if (sess.runningGroupCodes.isNotEmpty()) {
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
                            sess.currentLine > 0 && sess.totalLines > 0 ->
                                "Ln ${fmtNum(sess.currentLine)}/${fmtNum(sess.totalLines)}"
                            sess.isStalled -> "STALLED"
                            sess.isRunning -> sess.activityLabel
                            else -> sess.status
                        }
                        Text(
                            "$projLbl · $lineBrief",
                            color = if (sess.isStalled) Color(0xFFFCA5A5) else MonitorPalette.TextSecondary,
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

        // 1. Active Stall Alert Hero Banner (if stalled)
        if (detail.isStalled) {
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

        // 2b. Live Text Capture Integrity (Line # + Word-Wrap) + On-Demand PageFlow Launcher
        item(key = "text_capture_health") {
            TextCaptureHealthCard(
                health = detail.textCaptureHealth,
                capturedFramesCount = detail.capturedFramesCount,
                onOpenCaptures = onOpenCaptures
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
    val accent = when (act.kind) {
        "MAP_CAPTURE", "MAP_OCR" -> MonitorPalette.Cyan
        "PART_CAPTURE" -> MonitorPalette.Emerald
        "PART_OCR", "PART_STITCH" -> MonitorPalette.Violet
        "PART_INIT", "RECOVERY" -> MonitorPalette.Amber
        "ANALYZER", "COMPLETED" -> MonitorPalette.Sky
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
                    text = act.label.uppercase(),
                    color = accent,
                    pulsing = detail.isRunning && !detail.isStalled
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
            "stall" -> notifications.filter { it.eventKind == "stall" }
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
            containerColor = if (item.eventKind == "stall") MonitorPalette.CrimsonSurface.copy(alpha = 0.72f) else MonitorPalette.Surface
        ),
        border = BorderStroke(1.dp, accent.copy(alpha = 0.45f)),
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

@Composable
private fun MapFilesScreen(detail: SessionDetail) {
    val mapInfo = detail.mapInfo
    val activeLine = detail.activity.currentLine

    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        // Manifest Header Card
        item(key = "map_header") {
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
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            mapInfo.mapFileName.ifBlank { "${detail.projectName}_map.md" },
                            color = MonitorPalette.Cyan,
                            fontSize = 13.sp,
                            fontWeight = FontWeight.Bold,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f)
                        )
                        mapInfo.auditPassed?.let { passed ->
                            MetaTag(
                                if (passed) "AUDIT 100% ✔" else "AUDIT ${mapInfo.auditPct}%",
                                if (passed) MonitorPalette.Emerald else MonitorPalette.Amber
                            )
                        }
                    }

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        CompactStatTile("PART", detail.partLabel.ifBlank { "Part 1" }, Modifier.weight(1f))
                        CompactStatTile("FILES", "${detail.mappedFilesTotal}", Modifier.weight(1f))
                        CompactStatTile(
                            "PART LINES",
                            if (mapInfo.expectedPartLines > 0) fmtNum(mapInfo.expectedPartLines) else "—",
                            Modifier.weight(1f)
                        )
                    }
                }
            }
        }

        if (detail.mappedFiles.isEmpty()) {
            item(key = "empty_map_files") {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(vertical = 36.dp),
                    contentAlignment = Alignment.Center
                ) {
                    Column(
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        Icon(Icons.Default.FolderOpen, contentDescription = null, tint = MonitorPalette.TextMuted, modifier = Modifier.size(34.dp))
                        Text(
                            "No `_map.md` files indexed for this session",
                            color = MonitorPalette.TextPrimary,
                            fontSize = 13.sp,
                            fontWeight = FontWeight.SemiBold
                        )
                        Text(
                            "Once G1 scans and parses `_map.md`, every file, type, and line span appears here.",
                            color = MonitorPalette.TextMuted,
                            fontSize = 11.5.sp
                        )
                    }
                }
            }
        } else {
            items(detail.mappedFiles, key = { "${it.index}_${it.filePath}" }) { file ->
                val typeColor = fileCategoryColor(file.category)
                Card(
                    colors = CardDefaults.cardColors(
                        containerColor = if (file.isActive) MonitorPalette.EmeraldSoft.copy(alpha = 0.35f) else MonitorPalette.Surface
                    ),
                    border = BorderStroke(
                        if (file.isActive) 1.5.dp else 1.dp,
                        if (file.isActive) MonitorPalette.Emerald else MonitorPalette.Border
                    ),
                    shape = RoundedCornerShape(12.dp)
                ) {
                    Column(
                        modifier = Modifier.fillMaxWidth().padding(12.dp),
                        verticalArrangement = Arrangement.spacedBy(5.dp)
                    ) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Row(
                                modifier = Modifier.weight(1f).padding(end = 8.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(6.dp)
                            ) {
                                Text(
                                    "#${file.index}",
                                    color = MonitorPalette.TextMuted,
                                    fontSize = 11.sp,
                                    fontWeight = FontWeight.Bold,
                                    fontFamily = FontFamily.Monospace
                                )
                                Text(
                                    file.fileName,
                                    color = MonitorPalette.TextPrimary,
                                    fontSize = 13.sp,
                                    fontWeight = FontWeight.Bold,
                                    fontFamily = FontFamily.Monospace,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis
                                )
                            }
                            if (file.isActive) {
                                MetaTag(
                                    if (activeLine > 0) "ACTIVE · LN ${fmtNum(activeLine)}" else "ACTIVE",
                                    MonitorPalette.Emerald
                                )
                            }
                        }

                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            MetaTag(file.typeLabel.ifBlank { file.fileType }, typeColor)
                            val span = buildString {
                                if (file.startLine > 0 && file.endLine >= file.startLine) {
                                    append("Ln ${fmtNum(file.startLine)}–${fmtNum(file.endLine)}")
                                }
                                if (file.declaredLines > 0) {
                                    if (isNotEmpty()) append(" · ")
                                    append("${fmtNum(file.declaredLines)}L")
                                }
                                if (file.declaredBytes > 0) {
                                    if (isNotEmpty()) append(" · ")
                                    append(formatBytesCompact(file.declaredBytes))
                                }
                            }
                            Text(
                                span,
                                color = MonitorPalette.TextSecondary,
                                fontSize = 10.5.sp,
                                fontFamily = FontFamily.Monospace
                            )
                        }

                        if (file.filePath.isNotBlank() && file.filePath != file.fileName) {
                            Text(
                                file.filePath,
                                color = MonitorPalette.TextMuted,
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
    "stall" -> MonitorPalette.Crimson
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
