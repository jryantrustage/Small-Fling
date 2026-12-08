package com.matrixcapture.app.service

import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.media.projection.MediaProjection
import android.media.projection.MediaProjectionManager
import android.os.Binder
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import android.util.Log
import androidx.core.app.NotificationCompat
import androidx.core.content.IntentCompat
import com.matrixcapture.app.MatrixCaptureApp
import com.matrixcapture.app.capture.DisplayCaptureManager
import com.matrixcapture.app.capture.GutterOcrTracker
import com.matrixcapture.app.capture.LocalGutterOcrTracker
import com.matrixcapture.app.gemini.GeminiApiService
import com.matrixcapture.app.ui.MainActivity
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

class SegmentRecorderService : Service() {
    private val binder = LocalBinder()
    private val serviceScope = CoroutineScope(Dispatchers.Default + SupervisorJob())
    private var captureManager: DisplayCaptureManager? = null
    private var gutterTracker: GutterOcrTracker? = null
    private var mediaProjection: MediaProjection? = null
    private var geminiApiService: GeminiApiService? = null
    private var wakeLock: PowerManager.WakeLock? = null

    @Suppress("DEPRECATION")
    private fun acquireWakeLock() {
        try {
            if (wakeLock == null) {
                wakeLock = (getSystemService(Context.POWER_SERVICE) as PowerManager).newWakeLock(
                    PowerManager.SCREEN_BRIGHT_WAKE_LOCK or PowerManager.ON_AFTER_RELEASE or PowerManager.ACQUIRE_CAUSES_WAKEUP,
                    "MatrixCapture:CaptureWakeLock"
                )
            }
            if (wakeLock?.isHeld == false) wakeLock?.acquire(WAKE_LOCK_TIMEOUT_MS)
        } catch (e: Exception) {
            Log.e(TAG, "WakeLock error", e)
        }
    }

    private fun releaseWakeLock() {
        try {
            if (wakeLock?.isHeld == true) wakeLock?.release()
        } catch (_: Exception) {}
    }

    private val _serviceState = MutableStateFlow(RecorderState())
    val serviceState = _serviceState.asStateFlow()

    inner class LocalBinder : Binder() { fun getService(): SegmentRecorderService = this@SegmentRecorderService }
    override fun onBind(intent: Intent?): IBinder = binder

    override fun onCreate() {
        super.onCreate()
        instance = this
        val saved = applicationContext.getSharedPreferences("matrix_capture_prefs", Context.MODE_PRIVATE).getString("gemini_api_key", "") ?: ""
        if (saved.isNotEmpty() && apiKey.isEmpty()) apiKey = saved
        geminiApiService = GeminiApiService { apiKey }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_START -> {
                acquireWakeLock()
                startForegroundWithNotification()
                IntentCompat.getParcelableExtra(intent, EXTRA_RESULT_DATA, Intent::class.java)?.let {
                    initCapture(intent.getIntExtra(EXTRA_RESULT_CODE, 0), it)
                }
            }
            ACTION_STOP -> stopWorkflow()
        }
        return START_NOT_STICKY
    }

    private fun startForegroundWithNotification() {
        val pi = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val n = NotificationCompat.Builder(this, MatrixCaptureApp.CHANNEL_ID_RECORDER)
            .setContentTitle("MatrixCapture Active")
            .setContentText("Capturing settled frames & streaming to Studio")
            .setSmallIcon(android.R.drawable.presence_video_online)
            .setContentIntent(pi)
            .setOngoing(true)
            .build()
        startForeground(MatrixCaptureApp.NOTIFICATION_ID_RECORDER, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION)
    }

    private fun releaseCaptureResources() {
        gutterTracker?.close()
        captureManager?.release()
        mediaProjection?.stop()
        mediaProjection = null
        captureManager = null
        gutterTracker = null
    }

    private fun initCapture(resultCode: Int, resultData: Intent) {
        serviceScope.launch {
            try {
                releaseCaptureResources()
                val projectionManager = getSystemService(Context.MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
                val projection = projectionManager.getMediaProjection(resultCode, resultData)
                    ?: throw IllegalStateException("MediaProjection grant unavailable")
                projection.registerCallback(object : MediaProjection.Callback() {
                    override fun onStop() {
                        _serviceState.update { it.copy(isRecording = false, isReady = false) }
                    }
                }, Handler(Looper.getMainLooper()))
                mediaProjection = projection

                val manager = DisplayCaptureManager(applicationContext, projection)
                captureManager = manager
                val dInfo = manager.detectExternalDisplay()
                val tracker = LocalGutterOcrTracker(serviceScope, applicationContext)
                gutterTracker = tracker
                manager.connectLocalGutterTracker(tracker)
                manager.setupOcrVirtualDisplay(dInfo?.width ?: 1920, dInfo?.height ?: 1080, dInfo?.densityDpi ?: 320)
                _serviceState.update {
                    it.copy(
                        isReady = true,
                        isRecording = true,
                        targetDisplayInfo = dInfo,
                        processingStatus = "Ready for settled capture",
                        errorMessage = null
                    )
                }
            } catch (e: Exception) {
                _serviceState.update { it.copy(isReady = false, isRecording = false, errorMessage = e.message) }
            }
        }
    }

    fun reportFrameUploaded(pageIndex: Int, topLine: Int, bottomLine: Int, success: Boolean) {
        val detail = SegmentDetail(
            segmentIndex = pageIndex,
            startLine = topLine,
            endLine = bottomLine,
            status = if (success) SegmentStatus.EXTRACTED else SegmentStatus.FAILED,
            markdownLineCount = if (bottomLine >= topLine) bottomLine - topLine + 1 else 0,
            statusMessage = if (success) "Uploaded to Studio ✔" else "Upload Failed"
        )
        var extractedCount = 0
        _segmentDetails.update { current ->
            val updated = listOf(detail) + current
            extractedCount = updated.count { it.status == SegmentStatus.EXTRACTED }
            updated
        }
        _serviceState.update {
            it.copy(
                completedSegmentsCount = extractedCount,
                processingStatus = if (success) "Page $pageIndex (Lines $topLine-$bottomLine) Uploaded ✔" else "Page $pageIndex upload failed"
            )
        }
    }

    fun stopWorkflow() {
        releaseWakeLock()
        DesktopPaginationService.instance?.stopPagination()
        releaseCaptureResources()
        _serviceState.update { it.copy(isReady = false, isRecording = false, processingStatus = "Stopped") }
        stopForeground(STOP_FOREGROUND_REMOVE)
        stopSelf()
    }

    fun getGutterTracker(): GutterOcrTracker? = gutterTracker
    fun getCaptureManager(): DisplayCaptureManager? = captureManager
    fun getGeminiApiService(): GeminiApiService? = geminiApiService

    override fun onDestroy() {
        super.onDestroy()
        releaseWakeLock()
        serviceScope.cancel()
        releaseCaptureResources()
        _serviceState.update { it.copy(isReady = false, isRecording = false) }
        instance = null
    }

    enum class SegmentStatus { RECORDING, UPLOADING, PROCESSING, EXTRACTING, EXTRACTED, FAILED }
    data class SegmentDetail(val segmentIndex: Int, val startLine: Int, val endLine: Int, val status: SegmentStatus, val markdownLineCount: Int = 0, val statusMessage: String = "")
    data class RecorderState(val isReady: Boolean = false, val isRecording: Boolean = false, val currentSegmentIndex: Int = 0, val currentStartLine: Int = 1, val completedSegmentsCount: Int = 0, val processedSegmentsCount: Int = 0, val processingStatus: String = "Idle", val errorMessage: String? = null, val targetDisplayInfo: DisplayCaptureManager.ExternalDisplayInfo? = null)

    companion object {
        private const val TAG = "SegmentRecorderService"
        private const val WAKE_LOCK_TIMEOUT_MS = 60L * 60L * 1000L
        const val ACTION_START = "com.matrixcapture.app.action.START"
        const val ACTION_STOP = "com.matrixcapture.app.action.STOP"
        const val EXTRA_RESULT_CODE = "extra_result_code"
        const val EXTRA_RESULT_DATA = "extra_result_data"

        @Volatile var instance: SegmentRecorderService? = null; private set
        val _segmentDetails = MutableStateFlow<List<SegmentDetail>>(emptyList())
        val segmentDetails = _segmentDetails.asStateFlow()
        val _totalFinalLines = MutableStateFlow<Int?>(null)
        val totalFinalLines = _totalFinalLines.asStateFlow()
        var apiKey: String = ""
    }
}
