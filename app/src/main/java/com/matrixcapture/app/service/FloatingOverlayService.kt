package com.matrixcapture.app.service

import android.annotation.SuppressLint
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.PixelFormat
import android.os.Build
import android.os.IBinder
import android.os.PowerManager
import android.util.Log
import android.view.Gravity
import android.view.WindowManager
import androidx.compose.animation.animateColor
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Pause
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.Stop
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import androidx.lifecycle.*
import androidx.savedstate.SavedStateRegistry
import androidx.savedstate.SavedStateRegistryController
import androidx.savedstate.SavedStateRegistryOwner
import androidx.savedstate.setViewTreeSavedStateRegistryOwner
import com.matrixcapture.app.MatrixCaptureApp
import com.matrixcapture.app.network.FrameUploadClient
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow

private object HudPalette {
    val BgPill = Color(0xFF0B0E14)
    val BgSubtle = Color(0xFF151B26)
    val TextPrimary = Color(0xFFE6EDF3)
    val TextSecondary = Color(0xFFCBD5E1)
    val TextMuted = Color(0xFF94A3B8)
    val Emerald = Color(0xFF34D399)
    val Cyan = Color(0xFF22D3EE)
    val Sky = Color(0xFF60A5FA)
    val Amber = Color(0xFFEAB308)
    val Coral = Color(0xFFF87171)
    val DangerFill = Color(0xFFDC2626)
    val FlashRedBright = Color(0xFFEF4444)
    val FlashRedDark = Color(0xFF7F1D1D)
    val FlashBgBright = Color(0xFF450A0A)
    val FlashBgDark = Color(0xFF18080C)
}

class FloatingOverlayService : Service(), LifecycleOwner, ViewModelStoreOwner, SavedStateRegistryOwner {
    data class OverlayMonitorState(
        val projectName: String = "",
        val partLabel: String = "",
        val partFileName: String = "",
        val fileName: String = "",
        val lineLabel: String = "",
        val currentPage: Int = 0,
        val currentTopLine: Int = 0,
        val currentBottomLine: Int = 0,
        val frontierLine: Int = 0,
        val targetTotalLines: Int = 0,
        val completionPercent: Int = 0,
        val dagNode: String = "",
        val status: String = "IDLE",
        val isRunning: Boolean = false,
        val isStalled: Boolean = false,
        val flashRed: Boolean = false,
        val stallSource: String = "none",
        val stallReason: String = "",
        val resolutionBanner: String = "",
        val resolutionBannerUntilMs: Long = 0L,
        val delaySeconds: Int = 0,
        val mapSummary: String = "",
        val updatedAtMs: Long = 0L
    )

    private lateinit var windowManager: WindowManager
    private var composeView: ComposeView? = null
    private lateinit var layoutParams: WindowManager.LayoutParams
    private var wakeLock: PowerManager.WakeLock? = null
    private val serviceScope = CoroutineScope(Dispatchers.IO + SupervisorJob())
    private var telemetryJob: Job? = null
    private var lastExecutedCommand: String? = null
    private val lifecycleRegistry = LifecycleRegistry(this)
    private val savedStateRegistryController = SavedStateRegistryController.create(this)
    private val store = ViewModelStore()

    override val lifecycle: Lifecycle get() = lifecycleRegistry
    override val viewModelStore: ViewModelStore get() = store
    override val savedStateRegistry: SavedStateRegistry get() = savedStateRegistryController.savedStateRegistry
    override fun onBind(intent: Intent?): IBinder? = null

    private fun startOverlayForeground() {
        runCatching {
            val notif = NotificationCompat.Builder(this, MatrixCaptureApp.CHANNEL_ID_RECORDER)
                .setSmallIcon(android.R.drawable.ic_menu_view)
                .setContentTitle("Small-Fling Phone HUD Active")
                .setContentText("Monitoring project part, file, line & data-driven advancement")
                .setPriority(NotificationCompat.PRIORITY_LOW)
                .setOngoing(true)
                .build()
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
                startForeground(
                    MatrixCaptureApp.NOTIFICATION_ID_OVERLAY,
                    notif,
                    ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC
                )
            } else {
                startForeground(MatrixCaptureApp.NOTIFICATION_ID_OVERLAY, notif)
            }
        }.onFailure {
            Log.w(TAG, "Foreground start note: ${it.message}")
        }
    }

    private fun acquireWakeLock() {
        runCatching {
            if (wakeLock == null) {
                val pm = getSystemService(Context.POWER_SERVICE) as PowerManager
                @Suppress("DEPRECATION")
                wakeLock = pm.newWakeLock(
                    PowerManager.SCREEN_BRIGHT_WAKE_LOCK or PowerManager.ON_AFTER_RELEASE or PowerManager.ACQUIRE_CAUSES_WAKEUP,
                    "MatrixCapture:OverlayWakeLock"
                )
            }
            if (wakeLock?.isHeld == false) wakeLock?.acquire(WAKE_LOCK_TIMEOUT_MS)
        }
    }

    private fun releaseWakeLock() {
        runCatching { if (wakeLock?.isHeld == true) wakeLock?.release() }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        startOverlayForeground()
        return START_STICKY
    }

    override fun onCreate() {
        super.onCreate()
        instance = this
        startOverlayForeground()
        savedStateRegistryController.performRestore(null)
        listOf(Lifecycle.Event.ON_CREATE, Lifecycle.Event.ON_START, Lifecycle.Event.ON_RESUME).forEach(lifecycleRegistry::handleLifecycleEvent)
        acquireWakeLock()
        windowManager = getSystemService(Context.WINDOW_SERVICE) as WindowManager
        initOverlayView()
        _isOverlayRunning.value = true

        telemetryJob = serviceScope.launch {
            val uploadClient = getUploadClient(this@FloatingOverlayService)
            while (isActive) {
                delay(1500)
                try {
                    val pState = DesktopPaginationService.telemetry.value
                    val isRunning = DesktopPaginationService.paginationState.value == DesktopPaginationService.PaginationState.Running
                    val geminiApi = SegmentRecorderService.instance?.getGeminiApiService()
                    val dev = DesktopPaginationService.deviceModel.value.resolve()
                    val isOnline = uploadClient.sendTelemetry(
                        FrameUploadClient.TelemetryData(
                            deviceId = "${dev.displayName} Phone (HUD Active)",
                            isPacing = isRunning,
                            currentPage = pState.currentPage,
                            currentTopLine = pState.currentTopLine,
                            currentBottomLine = pState.currentBottomLine,
                            targetTotalLines = pState.targetTotalLines,
                            dwellCountdownMs = pState.dwellRemainingMs.toInt(),
                            phase = pState.phase,
                            activeStep = pState.activeStep,
                            source = "hud",
                            statusMessage = pState.statusMessage,
                            mobilePromptTokens = geminiApi?.mobilePromptTokens?.get() ?: 0,
                            mobileCandidatesTokens = geminiApi?.mobileCandidatesTokens?.get() ?: 0,
                            mobileTotalTokens = geminiApi?.mobileTotalTokens?.get() ?: 0,
                            autoTuneFactor = pState.autoTuneFactor,
                            linePitchPx = pState.linePitchPx,
                            bottomToTopError = pState.bottomToTopError,
                            wrappedLinesDetected = pState.wrappedLinesDetected
                        )
                    )
                    isBackendOnline.value = isOnline
                    uploadClient.fetchOrchestrationState().getOrNull()?.let { ro ->
                        remoteOrchestration.value = ro
                        val cmdKey = "${ro.command}_${ro.updatedAt.ifEmpty { ro.stepLabel }}"
                        if (ro.command != "NONE" && lastExecutedCommand != cmdKey) {
                            lastExecutedCommand = cmdKey
                            when (ro.command) {
                                "PAUSE" -> DesktopPaginationService.instance?.pausePagination()
                                "RESUME" -> DesktopPaginationService.instance?.resumePagination()
                                "END" -> DesktopPaginationService.instance?.stopPagination()
                                "RESTART" -> serviceScope.launch { DesktopPaginationService.instance?.restartFromBeginning() }
                                "CTRL_END" -> serviceScope.launch { DesktopPaginationService.instance?.dispatchKeyCombination(0, 113, 123) }
                                "CTRL_HOME" -> serviceScope.launch { DesktopPaginationService.instance?.dispatchKeyCombination(0, 113, 122) }
                                "CALIBRATE" -> serviceScope.launch { DesktopPaginationService.instance?.performInstantCalibration() }
                            }
                        }
                    }
                } catch (e: Exception) {
                    isBackendOnline.value = false
                    Log.w(TAG, "HUD telemetry error: ${e.message}")
                }
            }
        }
    }

    @SuppressLint("RtlHardcoded")
    private fun initOverlayView() {
        val overlayType = WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
        // Displayed on the Pixel 8 phone screen (Display #0), keeping external desktop Display #4 completely unobstructed.
        layoutParams = WindowManager.LayoutParams(
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.WRAP_CONTENT,
            overlayType,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL or
                WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS or
                WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.TOP or Gravity.CENTER_HORIZONTAL
            x = 0
            y = 48
        }

        composeView = ComposeView(this).apply {
            setViewTreeLifecycleOwner(this@FloatingOverlayService)
            setViewTreeViewModelStoreOwner(this@FloatingOverlayService)
            setViewTreeSavedStateRegistryOwner(this@FloatingOverlayService)
            setContent {
                MinimalHudPill(
                    onDrag = { dx, dy ->
                        this@FloatingOverlayService.layoutParams.x += dx.toInt()
                        this@FloatingOverlayService.layoutParams.y = (this@FloatingOverlayService.layoutParams.y + dy.toInt()).coerceIn(0, 1800)
                        runCatching {
                            windowManager.updateViewLayout(this@apply, this@FloatingOverlayService.layoutParams)
                        }
                    },
                    onClose = { stopSelf() }
                )
            }
        }
        runCatching { windowManager.addView(composeView, layoutParams) }
    }

    override fun onDestroy() {
        super.onDestroy()
        releaseWakeLock()
        telemetryJob?.cancel()
        val standbyClient = getUploadClient(this@FloatingOverlayService)
        CoroutineScope(Dispatchers.IO).launch {
            runCatching {
                standbyClient.sendTelemetry(
                    FrameUploadClient.TelemetryData(
                        deviceId = "Pixel Phone (Standby)",
                        isPacing = false,
                        phase = "STANDBY",
                        statusMessage = "HUD Closed"
                    )
                )
            }
            serviceScope.cancel()
        }
        listOf(Lifecycle.Event.ON_PAUSE, Lifecycle.Event.ON_STOP, Lifecycle.Event.ON_DESTROY).forEach(lifecycleRegistry::handleLifecycleEvent)
        store.clear()
        composeView?.let { view -> runCatching { windowManager.removeView(view) } }
        composeView = null
        _isOverlayRunning.value = false
        instance = null
    }

    companion object {
        private const val TAG = "FloatingOverlayService"
        private const val PREFS_NAME = "matrix_capture_prefs"
        private const val DEFAULT_SERVER_HOST = "192.168.86.97:8000"
        private const val WAKE_LOCK_TIMEOUT_MS = 60L * 60L * 1000L
        const val LOCAL_IMAGE_STALL_MS = 120_000L
        const val LOCAL_PROCESS_STALL_MS = 150_000L

        var instance: FloatingOverlayService? = null; private set
        private val _isOverlayRunning = MutableStateFlow(false)
        val isOverlayRunning = _isOverlayRunning.asStateFlow()
        val isBackendOnline = MutableStateFlow(false)
        val remoteOrchestration = MutableStateFlow<FrameUploadClient.OrchestrationState?>(null)
        val remoteMonitorState = MutableStateFlow<OverlayMonitorState?>(null)

        fun updateMonitorState(state: OverlayMonitorState) {
            remoteMonitorState.value = state
            isBackendOnline.value = true
        }

        fun recordIncomingStallAlert(
            title: String,
            message: String,
            projectName: String,
            partLabel: String,
            fileName: String,
            lineLabel: String,
            dagNode: String,
            stallSource: String,
            delaySeconds: Int
        ) {
            val prev = remoteMonitorState.value ?: OverlayMonitorState()
            remoteMonitorState.value = prev.copy(
                projectName = projectName.ifBlank { prev.projectName },
                partLabel = partLabel.ifBlank { prev.partLabel },
                fileName = fileName.ifBlank { prev.fileName },
                lineLabel = lineLabel.ifBlank { prev.lineLabel },
                dagNode = dagNode.ifBlank { prev.dagNode },
                status = "STALLED",
                isRunning = true,
                isStalled = true,
                flashRed = true,
                stallSource = stallSource.ifBlank { "data_driven_process" },
                stallReason = message.ifBlank { title },
                delaySeconds = delaySeconds,
                updatedAtMs = System.currentTimeMillis()
            )
        }

        fun clearStallAlert(resolutionBanner: String = "") {
            val prev = remoteMonitorState.value ?: OverlayMonitorState()
            val now = System.currentTimeMillis()
            remoteMonitorState.value = prev.copy(
                isStalled = false,
                flashRed = false,
                stallSource = "none",
                stallReason = "",
                resolutionBanner = resolutionBanner.ifBlank { prev.resolutionBanner },
                resolutionBannerUntilMs = if (resolutionBanner.isNotBlank()) now + 20_000L else prev.resolutionBannerUntilMs,
                delaySeconds = 0,
                status = if (prev.isRunning) "RUNNING" else "IDLE",
                updatedAtMs = now
            )
        }

        fun getUploadClient(ctx: Context): FrameUploadClient {
            val prefs = ctx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            return FrameUploadClient(prefs.getString("server_host", DEFAULT_SERVER_HOST) ?: DEFAULT_SERVER_HOST)
        }

        fun start(context: Context) {
            val intent = Intent(context, FloatingOverlayService::class.java)
            runCatching {
                ContextCompat.startForegroundService(context, intent)
            }.onFailure {
                runCatching { context.startService(intent) }
            }
        }

        fun stop(context: Context) = context.stopService(Intent(context, FloatingOverlayService::class.java))
    }
}

@Composable
fun MinimalHudPill(onDrag: (Float, Float) -> Unit, onClose: () -> Unit) {
    val paginationState by DesktopPaginationService.paginationState.collectAsState()
    val telemetry by DesktopPaginationService.telemetry.collectAsState()
    val currentPage by DesktopPaginationService.currentPage.collectAsState()
    val remoteOrch by FloatingOverlayService.remoteOrchestration.collectAsState()
    val pushedMon by FloatingOverlayService.remoteMonitorState.collectAsState()
    val isOnline by FloatingOverlayService.isBackendOnline.collectAsState()
    val context = LocalContext.current
    val coroutineScope = rememberCoroutineScope()

    // Prefer freshest ADB-pushed monitor state when updated recently; blend with HTTP orchestration state
    val hasPushed = pushedMon != null && pushedMon!!.updatedAtMs > 0L
    val remoteStatus = (pushedMon?.status?.takeIf { hasPushed && it.isNotBlank() }
        ?: remoteOrch?.status)?.trim()?.uppercase().orEmpty()

    val isRunning = paginationState == DesktopPaginationService.PaginationState.Running ||
        (pushedMon?.isRunning == true) ||
        (remoteOrch?.isPipelineRunning == true) ||
        remoteStatus == "RUNNING" ||
        remoteStatus == "STALLED"

    val isPaused = !isRunning && (paginationState == DesktopPaginationService.PaginationState.Paused || remoteStatus == "PAUSED")
    val isCompleted = !isRunning && remoteStatus == "COMPLETED"
    val isAborted = !isRunning && remoteStatus == "ABORTED"

    val projectName = (pushedMon?.projectName?.takeIf { it.isNotBlank() }
        ?: remoteOrch?.projectName?.takeIf { it.isNotBlank() }
        ?: "Small-Fling")
    val partLabel = (pushedMon?.partLabel?.takeIf { it.isNotBlank() }
        ?: remoteOrch?.partLabel?.takeIf { it.isNotBlank() }
        ?: "Part 1")
    val activeFileName = (pushedMon?.fileName?.takeIf { it.isNotBlank() }
        ?: remoteOrch?.activeFileName?.takeIf { it.isNotBlank() }
        ?: pushedMon?.partFileName?.takeIf { it.isNotBlank() }
        ?: remoteOrch?.partFileName?.takeIf { it.isNotBlank() }
        ?: "Waiting for file...")
    val activeDagNode = (pushedMon?.dagNode?.takeIf { it.isNotBlank() }
        ?: remoteOrch?.activeDagNode?.takeIf { it.isNotBlank() }
        ?: if (isRunning) "Capturing" else "Standby")
    val mapSummary = (pushedMon?.mapSummary?.takeIf { it.isNotBlank() }
        ?: remoteOrch?.mapSummary?.takeIf { it.isNotBlank() }
        ?: "")

    val activeTop = when {
        (pushedMon?.currentTopLine ?: 0) > 0 -> pushedMon!!.currentTopLine
        telemetry.currentTopLine > 0 -> telemetry.currentTopLine
        else -> remoteOrch?.currentTopLine ?: 0
    }
    val activeBot = when {
        (pushedMon?.currentBottomLine ?: 0) > 0 -> pushedMon!!.currentBottomLine
        telemetry.currentBottomLine > 0 -> telemetry.currentBottomLine
        else -> remoteOrch?.currentBottomLine ?: 0
    }
    val frontierLine = maxOf(pushedMon?.frontierLine ?: 0, activeBot)
    val targetTotalLines = when {
        (pushedMon?.targetTotalLines ?: 0) > 0 -> pushedMon!!.targetTotalLines
        (remoteOrch?.targetTotalLines ?: 0) > 0 -> remoteOrch!!.targetTotalLines
        else -> telemetry.targetTotalLines
    }
    val pageNum = when {
        (pushedMon?.currentPage ?: 0) > 0 -> pushedMon!!.currentPage
        telemetry.currentPage > 0 -> telemetry.currentPage
        (remoteOrch?.currentPage ?: 0) > 0 -> remoteOrch!!.currentPage
        else -> currentPage.coerceAtLeast(1)
    }
    val pct = when {
        (pushedMon?.completionPercent ?: 0) > 0 -> pushedMon!!.completionPercent
        (remoteOrch?.completionPercent ?: 0) > 0 -> remoteOrch!!.completionPercent
        targetTotalLines > 0 && frontierLine > 0 -> ((frontierLine * 100) / targetTotalLines).coerceIn(0, 100)
        else -> 0
    }

    // Dual local advancement tracking on Pixel 8 phone:
    // 1. Image capture signature (page / line numbers)
    // 2. Overall data-driven process signature (project / part / file / DAG node / line / status)
    val captureSig = "$projectName|$partLabel|$pageNum|$activeTop|$activeBot|$frontierLine"
    val processSig = "$captureSig|$activeFileName|$activeDagNode|$pct"
    var lastCaptureAdvanceMs by remember { mutableLongStateOf(System.currentTimeMillis()) }
    var lastProcessAdvanceMs by remember { mutableLongStateOf(System.currentTimeMillis()) }
    var prevCaptureSig by remember { mutableStateOf(captureSig) }
    var prevProcessSig by remember { mutableStateOf(processSig) }
    var nowClockMs by remember { mutableLongStateOf(System.currentTimeMillis()) }

    LaunchedEffect(isRunning) {
        if (isRunning) {
            val t = System.currentTimeMillis()
            lastCaptureAdvanceMs = t
            lastProcessAdvanceMs = t
        }
    }
    LaunchedEffect(captureSig) {
        if (captureSig != prevCaptureSig) {
            prevCaptureSig = captureSig
            lastCaptureAdvanceMs = System.currentTimeMillis()
        }
    }
    LaunchedEffect(processSig) {
        if (processSig != prevProcessSig) {
            prevProcessSig = processSig
            lastProcessAdvanceMs = System.currentTimeMillis()
        }
    }
    LaunchedEffect(Unit) {
        while (true) {
            delay(1000)
            nowClockMs = System.currentTimeMillis()
        }
    }

    val localCaptureIdleMs = if (isRunning) (nowClockMs - lastCaptureAdvanceMs).coerceAtLeast(0L) else 0L
    val localProcessIdleMs = if (isRunning) (nowClockMs - lastProcessAdvanceMs).coerceAtLeast(0L) else 0L
    val isInPostCaptureNode = activeDagNode.contains("G4.1") || activeDagNode.contains("G4.4") ||
        activeDagNode.contains("G4.5") || activeDagNode.contains("G5") || activeDagNode.contains("Stitch")
    val localCaptureStalled = isRunning && !isInPostCaptureNode &&
        (targetTotalLines <= 0 || frontierLine < targetTotalLines) &&
        localCaptureIdleMs >= FloatingOverlayService.LOCAL_IMAGE_STALL_MS
    val localProcessStalled = isRunning && localProcessIdleMs >= FloatingOverlayService.LOCAL_PROCESS_STALL_MS

    val backendStalled = (pushedMon?.isStalled == true) ||
        (pushedMon?.flashRed == true) ||
        (remoteOrch?.isStalled == true) ||
        remoteStatus == "STALLED" ||
        remoteStatus == "ERROR"
    val needsAttention = !isRunning && (remoteOrch?.manualAttentionRequired == true || remoteStatus == "HALTED")
    val isErrorFlashing = backendStalled || localCaptureStalled || localProcessStalled || needsAttention || isAborted

    val effectiveStallSource = when {
        pushedMon?.stallSource?.takeIf { it.isNotBlank() && it != "none" } != null -> pushedMon!!.stallSource
        remoteOrch?.stallSource?.takeIf { it.isNotBlank() && it != "none" } != null -> remoteOrch!!.stallSource
        localCaptureStalled && localProcessStalled -> "both"
        localCaptureStalled -> "image_capture"
        localProcessStalled -> "data_driven_process"
        else -> "none"
    }
    val effectiveDelaySec = maxOf(
        pushedMon?.delaySeconds ?: 0,
        remoteOrch?.delaySeconds ?: 0,
        if (localCaptureStalled) (localCaptureIdleMs / 1000L).toInt() else 0,
        if (localProcessStalled) (localProcessIdleMs / 1000L).toInt() else 0
    )
    val effectiveStallReason = when {
        !pushedMon?.stallReason.isNullOrBlank() -> pushedMon!!.stallReason
        !remoteOrch?.stallReason.isNullOrBlank() -> remoteOrch!!.stallReason
        !remoteOrch?.haltReason.isNullOrBlank() -> remoteOrch!!.haltReason
        localCaptureStalled -> "No image capture advancement for ${effectiveDelaySec}s (Pg $pageNum)"
        localProcessStalled -> "No data-driven process progress for ${effectiveDelaySec}s on $activeDagNode"
        else -> ""
    }

    val flashTransition = rememberInfiniteTransition(label = "stallRedFlash")
    val flashBorderColor by flashTransition.animateColor(
        initialValue = HudPalette.FlashRedBright,
        targetValue = HudPalette.FlashRedDark,
        animationSpec = infiniteRepeatable(tween(520), RepeatMode.Reverse),
        label = "flashBorder"
    )
    val flashCardBg by flashTransition.animateColor(
        initialValue = HudPalette.FlashBgBright,
        targetValue = HudPalette.FlashBgDark,
        animationSpec = infiniteRepeatable(tween(520), RepeatMode.Reverse),
        label = "flashBg"
    )

    val dotColor = when {
        isErrorFlashing -> flashBorderColor
        isRunning -> HudPalette.Emerald
        isPaused -> HudPalette.Amber
        isCompleted || isOnline -> HudPalette.Sky
        else -> HudPalette.TextMuted
    }
    val cardBg = if (isErrorFlashing) flashCardBg.copy(alpha = 0.96f) else HudPalette.BgPill.copy(alpha = 0.94f)
    val cardBorder = if (isErrorFlashing) flashBorderColor else dotColor.copy(alpha = 0.55f)

    val lineRange = pushedMon?.lineLabel?.takeIf { it.isNotBlank() } ?: when {
        activeTop > 0 && activeBot >= activeTop && targetTotalLines > 0 -> "Ln $activeTop–$activeBot / $targetTotalLines"
        frontierLine > 0 && targetTotalLines > 0 -> "Ln $frontierLine / $targetTotalLines"
        activeTop > 0 && activeBot >= activeTop -> "Ln $activeTop–$activeBot"
        frontierLine > 0 -> "Ln $frontierLine"
        else -> "Ready"
    }

    fun sendCmd(cmd: String, localAction: () -> Unit = {}) {
        coroutineScope.launch {
            FloatingOverlayService.getUploadClient(context).sendOrchestrationCommand(cmd, "hud")
            localAction()
        }
    }

    Card(
        colors = CardDefaults.cardColors(containerColor = cardBg),
        shape = RoundedCornerShape(14.dp),
        modifier = Modifier
            .widthIn(min = 260.dp, max = 350.dp)
            .pointerInput(Unit) {
                detectDragGestures { change, dragAmount ->
                    change.consume()
                    onDrag(dragAmount.x, dragAmount.y)
                }
            }
            .border(if (isErrorFlashing) 2.5.dp else 1.dp, cardBorder, RoundedCornerShape(14.dp))
    ) {
        Column(
            modifier = Modifier.padding(horizontal = 11.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            // Row 1: Status dot, Project + Part, DAG Node, Controls
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Row(
                    modifier = Modifier.weight(1f),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    Box(modifier = Modifier.size(8.dp).clip(CircleShape).background(dotColor))
                    Text(
                        "$projectName · $partLabel",
                        color = HudPalette.TextPrimary,
                        fontSize = 11.5.sp,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }

                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(5.dp)
                ) {
                    // Play / Pause toggle
                    Box(
                        modifier = Modifier
                            .size(21.dp)
                            .clip(CircleShape)
                            .background(if (isRunning && !isErrorFlashing) HudPalette.Amber else HudPalette.Emerald)
                            .clickable {
                                if (isRunning && !isErrorFlashing) {
                                    sendCmd("PAUSE") { DesktopPaginationService.instance?.pausePagination() }
                                } else if (isPaused || needsAttention || isErrorFlashing) {
                                    sendCmd("RESUME") { DesktopPaginationService.instance?.resumePagination() }
                                } else {
                                    sendCmd("RUN_DAG_CAPTURE")
                                }
                            },
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            imageVector = if (isRunning && !isErrorFlashing) Icons.Default.Pause else Icons.Default.PlayArrow,
                            contentDescription = if (isRunning) "Pause" else "Resume",
                            tint = Color.Black,
                            modifier = Modifier.size(13.dp)
                        )
                    }

                    if (isRunning || isPaused || isErrorFlashing) {
                        Box(
                            modifier = Modifier
                                .size(21.dp)
                                .clip(CircleShape)
                                .background(HudPalette.DangerFill)
                                .clickable {
                                    sendCmd("END") { DesktopPaginationService.instance?.stopPagination() }
                                },
                            contentAlignment = Alignment.Center
                        ) {
                            Icon(
                                imageVector = Icons.Default.Stop,
                                contentDescription = "Stop",
                                tint = Color.White,
                                modifier = Modifier.size(13.dp)
                            )
                        }
                    }

                    Box(
                        modifier = Modifier
                            .size(19.dp)
                            .clip(CircleShape)
                            .clickable { onClose() },
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            imageVector = Icons.Default.Close,
                            contentDescription = "Close HUD",
                            tint = HudPalette.TextMuted,
                            modifier = Modifier.size(13.dp)
                        )
                    }
                }
            }

            // Row 2: Active File Name being scanned
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                Text(
                    "FILE",
                    color = HudPalette.Cyan,
                    fontSize = 9.sp,
                    fontWeight = FontWeight.Bold,
                    fontFamily = FontFamily.Monospace
                )
                Text(
                    activeFileName,
                    color = HudPalette.TextSecondary,
                    fontSize = 10.5.sp,
                    fontWeight = FontWeight.Medium,
                    fontFamily = FontFamily.Monospace,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f)
                )
            }

            // Row 3: Line being scanned, Page, Completion %, and Active DAG Node
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Text(
                    "Pg $pageNum · $lineRange${if (pct > 0) " ($pct%)" else ""}",
                    color = if (isErrorFlashing) Color(0xFFFECACA) else HudPalette.Emerald,
                    fontSize = 10.5.sp,
                    fontWeight = FontWeight.SemiBold,
                    fontFamily = FontFamily.Monospace,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f)
                )
                Box(
                    modifier = Modifier
                        .clip(RoundedCornerShape(6.dp))
                        .background(if (isErrorFlashing) HudPalette.DangerFill.copy(alpha = 0.85f) else HudPalette.BgSubtle)
                        .border(1.dp, if (isErrorFlashing) HudPalette.FlashRedBright else HudPalette.Sky.copy(alpha = 0.35f), RoundedCornerShape(6.dp))
                        .padding(horizontal = 6.dp, vertical = 2.dp)
                ) {
                    Text(
                        activeDagNode,
                        color = if (isErrorFlashing) Color.White else HudPalette.Sky,
                        fontSize = 9.sp,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 1
                    )
                }
            }

            if (mapSummary.isNotBlank() && !isErrorFlashing) {
                Text(
                    mapSummary,
                    color = HudPalette.TextMuted,
                    fontSize = 9.sp,
                    fontFamily = FontFamily.Monospace,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
            }

            // Brief green resolution notice on Pixel 8 HUD right after a stall or issue resolves
            val activeResBanner = pushedMon?.resolutionBanner.orEmpty()
            val showResBanner = !isErrorFlashing &&
                activeResBanner.isNotBlank() &&
                (pushedMon?.resolutionBannerUntilMs ?: 0L) > nowClockMs
            if (showResBanner) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(7.dp))
                        .background(Color(0xFF064E3B).copy(alpha = 0.92f))
                        .border(1.dp, HudPalette.Emerald.copy(alpha = 0.7f), RoundedCornerShape(7.dp))
                        .padding(horizontal = 8.dp, vertical = 4.dp)
                ) {
                    Text(
                        "✓ Resolved: $activeResBanner",
                        color = Color(0xFFD1FAE5),
                        fontSize = 9.5.sp,
                        fontWeight = FontWeight.SemiBold,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis
                    )
                }
            }

            // Row 4: Flashing Red Error Banner when stalled (Image Capture OR Data-Driven Process)
            if (isErrorFlashing) {
                val badgeHeader = when (effectiveStallSource) {
                    "image_capture" -> "STALL: IMAGE CAPTURE DELAY (${effectiveDelaySec}s)"
                    "data_driven_process" -> "STALL: DATA PROCESS DELAY (${effectiveDelaySec}s)"
                    "both" -> "STALL: CAPTURE & PROCESS (${effectiveDelaySec}s)"
                    else -> "ERROR / NOT ADVANCING${if (effectiveDelaySec > 0) " (${effectiveDelaySec}s)" else ""}"
                }
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(8.dp))
                        .background(flashBorderColor.copy(alpha = 0.92f))
                        .padding(horizontal = 8.dp, vertical = 5.dp),
                    verticalArrangement = Arrangement.spacedBy(2.dp)
                ) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(5.dp)
                    ) {
                        Icon(
                            imageVector = Icons.Default.Warning,
                            contentDescription = "Stall Error",
                            tint = Color.White,
                            modifier = Modifier.size(13.dp)
                        )
                        Text(
                            badgeHeader,
                            color = Color.White,
                            fontSize = 10.sp,
                            fontWeight = FontWeight.ExtraBold,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                    if (effectiveStallReason.isNotBlank()) {
                        Text(
                            effectiveStallReason,
                            color = Color(0xFFFFF1F2),
                            fontSize = 9.5.sp,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                }
            }
        }
    }
}
