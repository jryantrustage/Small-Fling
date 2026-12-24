package com.matrixcapture.app.monitor

import android.graphics.Bitmap
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.ChevronLeft
import androidx.compose.material.icons.filled.ChevronRight
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.FirstPage
import androidx.compose.material.icons.filled.HighQuality
import androidx.compose.material.icons.filled.Pause
import androidx.compose.material.icons.filled.PhotoLibrary
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material.icons.filled.ZoomIn
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.launch
import java.text.NumberFormat
import java.util.Locale
import kotlin.math.abs

/**
 * Live Text Capture Integrity Card shown on the Live Status tab (and compactly in Captures),
 * tracking BOTH line-number continuity AND word-wrap text progression.
 */
@Composable
fun TextCaptureHealthCard(
    health: TextCaptureHealth,
    capturedFramesCount: Int,
    onOpenCaptures: (() -> Unit)? = null
) {
    val accent = textCaptureStatusColor(health.status)
    val badgeText = when (health.status.lowercase()) {
        "not_capturing" -> "TEXT NOT CAPTURING"
        "warning" -> "CAPTURE WARNING"
        "ok" -> "TEXT CAPTURING OK"
        else -> "STANDBY"
    }
    val modeLabel = when (health.trackingMode.lowercase()) {
        "word_wrap" -> "WORD WRAP"
        "hybrid" -> "LINE # + WRAP"
        "line_number" -> "LINE NUMBER"
        else -> "IDLE"
    }

    Card(
        colors = CardDefaults.cardColors(
            containerColor = if (health.status == "not_capturing") {
                MonitorPalette.CrimsonSurface.copy(alpha = 0.85f)
            } else {
                MonitorPalette.Surface
            }
        ),
        border = BorderStroke(
            if (health.status == "not_capturing") 1.5.dp else 1.dp,
            if (health.status == "not_capturing") MonitorPalette.Crimson else accent.copy(alpha = 0.45f)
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
                        imageVector = if (health.status == "ok") Icons.Default.CheckCircle else Icons.Default.Warning,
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

            if (health.summary.isNotBlank()) {
                Text(
                    health.summary,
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

            // Show live word-wrap text anchors when tracking wrapped content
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
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(8.dp))
                        .background(MonitorPalette.SurfaceInset)
                        .clickable { onOpenCaptures() }
                        .padding(horizontal = 10.dp, vertical = 8.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        Icon(
                            Icons.Default.PhotoLibrary,
                            contentDescription = null,
                            tint = MonitorPalette.Cyan,
                            modifier = Modifier.size(15.dp)
                        )
                        Text(
                            if (capturedFramesCount > 0) {
                                "Flip recent image captures ($capturedFramesCount total) · On-demand"
                            } else {
                                "Open PageFlow image captures · On-demand"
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
                        modifier = Modifier.size(16.dp)
                    )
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
 * Full-screen PageFlow-style Captured Image Browser.
 * Strictly on-demand: ViewModel only polls while this tab is active & app is foregrounded.
 * Displays frames most-recent-first (index 0 = latest capture).
 */
@Composable
fun PageFlowCapturesScreen(
    state: MonitorViewModel.MonitorUiState,
    onRefreshNow: () -> Unit,
    onTogglePollPaused: () -> Unit,
    getCachedFrameBitmap: (String, Boolean) -> Bitmap?,
    loadFrameBitmap: suspend (String, String, Boolean) -> Bitmap?
) {
    val snapshot = state.recentCaptures
    val frames = snapshot.frames
    val health = if (snapshot.textCaptureHealth.framesChecked > 0 || snapshot.textCaptureHealth.status != "idle") {
        snapshot.textCaptureHealth
    } else {
        state.selectedSession.textCaptureHealth
    }

    val scope = rememberCoroutineScope()
    var lightboxFrame by remember { mutableStateOf<CapturedFramePreview?>(null) }
    var preferFullRes by remember { mutableStateOf(false) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = 14.dp, vertical = 10.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        // 1. On-Demand Polling Status Bar + Refresh / Pause
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(11.dp))
                .background(MonitorPalette.Surface)
                .border(1.dp, MonitorPalette.Border, RoundedCornerShape(11.dp))
                .padding(horizontal = 11.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column(modifier = Modifier.weight(1f).padding(end = 8.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    val pollColor = if (state.capturesPollingActive) MonitorPalette.Emerald else MonitorPalette.Amber
                    Box(modifier = Modifier.size(7.dp).clip(CircleShape).background(pollColor))
                    Text(
                        if (state.capturesPollingActive) "ON-DEMAND POLLING (5s)" else "POLLING PAUSED",
                        color = pollColor,
                        fontSize = 10.sp,
                        fontWeight = FontWeight.ExtraBold,
                        fontFamily = FontFamily.Monospace
                    )
                    if (state.capturesLastSyncLabel.isNotBlank()) {
                        Text(
                            "· ${state.capturesLastSyncLabel}",
                            color = MonitorPalette.TextMuted,
                            fontSize = 9.5.sp,
                            fontFamily = FontFamily.Monospace
                        )
                    }
                }
                Text(
                    buildString {
                        if (frames.isNotEmpty()) {
                            append("Newest first · ${frames.size} of ${fmtInt(snapshot.totalFramesCount)} frames")
                            if (snapshot.isMapCaptures) append(" (_map.md)")
                        } else {
                            append("Pauses automatically when you leave Captures")
                        }
                    },
                    color = MonitorPalette.TextSecondary,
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
                IconButton(onClick = onTogglePollPaused, modifier = Modifier.size(32.dp)) {
                    Icon(
                        imageVector = if (state.capturesPollPaused) Icons.Default.PlayArrow else Icons.Default.Pause,
                        contentDescription = if (state.capturesPollPaused) "Resume On-Demand Polling" else "Pause Polling",
                        tint = if (state.capturesPollPaused) MonitorPalette.Emerald else MonitorPalette.Amber,
                        modifier = Modifier.size(18.dp)
                    )
                }
                IconButton(onClick = onRefreshNow, modifier = Modifier.size(32.dp)) {
                    if (state.isLoadingCaptures) {
                        CircularProgressIndicator(
                            modifier = Modifier.size(15.dp),
                            strokeWidth = 2.dp,
                            color = MonitorPalette.Cyan
                        )
                    } else {
                        Icon(
                            imageVector = Icons.Default.Refresh,
                            contentDescription = "Refresh Captures Now",
                            tint = MonitorPalette.Cyan,
                            modifier = Modifier.size(18.dp)
                        )
                    }
                }
            }
        }

        // 2. Compact Text Capture Health Strip (Line # + Word-Wrap)
        TextCaptureHealthCard(
            health = health,
            capturedFramesCount = snapshot.totalFramesCount,
            onOpenCaptures = null
        )

        if (!state.capturesError.isNullOrBlank() && frames.isEmpty()) {
            Card(
                colors = CardDefaults.cardColors(containerColor = MonitorPalette.CrimsonSurface),
                border = BorderStroke(1.dp, MonitorPalette.Crimson.copy(alpha = 0.55f)),
                shape = RoundedCornerShape(12.dp)
            ) {
                Column(modifier = Modifier.fillMaxWidth().padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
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
                        fontSize = 11.5.sp,
                        fontFamily = FontFamily.Monospace
                    )
                }
            }
        }

        // 3. PageFlow 3D Horizontal Pager (or Empty State)
        if (frames.isEmpty()) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .weight(1f)
                    .clip(RoundedCornerShape(16.dp))
                    .background(MonitorPalette.Surface)
                    .border(1.dp, MonitorPalette.Border, RoundedCornerShape(16.dp))
                    .padding(24.dp),
                contentAlignment = Alignment.Center
            ) {
                Column(
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    if (state.isLoadingCaptures) {
                        CircularProgressIndicator(color = MonitorPalette.Cyan, strokeWidth = 2.5.dp)
                        Text(
                            "Fetching latest image captures...",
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
                            "No captured frames for this session yet",
                            color = MonitorPalette.TextPrimary,
                            fontSize = 14.sp,
                            fontWeight = FontWeight.SemiBold
                        )
                        Text(
                            "Captures appear here newest-first as soon as G1 or G3 snaps frames.",
                            color = MonitorPalette.TextMuted,
                            fontSize = 11.5.sp
                        )
                    }
                }
            }
        } else {
            val pagerState = rememberPagerState(initialPage = 0, pageCount = { frames.size })
            val currentIdx = pagerState.currentPage.coerceIn(0, frames.lastIndex)
            val currentFrame = frames[currentIdx]
            val firstIssueIdx = remember(frames) { frames.indexOfFirst { it.textCaptureStatus != "ok" } }
            val density = LocalDensity.current.density

            // 3D CoverFlow / PageFlow HorizontalPager
            HorizontalPager(
                state = pagerState,
                contentPadding = PaddingValues(horizontal = 18.dp),
                pageSpacing = 10.dp,
                beyondViewportPageCount = 1,
                modifier = Modifier
                    .fillMaxWidth()
                    .weight(1f)
            ) { page ->
                val frame = frames[page]
                val isNearby = abs(page - pagerState.currentPage) <= 2
                val pageOffset = ((pagerState.currentPage - page) + pagerState.currentPageOffsetFraction)
                    .coerceIn(-1.5f, 1.5f)
                val absOffset = abs(pageOffset).coerceIn(0f, 1f)
                val scale = 0.87f + (1f - absOffset) * 0.13f

                PageFlowCaptureCard(
                    frame = frame,
                    isLatest = (page == 0),
                    shouldLoadImage = isNearby,
                    preferFullRes = preferFullRes && (page == pagerState.currentPage),
                    getCachedFrameBitmap = getCachedFrameBitmap,
                    loadFrameBitmap = loadFrameBitmap,
                    onOpenLightbox = { lightboxFrame = frame },
                    modifier = Modifier
                        .fillMaxSize()
                        .graphicsLayer {
                            scaleX = scale
                            scaleY = scale
                            rotationY = pageOffset * -18f
                            cameraDistance = 14f * density
                            alpha = 0.56f + (1f - absOffset) * 0.44f
                            translationX = pageOffset * -10f
                        }
                )
            }

            // 4. Quick PageFlow Controls + Issue Jump + HD Toggle
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    PageFlowNavButton(
                        icon = Icons.Default.FirstPage,
                        desc = "Jump to Latest",
                        enabled = currentIdx > 0,
                        onClick = { scope.launch { pagerState.animateScrollToPage(0) } }
                    )
                    PageFlowNavButton(
                        icon = Icons.Default.ChevronLeft,
                        desc = "Newer Capture",
                        enabled = currentIdx > 0,
                        onClick = { scope.launch { pagerState.animateScrollToPage((currentIdx - 1).coerceAtLeast(0)) } }
                    )
                    Text(
                        "${currentIdx + 1}/${frames.size}",
                        color = MonitorPalette.TextPrimary,
                        fontSize = 11.5.sp,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace,
                        modifier = Modifier.padding(horizontal = 4.dp)
                    )
                    PageFlowNavButton(
                        icon = Icons.Default.ChevronRight,
                        desc = "Older Capture",
                        enabled = currentIdx < frames.lastIndex,
                        onClick = { scope.launch { pagerState.animateScrollToPage((currentIdx + 1).coerceAtMost(frames.lastIndex)) } }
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
                            .background(if (preferFullRes) MonitorPalette.Cyan.copy(alpha = 0.2f) else MonitorPalette.Surface)
                            .border(
                                1.dp,
                                if (preferFullRes) MonitorPalette.Cyan else MonitorPalette.BorderBright,
                                RoundedCornerShape(8.dp)
                            )
                            .clickable { preferFullRes = !preferFullRes }
                            .padding(horizontal = 8.dp, vertical = 5.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        Icon(
                            Icons.Default.HighQuality,
                            contentDescription = "Toggle Full Resolution",
                            tint = if (preferFullRes) MonitorPalette.Cyan else MonitorPalette.TextSecondary,
                            modifier = Modifier.size(14.dp)
                        )
                        Text(
                            if (preferFullRes) "HD ON" else "HD",
                            color = if (preferFullRes) MonitorPalette.Cyan else MonitorPalette.TextSecondary,
                            fontSize = 10.sp,
                            fontWeight = FontWeight.Bold,
                            fontFamily = FontFamily.Monospace
                        )
                    }

                    IconButton(
                        onClick = { lightboxFrame = currentFrame },
                        modifier = Modifier
                            .size(30.dp)
                            .clip(RoundedCornerShape(8.dp))
                            .background(MonitorPalette.Surface)
                            .border(1.dp, MonitorPalette.BorderBright, RoundedCornerShape(8.dp))
                    ) {
                        Icon(
                            Icons.Default.ZoomIn,
                            contentDescription = "Zoom Capture",
                            tint = MonitorPalette.TextPrimary,
                            modifier = Modifier.size(16.dp)
                        )
                    }
                }
            }

            // 5. Compact Page Scrubber Strip (tap any recent page to flip straight to it)
            LazyRow(
                horizontalArrangement = Arrangement.spacedBy(6.dp),
                modifier = Modifier.fillMaxWidth()
            ) {
                itemsIndexed(frames, key = { _, f -> f.frameId }) { idx, f ->
                    val sel = idx == currentIdx
                    val dotCol = textCaptureStatusColor(f.textCaptureStatus)
                    Row(
                        modifier = Modifier
                            .clip(RoundedCornerShape(8.dp))
                            .background(if (sel) MonitorPalette.Cyan.copy(alpha = 0.20f) else MonitorPalette.Surface)
                            .border(
                                if (sel) 1.5.dp else 1.dp,
                                when {
                                    sel -> MonitorPalette.Cyan
                                    f.textCaptureStatus == "not_capturing" -> MonitorPalette.Crimson.copy(alpha = 0.7f)
                                    f.textCaptureStatus == "warning" -> MonitorPalette.Amber.copy(alpha = 0.7f)
                                    else -> MonitorPalette.Border
                                },
                                RoundedCornerShape(8.dp)
                            )
                            .clickable { scope.launch { pagerState.animateScrollToPage(idx) } }
                            .padding(horizontal = 8.dp, vertical = 5.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        Box(modifier = Modifier.size(6.dp).clip(CircleShape).background(dotCol))
                        Text(
                            if (f.isWrapFrame && f.wrapPlaceStamp.isNotBlank()) {
                                f.wrapPlaceStamp
                            } else if (f.pageIndex > 0) {
                                "Pg ${f.pageIndex}"
                            } else {
                                "#${idx + 1}"
                            },
                            color = if (sel) MonitorPalette.Cyan else MonitorPalette.TextSecondary,
                            fontSize = 10.sp,
                            fontWeight = if (sel) FontWeight.ExtraBold else FontWeight.SemiBold,
                            fontFamily = FontFamily.Monospace
                        )
                    }
                }
            }
        }
    }

    // Fullscreen Zoomable Lightbox Dialog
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
private fun PageFlowCaptureCard(
    frame: CapturedFramePreview,
    isLatest: Boolean,
    shouldLoadImage: Boolean,
    preferFullRes: Boolean,
    getCachedFrameBitmap: (String, Boolean) -> Bitmap?,
    loadFrameBitmap: suspend (String, String, Boolean) -> Bitmap?,
    onOpenLightbox: () -> Unit,
    modifier: Modifier = Modifier
) {
    val imgUrl = if (preferFullRes && frame.imageUrl.isNotBlank()) frame.imageUrl else frame.thumbnailUrl
    val cacheKey = "${frame.frameId}_${if (preferFullRes) "full" else "thumb"}"
    var bitmap by remember(cacheKey) {
        mutableStateOf(
            getCachedFrameBitmap(cacheKey, preferFullRes)
                ?: getCachedFrameBitmap("${frame.frameId}_thumb", false)
        )
    }
    var loading by remember(cacheKey) { mutableStateOf(false) }

    LaunchedEffect(cacheKey, shouldLoadImage) {
        if (!shouldLoadImage) return@LaunchedEffect
        val existing = getCachedFrameBitmap(cacheKey, preferFullRes)
        if (existing != null) {
            bitmap = existing
            return@LaunchedEffect
        }
        loading = true
        val fetched = loadFrameBitmap(imgUrl, cacheKey, preferFullRes)
        if (fetched != null) {
            bitmap = fetched
        }
        loading = false
    }

    val statusColor = textCaptureStatusColor(frame.textCaptureStatus)
    val borderColor = when (frame.textCaptureStatus) {
        "not_capturing" -> MonitorPalette.Crimson
        "warning" -> MonitorPalette.Amber
        else -> if (isLatest) MonitorPalette.Cyan.copy(alpha = 0.7f) else MonitorPalette.BorderBright
    }

    Card(
        colors = CardDefaults.cardColors(containerColor = MonitorPalette.Surface),
        border = BorderStroke(if (frame.textCaptureStatus == "not_capturing") 1.5.dp else 1.dp, borderColor),
        shape = RoundedCornerShape(16.dp),
        modifier = modifier
    ) {
        Column(
            modifier = Modifier.fillMaxSize().padding(10.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            // Card Header: Pg # + LATEST/WRAP pills + Time + Delta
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
                        fontSize = 13.sp,
                        fontWeight = FontWeight.ExtraBold,
                        fontFamily = FontFamily.Monospace
                    )
                    if (isLatest) {
                        CaptureMiniBadge("LATEST", MonitorPalette.Cyan)
                    }
                    if (frame.isMapFrame) {
                        CaptureMiniBadge("MAP", MonitorPalette.Sky)
                    }
                    if (frame.isWrapFrame) {
                        CaptureMiniBadge(frame.wrapPlaceStamp.ifBlank { "WRAP" }, MonitorPalette.Violet)
                    }
                }

                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(5.dp)
                ) {
                    val tsShort = frame.createdAt.substringAfter("T", frame.createdAt).take(8)
                    if (tsShort.isNotBlank()) {
                        Text(
                            tsShort,
                            color = MonitorPalette.TextMuted,
                            fontSize = 10.sp,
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

            // Image Viewport
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .weight(1f)
                    .clip(RoundedCornerShape(10.dp))
                    .background(Color.Black)
                    .border(1.dp, MonitorPalette.Border, RoundedCornerShape(10.dp))
                    .clickable { onOpenLightbox() },
                contentAlignment = Alignment.Center
            ) {
                val bmp = bitmap
                if (bmp != null) {
                    Image(
                        bitmap = bmp.asImageBitmap(),
                        contentDescription = "Captured frame ${frame.pageIndex}",
                        contentScale = ContentScale.Fit,
                        modifier = Modifier.fillMaxSize()
                    )
                } else if (loading) {
                    CircularProgressIndicator(
                        color = MonitorPalette.Cyan,
                        strokeWidth = 2.dp,
                        modifier = Modifier.size(26.dp)
                    )
                } else {
                    Text(
                        "Tap to load capture",
                        color = MonitorPalette.TextMuted,
                        fontSize = 11.sp,
                        fontFamily = FontFamily.Monospace
                    )
                }

                // Bottom-left position badge overlaid cleanly on the viewport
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
                    else -> "NO GUTTER LN"
                }
                Box(
                    modifier = Modifier
                        .align(Alignment.BottomStart)
                        .padding(6.dp)
                        .clip(RoundedCornerShape(6.dp))
                        .background(Color.Black.copy(alpha = 0.78f))
                        .border(1.dp, MonitorPalette.BorderBright, RoundedCornerShape(6.dp))
                        .padding(horizontal = 7.dp, vertical = 3.dp)
                ) {
                    Text(
                        posLabel,
                        color = if (frame.topLine <= 0 && !frame.isWrapFrame) MonitorPalette.Crimson else MonitorPalette.TextPrimary,
                        fontSize = 10.sp,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace
                    )
                }

                // Bottom-right text-capture verification pill
                val statusLabel = when {
                    frame.textCaptureStatus == "not_capturing" -> "✖ NO TEXT"
                    frame.gapBeforeLines > 0 -> "⚠ GAP ${frame.gapBeforeLines}L"
                    frame.textCaptureStatus == "warning" -> "⚠ CHECK"
                    else -> "✔ TEXT OK"
                }
                Box(
                    modifier = Modifier
                        .align(Alignment.BottomEnd)
                        .padding(6.dp)
                        .clip(RoundedCornerShape(6.dp))
                        .background(statusColor.copy(alpha = 0.88f))
                        .padding(horizontal = 7.dp, vertical = 3.dp)
                ) {
                    Text(
                        statusLabel,
                        color = if (frame.textCaptureStatus == "ok") Color.Black else Color.White,
                        fontSize = 9.5.sp,
                        fontWeight = FontWeight.ExtraBold,
                        fontFamily = FontFamily.Monospace
                    )
                }
            }

            // Issue warning box OR captured text anchor preview
            if (frame.textCaptureIssue.isNotBlank()) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(8.dp))
                        .background(statusColor.copy(alpha = 0.16f))
                        .border(1.dp, statusColor.copy(alpha = 0.55f), RoundedCornerShape(8.dp))
                        .padding(horizontal = 8.dp, vertical = 5.dp)
                ) {
                    Text(
                        frame.textCaptureIssue,
                        color = if (frame.textCaptureStatus == "not_capturing") Color(0xFFFECACA) else Color(0xFFFDE68A),
                        fontSize = 10.5.sp,
                        fontWeight = FontWeight.SemiBold,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis
                    )
                }
            } else if (frame.textPreviewTop.isNotBlank() || frame.textPreviewBottom.isNotBlank()) {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(8.dp))
                        .background(MonitorPalette.SurfaceInset)
                        .border(1.dp, MonitorPalette.Border, RoundedCornerShape(8.dp))
                        .padding(horizontal = 8.dp, vertical = 5.dp),
                    verticalArrangement = Arrangement.spacedBy(2.dp)
                ) {
                    if (frame.textPreviewTop.isNotBlank()) {
                        Text(
                            "TOP: ${frame.textPreviewTop}",
                            color = MonitorPalette.Cyan,
                            fontSize = 9.5.sp,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                    if (frame.textPreviewBottom.isNotBlank()) {
                        Text(
                            "BTM: ${frame.textPreviewBottom}",
                            color = MonitorPalette.TextSecondary,
                            fontSize = 9.5.sp,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                }
            } else {
                val footBits = buildList {
                    if (frame.extractedLineCount > 0) add("${frame.extractedLineCount} OCR lines")
                    if (frame.wrapOverlapRows != null) add("Overlap ${frame.wrapOverlapRows} rows")
                    if (frame.status.isNotBlank()) add(frame.status)
                }.joinToString(" · ")
                if (footBits.isNotBlank()) {
                    Text(
                        footBits,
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
    var scale by remember { mutableFloatStateOf(1f) }
    var offsetX by remember { mutableFloatStateOf(0f) }
    var offsetY by remember { mutableFloatStateOf(0f) }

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
                .background(Color.Black.copy(alpha = 0.96f))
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
                        .pointerInput(Unit) {
                            detectTransformGestures { _, pan, zoom, _ ->
                                val newScale = (scale * zoom).coerceIn(1f, 5f)
                                scale = newScale
                                if (newScale > 1.01f) {
                                    offsetX += pan.x
                                    offsetY += pan.y
                                } else {
                                    offsetX = 0f
                                    offsetY = 0f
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
                    .background(Color.Black.copy(alpha = 0.72f))
                    .padding(horizontal = 14.dp, vertical = 10.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    val hdr = buildString {
                        append("Pg ${frame.pageIndex}")
                        if (frame.isWrapFrame && frame.wrapPlaceStamp.isNotBlank()) {
                            append(" · ${frame.wrapPlaceStamp}")
                        } else if (frame.topLine > 0) {
                            append(" · Ln ${fmtInt(frame.topLine)}–${fmtInt(frame.bottomLine)}")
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
                        if (loadingFull) "Loading full-resolution PNG..." else "Pinch to zoom · ${frame.frameId}",
                        color = MonitorPalette.TextSecondary,
                        fontSize = 10.sp,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
                IconButton(onClick = onDismiss) {
                    Icon(Icons.Default.Close, contentDescription = "Close Zoom", tint = Color.White)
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
            .size(32.dp)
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
            modifier = Modifier.size(18.dp)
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
            fontSize = 9.sp,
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
