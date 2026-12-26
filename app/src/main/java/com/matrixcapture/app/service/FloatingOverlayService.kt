package com.matrixcapture.app.service

import android.annotation.SuppressLint
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.Bitmap
import android.graphics.PixelFormat
import android.os.Build
import android.os.IBinder
import android.os.PowerManager
import android.util.Log
import android.view.Gravity
import android.view.WindowManager
import androidx.compose.animation.animateColor
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.OpenInNew
import androidx.compose.material.icons.filled.ChevronLeft
import androidx.compose.material.icons.filled.ChevronRight
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.ExpandLess
import androidx.compose.material.icons.filled.ExpandMore
import androidx.compose.material.icons.filled.PhotoLibrary
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Replay
import androidx.compose.material.icons.filled.SkipNext
import androidx.compose.material.icons.filled.SwapHoriz
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextDecoration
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
import com.matrixcapture.app.monitor.CapturedFramePreview
import com.matrixcapture.app.monitor.DagGroupStatus
import com.matrixcapture.app.monitor.MobileDashboardSnapshot
import com.matrixcapture.app.monitor.MonitorEventStore
import com.matrixcapture.app.monitor.MonitorTab
import com.matrixcapture.app.monitor.RecentCapturesSnapshot
import com.matrixcapture.app.monitor.SmallFlingApiClient
import com.matrixcapture.app.network.FrameUploadClient
import com.matrixcapture.app.ui.MainActivity
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import java.text.NumberFormat
import java.util.Locale
import kotlin.math.abs

private object HudPalette {
    val BgCard = Color(0xFF0A0F18)
    val BgInset = Color(0xFF121A28)
    val Border = Color(0xFF233046)
    val TextPrimary = Color(0xFFF1F5F9)
    val TextSecondary = Color(0xFFCBD5E1)
    val TextMuted = Color(0xFF94A3B8)
    val Emerald = Color(0xFF10B981)
    val EmeraldDark = Color(0xFF064E3B)
    val Cyan = Color(0xFF22D3EE)
    val Sky = Color(0xFF38BDF8)
    val Violet = Color(0xFFA78BFA)
    val Amber = Color(0xFFF59E0B)
    val DangerFill = Color(0xFFDC2626)
    val FlashRedBright = Color(0xFFEF4444)
    val FlashRedDark = Color(0xFF7F1D1D)
    val FlashBgBright = Color(0xFF450A0A)
    val FlashBgDark = Color(0xFF18080C)
}

/**
 * Refined Floating Status HUD Overlay for both Pixel 10 (companion monitor HUD)
 * and Pixel 8 (Display #0 scan monitor HUD with flashing red stall indicator).
 *
 * Streams live multi-session telemetry via SmallFlingApiClient (auto LAN + ADB reverse)
 * blended with instant ADB broadcast updates:
 *  - Active session count & one-tap session cycle
 *  - Project activity (Map capture Line X of Y, Part capture, Batch OCR, Stitching)
 *  - Current part/markdown line + exact mapped file name, file type badge, and file line offset
 *  - Expandable G1..G5 DAG stage strip, stage detail, and flashing red stall root cause
 */
class FloatingOverlayService : Service(), LifecycleOwner, ViewModelStoreOwner, SavedStateRegistryOwner {
    data class OverlayMonitorState(
        val sessionId: String = "default",
        val sessionName: String = "Primary Session",
        val projectName: String = "",
        val partLabel: String = "",
        val partFileName: String = "",
        val fileName: String = "",
        val filePath: String = "",
        val fileType: String = "",
        val activityHeadline: String = "",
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
        val isHalted: Boolean = false,
        val severity: String = "normal",
        val haltedNode: String = "",
        val haltError: String = "",
        val flashRed: Boolean = false,
        val stallSource: String = "none",
        val stallReason: String = "",
        val rootCause: String = "",
        val resolutionBanner: String = "",
        val resolutionBannerUntilMs: Long = 0L,
        val delaySeconds: Int = 0,
        val mapSummary: String = "",
        val textCaptureStatus: String = "idle",
        val textCaptureSummary: String = "",
        val updatedAtMs: Long = 0L
    )

    private lateinit var windowManager: WindowManager
    private var composeView: ComposeView? = null
    private lateinit var layoutParams: WindowManager.LayoutParams
    private var wakeLock: PowerManager.WakeLock? = null
    private val serviceScope = CoroutineScope(Dispatchers.IO + SupervisorJob())
    private var pollJob: Job? = null
    private var hudCapturesPollJob: Job? = null
    private val apiClient = SmallFlingApiClient()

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
                .setSmallIcon(com.matrixcapture.app.R.drawable.ic_stat_small_fling)
                .setContentTitle("Small Fling Monitor HUD Active")
                .setContentText("Live session, text capture integrity, PageFlow captures & stall HUD")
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
        MonitorEventStore.initialize(this)
        startOverlayForeground()
        savedStateRegistryController.performRestore(null)
        listOf(Lifecycle.Event.ON_CREATE, Lifecycle.Event.ON_START, Lifecycle.Event.ON_RESUME)
            .forEach(lifecycleRegistry::handleLifecycleEvent)
        acquireWakeLock()
        windowManager = getSystemService(Context.WINDOW_SERVICE) as WindowManager
        initOverlayView()
        _isOverlayRunning.value = true

        pollJob = serviceScope.launch {
            while (isActive) {
                try {
                    val reqSid = selectedHudSessionId.value
                    val res = apiClient.fetchMobileDashboard(reqSid)
                    res.onSuccess { fetched ->
                        isBackendOnline.value = true
                        liveDashboard.value = fetched.snapshot
                        if (fetched.snapshot.backendUrl.isNotBlank()) {
                            MonitorEventStore.updateDiscoveredBackendUrl(this@FloatingOverlayService, fetched.snapshot.backendUrl)
                        }
                    }.onFailure {
                        isBackendOnline.value = false
                    }
                } catch (e: Exception) {
                    isBackendOnline.value = false
                    Log.w(TAG, "HUD poll note: ${e.message}")
                }
                delay(1800L)
            }
        }
    }

    private fun setHudCapturesDrawerOpen(open: Boolean) {
        hudCapturesOpen.value = open
        if (!open) {
            hudCapturesPollJob?.cancel()
            hudCapturesPollJob = null
            isLoadingHudCaptures.value = false
            return
        }
        if (hudCapturesPollJob?.isActive == true) return
        hudCapturesPollJob = serviceScope.launch {
            while (isActive) {
                fetchHudCapturesOnce()
                delay(5_500L)
            }
        }
    }

    private suspend fun fetchHudCapturesOnce() {
        isLoadingHudCaptures.value = true
        val reqSid = selectedHudSessionId.value ?: liveDashboard.value?.selectedSessionId
        apiClient.fetchRecentCaptures(reqSid, limit = 15).onSuccess { res ->
            hudCapturesBaseUrl.value = res.baseUrl
            hudRecentCaptures.value = res.snapshot
            isLoadingHudCaptures.value = false
        }.onFailure {
            isLoadingHudCaptures.value = false
        }
    }

    @SuppressLint("RtlHardcoded")
    private fun initOverlayView() {
        val overlayType = WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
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
            y = 56
        }

        composeView = ComposeView(this).apply {
            setViewTreeLifecycleOwner(this@FloatingOverlayService)
            setViewTreeViewModelStoreOwner(this@FloatingOverlayService)
            setViewTreeSavedStateRegistryOwner(this@FloatingOverlayService)
            setContent {
                RefinedStatusHudCard(
                    onDrag = { dx, dy ->
                        this@FloatingOverlayService.layoutParams.x += dx.toInt()
                        this@FloatingOverlayService.layoutParams.y =
                            (this@FloatingOverlayService.layoutParams.y + dy.toInt()).coerceIn(0, 2200)
                        runCatching {
                            windowManager.updateViewLayout(this@apply, this@FloatingOverlayService.layoutParams)
                        }
                    },
                    onCycleSession = { nextSid ->
                        selectedHudSessionId.value = nextSid
                        hudRecentCaptures.value = RecentCapturesSnapshot(sessionId = nextSid)
                        serviceScope.launch {
                            apiClient.fetchMobileDashboard(nextSid).onSuccess {
                                liveDashboard.value = it.snapshot
                                isBackendOnline.value = true
                            }
                            if (hudCapturesOpen.value) {
                                fetchHudCapturesOnce()
                            }
                        }
                    },
                    onToggleHudCaptures = { nextOpen ->
                        setHudCapturesDrawerOpen(nextOpen)
                    },
                    onRefreshHudCaptures = {
                        serviceScope.launch { fetchHudCapturesOnce() }
                    },
                    onSkipCurrentFile = { sid, pid, bid, pno, fpath, fnum, nextSkipped ->
                        serviceScope.launch {
                            apiClient.toggleSkipFile(
                                sessionId = sid,
                                projectId = pid,
                                bundleId = bid,
                                partNumber = pno,
                                filePath = fpath,
                                fileNumber = fnum,
                                skipped = nextSkipped,
                                reason = if (nextSkipped) "Skipped from Small Fling Monitor HUD" else ""
                            ).onSuccess {
                                apiClient.fetchMobileDashboard(sid).onSuccess {
                                    liveDashboard.value = it.snapshot
                                }
                            }
                        }
                    },
                    getCachedBitmap = { key -> apiClient.getCachedFrameBitmap(key, fullRes = false) },
                    loadBitmap = { url, key ->
                        val base = hudCapturesBaseUrl.value.ifBlank { apiClient.activeBaseUrl }
                        apiClient.fetchFrameBitmap(base, url, key, fullRes = false)
                    },
                    onOpenApp = { sid, tab ->
                        val openIntent = Intent(this@FloatingOverlayService, MainActivity::class.java).apply {
                            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
                            putExtra(MainActivity.EXTRA_OPEN_TAB, tab.key)
                            if (sid.isNotBlank()) putExtra(MainActivity.EXTRA_SESSION_ID, sid)
                        }
                        runCatching { startActivity(openIntent) }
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
        hudCapturesPollJob?.cancel()
        hudCapturesOpen.value = false
        pollJob?.cancel()
        serviceScope.cancel()
        listOf(Lifecycle.Event.ON_PAUSE, Lifecycle.Event.ON_STOP, Lifecycle.Event.ON_DESTROY)
            .forEach(lifecycleRegistry::handleLifecycleEvent)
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
        val liveDashboard = MutableStateFlow<MobileDashboardSnapshot?>(null)
        val selectedHudSessionId = MutableStateFlow<String?>(null)
        val hudCapturesOpen = MutableStateFlow(false)
        val isLoadingHudCaptures = MutableStateFlow(false)
        val hudCapturesBaseUrl = MutableStateFlow("")
        val hudRecentCaptures = MutableStateFlow(RecentCapturesSnapshot())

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
            delaySeconds: Int,
            isHalted: Boolean = false
        ) {
            val prev = remoteMonitorState.value ?: OverlayMonitorState()
            remoteMonitorState.value = prev.copy(
                projectName = projectName.ifBlank { prev.projectName },
                partLabel = partLabel.ifBlank { prev.partLabel },
                fileName = fileName.ifBlank { prev.fileName },
                lineLabel = lineLabel.ifBlank { prev.lineLabel },
                dagNode = dagNode.ifBlank { prev.dagNode },
                status = if (isHalted) "HALTED" else "STALLED",
                isRunning = !isHalted,
                isStalled = true,
                isHalted = isHalted,
                severity = if (isHalted) "critical" else "error",
                haltedNode = if (isHalted) dagNode else "",
                haltError = if (isHalted) message.ifBlank { title } else "",
                flashRed = true,
                stallSource = stallSource.ifBlank { if (isHalted) "pipeline_halted" else "data_driven_process" },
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
                isHalted = false,
                severity = "normal",
                haltedNode = "",
                haltError = "",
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
private fun RefinedStatusHudCard(
    onDrag: (Float, Float) -> Unit,
    onCycleSession: (String) -> Unit,
    onToggleHudCaptures: (Boolean) -> Unit,
    onRefreshHudCaptures: () -> Unit,
    onSkipCurrentFile: (String, String, String, Int, String, Int, Boolean) -> Unit,
    getCachedBitmap: (String) -> Bitmap?,
    loadBitmap: suspend (String, String) -> Bitmap?,
    onOpenApp: (String, MonitorTab) -> Unit,
    onClose: () -> Unit
) {
    val dash by FloatingOverlayService.liveDashboard.collectAsState()
    val pushed by FloatingOverlayService.remoteMonitorState.collectAsState()
    val isOnline by FloatingOverlayService.isBackendOnline.collectAsState()
    val capturesOpen by FloatingOverlayService.hudCapturesOpen.collectAsState()
    val loadingCaptures by FloatingOverlayService.isLoadingHudCaptures.collectAsState()
    val recentCaptures by FloatingOverlayService.hudRecentCaptures.collectAsState()
    var expanded by remember { mutableStateOf(false) }
    var nowClockMs by remember { mutableLongStateOf(System.currentTimeMillis()) }

    LaunchedEffect(Unit) {
        while (true) {
            delay(1000)
            nowClockMs = System.currentTimeMillis()
        }
    }

    val sel = dash?.selectedSession
    val sessions = dash?.sessions.orEmpty()
    val activeSessionsCount = maxOf(dash?.activeSessionCount ?: 0, sessions.size, 1)
    val runningSessionsCount = dash?.runningSessionCount ?: 0

    // Prefer live HTTP multi-session dashboard when online; seamlessly blend fresh ADB broadcast push (Pixel 8)
    val pushedFresh = pushed != null && (nowClockMs - (pushed?.updatedAtMs ?: 0L)) < 25_000L
    val sessionId = sel?.sessionId?.takeIf { it.isNotBlank() } ?: pushed?.sessionId ?: "default"
    val sessionName = sel?.sessionName?.takeIf { it.isNotBlank() } ?: pushed?.sessionName ?: "Primary Session"

    val isHalted = (sel?.isHalted == true) ||
        (sel?.status?.equals("HALTED", ignoreCase = true) == true) ||
        (pushedFresh && (pushed?.isHalted == true || pushed?.status?.equals("HALTED", ignoreCase = true) == true))
    val isStalled = isHalted || (sel?.isStalled == true) || (pushedFresh && (pushed?.isStalled == true || pushed?.flashRed == true))
    val isRunning = !isHalted && ((sel?.isRunning == true) || (pushedFresh && pushed?.isRunning == true))
    val statusText = when {
        isHalted -> "HALTED"
        isStalled -> "STALLED"
        sel?.status?.isNotBlank() == true -> sel.status.uppercase()
        pushedFresh && !pushed?.status.isNullOrBlank() -> pushed!!.status.uppercase()
        else -> "IDLE"
    }

    val act = sel?.activity
    val fal = sel?.fileAtLine

    val activityKind = act?.kind?.takeIf { it.isNotBlank() } ?: when {
        pushed?.activityHeadline?.contains("Map", ignoreCase = true) == true -> "MAP_CAPTURE"
        isRunning -> "PART_CAPTURE"
        else -> "IDLE"
    }
    val activityLabel = act?.label?.takeIf { it.isNotBlank() } ?: when (activityKind) {
        "MAP_CAPTURE" -> "Map Capture"
        "MAP_OCR" -> "Map OCR"
        "PART_OCR" -> "Batch OCR"
        "PART_STITCH" -> "Stitch"
        "PART_CAPTURE" -> "Part Capture"
        else -> statusText
    }
    val projectName = sel?.projectName?.takeIf { it.isNotBlank() }
        ?: pushed?.projectName?.takeIf { it.isNotBlank() }
        ?: "Small Fling Monitor"
    val partLabel = sel?.partLabel?.takeIf { it.isNotBlank() }
        ?: pushed?.partLabel?.takeIf { it.isNotBlank() }
        ?: ""
    val subjectFile = act?.subjectFile?.takeIf { it.isNotBlank() }
        ?: sel?.partFileName?.takeIf { it.isNotBlank() }
        ?: pushed?.partFileName?.takeIf { it.isNotBlank() }
        ?: ""
    val dagNodeLabel = act?.dagNodeLabel?.takeIf { it.isNotBlank() }
        ?: pushed?.dagNode?.takeIf { it.isNotBlank() }
        ?: if (isRunning) "Running" else "Standby"

    val currentLine = (act?.currentLine ?: 0).takeIf { it > 0 }
        ?: (pushed?.currentBottomLine ?: 0).takeIf { it > 0 }
        ?: (pushed?.frontierLine ?: 0)
    val totalLines = (act?.totalLines ?: 0).takeIf { it > 0 }
        ?: (pushed?.targetTotalLines ?: 0)
    val topLine = (act?.topLine ?: 0).takeIf { it > 0 } ?: (pushed?.currentTopLine ?: 0)
    val botLine = (act?.bottomLine ?: 0).takeIf { it > 0 } ?: (pushed?.currentBottomLine ?: 0)
    val currentPage = (act?.currentPage ?: 0).takeIf { it > 0 } ?: (pushed?.currentPage ?: 0)
    val totalPages = act?.totalPages ?: 0

    val progressFrac = when {
        statusText == "COMPLETED" -> 1f
        totalLines > 0 && currentLine > 0 -> (currentLine.toFloat() / totalLines.toFloat()).coerceIn(0f, 1f)
        (act?.percent ?: 0) > 0 -> ((act?.percent ?: 0) / 100f).coerceIn(0f, 1f)
        (pushed?.completionPercent ?: 0) > 0 -> ((pushed?.completionPercent ?: 0) / 100f).coerceIn(0f, 1f)
        else -> 0f
    }
    val animProgress by animateFloatAsState(targetValue = progressFrac, label = "hudProgress")
    val pct = (progressFrac * 100f).toInt()

    val mappedFileName = fal?.fileName?.takeIf { it.isNotBlank() }
        ?: pushed?.fileName?.takeIf { it.isNotBlank() }
        ?: subjectFile
    val mappedFilePath = fal?.filePath?.takeIf { it.isNotBlank() }
        ?: pushed?.filePath?.takeIf { it.isNotBlank() }
        ?: mappedFileName
    val mappedFileType = fal?.typeLabel?.takeIf { it.isNotBlank() }
        ?: fal?.fileType?.takeIf { it.isNotBlank() }
        ?: pushed?.fileType?.takeIf { it.isNotBlank() }
        ?: ""
    val fileLineOffset = fal?.fileLineOffset ?: 0
    val fileDeclaredLines = fal?.declaredLines ?: 0
    val fileIndex = fal?.fileIndex ?: 0
    val totalFilesInPart = fal?.totalFilesInPart ?: 0
    val stageDetail = act?.stageDetail?.takeIf { it.isNotBlank() } ?: ""
    val dagGroups: List<DagGroupStatus> = sel?.dagGroups.orEmpty()

    val stallReason = sel?.stallReason?.takeIf { it.isNotBlank() }
        ?: pushed?.stallReason?.takeIf { it.isNotBlank() }
        ?: ""
    val rootCause = sel?.haltError?.takeIf { it.isNotBlank() }
        ?: sel?.rootCause?.takeIf { it.isNotBlank() }
        ?: pushed?.haltError?.takeIf { it.isNotBlank() }
        ?: pushed?.rootCause?.takeIf { it.isNotBlank() }
        ?: ""
    val delaySec = maxOf(sel?.delaySeconds?.toInt() ?: 0, pushed?.delaySeconds ?: 0)
    val stallSource = sel?.stallSource?.takeIf { it.isNotBlank() && it != "none" }
        ?: pushed?.stallSource?.takeIf { it.isNotBlank() && it != "none" }
        ?: "none"

    val resBanner = sel?.resolutionBanner?.takeIf { it.isNotBlank() }
        ?: pushed?.resolutionBanner?.takeIf { it.isNotBlank() && (pushed?.resolutionBannerUntilMs ?: 0L) > nowClockMs }
        ?: ""

    val textHealth = when {
        capturesOpen && recentCaptures.textCaptureHealth.framesChecked > 0 -> recentCaptures.textCaptureHealth
        sel?.textCaptureHealth != null && (sel.textCaptureHealth.framesChecked > 0 || sel.textCaptureHealth.status != "idle") -> sel.textCaptureHealth
        else -> null
    }
    val textCapStatus = textHealth?.status?.takeIf { it.isNotBlank() && it != "idle" }
        ?: pushed?.textCaptureStatus?.takeIf { it.isNotBlank() && it != "idle" }
        ?: "idle"
    val textCapSummary = textHealth?.summary?.takeIf { it.isNotBlank() }
        ?: pushed?.textCaptureSummary?.takeIf { it.isNotBlank() }
        ?: ""
    val textNotCapturing = textCapStatus == "not_capturing"
    val hudAlertActive = isStalled || textNotCapturing

    val flashTransition = rememberInfiniteTransition(label = "hudStallFlash")
    val flashBorderColor by flashTransition.animateColor(
        initialValue = HudPalette.FlashRedBright,
        targetValue = HudPalette.FlashRedDark,
        animationSpec = infiniteRepeatable(tween(520), RepeatMode.Reverse),
        label = "hudFlashBorder"
    )
    val flashCardBg by flashTransition.animateColor(
        initialValue = HudPalette.FlashBgBright,
        targetValue = HudPalette.FlashBgDark,
        animationSpec = infiniteRepeatable(tween(520), RepeatMode.Reverse),
        label = "hudFlashBg"
    )

    val accent = when {
        hudAlertActive -> flashBorderColor
        activityKind in setOf("MAP_CAPTURE", "MAP_OCR") -> HudPalette.Cyan
        activityKind in setOf("PART_OCR", "PART_STITCH") -> HudPalette.Violet
        isRunning -> HudPalette.Emerald
        statusText == "COMPLETED" -> HudPalette.Sky
        else -> HudPalette.TextMuted
    }
    val cardBg = if (hudAlertActive) flashCardBg.copy(alpha = 0.96f) else HudPalette.BgCard.copy(alpha = 0.95f)
    val cardBorder = if (hudAlertActive) flashBorderColor else accent.copy(alpha = 0.52f)

    Card(
        colors = CardDefaults.cardColors(containerColor = cardBg),
        shape = RoundedCornerShape(16.dp),
        modifier = Modifier
            .widthIn(min = 296.dp, max = 374.dp)
            .pointerInput(Unit) {
                detectDragGestures { change, dragAmount ->
                    change.consume()
                    onDrag(dragAmount.x, dragAmount.y)
                }
            }
            .border(if (hudAlertActive) 2.dp else 1.dp, cardBorder, RoundedCornerShape(16.dp))
    ) {
        Column(
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 9.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            // Row 1: Live Dot · Session Switcher Pill · Activity Chip · Expand / Open / Close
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
                    Box(modifier = Modifier.size(8.dp).clip(CircleShape).background(accent))

                    // Session pill (tap to cycle across active sessions when >1)
                    val canCycle = sessions.size > 1
                    Row(
                        modifier = Modifier
                            .clip(RoundedCornerShape(6.dp))
                            .background(HudPalette.BgInset)
                            .border(1.dp, HudPalette.Border, RoundedCornerShape(6.dp))
                            .clickable(enabled = canCycle) {
                                val curIdx = sessions.indexOfFirst { it.sessionId == sessionId }
                                val next = sessions[(curIdx + 1) % sessions.size]
                                onCycleSession(next.sessionId)
                            }
                            .padding(horizontal = 6.dp, vertical = 2.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(3.dp)
                    ) {
                        Text(
                            if (activeSessionsCount > 1) "$sessionName ($activeSessionsCount)" else sessionName,
                            color = HudPalette.TextPrimary,
                            fontSize = 9.5.sp,
                            fontWeight = FontWeight.Bold,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                        if (canCycle) {
                            Icon(
                                Icons.Default.SwapHoriz,
                                contentDescription = "Switch Session",
                                tint = HudPalette.Cyan,
                                modifier = Modifier.size(11.dp)
                            )
                        }
                    }

                    // Activity pill
                    Box(
                        modifier = Modifier
                            .clip(RoundedCornerShape(6.dp))
                            .background(accent.copy(alpha = 0.16f))
                            .border(1.dp, accent.copy(alpha = 0.45f), RoundedCornerShape(6.dp))
                            .padding(horizontal = 6.dp, vertical = 2.dp)
                    ) {
                        Text(
                            activityLabel.uppercase(),
                            color = if (isStalled) Color.White else accent,
                            fontSize = 8.5.sp,
                            fontWeight = FontWeight.ExtraBold,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1
                        )
                    }
                }

                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(2.dp)
                ) {
                    HudIconButton(
                        icon = Icons.Default.PhotoLibrary,
                        desc = if (capturesOpen) "Hide PageFlow Captures" else "Show PageFlow Captures",
                        tint = if (capturesOpen) HudPalette.Emerald else HudPalette.Cyan,
                        onClick = { onToggleHudCaptures(!capturesOpen) }
                    )
                    HudIconButton(
                        icon = if (expanded) Icons.Default.ExpandLess else Icons.Default.ExpandMore,
                        desc = if (expanded) "Collapse HUD" else "Expand HUD",
                        tint = HudPalette.TextSecondary,
                        onClick = { expanded = !expanded }
                    )
                    HudIconButton(
                        icon = Icons.AutoMirrored.Filled.OpenInNew,
                        desc = "Open Small Fling Monitor",
                        tint = HudPalette.Cyan,
                        onClick = {
                            val targetTab = when {
                                isStalled -> MonitorTab.ALERTS
                                capturesOpen -> MonitorTab.CAPTURES
                                else -> MonitorTab.LIVE
                            }
                            onOpenApp(sessionId, targetTab)
                        }
                    )
                    HudIconButton(
                        icon = Icons.Default.Close,
                        desc = "Close HUD",
                        tint = HudPalette.TextMuted,
                        onClick = onClose
                    )
                }
            }

            // Row 2: Project + Part + Active DAG Node
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Row(
                    modifier = Modifier.weight(1f).padding(end = 6.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(5.dp)
                ) {
                    Text(
                        projectName,
                        color = HudPalette.TextPrimary,
                        fontSize = 12.5.sp,
                        fontWeight = FontWeight.Bold,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f, fill = false)
                    )
                    if (partLabel.isNotBlank()) {
                        Text(
                            partLabel,
                            color = HudPalette.Violet,
                            fontSize = 10.sp,
                            fontWeight = FontWeight.Bold,
                            fontFamily = FontFamily.Monospace
                        )
                    }
                }
                Box(
                    modifier = Modifier
                        .clip(RoundedCornerShape(6.dp))
                        .background(if (isStalled) HudPalette.DangerFill else HudPalette.BgInset)
                        .border(1.dp, if (isStalled) HudPalette.FlashRedBright else HudPalette.Sky.copy(alpha = 0.4f), RoundedCornerShape(6.dp))
                        .padding(horizontal = 6.dp, vertical = 2.dp)
                ) {
                    Text(
                        dagNodeLabel,
                        color = if (isStalled) Color.White else HudPalette.Sky,
                        fontSize = 9.sp,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 1
                    )
                }
            }

            // Row 3: Refined Progress Readout ("Line 232 of 3,434 · 7% · Pg 12") + Bar
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(9.dp))
                    .background(HudPalette.BgInset)
                    .border(1.dp, HudPalette.Border, RoundedCornerShape(9.dp))
                    .padding(horizontal = 9.dp, vertical = 6.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    val primaryLineText = when {
                        currentLine > 0 && totalLines > 0 ->
                            "Line ${fmtHudNum(currentLine)} of ${fmtHudNum(totalLines)}"
                        totalLines > 0 -> "Line 0 of ${fmtHudNum(totalLines)}"
                        currentLine > 0 -> "Line ${fmtHudNum(currentLine)}"
                        !pushed?.lineLabel.isNullOrBlank() -> pushed!!.lineLabel
                        else -> statusText
                    }
                    Text(
                        primaryLineText,
                        color = if (isStalled) Color(0xFFFECACA) else accent,
                        fontSize = 13.sp,
                        fontWeight = FontWeight.ExtraBold,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f)
                    )
                    val rightMetric = buildString {
                        if (pct > 0 || isRunning) append("$pct%")
                        if (activityKind == "PART_OCR" && totalPages > 0) {
                            if (isNotEmpty()) append(" · ")
                            append("F$currentPage/$totalPages")
                        } else if (currentPage > 0) {
                            if (isNotEmpty()) append(" · ")
                            append("Pg $currentPage")
                        }
                    }
                    if (rightMetric.isNotBlank()) {
                        Text(
                            rightMetric,
                            color = HudPalette.TextPrimary,
                            fontSize = 10.5.sp,
                            fontWeight = FontWeight.Bold,
                            fontFamily = FontFamily.Monospace
                        )
                    }
                }

                LinearProgressIndicator(
                    progress = { animProgress },
                    modifier = Modifier.fillMaxWidth().height(4.dp).clip(RoundedCornerShape(2.dp)),
                    color = if (isStalled) HudPalette.FlashRedBright else accent,
                    trackColor = HudPalette.Border
                )

                // Active Mapped File + File Type Badge + 1-Tap Skip (from _map.md)
                if (mappedFileName.isNotBlank()) {
                    val fileSkipped = fal?.skipped == true
                    val canSkipFile = fal?.canSkip == true && sel != null && activityKind !in setOf("MAP_CAPTURE", "MAP_OCR")
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Row(
                            modifier = Modifier.weight(1f).padding(end = 6.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(4.dp)
                        ) {
                            if (fileSkipped) {
                                Box(
                                    modifier = Modifier
                                        .clip(RoundedCornerShape(4.dp))
                                        .background(HudPalette.Amber.copy(alpha = 0.22f))
                                        .border(1.dp, HudPalette.Amber, RoundedCornerShape(4.dp))
                                        .padding(horizontal = 4.dp, vertical = 1.dp)
                                ) {
                                    Text(
                                        "SKIP",
                                        color = HudPalette.Amber,
                                        fontSize = 7.5.sp,
                                        fontWeight = FontWeight.ExtraBold,
                                        fontFamily = FontFamily.Monospace
                                    )
                                }
                            }
                            Text(
                                mappedFileName,
                                color = if (fileSkipped) Color(0xFFFDE68A) else HudPalette.TextSecondary,
                                fontSize = 10.5.sp,
                                fontWeight = FontWeight.SemiBold,
                                fontFamily = FontFamily.Monospace,
                                textDecoration = if (fileSkipped) TextDecoration.LineThrough else TextDecoration.None,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                        }
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(4.dp)
                        ) {
                            if (mappedFileType.isNotBlank()) {
                                Box(
                                    modifier = Modifier
                                        .clip(RoundedCornerShape(5.dp))
                                        .background(HudPalette.Violet.copy(alpha = 0.16f))
                                        .border(1.dp, HudPalette.Violet.copy(alpha = 0.45f), RoundedCornerShape(5.dp))
                                        .padding(horizontal = 5.dp, vertical = 1.dp)
                                ) {
                                    Text(
                                        mappedFileType,
                                        color = HudPalette.Violet,
                                        fontSize = 8.5.sp,
                                        fontWeight = FontWeight.Bold,
                                        fontFamily = FontFamily.Monospace,
                                        maxLines = 1
                                    )
                                }
                            }
                            if (canSkipFile) {
                                val skCol = if (fileSkipped) HudPalette.Emerald else HudPalette.Amber
                                Row(
                                    modifier = Modifier
                                        .clip(RoundedCornerShape(5.dp))
                                        .background(skCol.copy(alpha = 0.2f))
                                        .border(1.dp, skCol, RoundedCornerShape(5.dp))
                                        .clickable {
                                            onSkipCurrentFile(
                                                sessionId,
                                                sel!!.projectId,
                                                sel.bundleId.ifBlank { sel.mapInfo.bundleId },
                                                sel.partNumber,
                                                mappedFilePath.ifBlank { mappedFileName },
                                                (fal?.fileNumber ?: 0).takeIf { it > 0 } ?: (fal?.fileIndex ?: 0),
                                                !fileSkipped
                                            )
                                        }
                                        .padding(horizontal = 5.dp, vertical = 1.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(2.dp)
                                ) {
                                    Icon(
                                        imageVector = if (fileSkipped) Icons.Default.Replay else Icons.Default.SkipNext,
                                        contentDescription = if (fileSkipped) "Unskip file" else "Skip file",
                                        tint = skCol,
                                        modifier = Modifier.size(10.dp)
                                    )
                                    Text(
                                        if (fileSkipped) "Undo" else "Skip",
                                        color = skCol,
                                        fontSize = 8.sp,
                                        fontWeight = FontWeight.ExtraBold,
                                        fontFamily = FontFamily.Monospace
                                    )
                                }
                            }
                        }
                    }
                }

                // Compact Text Capture Health Pill Row (Line # + Word-Wrap)
                if (textCapStatus != "idle") {
                    val tcColor = when (textCapStatus) {
                        "not_capturing" -> HudPalette.FlashRedBright
                        "warning" -> HudPalette.Amber
                        else -> HudPalette.Emerald
                    }
                    val tcPrefix = when (textCapStatus) {
                        "not_capturing" -> "✖ TEXT NOT CAPTURING"
                        "warning" -> "⚠ TEXT CHECK"
                        else -> "✔ TEXT OK"
                    }
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(6.dp))
                            .background(tcColor.copy(alpha = if (textNotCapturing) 0.25f else 0.12f))
                            .border(1.dp, tcColor.copy(alpha = 0.5f), RoundedCornerShape(6.dp))
                            .clickable { onToggleHudCaptures(!capturesOpen) }
                            .padding(horizontal = 6.dp, vertical = 3.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Text(
                            if (textCapSummary.isNotBlank()) "$tcPrefix · $textCapSummary" else tcPrefix,
                            color = if (textNotCapturing) Color(0xFFFECACA) else tcColor,
                            fontSize = 8.5.sp,
                            fontWeight = FontWeight.Bold,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f)
                        )
                    }
                }
            }

            // On-Demand PageFlow Image Captures Strip inside the HUD (polls ONLY while open!)
            if (capturesOpen) {
                HudPageFlowCapturesSection(
                    frames = recentCaptures.frames,
                    totalFramesCount = recentCaptures.totalFramesCount,
                    isLoading = loadingCaptures,
                    getCachedBitmap = getCachedBitmap,
                    loadBitmap = loadBitmap,
                    onRefresh = onRefreshHudCaptures,
                    onOpenFullCaptures = { onOpenApp(sessionId, MonitorTab.CAPTURES) }
                )
            }

            // Expanded Detail Section (Full Path, File Line Offset, Stage Detail, G1..G5 Mini Strip)
            if (expanded) {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(9.dp))
                        .background(HudPalette.BgInset.copy(alpha = 0.85f))
                        .border(1.dp, HudPalette.Border, RoundedCornerShape(9.dp))
                        .padding(horizontal = 9.dp, vertical = 6.dp),
                    verticalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    if (mappedFilePath.isNotBlank() && mappedFilePath != mappedFileName) {
                        Text(
                            mappedFilePath,
                            color = HudPalette.TextMuted,
                            fontSize = 9.5.sp,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis
                        )
                    }

                    val detailBits = buildList {
                        if (topLine > 0 && botLine >= topLine) add("Viewport Ln $topLine–$botLine")
                        if (fileLineOffset > 0 && fileDeclaredLines > 0) add("File Ln $fileLineOffset/$fileDeclaredLines")
                        if (fileIndex > 0 && totalFilesInPart > 0) add("Map File $fileIndex/$totalFilesInPart")
                        if (runningSessionsCount > 1) add("$runningSessionsCount live sessions")
                        if (!isOnline) add("ADB Cache")
                    }.joinToString(" · ")

                    if (detailBits.isNotBlank()) {
                        Text(
                            detailBits,
                            color = HudPalette.Cyan,
                            fontSize = 9.5.sp,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis
                        )
                    }

                    if (stageDetail.isNotBlank()) {
                        Text(
                            stageDetail,
                            color = HudPalette.TextSecondary,
                            fontSize = 9.5.sp,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis
                        )
                    }

                    if (dagGroups.isNotEmpty()) {
                        Row(
                            modifier = Modifier.fillMaxWidth().padding(top = 2.dp),
                            horizontalArrangement = Arrangement.spacedBy(4.dp)
                        ) {
                            for (g in dagGroups) {
                                val gCol = when (g.status.lowercase()) {
                                    "active", "running" -> HudPalette.Emerald
                                    "completed", "done" -> HudPalette.Sky
                                    "error", "failed" -> HudPalette.FlashRedBright
                                    else -> HudPalette.TextMuted
                                }
                                Box(
                                    modifier = Modifier
                                        .weight(1f)
                                        .clip(RoundedCornerShape(5.dp))
                                        .background(gCol.copy(alpha = 0.16f))
                                        .border(1.dp, gCol.copy(alpha = 0.45f), RoundedCornerShape(5.dp))
                                        .padding(vertical = 2.dp),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Text(
                                        g.code,
                                        color = gCol,
                                        fontSize = 9.sp,
                                        fontWeight = FontWeight.ExtraBold,
                                        fontFamily = FontFamily.Monospace
                                    )
                                }
                            }
                        }
                    }
                }
            }

            // Brief green resolution notice right after a stall heals
            if (!isStalled && resBanner.isNotBlank()) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(7.dp))
                        .background(HudPalette.EmeraldDark.copy(alpha = 0.92f))
                        .border(1.dp, HudPalette.Emerald.copy(alpha = 0.7f), RoundedCornerShape(7.dp))
                        .padding(horizontal = 8.dp, vertical = 4.dp)
                ) {
                    Text(
                        "✓ Resolved: $resBanner",
                        color = Color(0xFFD1FAE5),
                        fontSize = 9.5.sp,
                        fontWeight = FontWeight.SemiBold,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis
                    )
                }
            }

            // Flashing Red Stall Banner (always visible when stalled; tap opens Alerts tab!)
            if (isStalled) {
                val badgeHeader = when {
                    isHalted || stallSource == "pipeline_halted" -> "⛔ SEVERE: PIPELINE HALTED"
                    stallSource == "text_not_capturing" -> "TEXT NOT CAPTURING"
                    stallSource == "image_capture" -> "STALL: IMAGE CAPTURE (${delaySec}s)"
                    stallSource == "data_driven_process" -> "STALL: DAG STEP (${delaySec}s)"
                    stallSource == "both" -> "STALL: CAPTURE & PROCESS (${delaySec}s)"
                    else -> "STALLED${if (delaySec > 0) " (${delaySec}s)" else ""}"
                }
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(8.dp))
                        .background(flashBorderColor.copy(alpha = 0.92f))
                        .clickable { onOpenApp(sessionId, MonitorTab.ALERTS) }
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
                    val detailLine = rootCause.ifBlank { stallReason }
                    if (detailLine.isNotBlank()) {
                        Text(
                            detailLine,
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

@Composable
private fun HudPageFlowCapturesSection(
    frames: List<CapturedFramePreview>,
    totalFramesCount: Int,
    isLoading: Boolean,
    getCachedBitmap: (String) -> Bitmap?,
    loadBitmap: suspend (String, String) -> Bitmap?,
    onRefresh: () -> Unit,
    onOpenFullCaptures: () -> Unit
) {
    val scope = rememberCoroutineScope()
    val density = LocalDensity.current.density

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(10.dp))
            .background(HudPalette.BgInset)
            .border(1.dp, HudPalette.Cyan.copy(alpha = 0.45f), RoundedCornerShape(10.dp))
            .padding(8.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp)
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                if (frames.isNotEmpty()) "CAPTURES · NEWEST (${frames.size}/$totalFramesCount)" else "CAPTURES · ON-DEMAND",
                color = HudPalette.Cyan,
                fontSize = 9.sp,
                fontWeight = FontWeight.ExtraBold,
                fontFamily = FontFamily.Monospace
            )
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                Text(
                    "FULL →",
                    color = HudPalette.Sky,
                    fontSize = 9.sp,
                    fontWeight = FontWeight.Bold,
                    fontFamily = FontFamily.Monospace,
                    modifier = Modifier.clickable { onOpenFullCaptures() }
                )
                HudIconButton(
                    icon = Icons.Default.Refresh,
                    desc = "Refresh HUD Captures",
                    tint = HudPalette.Cyan,
                    onClick = onRefresh
                )
            }
        }

        if (frames.isEmpty()) {
            Box(
                modifier = Modifier.fillMaxWidth().height(92.dp),
                contentAlignment = Alignment.Center
            ) {
                if (isLoading) {
                    CircularProgressIndicator(
                        color = HudPalette.Cyan,
                        strokeWidth = 2.dp,
                        modifier = Modifier.size(20.dp)
                    )
                } else {
                    Text(
                        "No captures yet for this session",
                        color = HudPalette.TextMuted,
                        fontSize = 10.sp,
                        fontFamily = FontFamily.Monospace
                    )
                }
            }
        } else {
            val pagerState = rememberPagerState(initialPage = 0, pageCount = { frames.size })
            val curIdx = pagerState.currentPage.coerceIn(0, frames.lastIndex)
            val curFrame = frames[curIdx]

            HorizontalPager(
                state = pagerState,
                contentPadding = PaddingValues(horizontal = 16.dp),
                pageSpacing = 8.dp,
                beyondViewportPageCount = 1,
                modifier = Modifier.fillMaxWidth().height(136.dp)
            ) { page ->
                val f = frames[page]
                val pageOffset = ((pagerState.currentPage - page) + pagerState.currentPageOffsetFraction)
                    .coerceIn(-1.4f, 1.4f)
                val absOff = abs(pageOffset).coerceIn(0f, 1f)
                val scale = 0.88f + (1f - absOff) * 0.12f
                val cacheKey = "${f.frameId}_thumb"
                var bmp by remember(cacheKey) { mutableStateOf(getCachedBitmap(cacheKey)) }
                val shouldLoad = abs(page - pagerState.currentPage) <= 1

                LaunchedEffect(cacheKey, shouldLoad) {
                    if (shouldLoad && bmp == null && f.thumbnailUrl.isNotBlank()) {
                        bmp = loadBitmap(f.thumbnailUrl, cacheKey)
                    }
                }

                val stCol = when (f.textCaptureStatus) {
                    "not_capturing" -> HudPalette.FlashRedBright
                    "warning" -> HudPalette.Amber
                    else -> HudPalette.Emerald
                }

                Box(
                    modifier = Modifier
                        .fillMaxSize()
                        .graphicsLayer {
                            scaleX = scale
                            scaleY = scale
                            rotationY = pageOffset * -16f
                            cameraDistance = 12f * density
                            alpha = 0.6f + (1f - absOff) * 0.4f
                        }
                        .clip(RoundedCornerShape(8.dp))
                        .background(Color.Black)
                        .border(1.dp, stCol.copy(alpha = 0.7f), RoundedCornerShape(8.dp))
                        .clickable { onOpenFullCaptures() },
                    contentAlignment = Alignment.Center
                ) {
                    val loadedBmp = bmp
                    if (loadedBmp != null) {
                        Image(
                            bitmap = loadedBmp.asImageBitmap(),
                            contentDescription = "HUD Capture Pg ${f.pageIndex}",
                            contentScale = ContentScale.Fit,
                            modifier = Modifier.fillMaxSize()
                        )
                    } else {
                        CircularProgressIndicator(
                            color = HudPalette.Cyan,
                            strokeWidth = 1.5.dp,
                            modifier = Modifier.size(18.dp)
                        )
                    }

                    // Top-left Pg + Latest badge
                    Box(
                        modifier = Modifier
                            .align(Alignment.TopStart)
                            .padding(4.dp)
                            .clip(RoundedCornerShape(4.dp))
                            .background(Color.Black.copy(alpha = 0.78f))
                            .padding(horizontal = 5.dp, vertical = 1.5.dp)
                    ) {
                        Text(
                            if (page == 0) "Pg ${f.pageIndex} · LATEST" else "Pg ${f.pageIndex}",
                            color = if (page == 0) HudPalette.Cyan else HudPalette.TextPrimary,
                            fontSize = 8.5.sp,
                            fontWeight = FontWeight.Bold,
                            fontFamily = FontFamily.Monospace
                        )
                    }

                    // Bottom-left Ln / Wrap stamp
                    val locLbl = when {
                        f.isWrapFrame -> f.wrapPlaceStamp.ifBlank { "L${f.wrapParentLine}+PD${f.wrapPdFromParent}" }
                        f.topLine > 0 -> "Ln ${f.topLine}–${f.bottomLine}"
                        else -> "NO LN"
                    }
                    Box(
                        modifier = Modifier
                            .align(Alignment.BottomStart)
                            .padding(4.dp)
                            .clip(RoundedCornerShape(4.dp))
                            .background(Color.Black.copy(alpha = 0.8f))
                            .padding(horizontal = 5.dp, vertical = 1.5.dp)
                    ) {
                        Text(
                            locLbl,
                            color = if (f.isWrapFrame) HudPalette.Violet else HudPalette.TextPrimary,
                            fontSize = 8.5.sp,
                            fontWeight = FontWeight.Bold,
                            fontFamily = FontFamily.Monospace
                        )
                    }

                    // Bottom-right text-capture status pill
                    Box(
                        modifier = Modifier
                            .align(Alignment.BottomEnd)
                            .padding(4.dp)
                            .clip(RoundedCornerShape(4.dp))
                            .background(stCol.copy(alpha = 0.9f))
                            .padding(horizontal = 5.dp, vertical = 1.5.dp)
                    ) {
                        Text(
                            when {
                                f.textCaptureStatus == "not_capturing" -> "NO TEXT"
                                f.gapBeforeLines > 0 -> "GAP ${f.gapBeforeLines}L"
                                f.textCaptureStatus == "warning" -> "CHECK"
                                else -> "OK"
                            },
                            color = if (f.textCaptureStatus == "ok") Color.Black else Color.White,
                            fontSize = 8.sp,
                            fontWeight = FontWeight.ExtraBold,
                            fontFamily = FontFamily.Monospace
                        )
                    }
                }
            }

            // Flip Controls + Current Issue/Time Footnote
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    HudIconButton(
                        icon = Icons.Default.ChevronLeft,
                        desc = "Newer Capture",
                        tint = if (curIdx > 0) HudPalette.TextPrimary else HudPalette.TextMuted.copy(alpha = 0.35f),
                        onClick = { if (curIdx > 0) scope.launch { pagerState.animateScrollToPage(curIdx - 1) } }
                    )
                    Text(
                        "${curIdx + 1}/${frames.size}",
                        color = HudPalette.TextSecondary,
                        fontSize = 9.5.sp,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace
                    )
                    HudIconButton(
                        icon = Icons.Default.ChevronRight,
                        desc = "Older Capture",
                        tint = if (curIdx < frames.lastIndex) HudPalette.TextPrimary else HudPalette.TextMuted.copy(alpha = 0.35f),
                        onClick = { if (curIdx < frames.lastIndex) scope.launch { pagerState.animateScrollToPage(curIdx + 1) } }
                    )
                }

                Text(
                    curFrame.textCaptureIssue.ifBlank {
                        "Auto-pauses when closed"
                    },
                    color = if (curFrame.textCaptureIssue.isNotBlank()) HudPalette.FlashRedBright else HudPalette.TextMuted,
                    fontSize = 8.5.sp,
                    fontFamily = FontFamily.Monospace,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f).padding(start = 6.dp)
                )
            }
        }
    }
}

@Composable
private fun HudIconButton(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    desc: String,
    tint: Color,
    onClick: () -> Unit
) {
    Box(
        modifier = Modifier
            .size(22.dp)
            .clip(CircleShape)
            .clickable { onClick() },
        contentAlignment = Alignment.Center
    ) {
        Icon(
            imageVector = icon,
            contentDescription = desc,
            tint = tint,
            modifier = Modifier.size(14.dp)
        )
    }
}

private fun fmtHudNum(n: Int): String = NumberFormat.getIntegerInstance(Locale.US).format(n)
