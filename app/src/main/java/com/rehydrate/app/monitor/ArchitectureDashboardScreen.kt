package com.rehydrate.app.monitor

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AccountTree
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.ChevronRight
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.DesktopWindows
import androidx.compose.material.icons.filled.Layers
import androidx.compose.material.icons.filled.PhoneAndroid
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Storage
import androidx.compose.material.icons.filled.TabletAndroid
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import java.text.NumberFormat
import java.util.Locale

private enum class MobileArchTab(val label: String) {
    OVERVIEW("Overview"),
    PERSISTENCE("Postgres & DB"),
    DEVICES("Pixel 8 & 10"),
    CAPABILITIES("Capabilities")
}

private fun fmtArchInt(v: Int): String = NumberFormat.getIntegerInstance(Locale.US).format(v)

private fun fmtArchBytes(b: Long): String {
    if (b <= 0L) return "0 B"
    if (b < 1024L) return "$b B"
    if (b < 1024L * 1024L) return String.format(Locale.US, "%.1f KB", b / 1024.0)
    return String.format(Locale.US, "%.2f MB", b / (1024.0 * 1024.0))
}

/**
 * Dynamic, data-driven Live Architecture & Persistence Dashboard rendered on launch
 * (and reopenable anytime from the top navbar "Arch" button) across BOTH:
 *  - 1080p Desktop Mode (multi-column studio bento layout)
 *  - Phone View (compact vertical scrollable layout)
 */
@Composable
internal fun ArchitectureDashboardDialog(
    state: MonitorViewModel.MonitorUiState,
    isDesktopWide: Boolean,
    resolutionTag: String,
    onRefresh: () -> Unit,
    onChangeHideOnStartup: (Boolean) -> Unit,
    onDismiss: () -> Unit
) {
    var activeTab by remember { mutableStateOf(MobileArchTab.OVERVIEW) }
    val snap = state.architectureDashboard
    val localP10 = state.localDevicePersistence

    Dialog(
        onDismissRequest = onDismiss,
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth(if (isDesktopWide) 0.94f else 0.97f)
                .fillMaxHeight(if (isDesktopWide) 0.93f else 0.92f)
                .clip(RoundedCornerShape(14.dp))
                .background(Color(0xFF0A101D))
                .border(1.dp, MonitorPalette.Cyan.copy(alpha = 0.42f), RoundedCornerShape(14.dp))
        ) {
            // 1. Header Bar
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(Color(0xFF0E1628))
                    .padding(horizontal = 12.dp, vertical = 9.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    modifier = Modifier.weight(1f).padding(end = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Box(
                        modifier = Modifier
                            .size(28.dp)
                            .clip(RoundedCornerShape(7.dp))
                            .background(MonitorPalette.Cyan.copy(alpha = 0.16f))
                            .border(1.dp, MonitorPalette.Cyan.copy(alpha = 0.55f), RoundedCornerShape(7.dp)),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(Icons.Default.AccountTree, contentDescription = null, tint = MonitorPalette.Cyan, modifier = Modifier.size(16.dp))
                    }
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            "Rehydrate Live Architecture & Persistence",
                            color = MonitorPalette.TextPrimary,
                            fontSize = if (isDesktopWide) 13.5.sp else 12.5.sp,
                            fontWeight = FontWeight.ExtraBold,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                        Text(
                            "Postgres / SQLite · FastAPI · Web UI · Pixel 8 Pro · Pixel 10 Pro XL ($resolutionTag)",
                            color = MonitorPalette.TextMuted,
                            fontSize = 9.5.sp,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                }

                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(5.dp)
                ) {
                    if (snap != null && isDesktopWide) {
                        val pgCol = if (snap.pgReachable) MonitorPalette.Emerald else MonitorPalette.Amber
                        ArchMiniBadge(
                            if (snap.pgReachable) "PG LIVE" else "PG OFF → ${snap.activeDriver.uppercase()}",
                            pgCol
                        )
                        ArchMiniBadge(
                            if (snap.pixel8?.connected == true) "P8 ON" else "P8 OFF",
                            if (snap.pixel8?.connected == true) MonitorPalette.Cyan else MonitorPalette.TextMuted
                        )
                        ArchMiniBadge(
                            if (snap.pixel10?.connected == true) "P10 ON" else "P10 LOCAL",
                            MonitorPalette.Violet
                        )
                    }
                    IconButton(onClick = onRefresh, modifier = Modifier.size(28.dp)) {
                        if (state.isLoadingArchDashboard) {
                            CircularProgressIndicator(modifier = Modifier.size(13.dp), strokeWidth = 2.dp, color = MonitorPalette.Cyan)
                        } else {
                            Icon(Icons.Default.Refresh, contentDescription = "Refresh", tint = MonitorPalette.Cyan, modifier = Modifier.size(16.dp))
                        }
                    }
                    IconButton(onClick = onDismiss, modifier = Modifier.size(28.dp)) {
                        Icon(Icons.Default.Close, contentDescription = "Close", tint = MonitorPalette.TextSecondary, modifier = Modifier.size(16.dp))
                    }
                }
            }

            HorizontalDivider(color = MonitorPalette.Border, thickness = 1.dp)

            // 2. Section Tabs
            LazyRow(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(Color(0xFF0C1322))
                    .padding(horizontal = 10.dp, vertical = 6.dp),
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                items(MobileArchTab.entries, key = { it.name }) { tab ->
                    val sel = activeTab == tab
                    Box(
                        modifier = Modifier
                            .clip(RoundedCornerShape(6.dp))
                            .background(if (sel) MonitorPalette.Cyan.copy(alpha = 0.20f) else MonitorPalette.SurfaceInset)
                            .border(1.dp, if (sel) MonitorPalette.Cyan else MonitorPalette.Border, RoundedCornerShape(6.dp))
                            .clickable { activeTab = tab }
                            .padding(horizontal = 10.dp, vertical = 4.dp)
                    ) {
                        Text(
                            tab.label,
                            color = if (sel) MonitorPalette.Cyan else MonitorPalette.TextSecondary,
                            fontSize = 10.sp,
                            fontWeight = if (sel) FontWeight.ExtraBold else FontWeight.Medium,
                            fontFamily = FontFamily.Monospace
                        )
                    }
                }
            }

            HorizontalDivider(color = MonitorPalette.Border, thickness = 1.dp)

            // 3. Scrollable Data-Driven Body
            LazyColumn(
                modifier = Modifier
                    .fillMaxWidth()
                    .weight(1f),
                contentPadding = PaddingValues(10.dp),
                verticalArrangement = Arrangement.spacedBy(9.dp)
            ) {
                if (snap == null) {
                    item(key = "loading") {
                        Row(
                            modifier = Modifier.fillMaxWidth().padding(24.dp),
                            horizontalArrangement = Arrangement.Center,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp, color = MonitorPalette.Cyan)
                            Spacer(modifier = Modifier.width(10.dp))
                            Text(
                                "Probing PostgreSQL, SQLite, and Pixel 8 / Pixel 10 state...",
                                color = MonitorPalette.TextSecondary,
                                fontSize = 11.sp,
                                fontFamily = FontFamily.Monospace
                            )
                        }
                    }
                } else {
                    // Elephant-in-the-Room Persistence Banner
                    item(key = "elephant") {
                        val isOk = snap.elephantSeverity == "ok"
                        val bannerCol = if (isOk) MonitorPalette.Emerald else MonitorPalette.Amber
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(9.dp))
                                .background(bannerCol.copy(alpha = 0.12f))
                                .border(1.dp, bannerCol.copy(alpha = 0.55f), RoundedCornerShape(9.dp))
                                .padding(horizontal = 10.dp, vertical = 8.dp),
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            verticalAlignment = Alignment.Top
                        ) {
                            Icon(
                                if (isOk) Icons.Default.CheckCircle else Icons.Default.Warning,
                                contentDescription = null,
                                tint = bannerCol,
                                modifier = Modifier.size(16.dp).padding(top = 1.dp)
                            )
                            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                Text(
                                    snap.elephantTitle.ifBlank { "Active Driver: ${snap.activeDriver.uppercase()}" },
                                    color = if (isOk) Color(0xFFD1FAE5) else Color(0xFFFEF3C7),
                                    fontSize = 11.sp,
                                    fontWeight = FontWeight.ExtraBold
                                )
                                Text(
                                    snap.elephantDetail,
                                    color = MonitorPalette.TextSecondary,
                                    fontSize = 10.sp,
                                    lineHeight = 14.sp
                                )
                            }
                        }
                    }

                    // Live Topology Flow (Overview)
                    if (activeTab == MobileArchTab.OVERVIEW) {
                        item(key = "topology") {
                            ArchSectionTitle("LIVE SYSTEM TOPOLOGY")
                            Spacer(modifier = Modifier.height(5.dp))
                            if (isDesktopWide) {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    ArchTopoCard(
                                        eyebrow = "PRIMARY SOURCE + HUD",
                                        title = "Pixel 8 Pro (husky)",
                                        line1 = if (snap.pixel8?.connected == true) "ADB ${snap.pixel8.serial}" else "Offline",
                                        line2 = "${fmtArchBytes(snap.pixel8?.totalPrefsBytes ?: 0L)} prefs · ${if (snap.pixel8?.overlayHudRunning == true) "HUD Live" else "Standby"}",
                                        accent = MonitorPalette.Cyan,
                                        modifier = Modifier.weight(1f),
                                        onClick = { activeTab = MobileArchTab.DEVICES }
                                    )
                                    Icon(Icons.Default.ChevronRight, contentDescription = null, tint = MonitorPalette.TextMuted, modifier = Modifier.size(16.dp))
                                    ArchTopoCard(
                                        eyebrow = "ORCHESTRATOR",
                                        title = "FastAPI :8000",
                                        line1 = "${snap.sessionsTotal} sess · ${snap.wsClientsTotal} WS (${snap.wsClientsMobileLite} lite)",
                                        line2 = snap.activeProjectName.ifBlank { "G1–G5 DAG Engine" },
                                        accent = MonitorPalette.Sky,
                                        modifier = Modifier.weight(1f),
                                        onClick = { activeTab = MobileArchTab.CAPABILITIES }
                                    )
                                    Icon(Icons.Default.ChevronRight, contentDescription = null, tint = MonitorPalette.TextMuted, modifier = Modifier.size(16.dp))
                                    ArchTopoCard(
                                        eyebrow = "PERSISTENCE",
                                        title = if (snap.pgReachable) "PostgreSQL Live" else "PG Off → SQLite",
                                        line1 = "${fmtArchInt(snap.coreDocumentLinesCount)} lines · ${fmtArchInt(snap.coreFramesCount)} frames",
                                        line2 = "${snap.sessionDbFilesCount} sess DBs (${snap.sessionDbsTotalGb} GB)",
                                        accent = if (snap.pgReachable) MonitorPalette.Emerald else MonitorPalette.Amber,
                                        modifier = Modifier.weight(1f),
                                        onClick = { activeTab = MobileArchTab.PERSISTENCE }
                                    )
                                    Icon(Icons.Default.ChevronRight, contentDescription = null, tint = MonitorPalette.TextMuted, modifier = Modifier.size(16.dp))
                                    ArchTopoCard(
                                        eyebrow = "MONITOR + 1080p",
                                        title = "Web UI & Pixel 10",
                                        line1 = "P10: ${fmtArchBytes(localP10.totalPrefsBytes)} prefs · ${localP10.usedJavaHeapMb}MB heap",
                                        line2 = "${localP10.cachedNotificationsCount} alerts · $resolutionTag",
                                        accent = MonitorPalette.Violet,
                                        modifier = Modifier.weight(1f),
                                        onClick = { activeTab = MobileArchTab.DEVICES }
                                    )
                                }
                            } else {
                                Column(verticalArrangement = Arrangement.spacedBy(5.dp)) {
                                    ArchTopoCard(
                                        eyebrow = "1. SOURCE + HUD",
                                        title = "Pixel 8 Pro (husky) → FastAPI :8000",
                                        line1 = "${if (snap.pixel8?.connected == true) "P8 Online" else "P8 Offline"} · ${snap.sessionsTotal} sessions",
                                        line2 = "ADB/HID Teams Markdown Source + Display 0 HUD",
                                        accent = MonitorPalette.Cyan,
                                        modifier = Modifier.fillMaxWidth(),
                                        onClick = { activeTab = MobileArchTab.DEVICES }
                                    )
                                    ArchTopoCard(
                                        eyebrow = "2. PERSISTENCE LAYER",
                                        title = if (snap.pgReachable) "PostgreSQL Active + Disk" else "PostgreSQL (Off) → SQLite WAL",
                                        line1 = "${fmtArchInt(snap.coreDocumentLinesCount)} OCR lines · ${fmtArchInt(snap.coreFramesCount)} frames",
                                        line2 = "${snap.sessionDbFilesCount} dynamic session DBs (${snap.sessionDbsTotalGb} GB)",
                                        accent = if (snap.pgReachable) MonitorPalette.Emerald else MonitorPalette.Amber,
                                        modifier = Modifier.fillMaxWidth(),
                                        onClick = { activeTab = MobileArchTab.PERSISTENCE }
                                    )
                                    ArchTopoCard(
                                        eyebrow = "3. CONTROL & MONITOR UI",
                                        title = "Web UI Studio & Pixel 10 Pro XL",
                                        line1 = "This P10: ${fmtArchBytes(localP10.totalPrefsBytes)} local prefs · ${localP10.usedJavaHeapMb}MB heap",
                                        line2 = "${localP10.cachedNotificationsCount} cached alerts · ${localP10.dismissedAlertsCount} dismissed · ${localP10.escalatedAlertsCount} escalated",
                                        accent = MonitorPalette.Violet,
                                        modifier = Modifier.fillMaxWidth(),
                                        onClick = { activeTab = MobileArchTab.DEVICES }
                                    )
                                }
                            }
                        }
                    }

                    // Persistence: PostgreSQL + Core SQLite + Session DBs + Disk
                    if (activeTab == MobileArchTab.OVERVIEW || activeTab == MobileArchTab.PERSISTENCE) {
                        item(key = "persistence_cards") {
                            ArchSectionTitle("POSTGRESQL, ACTIVE SQLITE & DISK PERSISTENCE")
                            Spacer(modifier = Modifier.height(5.dp))
                            if (isDesktopWide) {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    ArchPostgresCard(snap = snap, modifier = Modifier.weight(1f))
                                    ArchCoreDbCard(snap = snap, modifier = Modifier.weight(1f))
                                }
                            } else {
                                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                    ArchPostgresCard(snap = snap, modifier = Modifier.fillMaxWidth())
                                    ArchCoreDbCard(snap = snap, modifier = Modifier.fillMaxWidth())
                                }
                            }
                        }

                        if (snap.topSessionDbs.isNotEmpty()) {
                            item(key = "session_dbs") {
                                Column(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .clip(RoundedCornerShape(9.dp))
                                        .background(MonitorPalette.Surface)
                                        .border(1.dp, MonitorPalette.Border, RoundedCornerShape(9.dp))
                                        .padding(10.dp),
                                    verticalArrangement = Arrangement.spacedBy(5.dp)
                                ) {
                                    Row(
                                        modifier = Modifier.fillMaxWidth(),
                                        horizontalArrangement = Arrangement.SpaceBetween,
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        Text(
                                            "Dynamic Per-Session DBs (${snap.sessionDbFilesCount} files · ${snap.sessionDbsTotalGb} GB)",
                                            color = MonitorPalette.TextPrimary,
                                            fontSize = 11.sp,
                                            fontWeight = FontWeight.Bold
                                        )
                                        ArchMiniBadge("Registry: ${snap.controlRegistryCount}", MonitorPalette.Violet)
                                    }
                                    snap.topSessionDbs.take(5).forEach { sdb ->
                                        Row(
                                            modifier = Modifier
                                                .fillMaxWidth()
                                                .clip(RoundedCornerShape(6.dp))
                                                .background(MonitorPalette.SurfaceInset)
                                                .padding(horizontal = 8.dp, vertical = 5.dp),
                                            horizontalArrangement = Arrangement.SpaceBetween,
                                            verticalAlignment = Alignment.CenterVertically
                                        ) {
                                            Text(
                                                sdb.name,
                                                color = MonitorPalette.Cyan,
                                                fontSize = 9.5.sp,
                                                fontFamily = FontFamily.Monospace,
                                                maxLines = 1,
                                                overflow = TextOverflow.Ellipsis,
                                                modifier = Modifier.weight(1f).padding(end = 6.dp)
                                            )
                                            Text(
                                                "${String.format(Locale.US, "%.1f", sdb.sizeMb)} MB · ${fmtArchInt(sdb.frameImages)} blobs · ${sdb.tableCount} tbl",
                                                color = MonitorPalette.TextSecondary,
                                                fontSize = 9.sp,
                                                fontFamily = FontFamily.Monospace,
                                                maxLines = 1
                                            )
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // Pixel 8 Pro & Pixel 10 Pro XL Persisted Mobile UI Data + Capabilities
                    if (activeTab == MobileArchTab.OVERVIEW || activeTab == MobileArchTab.DEVICES) {
                        item(key = "device_cards") {
                            ArchSectionTitle("MOBILE UI PERSISTENCE & CAPABILITIES (PIXEL 8 PRO vs PIXEL 10 PRO XL)")
                            Spacer(modifier = Modifier.height(5.dp))
                            if (isDesktopWide) {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    ArchDeviceDetailCard(
                                        dev = snap.pixel8,
                                        localOverride = null,
                                        isPixel10 = false,
                                        modifier = Modifier.weight(1f)
                                    )
                                    ArchDeviceDetailCard(
                                        dev = snap.pixel10,
                                        localOverride = localP10,
                                        isPixel10 = true,
                                        modifier = Modifier.weight(1f)
                                    )
                                }
                            } else {
                                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                    ArchDeviceDetailCard(
                                        dev = snap.pixel8,
                                        localOverride = null,
                                        isPixel10 = false,
                                        modifier = Modifier.fillMaxWidth()
                                    )
                                    ArchDeviceDetailCard(
                                        dev = snap.pixel10,
                                        localOverride = localP10,
                                        isPixel10 = true,
                                        modifier = Modifier.fillMaxWidth()
                                    )
                                }
                            }
                        }
                    }

                    // 4-Interface Capabilities Summary
                    if (activeTab == MobileArchTab.OVERVIEW || activeTab == MobileArchTab.CAPABILITIES) {
                        item(key = "iface_header") {
                            ArchSectionTitle("INTERFACE CAPABILITIES SUMMARY")
                        }
                        items(snap.interfaces, key = { it.id }) { iface ->
                            val accent = when (iface.id) {
                                "web_ui" -> MonitorPalette.Sky
                                "backend_persistence" -> MonitorPalette.Emerald
                                "pixel_8" -> MonitorPalette.Cyan
                                else -> MonitorPalette.Violet
                            }
                            Column(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clip(RoundedCornerShape(9.dp))
                                    .background(MonitorPalette.Surface)
                                    .border(1.dp, accent.copy(alpha = 0.4f), RoundedCornerShape(9.dp))
                                    .padding(10.dp),
                                verticalArrangement = Arrangement.spacedBy(4.dp)
                            ) {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Column(modifier = Modifier.weight(1f).padding(end = 6.dp)) {
                                        Text(iface.name, color = MonitorPalette.TextPrimary, fontSize = 11.5.sp, fontWeight = FontWeight.ExtraBold)
                                        Text("${iface.platform} · ${iface.role}", color = accent, fontSize = 9.5.sp, fontFamily = FontFamily.Monospace)
                                    }
                                    ArchMiniBadge(iface.authority.take(28), accent)
                                }
                                Text(
                                    "Persisted: ${iface.persistedData}",
                                    color = MonitorPalette.TextSecondary,
                                    fontSize = 9.5.sp,
                                    lineHeight = 13.5.sp
                                )
                                Text(
                                    "Transport: ${iface.transport}",
                                    color = MonitorPalette.TextMuted,
                                    fontSize = 9.sp,
                                    fontFamily = FontFamily.Monospace
                                )
                                iface.capabilities.forEach { cap ->
                                    Text(
                                        "• $cap",
                                        color = MonitorPalette.TextPrimary,
                                        fontSize = 9.5.sp,
                                        lineHeight = 13.5.sp
                                    )
                                }
                            }
                        }
                    }
                }
            }

            HorizontalDivider(color = MonitorPalette.Border, thickness = 1.dp)

            // 4. Footer with "Don't show on startup" Checkbox + Continue CTA
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(Color(0xFF0E1628))
                    .padding(horizontal = 12.dp, vertical = 7.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    modifier = Modifier
                        .weight(1f)
                        .clickable { onChangeHideOnStartup(!state.hideArchDashboardOnLaunch) }
                        .padding(end = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    Checkbox(
                        checked = state.hideArchDashboardOnLaunch,
                        onCheckedChange = onChangeHideOnStartup,
                        colors = CheckboxDefaults.colors(
                            checkedColor = MonitorPalette.Cyan,
                            uncheckedColor = MonitorPalette.TextSecondary,
                            checkmarkColor = Color.Black
                        ),
                        modifier = Modifier.size(24.dp)
                    )
                    Column {
                        Text(
                            "Don't show on startup",
                            color = MonitorPalette.TextPrimary,
                            fontSize = 11.sp,
                            fontWeight = FontWeight.SemiBold,
                            maxLines = 1
                        )
                        if (isDesktopWide) {
                            Text(
                                "Reopen anytime via the top bar \"Arch\" button",
                                color = MonitorPalette.TextMuted,
                                fontSize = 9.sp,
                                maxLines = 1
                            )
                        }
                    }
                }

                Row(
                    modifier = Modifier
                        .clip(RoundedCornerShape(8.dp))
                        .background(MonitorPalette.Cyan.copy(alpha = 0.22f))
                        .border(1.dp, MonitorPalette.Cyan, RoundedCornerShape(8.dp))
                        .clickable { onDismiss() }
                        .padding(horizontal = 12.dp, vertical = 7.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    Text(
                        if (isDesktopWide) "Continue to Studio" else "Continue",
                        color = Color(0xFFE0F2FE),
                        fontSize = 11.sp,
                        fontWeight = FontWeight.ExtraBold
                    )
                    Icon(Icons.Default.ChevronRight, contentDescription = null, tint = MonitorPalette.Cyan, modifier = Modifier.size(15.dp))
                }
            }
        }
    }
}

@Composable
private fun ArchSectionTitle(text: String) {
    Text(
        text,
        color = MonitorPalette.TextMuted,
        fontSize = 9.5.sp,
        fontWeight = FontWeight.ExtraBold,
        fontFamily = FontFamily.Monospace
    )
}

@Composable
private fun ArchMiniBadge(text: String, accent: Color) {
    Box(
        modifier = Modifier
            .clip(RoundedCornerShape(5.dp))
            .background(accent.copy(alpha = 0.16f))
            .border(1.dp, accent.copy(alpha = 0.55f), RoundedCornerShape(5.dp))
            .padding(horizontal = 6.dp, vertical = 2.dp)
    ) {
        Text(
            text,
            color = accent,
            fontSize = 8.5.sp,
            fontWeight = FontWeight.ExtraBold,
            fontFamily = FontFamily.Monospace,
            maxLines = 1,
            softWrap = false
        )
    }
}

@Composable
private fun ArchTopoCard(
    eyebrow: String,
    title: String,
    line1: String,
    line2: String,
    accent: Color,
    modifier: Modifier = Modifier,
    onClick: () -> Unit
) {
    Column(
        modifier = modifier
            .clip(RoundedCornerShape(8.dp))
            .background(MonitorPalette.Surface)
            .border(1.dp, accent.copy(alpha = 0.45f), RoundedCornerShape(8.dp))
            .clickable { onClick() }
            .padding(8.dp),
        verticalArrangement = Arrangement.spacedBy(2.dp)
    ) {
        Text(eyebrow, color = MonitorPalette.TextMuted, fontSize = 8.sp, fontWeight = FontWeight.ExtraBold, fontFamily = FontFamily.Monospace, maxLines = 1)
        Text(title, color = MonitorPalette.TextPrimary, fontSize = 10.5.sp, fontWeight = FontWeight.ExtraBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
        Text(line1, color = accent, fontSize = 9.sp, fontFamily = FontFamily.Monospace, maxLines = 1, overflow = TextOverflow.Ellipsis)
        Text(line2, color = MonitorPalette.TextSecondary, fontSize = 8.5.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
    }
}

@Composable
private fun ArchPostgresCard(snap: ArchitectureDashboardSnapshot, modifier: Modifier = Modifier) {
    val col = if (snap.pgReachable) MonitorPalette.Emerald else MonitorPalette.Amber
    Column(
        modifier = modifier
            .clip(RoundedCornerShape(9.dp))
            .background(MonitorPalette.Surface)
            .border(1.dp, col.copy(alpha = 0.45f), RoundedCornerShape(9.dp))
            .padding(10.dp),
        verticalArrangement = Arrangement.spacedBy(5.dp)
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                Icon(Icons.Default.Storage, contentDescription = null, tint = col, modifier = Modifier.size(14.dp))
                Text("PostgreSQL Engine", color = MonitorPalette.TextPrimary, fontSize = 11.sp, fontWeight = FontWeight.Bold)
            }
            ArchMiniBadge(if (snap.pgReachable) "ONLINE" else "OFFLINE → FALLBACK", col)
        }
        Text(
            "${snap.pgHost}:${snap.pgPort} · mode=${snap.configuredBackend} · control=${snap.pgControlDb}",
            color = MonitorPalette.TextSecondary,
            fontSize = 9.sp,
            fontFamily = FontFamily.Monospace
        )
        if (snap.pgReachable && snap.pgDatabases.isNotEmpty()) {
            snap.pgDatabases.take(6).forEach { db ->
                Text(
                    "• ${db.name} (${db.role}): ${db.tableCount} tbl · ${fmtArchInt(db.totalRows)} rows · ${db.sizeMb} MB",
                    color = MonitorPalette.TextPrimary,
                    fontSize = 9.5.sp,
                    fontFamily = FontFamily.Monospace
                )
            }
        } else {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(6.dp))
                    .background(MonitorPalette.Amber.copy(alpha = 0.10f))
                    .border(1.dp, MonitorPalette.Amber.copy(alpha = 0.35f), RoundedCornerShape(6.dp))
                    .padding(7.dp)
            ) {
                Text(
                    "Probe: ${snap.pgError.ifBlank { "Port 5432 unreachable (Docker Postgres stopped)" }}. Run `docker compose up -d postgres` to enable PG; all writes safely persist to SQLite WAL.",
                    color = Color(0xFFFDE68A),
                    fontSize = 9.sp,
                    lineHeight = 13.sp
                )
            }
        }
    }
}

@Composable
private fun ArchCoreDbCard(snap: ArchitectureDashboardSnapshot, modifier: Modifier = Modifier) {
    Column(
        modifier = modifier
            .clip(RoundedCornerShape(9.dp))
            .background(MonitorPalette.Surface)
            .border(1.dp, MonitorPalette.Cyan.copy(alpha = 0.4f), RoundedCornerShape(9.dp))
            .padding(10.dp),
        verticalArrangement = Arrangement.spacedBy(5.dp)
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text("Core DB (${snap.coreDbName}) & Disk", color = MonitorPalette.TextPrimary, fontSize = 11.sp, fontWeight = FontWeight.Bold)
            ArchMiniBadge("${snap.coreDbSizeMb} MB · ${snap.coreDbTableCount} tbl", MonitorPalette.Cyan)
        }
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(5.dp)) {
            ArchStatBox("OCR Lines", fmtArchInt(snap.coreDocumentLinesCount), MonitorPalette.Emerald, Modifier.weight(1f))
            ArchStatBox("Frames", fmtArchInt(snap.coreFramesCount), MonitorPalette.Cyan, Modifier.weight(1f))
            ArchStatBox("Projects", fmtArchInt(snap.coreProjectsCount), MonitorPalette.Violet, Modifier.weight(1f))
        }
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(5.dp)) {
            ArchStatBox("VFS Files", fmtArchInt(snap.coreVfsFilesCount), MonitorPalette.Sky, Modifier.weight(1f))
            ArchStatBox("Master", fmtArchInt(snap.corePlatformMasterCount), MonitorPalette.Emerald, Modifier.weight(1f))
            ArchStatBox("Sessions", fmtArchInt(snap.coreSessionsCount), MonitorPalette.Amber, Modifier.weight(1f))
        }
        Text(
            "Disk: ${fmtArchInt(snap.diskFramesCount)} PNG (${snap.diskFramesMb} MB) · ${fmtArchInt(snap.diskThumbsCount)} WebP (${snap.diskThumbsMb} MB) · ${snap.diskSandboxesCount} sandboxes",
            color = MonitorPalette.TextMuted,
            fontSize = 8.5.sp,
            fontFamily = FontFamily.Monospace
        )
    }
}

@Composable
private fun ArchStatBox(label: String, value: String, color: Color, modifier: Modifier = Modifier) {
    Column(
        modifier = modifier
            .clip(RoundedCornerShape(6.dp))
            .background(MonitorPalette.SurfaceInset)
            .border(1.dp, MonitorPalette.Border, RoundedCornerShape(6.dp))
            .padding(horizontal = 6.dp, vertical = 4.dp)
    ) {
        Text(value, color = color, fontSize = 10.5.sp, fontWeight = FontWeight.ExtraBold, fontFamily = FontFamily.Monospace, maxLines = 1)
        Text(label, color = MonitorPalette.TextMuted, fontSize = 8.sp, maxLines = 1)
    }
}

@Composable
private fun ArchDeviceDetailCard(
    dev: ArchDeviceNodeInfo?,
    localOverride: LocalDevicePersistenceSummary?,
    isPixel10: Boolean,
    modifier: Modifier = Modifier
) {
    val accent = if (isPixel10) MonitorPalette.Violet else MonitorPalette.Cyan
    val title = dev?.displayName?.ifBlank { if (isPixel10) "Pixel 10 Pro XL" else "Pixel 8 Pro" }
        ?: if (isPixel10) "Pixel 10 Pro XL" else "Pixel 8 Pro"
    val codename = dev?.codename?.ifBlank { if (isPixel10) "mustang" else "husky" } ?: if (isPixel10) "mustang" else "husky"
    val isOnline = dev?.connected == true || localOverride != null
    val prefsBytes = localOverride?.totalPrefsBytes?.takeIf { it > 0L } ?: (dev?.totalPrefsBytes ?: 0L)
    val cachedAlerts = localOverride?.cachedNotificationsCount ?: (dev?.cachedNotificationsCount ?: 0)
    val dismissedAlerts = localOverride?.dismissedAlertsCount ?: (dev?.dismissedAlertsCount ?: 0)
    val escalatedAlerts = localOverride?.escalatedAlertsCount ?: (dev?.escalatedAlertsCount ?: 0)
    val snapSummary = localOverride?.cachedSnapshotSummary?.ifBlank { dev?.cachedSnapshotSummary.orEmpty() }
        ?: dev?.cachedSnapshotSummary.orEmpty()
    val keys = if (localOverride != null && localOverride.keysPresent.isNotEmpty()) localOverride.keysPresent else dev?.keysPresent.orEmpty()

    Column(
        modifier = modifier
            .clip(RoundedCornerShape(9.dp))
            .background(MonitorPalette.Surface)
            .border(1.dp, accent.copy(alpha = 0.45f), RoundedCornerShape(9.dp))
            .padding(10.dp),
        verticalArrangement = Arrangement.spacedBy(5.dp)
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                Icon(
                    if (isPixel10) Icons.Default.TabletAndroid else Icons.Default.PhoneAndroid,
                    contentDescription = null,
                    tint = accent,
                    modifier = Modifier.size(14.dp)
                )
                Text("$title ($codename)", color = MonitorPalette.TextPrimary, fontSize = 11.sp, fontWeight = FontWeight.ExtraBold)
            }
            ArchMiniBadge(if (isOnline) (if (isPixel10) "THIS DEVICE" else "ONLINE") else "OFFLINE", if (isOnline) accent else MonitorPalette.TextMuted)
        }

        Text(
            dev?.role?.ifBlank { if (isPixel10) "Companion Monitor & 1080p Studio" else "Primary Capture Host & Display 0 HUD" }
                ?: "",
            color = accent,
            fontSize = 9.5.sp,
            fontWeight = FontWeight.SemiBold
        )

        val metaLine = buildString {
            if (!dev?.serial.isNullOrBlank()) append("ADB ${dev?.serial}")
            val osVer = localOverride?.androidVersion?.ifBlank { dev?.androidVersion.orEmpty() } ?: dev?.androidVersion.orEmpty()
            if (osVer.isNotBlank()) {
                if (isNotEmpty()) append(" · ")
                append("Android $osVer")
            }
            if (localOverride != null && localOverride.maxJavaHeapMb > 0) {
                if (isNotEmpty()) append(" · ")
                append("Heap ${localOverride.usedJavaHeapMb}/${localOverride.maxJavaHeapMb}MB")
            }
        }
        if (metaLine.isNotBlank()) {
            Text(metaLine, color = MonitorPalette.TextMuted, fontSize = 8.5.sp, fontFamily = FontFamily.Monospace)
        }

        // On-Device Persisted Data Box
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(7.dp))
                .background(MonitorPalette.SurfaceInset)
                .border(1.dp, MonitorPalette.Border, RoundedCornerShape(7.dp))
                .padding(7.dp),
            verticalArrangement = Arrangement.spacedBy(3.dp)
        ) {
            Text(
                "ON-DEVICE PERSISTED MOBILE UI DATA (${fmtArchBytes(prefsBytes)})",
                color = MonitorPalette.Sky,
                fontSize = 8.5.sp,
                fontWeight = FontWeight.ExtraBold,
                fontFamily = FontFamily.Monospace
            )
            Text(
                "Alerts: $cachedAlerts cached · $dismissedAlerts dismissed · $escalatedAlerts escalated",
                color = MonitorPalette.TextPrimary,
                fontSize = 9.5.sp,
                fontFamily = FontFamily.Monospace
            )
            if (isPixel10) {
                Text(
                    "In-Memory LRU: 16 MB WebP Thumbs + 12 MB Full-Res PNG",
                    color = MonitorPalette.TextSecondary,
                    fontSize = 8.5.sp,
                    fontFamily = FontFamily.Monospace
                )
            }
            if (snapSummary.isNotBlank()) {
                Text(
                    "Cached Snapshot: $snapSummary",
                    color = Color(0xFFFDE68A),
                    fontSize = 8.5.sp,
                    fontFamily = FontFamily.Monospace,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis
                )
            }
            if (keys.isNotEmpty()) {
                Text(
                    "Keys: ${keys.joinToString(", ")}",
                    color = MonitorPalette.TextMuted,
                    fontSize = 8.sp,
                    fontFamily = FontFamily.Monospace,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis
                )
            }
        }

        // Capabilities
        val caps = dev?.capabilities.orEmpty()
        if (caps.isNotEmpty()) {
            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text("CAPABILITIES", color = MonitorPalette.TextMuted, fontSize = 8.sp, fontWeight = FontWeight.ExtraBold, fontFamily = FontFamily.Monospace)
                caps.forEach { cap ->
                    Text("• $cap", color = MonitorPalette.TextSecondary, fontSize = 9.sp, lineHeight = 12.5.sp)
                }
            }
        }
    }
}
