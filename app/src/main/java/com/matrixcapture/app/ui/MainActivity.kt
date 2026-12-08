package com.matrixcapture.app.ui

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.media.projection.MediaProjectionManager
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.animation.core.*
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.matrixcapture.app.R
import com.matrixcapture.app.service.DesktopPaginationService
import com.matrixcapture.app.service.FloatingOverlayService

// Calm unified dark design tokens aligned with the web studio frontend
private object MatrixPalette {
    val BgCanvas = Color(0xFF0B0E14)
    val BgCard = Color(0xFF111620)
    val BgInset = Color(0xFF0E131B)
    val BgControlIdle = Color(0xFF1A2230)
    val BorderSubtle = Color(0xFF1E2633)
    val BorderStrong = Color(0xFF2B3547)

    val TextPrimary = Color(0xFFE6EDF3)
    val TextSecondary = Color(0xFF94A3B8)
    val TextMuted = Color(0xFF64748B)

    val AccentEmerald = Color(0xFF34D399)
    val AccentSky = Color(0xFF60A5FA)
    val AccentViolet = Color(0xFFA78BFA)
    val AccentAmber = Color(0xFFEAB308)
    val AccentCoral = Color(0xFFF87171)
    val DangerFill = Color(0xFFDC2626)
    val DangerSurface = Color(0xFF2A1418)
    val SuccessFill = Color(0xFF059669)
}

class MainActivity : ComponentActivity() {
    private val viewModel: CaptureViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)

        setContent {
            MatrixCaptureTheme {
                val uiState by viewModel.uiState.collectAsState()
                val isOverlayActive by FloatingOverlayService.isOverlayRunning.collectAsState()
                val projectionLauncher = rememberLauncherForActivityResult(ActivityResultContracts.StartActivityForResult()) { res ->
                    if (res.resultCode == Activity.RESULT_OK && res.data != null) {
                        viewModel.startFullWorkflow(res.resultCode, res.data!!)
                    }
                }

                Surface(
                    modifier = Modifier.fillMaxSize().safeDrawingPadding(),
                    color = MatrixPalette.BgCanvas
                ) {
                    MinimalStatusCardScreen(
                        uiState = uiState,
                        isOverlayActive = isOverlayActive,
                        onRun = { viewModel.beginOrchestration() },
                        onPause = { viewModel.pauseOrchestration() },
                        onResume = { viewModel.resumeOrchestration() },
                        onStop = { viewModel.endOrchestration() },
                        onInit = { viewModel.runDagInit() },
                        onOpenAccessibility = { viewModel.openAccessibilitySettings() },
                        onStartProjection = {
                            val mpm = getSystemService(Context.MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
                            projectionLauncher.launch(mpm.createScreenCaptureIntent())
                        },
                        onToggleHud = {
                            if (!Settings.canDrawOverlays(this)) {
                                startActivity(Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:$packageName")))
                            } else if (isOverlayActive) {
                                FloatingOverlayService.stop(this)
                            } else {
                                FloatingOverlayService.start(this)
                            }
                        }
                    )
                }
            }
        }
    }
}

@Composable
fun MinimalStatusCardScreen(
    uiState: CaptureViewModel.UiState,
    isOverlayActive: Boolean,
    onRun: () -> Unit,
    onPause: () -> Unit,
    onResume: () -> Unit,
    onStop: () -> Unit,
    onInit: () -> Unit,
    onOpenAccessibility: () -> Unit,
    onStartProjection: () -> Unit,
    onToggleHud: () -> Unit
) {
    val isKeyboardSuppressed by DesktopPaginationService.isSoftKeyboardSuppressed.collectAsState()
    val normalizedStatus = uiState.orchestrationStatus.trim().uppercase().ifEmpty { "IDLE" }
    val isRunning = normalizedStatus == "RUNNING" || uiState.isWorkflowRunning
    val isPaused = !isRunning && normalizedStatus == "PAUSED"
    val needsAttention = !isRunning && (uiState.manualAttentionRequired || normalizedStatus == "HALTED")
    val statusText = when {
        isRunning -> "RUNNING"
        needsAttention -> "HALTED"
        isPaused -> "PAUSED"
        normalizedStatus == "COMPLETED" -> "COMPLETED"
        normalizedStatus == "ABORTED" -> "ABORTED"
        else -> "IDLE"
    }
    val statusColor = when (statusText) {
        "RUNNING" -> MatrixPalette.AccentEmerald
        "HALTED", "ABORTED" -> MatrixPalette.AccentCoral
        "PAUSED" -> MatrixPalette.AccentAmber
        "COMPLETED" -> MatrixPalette.AccentSky
        else -> MatrixPalette.TextSecondary
    }

    val resolvedDev = uiState.deviceModel.resolve()
    val topLn = if (uiState.currentTopLine > 0) uiState.currentTopLine else 1
    val botLn = when {
        uiState.currentBottomLine >= topLn -> uiState.currentBottomLine
        uiState.currentBottomLine > 0 -> uiState.currentBottomLine
        else -> resolvedDev.linesPerPage
    }
    val displayPage = if (uiState.currentPage > 1) {
        uiState.currentPage
    } else {
        uiState.deviceModel.displayPageForTopLine(topLn)
    }
    val totalLn = if (uiState.calculatedTotalLines > 0) uiState.calculatedTotalLines else uiState.targetTotalLines
    val progress = when {
        statusText == "COMPLETED" -> 1f
        totalLn > 0 -> (botLn.toFloat() / totalLn.toFloat()).coerceIn(0f, 1f)
        else -> 0f
    }
    val progressPct = (progress * 100f).toInt()
    val extDisplay = uiState.targetDisplay
    val displayIdLabel = extDisplay?.let { "Display #${it.displayId}" } ?: "Display #0"
    val resolutionLabel = extDisplay?.let { "${it.width}x${it.height}" } ?: "1920x1080"
    val dagStepLabel = uiState.orchestrationStepLabel.ifBlank {
        uiState.orchestrationActiveStep.ifBlank { "START_READY" }
    }

    Column(
        modifier = Modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        // Top Header Row
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column(modifier = Modifier.weight(1f).padding(end = 10.dp)) {
                Text(
                    "SMALL-FLING MOBILE",
                    color = MatrixPalette.TextPrimary,
                    fontSize = 15.sp,
                    fontWeight = FontWeight.Bold,
                    fontFamily = FontFamily.Monospace,
                    letterSpacing = 0.8.sp
                )
                Text(
                    "${resolvedDev.displayName} · ${resolvedDev.linesPerPage} lines/pg",
                    color = MatrixPalette.TextSecondary,
                    fontSize = 11.sp,
                    fontFamily = FontFamily.Monospace,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
            }
            Box(
                modifier = Modifier
                    .background(statusColor.copy(alpha = 0.12f), RoundedCornerShape(12.dp))
                    .border(1.dp, statusColor.copy(alpha = 0.45f), RoundedCornerShape(12.dp))
                    .padding(horizontal = 10.dp, vertical = 5.dp)
            ) {
                PulsingStatusIndicator(isRunning = isRunning, statusText = statusText, statusColor = statusColor)
            }
        }

        // Single Calm Status Card
        Card(
            colors = CardDefaults.cardColors(containerColor = MatrixPalette.BgCard),
            shape = RoundedCornerShape(14.dp),
            modifier = Modifier
                .fillMaxWidth()
                .weight(1f)
                .border(1.dp, statusColor.copy(alpha = 0.30f), RoundedCornerShape(14.dp))
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .verticalScroll(rememberScrollState())
                    .padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                // 1. Progress & Current DAG Step (Primary Focus)
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .background(MatrixPalette.BgInset, RoundedCornerShape(12.dp))
                        .border(1.dp, MatrixPalette.BorderStrong, RoundedCornerShape(12.dp))
                        .padding(horizontal = 16.dp, vertical = 14.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    Text(
                        dagStepLabel,
                        color = MatrixPalette.AccentViolet,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.SemiBold,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                    Text(
                        "PAGE $displayPage",
                        color = MatrixPalette.TextPrimary,
                        fontSize = 28.sp,
                        fontWeight = FontWeight.ExtraBold,
                        fontFamily = FontFamily.Monospace,
                        letterSpacing = 0.8.sp
                    )
                    val totalText = if (totalLn > 0) "$totalLn" else "—"
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Text(
                            "Ln $topLn–$botLn / $totalText",
                            color = MatrixPalette.AccentEmerald,
                            fontSize = 15.sp,
                            fontWeight = FontWeight.Bold,
                            fontFamily = FontFamily.Monospace
                        )
                        if (totalLn > 0) {
                            Text(
                                "$progressPct%",
                                color = MatrixPalette.TextSecondary,
                                fontSize = 12.sp,
                                fontWeight = FontWeight.Medium,
                                fontFamily = FontFamily.Monospace
                            )
                        }
                    }

                    LinearProgressIndicator(
                        progress = { progress },
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(top = 6.dp)
                            .height(5.dp)
                            .clip(RoundedCornerShape(3.dp)),
                        color = statusColor,
                        trackColor = MatrixPalette.BorderSubtle
                    )
                }

                // 2. External Display Status (Display ID, Resolution, KB Suppressed toggle)
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .background(MatrixPalette.BgInset, RoundedCornerShape(10.dp))
                        .border(1.dp, MatrixPalette.BorderSubtle, RoundedCornerShape(10.dp))
                        .padding(12.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Text(
                        "EXTERNAL DISPLAY",
                        color = MatrixPalette.TextMuted,
                        fontSize = 10.sp,
                        fontWeight = FontWeight.SemiBold,
                        fontFamily = FontFamily.Monospace,
                        letterSpacing = 0.6.sp
                    )
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        StatusChip(
                            label = displayIdLabel,
                            active = extDisplay != null,
                            activeColor = MatrixPalette.AccentEmerald
                        )
                        StatusChip(
                            label = resolutionLabel,
                            active = true,
                            activeColor = MatrixPalette.AccentSky
                        )
                        Box(
                            modifier = Modifier
                                .clip(RoundedCornerShape(6.dp))
                                .clickable {
                                    DesktopPaginationService.instance?.toggleSoftKeyboard()
                                }
                        ) {
                            StatusChip(
                                label = if (isKeyboardSuppressed) "KB Hidden" else "KB Open",
                                active = isKeyboardSuppressed,
                                activeColor = MatrixPalette.AccentEmerald,
                                inactiveColor = MatrixPalette.AccentCoral
                            )
                        }
                    }
                }

                // 3. Backend WS/HTTP Sync Status
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .background(MatrixPalette.BgInset, RoundedCornerShape(10.dp))
                        .border(1.dp, MatrixPalette.BorderSubtle, RoundedCornerShape(10.dp))
                        .padding(horizontal = 12.dp, vertical = 10.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(modifier = Modifier.weight(1f).padding(end = 8.dp)) {
                        Text(
                            "BACKEND SYNC",
                            color = MatrixPalette.TextMuted,
                            fontSize = 10.sp,
                            fontWeight = FontWeight.SemiBold,
                            fontFamily = FontFamily.Monospace,
                            letterSpacing = 0.6.sp
                        )
                        Text(
                            uiState.serverHost,
                            color = MatrixPalette.TextPrimary,
                            fontSize = 12.sp,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                    StatusChip(
                        label = if (uiState.isBackendConnected) "SYNCED" else "OFFLINE",
                        active = uiState.isBackendConnected,
                        activeColor = MatrixPalette.AccentEmerald,
                        inactiveColor = MatrixPalette.AccentCoral
                    )
                }

                // 4. Halted Attention Banner (tap to resume)
                if (needsAttention) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .background(MatrixPalette.DangerSurface, RoundedCornerShape(10.dp))
                            .border(1.dp, MatrixPalette.AccentCoral.copy(alpha = 0.65f), RoundedCornerShape(10.dp))
                            .clickable { onResume() }
                            .padding(horizontal = 12.dp, vertical = 10.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Column(modifier = Modifier.weight(1f).padding(end = 10.dp)) {
                            Text(
                                "LOOP HALTED · ATTENTION REQUIRED",
                                color = MatrixPalette.AccentCoral,
                                fontSize = 10.sp,
                                fontWeight = FontWeight.Bold,
                                fontFamily = FontFamily.Monospace
                            )
                            Text(
                                uiState.haltReason.ifBlank { "Capture loop paused before reaching target lines. Tap to resume." },
                                color = MatrixPalette.TextPrimary,
                                fontSize = 11.sp,
                                fontFamily = FontFamily.Monospace,
                                maxLines = 2,
                                overflow = TextOverflow.Ellipsis
                            )
                        }
                        Box(
                            modifier = Modifier
                                .background(MatrixPalette.AccentEmerald, RoundedCornerShape(6.dp))
                                .padding(horizontal = 10.dp, vertical = 6.dp)
                        ) {
                            Text(
                                "RESUME",
                                color = Color.Black,
                                fontSize = 10.sp,
                                fontWeight = FontWeight.Bold,
                                fontFamily = FontFamily.Monospace
                            )
                        }
                    }
                }

                // 5. Inline Error Message (if any)
                uiState.errorMessage?.takeIf { it.isNotBlank() }?.let { errMsg ->
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .background(MatrixPalette.DangerSurface, RoundedCornerShape(8.dp))
                            .border(1.dp, MatrixPalette.AccentCoral.copy(alpha = 0.4f), RoundedCornerShape(8.dp))
                            .padding(horizontal = 10.dp, vertical = 8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            errMsg,
                            color = MatrixPalette.AccentCoral,
                            fontSize = 11.sp,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                }

                // 6. Accessibility Service Warning
                if (!uiState.isAccessibilityActive) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .background(MatrixPalette.DangerSurface, RoundedCornerShape(8.dp))
                            .border(1.dp, MatrixPalette.AccentCoral.copy(alpha = 0.45f), RoundedCornerShape(8.dp))
                            .clickable { onOpenAccessibility() }
                            .padding(horizontal = 12.dp, vertical = 9.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            "Accessibility Service Disabled",
                            color = MatrixPalette.AccentCoral,
                            fontSize = 11.sp,
                            fontWeight = FontWeight.SemiBold,
                            fontFamily = FontFamily.Monospace
                        )
                        Text(
                            "ENABLE",
                            color = MatrixPalette.TextPrimary,
                            fontSize = 11.sp,
                            fontWeight = FontWeight.Bold,
                            fontFamily = FontFamily.Monospace
                        )
                    }
                }
            }
        }

        // Primary Run / Pause / Stop Controls and Secondary DAG Init / HUD Toggle
        Column(
            modifier = Modifier.fillMaxWidth(),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                ControlButton(
                    text = if (isPaused || needsAttention) "RESUME" else "RUN",
                    icon = Icons.Default.PlayArrow,
                    bg = if (isRunning) MatrixPalette.BgControlIdle else MatrixPalette.AccentEmerald,
                    fg = if (isRunning) MatrixPalette.TextMuted else Color.Black,
                    modifier = Modifier.weight(1f),
                    onClick = { if (isPaused || needsAttention) onResume() else onRun() }
                )
                ControlButton(
                    text = "PAUSE",
                    icon = Icons.Default.Pause,
                    bg = if (isRunning) MatrixPalette.AccentAmber else MatrixPalette.BgControlIdle,
                    fg = if (isRunning) Color.Black else MatrixPalette.TextMuted,
                    modifier = Modifier.weight(1f),
                    onClick = onPause
                )
                ControlButton(
                    text = "STOP",
                    icon = Icons.Default.Stop,
                    bg = if (isRunning || isPaused || needsAttention) MatrixPalette.DangerFill else MatrixPalette.BgControlIdle,
                    fg = if (isRunning || isPaused || needsAttention) Color.White else MatrixPalette.TextMuted,
                    modifier = Modifier.weight(1f),
                    onClick = onStop
                )
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                OutlinedButton(
                    onClick = onInit,
                    modifier = Modifier.weight(1f).height(44.dp),
                    shape = RoundedCornerShape(10.dp),
                    colors = ButtonDefaults.outlinedButtonColors(contentColor = MatrixPalette.AccentSky),
                    border = BorderStroke(1.dp, MatrixPalette.BorderStrong)
                ) {
                    Icon(Icons.Default.Refresh, contentDescription = null, tint = MatrixPalette.AccentSky, modifier = Modifier.size(16.dp))
                    Spacer(modifier = Modifier.width(6.dp))
                    Text("DAG Init", fontFamily = FontFamily.Monospace, fontWeight = FontWeight.SemiBold, fontSize = 12.sp)
                }

                Button(
                    onClick = onToggleHud,
                    modifier = Modifier.weight(1f).height(44.dp),
                    shape = RoundedCornerShape(10.dp),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = if (isOverlayActive) MatrixPalette.DangerFill else MatrixPalette.SuccessFill
                    )
                ) {
                    Icon(Icons.Default.Layers, contentDescription = null, tint = Color.White, modifier = Modifier.size(16.dp))
                    Spacer(modifier = Modifier.width(6.dp))
                    Text(
                        stringResource(if (isOverlayActive) R.string.hud_close else R.string.hud_launch),
                        color = Color.White,
                        fontFamily = FontFamily.Monospace,
                        fontWeight = FontWeight.SemiBold,
                        fontSize = 12.sp
                    )
                }
            }
        }
    }
}

@Composable
private fun StatusChip(
    label: String,
    active: Boolean,
    activeColor: Color,
    inactiveColor: Color = MatrixPalette.TextSecondary
) {
    val color = if (active) activeColor else inactiveColor
    Row(
        modifier = Modifier
            .background(color.copy(alpha = 0.10f), RoundedCornerShape(6.dp))
            .border(1.dp, color.copy(alpha = 0.35f), RoundedCornerShape(6.dp))
            .padding(horizontal = 8.dp, vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(5.dp)
    ) {
        Box(modifier = Modifier.size(6.dp).clip(CircleShape).background(color))
        Text(
            label,
            color = color,
            fontSize = 10.sp,
            fontWeight = FontWeight.SemiBold,
            fontFamily = FontFamily.Monospace,
            maxLines = 1
        )
    }
}

@Composable
private fun ControlButton(
    text: String,
    icon: ImageVector,
    bg: Color,
    fg: Color,
    modifier: Modifier,
    onClick: () -> Unit
) {
    Button(
        onClick = onClick,
        modifier = modifier.height(48.dp),
        shape = RoundedCornerShape(10.dp),
        colors = ButtonDefaults.buttonColors(containerColor = bg),
        contentPadding = PaddingValues(horizontal = 8.dp)
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
            Icon(icon, contentDescription = null, tint = fg, modifier = Modifier.size(17.dp))
            Text(text, color = fg, fontWeight = FontWeight.Bold, fontFamily = FontFamily.Monospace, fontSize = 12.sp)
        }
    }
}

@Composable
fun PulsingStatusIndicator(isRunning: Boolean, statusText: String, statusColor: Color) {
    val alpha by rememberInfiniteTransition("pulse").animateFloat(
        initialValue = 0.35f,
        targetValue = 1.0f,
        animationSpec = infiniteRepeatable(tween(800, easing = LinearEasing), RepeatMode.Reverse),
        label = "alpha"
    )
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        Box(
            modifier = Modifier
                .size(7.dp)
                .clip(CircleShape)
                .background(if (isRunning) statusColor.copy(alpha = alpha) else statusColor)
        )
        Text(
            statusText,
            color = statusColor,
            fontSize = 10.sp,
            fontFamily = FontFamily.Monospace,
            fontWeight = FontWeight.Bold,
            letterSpacing = 0.5.sp
        )
    }
}

@Composable
fun MatrixCaptureTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = darkColorScheme(
            primary = MatrixPalette.AccentEmerald,
            background = MatrixPalette.BgCanvas,
            surface = MatrixPalette.BgCard,
            onPrimary = Color.Black,
            onBackground = MatrixPalette.TextPrimary,
            onSurface = MatrixPalette.TextPrimary
        ),
        content = content
    )
}
