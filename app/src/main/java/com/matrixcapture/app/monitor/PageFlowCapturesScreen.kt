package com.matrixcapture.app.monitor

import android.graphics.Bitmap
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.calculateCentroidSize
import androidx.compose.foundation.gestures.calculatePan
import androidx.compose.foundation.gestures.calculateZoom
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.ChevronLeft
import androidx.compose.material.icons.filled.ChevronRight
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Description
import androidx.compose.material.icons.filled.FirstPage
import androidx.compose.material.icons.filled.FolderOpen
import androidx.compose.material.icons.filled.Map
import androidx.compose.material.icons.filled.Pause
import androidx.compose.material.icons.filled.PhotoLibrary
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Remove
import androidx.compose.material.icons.filled.Replay
import androidx.compose.material.icons.filled.SkipNext
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material.icons.filled.ZoomIn
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.positionChanged
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.compose.ui.zIndex
import kotlinx.coroutines.launch
import java.text.NumberFormat
import java.util.Locale
import kotlin.math.abs
import kotlin.math.hypot
import kotlin.math.roundToInt

/**
 * Live Text Capture Integrity Card shown on the Live Status tab,
 * tracking BOTH line-number continuity AND word-wrap text progression,
 * plus showing accurate `_map.md` + part capture counts.
 */
@Composable
fun TextCaptureHealthCard(
    health: TextCaptureHealth,
    capturedFramesCount: Int,
    mapFramesCount: Int = 0,
    onOpenCaptures: (() -> Unit)? = null,
    onOpenMapCaptures: (() -> Unit)? = null
) {
    val hasAnyCaptures = capturedFramesCount > 0 || mapFramesCount > 0
    val effectiveStatus = if (health.status == "idle" && hasAnyCaptures) "ok" else health.status
    val accent = textCaptureStatusColor(effectiveStatus)
    val badgeText = when (effectiveStatus.lowercase()) {
        "not_capturing" -> "TEXT NOT CAPTURING"
        "warning" -> "CAPTURE WARNING"
        "ok" -> if (capturedFramesCount == 0 && mapFramesCount > 0) "MAP CAPTURES READY" else "TEXT CAPTURING OK"
        else -> "STANDBY"
    }
    val modeLabel = when (health.trackingMode.lowercase()) {
        "word_wrap" -> "WORD WRAP"
        "hybrid" -> "LINE # + WRAP"
        "line_number" -> "LINE NUMBER"
        else -> if (mapFramesCount > 0) "MAP + PART" else "IDLE"
    }

    Card(
        colors = CardDefaults.cardColors(
            containerColor = if (effectiveStatus == "not_capturing") {
                MonitorPalette.CrimsonSurface.copy(alpha = 0.85f)
            } else {
                MonitorPalette.Surface
            }
        ),
        border = BorderStroke(
            if (effectiveStatus == "not_capturing") 1.5.dp else 1.dp,
            if (effectiveStatus == "not_capturing") MonitorPalette.Crimson else accent.copy(alpha = 0.45f)
        ),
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
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    Icon(
                        imageVector = if (effectiveStatus == "ok") Icons.Default.CheckCircle else Icons.Default.Warning,
                        contentDescription = null,
                        tint = accent,
                        modifier = Modifier.size(16.dp)
                    )
                    Text(
                        badgeText,
                        color = accent,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.ExtraBold,
                        fontFamily = FontFamily.Monospace
                    )
                }
                Box(
                    modifier = Modifier
                        .clip(RoundedCornerShape(6.dp))
                        .background(MonitorPalette.SurfaceInset)
                        .border(1.dp, MonitorPalette.BorderBright, RoundedCornerShape(6.dp))
                        .padding(horizontal = 7.dp, vertical = 2.dp)
                ) {
                    Text(
                        modeLabel,
                        color = MonitorPalette.Cyan,
                        fontSize = 9.5.sp,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace
                    )
                }
            }

            val summaryText = when {
                health.summary.isNotBlank() && !(capturedFramesCount == 0 && mapFramesCount > 0 && health.summary.contains("No image captures", ignoreCase = true)) ->
                    health.summary
                mapFramesCount > 0 && capturedFramesCount > 0 ->
                    "${fmtInt(capturedFramesCount)} part captures + ${fmtInt(mapFramesCount)} _map.md captures ready"
                mapFramesCount > 0 ->
                    "${fmtInt(mapFramesCount)} _map.md image captures available (part awaiting capture)"
                else -> ""
            }
            if (summaryText.isNotBlank()) {
                Text(
                    summaryText,
                    color = MonitorPalette.TextPrimary,
                    fontSize = 12.sp,
                    lineHeight = 16.sp
                )
            }

            // Dual tracker status pills: Line # Tracking + Word-Wrap Text Tracking
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                val lineVal = when {
                    health.issueCode in setOf("missing_gutter_line", "frozen_line_range", "empty_ocr_text") -> "NOT CAPTURING"
                    health.gapCount > 0 -> "${health.gapCount} GAP${if (health.gapCount == 1) "" else "S"}"
                    health.lineTrackingOk -> "OK"
                    else -> "CHECK"
                }
                val lineCol = when {
                    health.issueCode in setOf("missing_gutter_line", "frozen_line_range", "empty_ocr_text") -> MonitorPalette.Crimson
                    health.gapCount > 0 || !health.lineTrackingOk -> MonitorPalette.Amber
                    else -> MonitorPalette.Emerald
                }
                val wrapVal = when {
                    health.issueCode in setOf("wrap_text_frozen", "wrap_text_empty") -> "NOT CAPTURING"
                    health.wrapOverlapLossCount > 0 -> "OVERLAP LOST"
                    health.wrapPlaceStamp.isNotBlank() -> health.wrapPlaceStamp
                    health.wrapTrackingOk -> "OK"
                    else -> "CHECK"
                }
                val wrapCol = when {
                    health.issueCode in setOf("wrap_text_frozen", "wrap_text_empty") -> MonitorPalette.Crimson
                    health.wrapOverlapLossCount > 0 || !health.wrapTrackingOk -> MonitorPalette.Amber
                    health.wrapPlaceStamp.isNotBlank() -> MonitorPalette.Cyan
                    else -> MonitorPalette.Emerald
                }

                DualTrackerChip("LINE # TRACKING", lineVal, lineCol, Modifier.weight(1f))
                DualTrackerChip("WORD-WRAP TEXT", wrapVal, wrapCol, Modifier.weight(1f))
            }

            if (health.wrapTopAnchor.isNotBlank() || health.wrapBottomAnchor.isNotBlank()) {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(8.dp))
                        .background(MonitorPalette.SurfaceInset)
                        .border(1.dp, MonitorPalette.Border, RoundedCornerShape(8.dp))
                        .padding(horizontal = 9.dp, vertical = 6.dp),
                    verticalArrangement = Arrangement.spacedBy(2.dp)
                ) {
                    if (health.wrapTopAnchor.isNotBlank()) {
                        Text(
                            "TOP: ${health.wrapTopAnchor}",
                            color = MonitorPalette.Cyan,
                            fontSize = 10.sp,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                    if (health.wrapBottomAnchor.isNotBlank()) {
                        Text(
                            "BTM: ${health.wrapBottomAnchor}",
                            color = MonitorPalette.Violet,
                            fontSize = 10.sp,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                }
            }

            if (onOpenCaptures != null) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Row(
                        modifier = Modifier
                            .weight(1f)
                            .clip(RoundedCornerShape(8.dp))
                            .background(MonitorPalette.SurfaceInset)
                            .border(1.dp, MonitorPalette.Cyan.copy(alpha = 0.35f), RoundedCornerShape(8.dp))
                            .clickable { onOpenCaptures() }
                            .padding(horizontal = 10.dp, vertical = 8.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(6.dp),
                            modifier = Modifier.weight(1f)
                        ) {
                            Icon(
                                Icons.Default.PhotoLibrary,
                                contentDescription = null,
                                tint = MonitorPalette.Cyan,
                                modifier = Modifier.size(14.dp)
                            )
                            Text(
                                when {
                                    capturedFramesCount > 0 -> "CoverFlow (${fmtInt(capturedFramesCount)})"
                                    mapFramesCount > 0 -> "CoverFlow (${fmtInt(mapFramesCount)} map)"
                                    else -> "Open CoverFlow"
                                },
                                color = MonitorPalette.Cyan,
                                fontSize = 11.sp,
                                fontWeight = FontWeight.SemiBold,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                        }
                        Icon(
                            Icons.Default.ChevronRight,
                            contentDescription = null,
                            tint = MonitorPalette.Cyan,
                            modifier = Modifier.size(15.dp)
                        )
                    }

                    if (mapFramesCount > 0 && onOpenMapCaptures != null) {
                        Row(
                            modifier = Modifier
                                .clip(RoundedCornerShape(8.dp))
                                .background(MonitorPalette.Amber.copy(alpha = 0.14f))
                                .border(1.dp, MonitorPalette.Amber.copy(alpha = 0.5f), RoundedCornerShape(8.dp))
                                .clickable { onOpenMapCaptures() }
                                .padding(horizontal = 10.dp, vertical = 8.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(5.dp)
                        ) {
                            Icon(
                                Icons.Default.Map,
                                contentDescription = null,
                                tint = MonitorPalette.Amber,
                                modifier = Modifier.size(14.dp)
                            )
                            Text(
                                "_map (${fmtInt(mapFramesCount)})",
                                color = MonitorPalette.Amber,
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold,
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
private fun DualTrackerChip(
    label: String,
    value: String,
    color: Color,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier
            .clip(RoundedCornerShape(9.dp))
            .background(MonitorPalette.SurfaceInset)
            .border(1.dp, color.copy(alpha = 0.42f), RoundedCornerShape(9.dp))
            .padding(horizontal = 9.dp, vertical = 6.dp),
        verticalArrangement = Arrangement.spacedBy(2.dp)
    ) {
        Text(
            label,
            color = MonitorPalette.TextMuted,
            fontSize = 8.5.sp,
            fontWeight = FontWeight.Bold,
            fontFamily = FontFamily.Monospace
        )
        Text(
            value,
            color = color,
            fontSize = 11.sp,
            fontWeight = FontWeight.ExtraBold,
            fontFamily = FontFamily.Monospace,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis
        )
    }
}

/**
 * CoverFlow-style Captured Image Browser & Interactive Mini-Map.
 *
 * Key guarantees:
 *  - Strictly READ-ONLY: browsing `_map.md`, any project part, file, or Mini-Map position
 *    NEVER alters the Web UI session or active capture/OCR pipeline.
 *  - Strictly ON-DEMAND polling: polls ONLY while this tab is open, foregrounded, not paused,
 *    and following the live session.
 *  - Authentic 3D CoverFlow over THUMBNAILS ONLY, ordered newest-first (index 0 = most recent):
 *      * Flinging RIGHT (finger left -> right) reveals the MOST RECENT captures.
 *      * Flinging LEFT (finger right -> left) reveals PREVIOUS (older) captured images.
 *  - Tapping a flanking thumbnail smoothly centers it; tapping the CENTERED thumbnail opens
 *    the single-frame High-Resolution Zoom modal (pinch/buttons zoom in & out, NO swiping
 *    between high-res images, tapping the full-res image again backs out straight to the
 *    centered CoverFlow thumbnail).
 */
@Composable
fun PageFlowCapturesScreen(
    state: MonitorViewModel.MonitorUiState,
    onRefreshNow: () -> Unit,
    onTogglePollPaused: () -> Unit,
    onBrowseMapCaptures: (String, String, String) -> Unit,
    onBrowsePartCaptures: (String, String, String, Int?) -> Unit,
    onFollowLiveCaptures: () -> Unit,
    onJumpMiniMapIndex: (Int) -> Unit,
    onOpenProjectsBrowser: () -> Unit,
    onToggleSkipFile: (String, String, Int, Boolean, String, String, Int) -> Unit,
    onDismissSkipBanner: () -> Unit,
    getCachedFrameBitmap: (String, Boolean) -> Bitmap?,
    loadFrameBitmap: suspend (String, String, Boolean) -> Bitmap?
) {
    val snapshot = state.recentCaptures
    val frames = snapshot.frames
    val detail = state.selectedSession
    val health = if (snapshot.textCaptureHealth.framesChecked > 0 || snapshot.textCaptureHealth.status != "idle") {
        snapshot.textCaptureHealth
    } else {
        detail.textCaptureHealth
    }

    val scope = rememberCoroutineScope()
    var lightboxFrame by remember { mutableStateOf<CapturedFramePreview?>(null) }
    var expandHealthDetails by remember { mutableStateOf(false) }

    val effBundleId = snapshot.bundleId
        .ifBlank { detail.bundleId }
        .ifBlank { detail.mapInfo.bundleId }
        .ifBlank { state.projectsTree.bundles.firstOrNull { it.isActiveInSession }?.bundleId.orEmpty() }
    val effMapName = snapshot.mapFileName
        .ifBlank { detail.mapInfo.mapFileName }
        .ifBlank { state.projectsTree.bundles.firstOrNull { it.bundleId == effBundleId }?.mapFile?.mapFileName.orEmpty() }
    val mapCountBadge = maxOf(
        snapshot.mapFramesCount,
        detail.mapInfo.mapFramesCaptured,
        state.projectsTree.bundles.firstOrNull { it.bundleId == effBundleId }?.mapFramesCount ?: 0
    )
    val partCountBadge = maxOf(
        snapshot.partFramesCount,
        if (!snapshot.isMapCaptures) snapshot.totalFramesCount else detail.capturedFramesCount
    )

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = 12.dp, vertical = 8.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        // 1. Target Context + Read-Only Source Switcher Bar
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(12.dp))
                .background(MonitorPalette.Surface)
                .border(1.dp, MonitorPalette.Border, RoundedCornerShape(12.dp))
                .padding(horizontal = 10.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column(modifier = Modifier.weight(1f).padding(end = 6.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        val isReadOnlyStatic = !state.captureTarget.isLiveAuto || snapshot.readOnlyBrowse
                        val dotCol = when {
                            isReadOnlyStatic -> MonitorPalette.Sky
                            state.capturesPollingActive -> MonitorPalette.Emerald
                            else -> MonitorPalette.Amber
                        }
                        Box(modifier = Modifier.size(7.dp).clip(CircleShape).background(dotCol))
                        Text(
                            when {
                                isReadOnlyStatic -> "READ-ONLY BROWSE"
                                state.capturesPollingActive -> "LIVE POLL (5s)"
                                else -> "POLL PAUSED"
                            },
                            color = dotCol,
                            fontSize = 9.5.sp,
                            fontWeight = FontWeight.ExtraBold,
                            fontFamily = FontFamily.Monospace
                        )
                        if (snapshot.isMapCaptures) {
                            CaptureMiniBadge("_MAP.MD", MonitorPalette.Amber)
                        }
                        if (state.capturesLastSyncLabel.isNotBlank()) {
                            Text(
                                "· ${state.capturesLastSyncLabel}",
                                color = MonitorPalette.TextMuted,
                                fontSize = 9.sp,
                                fontFamily = FontFamily.Monospace
                            )
                        }
                    }
                    Text(
                        buildString {
                            val subj = state.captureTarget.label.ifBlank {
                                snapshot.partFileName.ifBlank { detail.partFileName.ifBlank { detail.projectName } }
                            }
                            if (subj.isNotBlank()) append(subj)
                            if (snapshot.totalFramesCount > 0) {
                                if (isNotEmpty()) append(" · ")
                                append("${fmtInt(snapshot.totalFramesCount)} captures")
                            }
                        }.ifBlank { "Select a session, _map.md, or part to browse captures" },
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
                    horizontalArrangement = Arrangement.spacedBy(3.dp)
                ) {
                    if (state.captureTarget.isLiveAuto) {
                        IconButton(onClick = onTogglePollPaused, modifier = Modifier.size(30.dp)) {
                            Icon(
                                imageVector = if (state.capturesPollPaused) Icons.Default.PlayArrow else Icons.Default.Pause,
                                contentDescription = if (state.capturesPollPaused) "Resume Polling" else "Pause Polling",
                                tint = if (state.capturesPollPaused) MonitorPalette.Emerald else MonitorPalette.Amber,
                                modifier = Modifier.size(17.dp)
                            )
                        }
                    }
                    IconButton(onClick = onRefreshNow, modifier = Modifier.size(30.dp)) {
                        if (state.isLoadingCaptures) {
                            CircularProgressIndicator(
                                modifier = Modifier.size(14.dp),
                                strokeWidth = 2.dp,
                                color = MonitorPalette.Cyan
                            )
                        } else {
                            Icon(
                                imageVector = Icons.Default.Refresh,
                                contentDescription = "Refresh Captures",
                                tint = MonitorPalette.Cyan,
                                modifier = Modifier.size(17.dp)
                            )
                        }
                    }
                }
            }

            // Quick Read-Only Target Chips: Follow Live | _map.md (N) | Part (M) | Browse Projects
            LazyRow(
                horizontalArrangement = Arrangement.spacedBy(6.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                item(key = "chip_live") {
                    val active = state.captureTarget.isLiveAuto
                    SourceQuickChip(
                        label = if (active) "● Live" else "↺ Follow Live",
                        selected = active,
                        accent = MonitorPalette.Emerald,
                        onClick = onFollowLiveCaptures
                    )
                }
                if (effBundleId.isNotBlank() || mapCountBadge > 0) {
                    item(key = "chip_map") {
                        val active = snapshot.isMapCaptures && state.captureTarget.source == "map"
                        SourceQuickChip(
                            label = if (mapCountBadge > 0) "_map.md (${fmtInt(mapCountBadge)})" else "_map.md",
                            selected = active,
                            accent = MonitorPalette.Amber,
                            icon = Icons.Default.Map,
                            onClick = {
                                onBrowseMapCaptures(
                                    effBundleId,
                                    effMapName,
                                    effMapName.ifBlank { "${detail.projectName}_map.md" }
                                )
                            }
                        )
                    }
                }
                if (detail.projectId.isNotBlank()) {
                    item(key = "chip_part") {
                        val active = !snapshot.isMapCaptures && state.captureTarget.source == "part" && state.captureTarget.projectId == detail.projectId
                        SourceQuickChip(
                            label = buildString {
                                append(detail.partLabel.ifBlank { "Part" })
                                if (partCountBadge > 0) append(" (${fmtInt(partCountBadge)})")
                            },
                            selected = active,
                            accent = MonitorPalette.Cyan,
                            icon = Icons.Default.Description,
                            onClick = {
                                onBrowsePartCaptures(
                                    detail.projectId,
                                    effBundleId,
                                    detail.partFileName.ifBlank { detail.partLabel },
                                    null
                                )
                            }
                        )
                    }
                }
                item(key = "chip_projects") {
                    SourceQuickChip(
                        label = "Projects & Files ▾",
                        selected = false,
                        accent = MonitorPalette.Violet,
                        icon = Icons.Default.FolderOpen,
                        onClick = onOpenProjectsBrowser
                    )
                }
            }
        }

        if (state.skipActionBanner.isNotBlank()) {
            SkipActionFeedbackBanner(
                message = state.skipActionBanner,
                isError = state.skipActionIsError,
                onDismiss = onDismissSkipBanner
            )
        }

        // 1b. Currently Capturing File Strip + 1-tap Skip (from _map.md)
        val capActiveFile = if (snapshot.activeFile.fileName.isNotBlank()) snapshot.activeFile else detail.fileAtLine
        if (!snapshot.isMapCaptures && capActiveFile.fileName.isNotBlank()) {
            val fileAccent = when {
                capActiveFile.skipped -> MonitorPalette.Amber
                detail.isRunning -> MonitorPalette.Emerald
                else -> MonitorPalette.Cyan
            }
            val effPidSkip = snapshot.projectId.ifBlank { detail.projectId }
            val effBidSkip = effBundleId.ifBlank { detail.bundleId }
            val effPartNoSkip = if (snapshot.partNumber > 0) snapshot.partNumber else detail.partNumber
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(10.dp))
                    .background(if (capActiveFile.skipped) Color(0xFF241B0D) else fileAccent.copy(alpha = 0.11f))
                    .border(1.dp, fileAccent.copy(alpha = 0.55f), RoundedCornerShape(10.dp))
                    .padding(horizontal = 10.dp, vertical = 7.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column(
                    modifier = Modifier.weight(1f).padding(end = 8.dp),
                    verticalArrangement = Arrangement.spacedBy(1.dp)
                ) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(5.dp)
                    ) {
                        CaptureMiniBadge(
                            if (capActiveFile.skipped) "SKIPPED" else if (detail.isRunning) "CAPTURING" else "FILE",
                            fileAccent
                        )
                        if (capActiveFile.startLine > 0 && capActiveFile.endLine >= capActiveFile.startLine) {
                            Text(
                                "L${fmtInt(capActiveFile.startLine)}–${fmtInt(capActiveFile.endLine)}",
                                color = MonitorPalette.TextMuted,
                                fontSize = 9.sp,
                                fontFamily = FontFamily.Monospace
                            )
                        }
                    }
                    Text(
                        capActiveFile.fileName,
                        color = if (capActiveFile.skipped) Color(0xFFFDE68A) else MonitorPalette.TextPrimary,
                        fontSize = 11.5.sp,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace,
                        textDecoration = if (capActiveFile.skipped) TextDecoration.LineThrough else TextDecoration.None,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
                if (capActiveFile.canSkip) {
                    val btnCol = if (capActiveFile.skipped) MonitorPalette.Emerald else MonitorPalette.Amber
                    Row(
                        modifier = Modifier
                            .clip(RoundedCornerShape(7.dp))
                            .background(btnCol.copy(alpha = 0.18f))
                            .border(1.dp, btnCol, RoundedCornerShape(7.dp))
                            .clickable(enabled = state.skippingFileKey == null) {
                                onToggleSkipFile(
                                    capActiveFile.filePath.ifBlank { capActiveFile.fileName },
                                    capActiveFile.fileName,
                                    capActiveFile.fileNumber.takeIf { it > 0 } ?: capActiveFile.fileIndex,
                                    !capActiveFile.skipped,
                                    effPidSkip,
                                    effBidSkip,
                                    effPartNoSkip
                                )
                            }
                            .padding(horizontal = 8.dp, vertical = 5.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(3.dp)
                    ) {
                        Icon(
                            imageVector = if (capActiveFile.skipped) Icons.Default.Replay else Icons.Default.SkipNext,
                            contentDescription = if (capActiveFile.skipped) "Unskip File" else "Skip File",
                            tint = btnCol,
                            modifier = Modifier.size(13.dp)
                        )
                        Text(
                            if (capActiveFile.skipped) "Unskip" else "Skip",
                            color = btnCol,
                            fontSize = 10.sp,
                            fontWeight = FontWeight.ExtraBold,
                            fontFamily = FontFamily.Monospace
                        )
                    }
                }
            }
        }

        // 2. Slim Collapsible Capture Health Strip (auto-expands if warning / not_capturing)
        val healthAlert = health.status == "not_capturing" || health.status == "warning"
        if (healthAlert || expandHealthDetails) {
            Box(modifier = Modifier.clickable { expandHealthDetails = !expandHealthDetails }) {
                TextCaptureHealthCard(
                    health = health,
                    capturedFramesCount = snapshot.totalFramesCount,
                    mapFramesCount = mapCountBadge,
                    onOpenCaptures = null
                )
            }
        } else {
            val hAccent = textCaptureStatusColor(if (snapshot.totalFramesCount > 0 && health.status == "idle") "ok" else health.status)
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(9.dp))
                    .background(MonitorPalette.Surface)
                    .border(1.dp, hAccent.copy(alpha = 0.35f), RoundedCornerShape(9.dp))
                    .clickable { expandHealthDetails = true }
                    .padding(horizontal = 10.dp, vertical = 6.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    modifier = Modifier.weight(1f)
                ) {
                    Icon(
                        Icons.Default.CheckCircle,
                        contentDescription = null,
                        tint = hAccent,
                        modifier = Modifier.size(13.dp)
                    )
                    Text(
                        health.summary.takeIf { it.isNotBlank() && !(snapshot.totalFramesCount > 0 && it.contains("No image captures", ignoreCase = true)) }
                            ?: if (snapshot.totalFramesCount > 0) {
                                "${if (snapshot.isMapCaptures) "_map.md" else "Part"} · ${fmtInt(snapshot.totalFramesCount)} captures ready · 0 gaps"
                            } else {
                                "Standby · Select _map.md or a part above"
                            },
                        color = MonitorPalette.TextSecondary,
                        fontSize = 10.sp,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
                Text(
                    "Details",
                    color = MonitorPalette.Cyan,
                    fontSize = 9.5.sp,
                    fontWeight = FontWeight.Bold,
                    fontFamily = FontFamily.Monospace
                )
            }
        }

        if (!state.capturesError.isNullOrBlank() && frames.isEmpty()) {
            Card(
                colors = CardDefaults.cardColors(containerColor = MonitorPalette.CrimsonSurface),
                border = BorderStroke(1.dp, MonitorPalette.Crimson.copy(alpha = 0.55f)),
                shape = RoundedCornerShape(12.dp)
            ) {
                Column(modifier = Modifier.fillMaxWidth().padding(10.dp), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                    Text(
                        "UNABLE TO FETCH CAPTURES",
                        color = MonitorPalette.Crimson,
                        fontSize = 10.sp,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace
                    )
                    Text(
                        state.capturesError,
                        color = MonitorPalette.TextPrimary,
                        fontSize = 11.sp,
                        fontFamily = FontFamily.Monospace
                    )
                }
            }
        }

        // 3. True 3D CoverFlow Thumbnail Carousel (ONLY thumbnails swiped; newest-first)
        if (frames.isEmpty()) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .weight(1f)
                    .clip(RoundedCornerShape(16.dp))
                    .background(MonitorPalette.Surface)
                    .border(1.dp, MonitorPalette.Border, RoundedCornerShape(16.dp))
                    .padding(22.dp),
                contentAlignment = Alignment.Center
            ) {
                Column(
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    if (state.isLoadingCaptures) {
                        CircularProgressIndicator(color = MonitorPalette.Cyan, strokeWidth = 2.5.dp)
                        Text(
                            "Loading thumbnail captures...",
                            color = MonitorPalette.TextSecondary,
                            fontSize = 12.sp,
                            fontFamily = FontFamily.Monospace
                        )
                    } else {
                        Icon(
                            Icons.Default.PhotoLibrary,
                            contentDescription = null,
                            tint = MonitorPalette.TextMuted,
                            modifier = Modifier.size(36.dp)
                        )
                        Text(
                            if (state.captureTarget.source == "part") {
                                "No image captures on this part yet"
                            } else {
                                "No image captures found for current selection"
                            },
                            color = MonitorPalette.TextPrimary,
                            fontSize = 13.5.sp,
                            fontWeight = FontWeight.SemiBold
                        )
                        Text(
                            "Tap _map.md above or browse another project/part (read-only) without affecting Web UI.",
                            color = MonitorPalette.TextMuted,
                            fontSize = 11.sp
                        )
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            if (mapCountBadge > 0 && effBundleId.isNotBlank()) {
                                OutlinedButton(
                                    onClick = { onBrowseMapCaptures(effBundleId, effMapName, effMapName.ifBlank { "_map.md" }) },
                                    border = BorderStroke(1.dp, MonitorPalette.Amber)
                                ) {
                                    Text("View _map.md (${fmtInt(mapCountBadge)})", color = MonitorPalette.Amber, fontSize = 11.sp)
                                }
                            }
                            OutlinedButton(
                                onClick = onOpenProjectsBrowser,
                                border = BorderStroke(1.dp, MonitorPalette.Cyan)
                            ) {
                                Text("Browse Projects", color = MonitorPalette.Cyan, fontSize = 11.sp)
                            }
                        }
                    }
                }
            }
        } else {
            val initialFocus = snapshot.focusIndexInWindow.coerceIn(0, frames.lastIndex)
            val pagerState = rememberPagerState(initialPage = initialFocus, pageCount = { frames.size })

            // Sync CoverFlow center whenever a new window/target/Mini-Map jump arrives
            LaunchedEffect(
                state.captureFocusNonce,
                snapshot.windowOffset,
                snapshot.projectId,
                snapshot.bundleId,
                snapshot.source,
                frames.size
            ) {
                val targetPage = snapshot.focusIndexInWindow.coerceIn(0, frames.lastIndex)
                if (pagerState.currentPage != targetPage) {
                    pagerState.scrollToPage(targetPage)
                }
            }

            val currentIdx = pagerState.currentPage.coerceIn(0, frames.lastIndex)
            val currentFrame = frames[currentIdx]
            val currentGlobalNewestIdx = currentFrame.newestIndex.coerceIn(0, (snapshot.totalFramesCount - 1).coerceAtLeast(0))
            val firstIssueIdx = remember(frames) { frames.indexOfFirst { it.textCaptureStatus != "ok" } }
            val density = LocalDensity.current.density

            // Authentic 3D CoverFlow Pager — THUMBNAILS ONLY
            // Ordered newest-first (index 0 = most recent, index N-1 = oldest):
            //   • Fling RIGHT (finger left -> right) scrolls toward index 0 (MOST RECENT captures)
            //   • Fling LEFT  (finger right -> left) scrolls toward index N-1 (PREVIOUS / older captures)
            HorizontalPager(
                state = pagerState,
                contentPadding = PaddingValues(horizontal = 42.dp),
                pageSpacing = (-6).dp,
                beyondViewportPageCount = 2,
                modifier = Modifier
                    .fillMaxWidth()
                    .weight(1f)
            ) { page ->
                val frame = frames[page]
                val isCentered = (page == pagerState.currentPage)
                val isNearby = abs(page - pagerState.currentPage) <= 3
                val pageOffset = ((pagerState.currentPage - page) + pagerState.currentPageOffsetFraction)
                    .coerceIn(-1.5f, 1.5f)
                val absOffset = abs(pageOffset).coerceIn(0f, 1f)
                val scale = 0.79f + (1f - absOffset) * 0.21f

                CoverFlowThumbnailCard(
                    frame = frame,
                    isCentered = isCentered,
                    isLatest = (frame.newestIndex == 0),
                    shouldLoadThumb = isNearby,
                    getCachedFrameBitmap = getCachedFrameBitmap,
                    loadFrameBitmap = loadFrameBitmap,
                    onClickCard = {
                        if (isCentered) {
                            // Touching the CENTER thumbnail opens the single-frame High-Res Zoom view!
                            lightboxFrame = frame
                        } else {
                            // Touching a side/flanking thumbnail centers it smoothly in the CoverFlow
                            scope.launch { pagerState.animateScrollToPage(page) }
                        }
                    },
                    modifier = Modifier
                        .fillMaxSize()
                        .zIndex(if (isCentered) 10f else (5f - absOffset * 3f))
                        .graphicsLayer {
                            scaleX = scale
                            scaleY = scale
                            rotationY = pageOffset * -28f
                            cameraDistance = 12f * density
                            alpha = 0.52f + (1f - absOffset) * 0.48f
                            translationX = pageOffset * -14f
                        }
                )
            }

            // Directional CoverFlow hint + compact controls
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(5.dp)
                ) {
                    PageFlowNavButton(
                        icon = Icons.Default.FirstPage,
                        desc = "Most Recent Capture",
                        enabled = currentGlobalNewestIdx > 0,
                        onClick = { onJumpMiniMapIndex(0) }
                    )
                    PageFlowNavButton(
                        icon = Icons.Default.ChevronLeft,
                        desc = "Newer Capture",
                        enabled = currentGlobalNewestIdx > 0,
                        onClick = {
                            if (currentIdx > 0) {
                                scope.launch { pagerState.animateScrollToPage(currentIdx - 1) }
                            } else {
                                onJumpMiniMapIndex((currentGlobalNewestIdx - 1).coerceAtLeast(0))
                            }
                        }
                    )
                    Text(
                        "${currentGlobalNewestIdx + 1}/${maxOf(snapshot.totalFramesCount, frames.size)}",
                        color = MonitorPalette.TextPrimary,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace,
                        modifier = Modifier.padding(horizontal = 3.dp)
                    )
                    PageFlowNavButton(
                        icon = Icons.Default.ChevronRight,
                        desc = "Older Capture",
                        enabled = currentGlobalNewestIdx < (maxOf(snapshot.totalFramesCount, frames.size) - 1),
                        onClick = {
                            if (currentIdx < frames.lastIndex) {
                                scope.launch { pagerState.animateScrollToPage(currentIdx + 1) }
                            } else {
                                onJumpMiniMapIndex(currentGlobalNewestIdx + 1)
                            }
                        }
                    )
                }

                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    if (firstIssueIdx >= 0) {
                        Row(
                            modifier = Modifier
                                .clip(RoundedCornerShape(8.dp))
                                .background(MonitorPalette.Crimson.copy(alpha = 0.18f))
                                .border(1.dp, MonitorPalette.Crimson.copy(alpha = 0.65f), RoundedCornerShape(8.dp))
                                .clickable { scope.launch { pagerState.animateScrollToPage(firstIssueIdx) } }
                                .padding(horizontal = 8.dp, vertical = 5.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(4.dp)
                        ) {
                            Icon(Icons.Default.Warning, contentDescription = null, tint = MonitorPalette.Crimson, modifier = Modifier.size(13.dp))
                            Text(
                                "Issue",
                                color = MonitorPalette.Crimson,
                                fontSize = 10.sp,
                                fontWeight = FontWeight.ExtraBold,
                                fontFamily = FontFamily.Monospace
                            )
                        }
                    }

                    Row(
                        modifier = Modifier
                            .clip(RoundedCornerShape(8.dp))
                            .background(MonitorPalette.Cyan.copy(alpha = 0.14f))
                            .border(1.dp, MonitorPalette.Cyan.copy(alpha = 0.5f), RoundedCornerShape(8.dp))
                            .clickable { lightboxFrame = currentFrame }
                            .padding(horizontal = 8.dp, vertical = 5.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        Icon(
                            Icons.Default.ZoomIn,
                            contentDescription = "Open Full-Resolution Image",
                            tint = MonitorPalette.Cyan,
                            modifier = Modifier.size(14.dp)
                        )
                        Text(
                            "Tap HD",
                            color = MonitorPalette.Cyan,
                            fontSize = 10.sp,
                            fontWeight = FontWeight.Bold,
                            fontFamily = FontFamily.Monospace
                        )
                    }
                }
            }

            // 4. Performant Interactive Mini-Map Selector across ALL captures (e.g. 218 map / 800 part frames)
            CapturesMiniMapStrip(
                minimap = snapshot.minimap,
                totalCount = maxOf(snapshot.totalFramesCount, frames.size),
                windowOffset = snapshot.windowOffset,
                windowSize = frames.size,
                currentNewestIndex = currentGlobalNewestIdx,
                currentFrame = currentFrame,
                onSelectNewestIndex = { idx ->
                    if (idx in snapshot.windowOffset until (snapshot.windowOffset + frames.size)) {
                        scope.launch { pagerState.animateScrollToPage(idx - snapshot.windowOffset) }
                    } else {
                        onJumpMiniMapIndex(idx)
                    }
                }
            )
        }
    }

    // Single-frame Full-Resolution Zoom Modal (NO swiping; tap image again to back out to CoverFlow)
    lightboxFrame?.let { target ->
        CaptureZoomLightboxDialog(
            frame = target,
            getCachedFrameBitmap = getCachedFrameBitmap,
            loadFrameBitmap = loadFrameBitmap,
            onDismiss = { lightboxFrame = null }
        )
    }
}

@Composable
private fun SourceQuickChip(
    label: String,
    selected: Boolean,
    accent: Color,
    icon: androidx.compose.ui.graphics.vector.ImageVector? = null,
    onClick: () -> Unit
) {
    Row(
        modifier = Modifier
            .clip(RoundedCornerShape(8.dp))
            .background(if (selected) accent.copy(alpha = 0.22f) else MonitorPalette.SurfaceInset)
            .border(
                if (selected) 1.5.dp else 1.dp,
                if (selected) accent else MonitorPalette.BorderBright,
                RoundedCornerShape(8.dp)
            )
            .clickable { onClick() }
            .padding(horizontal = 8.dp, vertical = 5.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(4.dp)
    ) {
        if (icon != null) {
            Icon(icon, contentDescription = null, tint = if (selected) accent else MonitorPalette.TextSecondary, modifier = Modifier.size(12.dp))
        }
        Text(
            label,
            color = if (selected) accent else MonitorPalette.TextSecondary,
            fontSize = 10.sp,
            fontWeight = if (selected) FontWeight.ExtraBold else FontWeight.SemiBold,
            fontFamily = FontFamily.Monospace,
            maxLines = 1
        )
    }
}

/**
 * CoverFlow Thumbnail Card: ALWAYS loads & displays ONLY lightweight thumbnails (`thumbnailUrl`).
 * Never fetches full-res PNGs while swiping so flinging across captures stays silky-smooth.
 */
@Composable
private fun CoverFlowThumbnailCard(
    frame: CapturedFramePreview,
    isCentered: Boolean,
    isLatest: Boolean,
    shouldLoadThumb: Boolean,
    getCachedFrameBitmap: (String, Boolean) -> Bitmap?,
    loadFrameBitmap: suspend (String, String, Boolean) -> Bitmap?,
    onClickCard: () -> Unit,
    modifier: Modifier = Modifier
) {
    val cacheKey = "${frame.frameId}_thumb"
    var bitmap by remember(cacheKey) { mutableStateOf(getCachedFrameBitmap(cacheKey, false)) }
    var loading by remember(cacheKey) { mutableStateOf(false) }

    LaunchedEffect(cacheKey, shouldLoadThumb) {
        if (!shouldLoadThumb) return@LaunchedEffect
        val existing = getCachedFrameBitmap(cacheKey, false)
        if (existing != null) {
            bitmap = existing
            return@LaunchedEffect
        }
        loading = true
        val fetched = loadFrameBitmap(frame.thumbnailUrl, cacheKey, false)
        if (fetched != null) {
            bitmap = fetched
        }
        loading = false
    }

    val statusColor = textCaptureStatusColor(frame.textCaptureStatus)
    val borderColor = when {
        frame.textCaptureStatus == "not_capturing" -> MonitorPalette.Crimson
        frame.textCaptureStatus == "warning" -> MonitorPalette.Amber
        isCentered -> if (frame.isMapFrame) MonitorPalette.Amber else MonitorPalette.Cyan
        else -> MonitorPalette.BorderBright
    }

    Card(
        colors = CardDefaults.cardColors(containerColor = MonitorPalette.Surface),
        border = BorderStroke(if (isCentered || frame.textCaptureStatus == "not_capturing") 1.8.dp else 1.dp, borderColor),
        shape = RoundedCornerShape(16.dp),
        modifier = modifier.clickable { onClickCard() }
    ) {
        Column(
            modifier = Modifier.fillMaxSize().padding(9.dp),
            verticalArrangement = Arrangement.spacedBy(7.dp)
        ) {
            // Card Header: Pg # + LATEST/MAP/WRAP pills + Time + Delta
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(5.dp),
                    modifier = Modifier.weight(1f)
                ) {
                    Text(
                        if (frame.pageIndex > 0) "Pg ${frame.pageIndex}" else frame.frameId.take(12),
                        color = MonitorPalette.TextPrimary,
                        fontSize = 12.5.sp,
                        fontWeight = FontWeight.ExtraBold,
                        fontFamily = FontFamily.Monospace
                    )
                    if (isLatest) {
                        CaptureMiniBadge("LATEST", MonitorPalette.Cyan)
                    }
                    if (frame.isMapFrame) {
                        CaptureMiniBadge("MAP", MonitorPalette.Amber)
                    }
                    if (frame.isWrapFrame) {
                        CaptureMiniBadge(frame.wrapPlaceStamp.ifBlank { "WRAP" }, MonitorPalette.Violet)
                    }
                }

                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    val tsShort = frame.createdAt.substringAfter("T", frame.createdAt).take(8)
                    if (tsShort.isNotBlank()) {
                        Text(
                            tsShort,
                            color = MonitorPalette.TextMuted,
                            fontSize = 9.5.sp,
                            fontFamily = FontFamily.Monospace
                        )
                    }
                    frame.deltaSeconds?.let { d ->
                        val dCol = when {
                            d >= 90.0 -> MonitorPalette.Crimson
                            d >= 45.0 -> MonitorPalette.Amber
                            else -> MonitorPalette.TextSecondary
                        }
                        val dTxt = if (d >= 60.0) "+${(d / 60).toInt()}m${(d % 60).toInt()}s" else "+${d.toInt()}s"
                        CaptureMiniBadge(dTxt, dCol)
                    }
                }
            }

            // Thumbnail Viewport
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .weight(1f)
                    .clip(RoundedCornerShape(10.dp))
                    .background(Color.Black)
                    .border(1.dp, MonitorPalette.Border, RoundedCornerShape(10.dp)),
                contentAlignment = Alignment.Center
            ) {
                val bmp = bitmap
                if (bmp != null) {
                    Image(
                        bitmap = bmp.asImageBitmap(),
                        contentDescription = "Thumbnail capture ${frame.pageIndex}",
                        contentScale = ContentScale.Fit,
                        modifier = Modifier.fillMaxSize()
                    )
                } else if (loading) {
                    CircularProgressIndicator(
                        color = MonitorPalette.Cyan,
                        strokeWidth = 2.dp,
                        modifier = Modifier.size(24.dp)
                    )
                } else {
                    Text(
                        "Loading thumbnail...",
                        color = MonitorPalette.TextMuted,
                        fontSize = 10.5.sp,
                        fontFamily = FontFamily.Monospace
                    )
                }

                // Subtle centered tap-to-HD hint pill
                if (isCentered && bmp != null) {
                    Box(
                        modifier = Modifier
                            .align(Alignment.TopEnd)
                            .padding(6.dp)
                            .clip(RoundedCornerShape(6.dp))
                            .background(Color.Black.copy(alpha = 0.72f))
                            .border(1.dp, MonitorPalette.Cyan.copy(alpha = 0.6f), RoundedCornerShape(6.dp))
                            .padding(horizontal = 6.dp, vertical = 2.dp)
                    ) {
                        Text(
                            "TAP FOR HD",
                            color = MonitorPalette.Cyan,
                            fontSize = 8.5.sp,
                            fontWeight = FontWeight.ExtraBold,
                            fontFamily = FontFamily.Monospace
                        )
                    }
                }

                // Bottom-left position badge
                val posLabel = when {
                    frame.isWrapFrame -> buildString {
                        append(frame.wrapPlaceStamp.ifBlank { "L${frame.wrapParentLine}+PD${frame.wrapPdFromParent}" })
                        if (frame.wrapEstCharEnd > 0) {
                            append(" · ~${fmtCompactCount(frame.wrapEstCharStart)}–${fmtCompactCount(frame.wrapEstCharEnd)}")
                        }
                    }
                    frame.topLine > 0 && frame.bottomLine >= frame.topLine ->
                        "Ln ${fmtInt(frame.topLine)}–${fmtInt(frame.bottomLine)}"
                    frame.topLine > 0 -> "Ln ${fmtInt(frame.topLine)}"
                    frame.isMapFrame -> "Map Pg ${frame.pageIndex}"
                    else -> "NO GUTTER LN"
                }
                Box(
                    modifier = Modifier
                        .align(Alignment.BottomStart)
                        .padding(6.dp)
                        .clip(RoundedCornerShape(6.dp))
                        .background(Color.Black.copy(alpha = 0.80f))
                        .border(1.dp, MonitorPalette.BorderBright, RoundedCornerShape(6.dp))
                        .padding(horizontal = 7.dp, vertical = 3.dp)
                ) {
                    Text(
                        posLabel,
                        color = if (frame.topLine <= 0 && !frame.isWrapFrame && !frame.isMapFrame) MonitorPalette.Crimson else MonitorPalette.TextPrimary,
                        fontSize = 9.5.sp,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace
                    )
                }

                // Bottom-right status badge
                val statusLabel = when {
                    frame.textCaptureStatus == "not_capturing" -> "✖ NO TEXT"
                    frame.gapBeforeLines > 0 -> "⚠ GAP ${frame.gapBeforeLines}L"
                    frame.textCaptureStatus == "warning" -> "⚠ CHECK"
                    else -> "✔ OK"
                }
                Box(
                    modifier = Modifier
                        .align(Alignment.BottomEnd)
                        .padding(6.dp)
                        .clip(RoundedCornerShape(6.dp))
                        .background(statusColor.copy(alpha = 0.88f))
                        .padding(horizontal = 6.dp, vertical = 2.5.dp)
                ) {
                    Text(
                        statusLabel,
                        color = if (frame.textCaptureStatus == "ok") Color.Black else Color.White,
                        fontSize = 9.sp,
                        fontWeight = FontWeight.ExtraBold,
                        fontFamily = FontFamily.Monospace
                    )
                }
            }

            // Compact Footer: Issue / Text Anchor / Directional Swipe Legend
            if (frame.textCaptureIssue.isNotBlank()) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(7.dp))
                        .background(statusColor.copy(alpha = 0.16f))
                        .border(1.dp, statusColor.copy(alpha = 0.55f), RoundedCornerShape(7.dp))
                        .padding(horizontal = 7.dp, vertical = 4.dp)
                ) {
                    Text(
                        frame.textCaptureIssue,
                        color = if (frame.textCaptureStatus == "not_capturing") Color(0xFFFECACA) else Color(0xFFFDE68A),
                        fontSize = 10.sp,
                        fontWeight = FontWeight.SemiBold,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
            } else if (frame.textPreviewTop.isNotBlank()) {
                Text(
                    "TOP: ${frame.textPreviewTop}",
                    color = MonitorPalette.Cyan,
                    fontSize = 9.5.sp,
                    fontFamily = FontFamily.Monospace,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
            } else {
                Text(
                    if (isCentered) "← Fling left: older · Fling right: newest →" else frame.frameId,
                    color = MonitorPalette.TextMuted,
                    fontSize = 9.sp,
                    fontFamily = FontFamily.Monospace,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
            }
        }
    }
}

/**
 * High-performance Interactive Mini-Map covering ALL captures (`0 = Newest` on left to `N-1 = Oldest` on right).
 * Renders color-coded segments in a single Canvas pass (0 Compose sub-nodes per frame!) so
 * jumping anywhere across 218 `_map.md` frames or 800+ part frames is instantaneous.
 */
@Composable
private fun CapturesMiniMapStrip(
    minimap: List<CaptureMiniMapEntry>,
    totalCount: Int,
    windowOffset: Int,
    windowSize: Int,
    currentNewestIndex: Int,
    currentFrame: CapturedFramePreview,
    onSelectNewestIndex: (Int) -> Unit
) {
    val effTotal = maxOf(totalCount, minimap.size, 1)
    var stripWidthPx by remember { mutableFloatStateOf(1f) }
    var dragPreviewIdx by remember { mutableStateOf<Int?>(null) }

    val displayIdx = dragPreviewIdx ?: currentNewestIndex
    val previewEntry = minimap.getOrNull(displayIdx.coerceIn(0, (minimap.size - 1).coerceAtLeast(0)))

    fun xToIndex(x: Float): Int {
        if (effTotal <= 1 || stripWidthPx <= 1f) return 0
        val frac = (x / stripWidthPx).coerceIn(0f, 1f)
        return (frac * (effTotal - 1)).roundToInt().coerceIn(0, effTotal - 1)
    }

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(11.dp))
            .background(MonitorPalette.Surface)
            .border(1.dp, MonitorPalette.Border, RoundedCornerShape(11.dp))
            .padding(horizontal = 10.dp, vertical = 7.dp),
        verticalArrangement = Arrangement.spacedBy(5.dp)
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                "MINI-MAP (${fmtInt(effTotal)})",
                color = MonitorPalette.TextMuted,
                fontSize = 9.sp,
                fontWeight = FontWeight.ExtraBold,
                fontFamily = FontFamily.Monospace
            )
            val readout = buildString {
                val pg = previewEntry?.pageIndex?.takeIf { it > 0 } ?: currentFrame.pageIndex
                val tl = previewEntry?.topLine ?: currentFrame.topLine
                val bl = previewEntry?.bottomLine ?: currentFrame.bottomLine
                if (pg > 0) append("Pg $pg")
                if (tl > 0 && bl >= tl) append(" · Ln ${fmtInt(tl)}–${fmtInt(bl)}")
                else if (tl > 0) append(" · Ln ${fmtInt(tl)}")
            }
            Text(
                readout.ifBlank { "#${displayIdx + 1}" },
                color = MonitorPalette.Cyan,
                fontSize = 9.5.sp,
                fontWeight = FontWeight.Bold,
                fontFamily = FontFamily.Monospace
            )
        }

        // Interactive Color-Coded Capture Density Bar (Newest on Left -> Oldest on Right)
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(26.dp)
                .clip(RoundedCornerShape(7.dp))
                .background(MonitorPalette.SurfaceInset)
                .border(1.dp, MonitorPalette.BorderBright, RoundedCornerShape(7.dp))
                .onSizeChanged { stripWidthPx = it.width.toFloat().coerceAtLeast(1f) }
                .pointerInput(effTotal) {
                    detectTapGestures { offset ->
                        val idx = xToIndex(offset.x)
                        dragPreviewIdx = null
                        onSelectNewestIndex(idx)
                    }
                }
                .pointerInput(effTotal) {
                    detectHorizontalDragGestures(
                        onDragStart = { offset -> dragPreviewIdx = xToIndex(offset.x) },
                        onHorizontalDrag = { change, _ ->
                            change.consume()
                            dragPreviewIdx = xToIndex(change.position.x)
                        },
                        onDragEnd = {
                            dragPreviewIdx?.let { onSelectNewestIndex(it) }
                            dragPreviewIdx = null
                        },
                        onDragCancel = { dragPreviewIdx = null }
                    )
                }
        ) {
            Canvas(modifier = Modifier.fillMaxSize().padding(horizontal = 3.dp, vertical = 4.dp)) {
                val w = size.width
                val h = size.height
                val bins = minOf(effTotal, 96).coerceAtLeast(1)
                val barW = (w / bins).coerceAtLeast(2f)

                // Draw color-coded capture health ticks across the entire capture sequence
                for (b in 0 until bins) {
                    val startI = (b * effTotal) / bins
                    val endI = (((b + 1) * effTotal) / bins).coerceAtLeast(startI + 1).coerceAtMost(effTotal)
                    var hasErr = false
                    var hasWarn = false
                    var hasWrap = false
                    if (minimap.isNotEmpty()) {
                        for (k in startI until minOf(endI, minimap.size)) {
                            val m = minimap[k]
                            if (m.status == "err") hasErr = true
                            else if (m.status == "warn") hasWarn = true
                            if (m.isWrap) hasWrap = true
                        }
                    }
                    val col = when {
                        hasErr -> MonitorPalette.Crimson
                        hasWarn -> MonitorPalette.Amber
                        hasWrap -> MonitorPalette.Violet.copy(alpha = 0.85f)
                        else -> MonitorPalette.Emerald.copy(alpha = 0.55f)
                    }
                    drawRoundRect(
                        color = col,
                        topLeft = Offset(b * (w / bins), h * 0.22f),
                        size = Size((barW - 1f).coerceAtLeast(1.5f), h * 0.56f),
                        cornerRadius = CornerRadius(2f, 2f)
                    )
                }

                // Draw loaded-window highlight bracket
                if (windowSize > 0 && effTotal > 1) {
                    val winStartX = (windowOffset.toFloat() / effTotal.toFloat()) * w
                    val winW = ((windowSize.toFloat() / effTotal.toFloat()) * w).coerceAtLeast(8f)
                    drawRoundRect(
                        color = MonitorPalette.Cyan.copy(alpha = 0.22f),
                        topLeft = Offset(winStartX, 0f),
                        size = Size(winW.coerceAtMost(w - winStartX), h),
                        cornerRadius = CornerRadius(4f, 4f)
                    )
                }

                // Draw active centered-frame cursor pin
                val frac = if (effTotal > 1) displayIdx.toFloat() / (effTotal - 1).toFloat() else 0f
                val pinX = (frac * w).coerceIn(2f, (w - 2f).coerceAtLeast(2f))
                drawRoundRect(
                    color = Color.White,
                    topLeft = Offset((pinX - 2.5f).coerceAtLeast(0f), 0f),
                    size = Size(5f, h),
                    cornerRadius = CornerRadius(2.5f, 2.5f)
                )
            }
        }

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            val newestPg = minimap.firstOrNull()?.pageIndex ?: 0
            val oldestPg = minimap.lastOrNull()?.pageIndex ?: 0
            Text(
                if (newestPg > 0) "◀ Newest (Pg $newestPg)" else "◀ Newest",
                color = MonitorPalette.TextSecondary,
                fontSize = 8.5.sp,
                fontFamily = FontFamily.Monospace
            )
            Text(
                "Tap / drag mini-map",
                color = MonitorPalette.TextMuted,
                fontSize = 8.5.sp,
                fontFamily = FontFamily.Monospace
            )
            Text(
                if (oldestPg > 0) "Oldest (Pg $oldestPg) ▶" else "Oldest ▶",
                color = MonitorPalette.TextSecondary,
                fontSize = 8.5.sp,
                fontFamily = FontFamily.Monospace
            )
        }
    }
}

/**
 * Single-Frame Full-Resolution Zoom Viewer.
 *
 * Strictly enforces:
 *  1. Displays ONLY the tapped frame in full resolution (NO swiping between high-res images).
 *  2. Supports smooth pinch-to-zoom (1x–5x), panning while zoomed in, and +/- zoom controls.
 *  3. Single-tapping anywhere on the full-resolution image backs out immediately and returns
 *     to the CoverFlow with that exact thumbnail centered.
 */
@Composable
private fun CaptureZoomLightboxDialog(
    frame: CapturedFramePreview,
    getCachedFrameBitmap: (String, Boolean) -> Bitmap?,
    loadFrameBitmap: suspend (String, String, Boolean) -> Bitmap?,
    onDismiss: () -> Unit
) {
    val fullKey = "${frame.frameId}_full"
    var bitmap by remember(fullKey) {
        mutableStateOf(
            getCachedFrameBitmap(fullKey, true)
                ?: getCachedFrameBitmap("${frame.frameId}_thumb", false)
        )
    }
    var loadingFull by remember(fullKey) { mutableStateOf(false) }
    var scale by remember(fullKey) { mutableFloatStateOf(1f) }
    var offsetX by remember(fullKey) { mutableFloatStateOf(0f) }
    var offsetY by remember(fullKey) { mutableFloatStateOf(0f) }
    val touchSlopPx = with(LocalDensity.current) { 12.dp.toPx() }

    LaunchedEffect(fullKey) {
        if (getCachedFrameBitmap(fullKey, true) == null && frame.imageUrl.isNotBlank()) {
            loadingFull = true
            loadFrameBitmap(frame.imageUrl, fullKey, true)?.let { bitmap = it }
            loadingFull = false
        }
    }

    Dialog(
        onDismissRequest = onDismiss,
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
        Box(
            modifier = Modifier
                .fillMaxSize()
                .background(Color.Black.copy(alpha = 0.97f))
                .systemBarsPadding()
        ) {
            val bmp = bitmap
            if (bmp != null) {
                Image(
                    bitmap = bmp.asImageBitmap(),
                    contentDescription = "Full resolution capture ${frame.pageIndex}",
                    contentScale = ContentScale.Fit,
                    modifier = Modifier
                        .fillMaxSize()
                        .pointerInput(fullKey) {
                            // Unified single-frame gesture handler:
                            //   • Pinch (2 fingers) -> zoom in/out (1x..5x)
                            //   • Drag while zoomed -> pan smoothly
                            //   • Single tap (1 finger, < touchSlop, no multi-touch) -> close back to CoverFlow!
                            awaitEachGesture {
                                val firstDown = awaitFirstDown(requireUnconsumed = false)
                                val downPos = firstDown.position
                                var multiTouchUsed = false
                                var movedPastSlop = false

                                do {
                                    val event = awaitPointerEvent()
                                    val pressedCount = event.changes.count { it.pressed }
                                    if (pressedCount > 1) {
                                        multiTouchUsed = true
                                    }
                                    val zoomChange = event.calculateZoom()
                                    val panChange = event.calculatePan()
                                    val centroidSize = event.calculateCentroidSize(useCurrent = false)
                                    val isZooming = multiTouchUsed && (abs(zoomChange - 1f) > 0.005f || centroidSize > 0f)

                                    if (!movedPastSlop) {
                                        val primary = event.changes.firstOrNull { it.id == firstDown.id }
                                        if (primary != null) {
                                            val dist = hypot(
                                                (primary.position.x - downPos.x).toDouble(),
                                                (primary.position.y - downPos.y).toDouble()
                                            )
                                            if (dist > touchSlopPx) {
                                                movedPastSlop = true
                                            }
                                        }
                                    }

                                    if (isZooming) {
                                        val nextScale = (scale * zoomChange).coerceIn(1f, 5f)
                                        scale = nextScale
                                        if (nextScale > 1.02f) {
                                            offsetX += panChange.x
                                            offsetY += panChange.y
                                        } else {
                                            offsetX = 0f
                                            offsetY = 0f
                                        }
                                        event.changes.forEach { if (it.positionChanged()) it.consume() }
                                    } else if (movedPastSlop && scale > 1.02f) {
                                        offsetX += panChange.x
                                        offsetY += panChange.y
                                        event.changes.forEach { if (it.positionChanged()) it.consume() }
                                    }
                                } while (event.changes.any { it.pressed })

                                // Clean single tap anywhere on the full-resolution image -> back out to CoverFlow!
                                if (!multiTouchUsed && !movedPastSlop) {
                                    onDismiss()
                                }
                            }
                        }
                        .graphicsLayer {
                            scaleX = scale
                            scaleY = scale
                            translationX = offsetX
                            translationY = offsetY
                        }
                )
            } else {
                CircularProgressIndicator(
                    color = MonitorPalette.Cyan,
                    modifier = Modifier.align(Alignment.Center)
                )
            }

            // Top bar with Pg/Line metadata & Close
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .align(Alignment.TopCenter)
                    .background(Color.Black.copy(alpha = 0.74f))
                    .padding(horizontal = 14.dp, vertical = 10.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    val hdr = buildString {
                        append(if (frame.isMapFrame) "MAP Pg ${frame.pageIndex}" else "Pg ${frame.pageIndex}")
                        if (frame.isWrapFrame && frame.wrapPlaceStamp.isNotBlank()) {
                            append(" · ${frame.wrapPlaceStamp}")
                        } else if (frame.topLine > 0 && frame.bottomLine >= frame.topLine) {
                            append(" · Ln ${fmtInt(frame.topLine)}–${fmtInt(frame.bottomLine)}")
                        } else if (frame.topLine > 0) {
                            append(" · Ln ${fmtInt(frame.topLine)}")
                        }
                    }
                    Text(
                        hdr,
                        color = Color.White,
                        fontSize = 13.sp,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace
                    )
                    Text(
                        if (loadingFull) {
                            "Loading full-resolution PNG..."
                        } else {
                            "Pinch to zoom · Tap image to return to CoverFlow"
                        },
                        color = MonitorPalette.TextSecondary,
                        fontSize = 10.sp,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
                IconButton(onClick = onDismiss) {
                    Icon(Icons.Default.Close, contentDescription = "Return to CoverFlow", tint = Color.White)
                }
            }

            // Bottom-right Zoom In / Reset / Zoom Out controls (one-handed zoom without dismissing)
            Row(
                modifier = Modifier
                    .align(Alignment.BottomEnd)
                    .padding(16.dp)
                    .clip(RoundedCornerShape(10.dp))
                    .background(Color.Black.copy(alpha = 0.78f))
                    .border(1.dp, MonitorPalette.BorderBright, RoundedCornerShape(10.dp))
                    .padding(horizontal = 4.dp, vertical = 2.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(2.dp)
            ) {
                IconButton(
                    onClick = {
                        val next = (scale - 0.75f).coerceIn(1f, 5f)
                        scale = next
                        if (next <= 1.02f) {
                            offsetX = 0f
                            offsetY = 0f
                        }
                    },
                    modifier = Modifier.size(34.dp)
                ) {
                    Icon(Icons.Default.Remove, contentDescription = "Zoom Out", tint = Color.White, modifier = Modifier.size(18.dp))
                }
                Text(
                    String.format(Locale.US, "%.1fx", scale),
                    color = MonitorPalette.Cyan,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold,
                    fontFamily = FontFamily.Monospace,
                    modifier = Modifier
                        .clickable {
                            scale = 1f
                            offsetX = 0f
                            offsetY = 0f
                        }
                        .padding(horizontal = 6.dp, vertical = 4.dp)
                )
                IconButton(
                    onClick = {
                        scale = (scale + 0.75f).coerceIn(1f, 5f)
                    },
                    modifier = Modifier.size(34.dp)
                ) {
                    Icon(Icons.Default.Add, contentDescription = "Zoom In", tint = Color.White, modifier = Modifier.size(18.dp))
                }
            }
        }
    }
}

@Composable
private fun PageFlowNavButton(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    desc: String,
    enabled: Boolean,
    onClick: () -> Unit
) {
    Box(
        modifier = Modifier
            .size(30.dp)
            .clip(RoundedCornerShape(8.dp))
            .background(MonitorPalette.Surface)
            .border(1.dp, if (enabled) MonitorPalette.BorderBright else MonitorPalette.Border, RoundedCornerShape(8.dp))
            .clickable(enabled = enabled) { onClick() },
        contentAlignment = Alignment.Center
    ) {
        Icon(
            imageVector = icon,
            contentDescription = desc,
            tint = if (enabled) MonitorPalette.TextPrimary else MonitorPalette.TextMuted.copy(alpha = 0.45f),
            modifier = Modifier.size(17.dp)
        )
    }
}

@Composable
private fun CaptureMiniBadge(text: String, color: Color) {
    Box(
        modifier = Modifier
            .clip(RoundedCornerShape(5.dp))
            .background(color.copy(alpha = 0.16f))
            .border(1.dp, color.copy(alpha = 0.45f), RoundedCornerShape(5.dp))
            .padding(horizontal = 5.dp, vertical = 1.5.dp)
    ) {
        Text(
            text,
            color = color,
            fontSize = 8.5.sp,
            fontWeight = FontWeight.ExtraBold,
            fontFamily = FontFamily.Monospace,
            maxLines = 1
        )
    }
}

fun textCaptureStatusColor(status: String): Color = when (status.lowercase()) {
    "not_capturing" -> MonitorPalette.Crimson
    "warning" -> MonitorPalette.Amber
    "ok" -> MonitorPalette.Emerald
    else -> MonitorPalette.TextMuted
}

private fun fmtInt(n: Int): String = NumberFormat.getIntegerInstance(Locale.US).format(n)

private fun fmtCompactCount(n: Int): String = when {
    n >= 1_000_000 -> String.format(Locale.US, "%.1fM", n / 1_000_000.0)
    n >= 1_000 -> "${n / 1_000}K"
    else -> n.toString()
}
