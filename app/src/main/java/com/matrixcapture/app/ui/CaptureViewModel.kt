package com.matrixcapture.app.ui

import android.app.Application
import android.content.Context
import android.content.Intent
import android.hardware.display.DisplayManager
import android.os.PowerManager
import android.provider.Settings
import android.view.Display
import android.view.WindowManager
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.matrixcapture.app.capture.DisplayCaptureManager
import com.matrixcapture.app.data.DeviceModel
import com.matrixcapture.app.network.FrameUploadClient
import com.matrixcapture.app.service.DesktopPaginationService
import com.matrixcapture.app.service.SegmentRecorderService
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.*
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

class CaptureViewModel(application: Application) : AndroidViewModel(application) {
    private val context: Context get() = getApplication<Application>().applicationContext
    val uploadClient = FrameUploadClient()
    private val _uiState = MutableStateFlow(UiState())
    val uiState = _uiState.asStateFlow()
    private var vmWakeLock: PowerManager.WakeLock? = null
    private var displayManager: DisplayManager? = null
    private var displayListener: DisplayManager.DisplayListener? = null
    private var lastHandledRemoteCommand: String? = null

    private fun acquireVmWakeLock() = runCatching {
        if (vmWakeLock == null) {
            val pm = context.getSystemService(Context.POWER_SERVICE) as PowerManager
            @Suppress("DEPRECATION")
            vmWakeLock = pm.newWakeLock(
                PowerManager.SCREEN_BRIGHT_WAKE_LOCK or PowerManager.ON_AFTER_RELEASE or PowerManager.ACQUIRE_CAUSES_WAKEUP,
                "MatrixCapture:VmWakeLock"
            )
        }
        if (vmWakeLock?.isHeld == false) vmWakeLock?.acquire(WAKE_LOCK_TIMEOUT_MS)
    }

    private fun releaseVmWakeLock() = runCatching {
        if (vmWakeLock?.isHeld == true) vmWakeLock?.release()
    }

    init {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        prefs.getString("gemini_api_key", "")?.takeIf { it.isNotEmpty() }?.let {
            SegmentRecorderService.apiKey = it
            _uiState.update { s -> s.copy(geminiApiKey = it) }
        }
        val host = prefs.getString("server_host", DEFAULT_SERVER_HOST) ?: DEFAULT_SERVER_HOST
        uploadClient.serverHost = host
        _uiState.update { it.copy(serverHost = host) }

        val lines = prefs.getInt("target_total_lines", 0).let {
            if (it in listOf(9487, 9994)) {
                prefs.edit().putInt("target_total_lines", 0).apply()
                0
            } else it
        }
        val savedDeviceStr = prefs.getString("device_model", DeviceModel.AUTO.id)
        val initialDevice = DeviceModel.fromString(savedDeviceStr)
        DesktopPaginationService.setDeviceModel(initialDevice)
        _uiState.update { it.copy(targetTotalLines = lines, calculatedTotalLines = lines, deviceModel = initialDevice) }
        DesktopPaginationService.resetToStart(lines)

        viewModelScope.launch { _uiState.update { it.copy(isBackendConnected = uploadClient.testConnection()) } }

        fun <T> Flow<T>.bind(block: (T) -> Unit) = viewModelScope.launch { collect { block(it) } }
        DesktopPaginationService.isServiceActive.bind { a -> _uiState.update { it.copy(isAccessibilityActive = a) } }
        DesktopPaginationService.dwellCountdownMs.bind { c -> _uiState.update { it.copy(dwellCountdownMs = c) } }
        DesktopPaginationService.currentPage.bind { p -> _uiState.update { it.copy(currentPage = p) } }
        DesktopPaginationService.calibrationState.bind { cs -> _uiState.update { it.copy(calibrationStatus = cs) } }
        DesktopPaginationService.calculatedTotalLines.bind { t -> _uiState.update { it.copy(calculatedTotalLines = t) } }
        DesktopPaginationService.deviceModel.bind { m -> _uiState.update { it.copy(deviceModel = m) } }

        viewModelScope.launch {
            while (isActive) {
                delay(1200)
                try {
                    val pState = DesktopPaginationService.telemetry.value
                    val api = SegmentRecorderService.instance?.getGeminiApiService()
                    val pt = api?.mobilePromptTokens?.get() ?: 0
                    val ct = api?.mobileCandidatesTokens?.get() ?: 0
                    val tt = api?.mobileTotalTokens?.get() ?: 0
                    _uiState.update {
                        it.copy(
                            mobilePromptTokens = pt,
                            mobileCandidatesTokens = ct,
                            mobileTotalTokens = tt,
                            autoTuneFactor = pState.autoTuneFactor,
                            bottomToTopError = pState.bottomToTopError,
                            wrappedLinesDetected = pState.wrappedLinesDetected,
                            currentTopLine = if (pState.currentTopLine > 0) pState.currentTopLine else it.currentTopLine,
                            currentBottomLine = if (pState.currentBottomLine > 0) pState.currentBottomLine else it.currentBottomLine
                        )
                    }

                    val resolvedDevice = DesktopPaginationService.deviceModel.value.resolve()
                    val devName = "${resolvedDevice.displayName} Desktop (${_uiState.value.targetDisplay?.name ?: "Display 1"})"
                    val ok = uploadClient.sendTelemetry(
                        FrameUploadClient.TelemetryData(
                            devName,
                            DesktopPaginationService.paginationState.value == DesktopPaginationService.PaginationState.Running,
                            pState.currentPage,
                            pState.currentTopLine,
                            pState.currentBottomLine,
                            pState.targetTotalLines,
                            pState.dwellRemainingMs.toInt(),
                            pState.phase,
                            pState.statusMessage,
                            pState.activeStep,
                            "mobile",
                            pt,
                            ct,
                            tt,
                            pState.autoTuneFactor,
                            pState.linePitchPx,
                            pState.bottomToTopError,
                            pState.wrappedLinesDetected
                        )
                    )
                    _uiState.update { it.copy(isBackendConnected = ok) }

                    uploadClient.fetchOrchestrationState().getOrNull()?.let { ro ->
                        val prev = _uiState.value.orchestrationStatus
                        val normalizedRemoteStatus = ro.status.trim().uppercase().ifEmpty { "IDLE" }
                        _uiState.update { cur ->
                            cur.copy(
                                orchestrationStatus = normalizedRemoteStatus,
                                orchestrationInvokedBy = ro.invokedBy,
                                orchestrationActiveStep = ro.activeStep,
                                orchestrationStepLabel = ro.stepLabel,
                                orchestrationNextTargetTop = ro.nextTargetTop.takeIf { it > 0 } ?: cur.orchestrationNextTargetTop,
                                manualAttentionRequired = ro.manualAttentionRequired,
                                haltReason = ro.haltReason,
                                currentPage = if (ro.currentPage > 0) ro.currentPage else cur.currentPage,
                                currentTopLine = if (ro.currentTopLine > 0) ro.currentTopLine else cur.currentTopLine,
                                currentBottomLine = if (ro.currentBottomLine > 0) ro.currentBottomLine else cur.currentBottomLine,
                                calculatedTotalLines = if (ro.targetTotalLines > 0) ro.targetTotalLines else cur.calculatedTotalLines,
                                targetTotalLines = if (ro.targetTotalLines > 0) ro.targetTotalLines else cur.targetTotalLines,
                                isWorkflowRunning = when (normalizedRemoteStatus) {
                                    "RUNNING" -> true
                                    "PAUSED", "HALTED", "COMPLETED", "ABORTED", "IDLE" -> false
                                    else -> cur.isWorkflowRunning
                                }
                            )
                        }
                        if (normalizedRemoteStatus != prev) {
                            when (normalizedRemoteStatus) {
                                "RUNNING" -> {
                                    acquireVmWakeLock()
                                    if (DesktopPaginationService.paginationState.value == DesktopPaginationService.PaginationState.Paused) {
                                        DesktopPaginationService.instance?.resumePagination()
                                    }
                                }
                                "PAUSED", "HALTED" -> if (DesktopPaginationService.paginationState.value == DesktopPaginationService.PaginationState.Running) {
                                    DesktopPaginationService.instance?.pausePagination()
                                }
                                "COMPLETED", "ABORTED" -> {
                                    releaseVmWakeLock()
                                    if (DesktopPaginationService.paginationState.value == DesktopPaginationService.PaginationState.Running) {
                                        stopWorkflow()
                                    }
                                }
                            }
                        }
                        val cmdKey = "${ro.command}_${ro.updatedAt.ifEmpty { ro.stepLabel }}"
                        if (ro.command != "NONE" && lastHandledRemoteCommand != cmdKey) {
                            when (ro.command) {
                                "GET_NEXT_LINE" -> {
                                    lastHandledRemoteCommand = cmdKey
                                    getNextPageLine()
                                }
                                "CALIBRATE_INSTANT", "CALIBRATE" -> {
                                    lastHandledRemoteCommand = cmdKey
                                    calibrateDocument()
                                }
                                "ADVANCE_PAGE_ARROW", "PAGE_DOWN_ARROW" -> {
                                    lastHandledRemoteCommand = cmdKey
                                    alignAndCaptureNextPage()
                                }
                                "CTRL_END" -> {
                                    lastHandledRemoteCommand = cmdKey
                                    viewModelScope.launch { DesktopPaginationService.instance?.dispatchKeyCombination(0, 113, 123) }
                                }
                                "CTRL_HOME" -> {
                                    lastHandledRemoteCommand = cmdKey
                                    viewModelScope.launch { DesktopPaginationService.instance?.dispatchKeyCombination(0, 113, 122) }
                                }
                            }
                        }
                    }
                } catch (_: Exception) {
                    _uiState.update { it.copy(isBackendConnected = false) }
                }
            }
        }
        initDisplayDetection()
    }

    private fun initDisplayDetection() {
        val dm = context.getSystemService(Context.DISPLAY_SERVICE) as DisplayManager
        displayManager = dm
        val upd = {
            val ext = dm.displays.firstOrNull { it.displayId != Display.DEFAULT_DISPLAY }
            if (ext != null) {
                val displayCtx = context.createDisplayContext(ext)
                val wm = displayCtx.getSystemService(Context.WINDOW_SERVICE) as? WindowManager
                val bounds = wm?.currentWindowMetrics?.bounds
                val w = bounds?.width() ?: 1920
                val h = bounds?.height() ?: 1080
                val dpi = displayCtx.resources.configuration.densityDpi
                _uiState.update {
                    it.copy(targetDisplay = DisplayCaptureManager.ExternalDisplayInfo(ext.displayId, ext.name, w, h, dpi, ext.refreshRate, true))
                }
            } else {
                _uiState.update { it.copy(targetDisplay = null) }
            }
        }
        upd()
        val listener = object : DisplayManager.DisplayListener {
            override fun onDisplayAdded(id: Int) = upd()
            override fun onDisplayRemoved(id: Int) = upd()
            override fun onDisplayChanged(id: Int) = upd()
        }
        displayListener = listener
        dm.registerDisplayListener(listener, null)
    }

    fun setApiKey(k: String) {
        val t = k.trim()
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE).edit().putString("gemini_api_key", t).apply()
        SegmentRecorderService.apiKey = t
        _uiState.update { it.copy(geminiApiKey = t) }
    }

    fun startFullWorkflow(resultCode: Int, resultData: Intent) {
        if (_uiState.value.isWorkflowRunning) return
        acquireVmWakeLock()
        viewModelScope.launch {
            try {
                _uiState.update { it.copy(isWorkflowRunning = true, workflowStatus = "Initializing capture...", errorMessage = null) }
                context.startForegroundService(
                    Intent(context, SegmentRecorderService::class.java).apply {
                        action = SegmentRecorderService.ACTION_START
                        putExtra(SegmentRecorderService.EXTRA_RESULT_CODE, resultCode)
                        putExtra(SegmentRecorderService.EXTRA_RESULT_DATA, resultData)
                    }
                )

                var rs = SegmentRecorderService.instance
                var w = 0
                while ((rs == null || !rs.serviceState.value.isReady) && w < 40) {
                    delay(200)
                    rs = SegmentRecorderService.instance
                    w++
                }
                if (rs == null) {
                    releaseVmWakeLock()
                    _uiState.update { it.copy(isWorkflowRunning = false, errorMessage = "Failed to bind to SegmentRecorderService.") }
                    return@launch
                }

                val svc: SegmentRecorderService = rs
                launch { svc.serviceState.collect { s -> _uiState.update { it.copy(recorderState = s, targetDisplay = s.targetDisplayInfo) } } }
                svc.getGutterTracker()?.let { gt ->
                    launch {
                        gt.gutterState.collect { g ->
                            _uiState.update { it.copy(currentTopLine = g.currentTopLine, currentBottomLine = g.currentBottomLine, linePitchPx = g.linePitchPx) }
                        }
                    }
                }

                val ps = DesktopPaginationService.instance ?: return@launch run {
                    releaseVmWakeLock()
                    _uiState.update { it.copy(isWorkflowRunning = false, errorMessage = "Accessibility Service not enabled.") }
                }
                val dId = svc.serviceState.value.targetDisplayInfo?.displayId ?: ps.resolveTargetDisplayId()
                _uiState.update { it.copy(workflowStatus = "Calibrating line count...", uploadedFramesCount = 0) }

                val measured = ps.performLineCalibration(dId) { svc.getGutterTracker()?.getCalibrationSnapshot() }
                val total = if (measured > 10) measured else _uiState.value.targetTotalLines
                setTargetTotalLines(total)
                _uiState.update { it.copy(workflowStatus = "Calibrated: $total lines. Triggering DAG Capture...", calculatedTotalLines = total, targetTotalLines = total) }
                runDagCapture()
            } catch (e: Exception) {
                releaseVmWakeLock()
                _uiState.update { it.copy(isWorkflowRunning = false, errorMessage = "Workflow error: ${e.message}") }
            }
        }
    }

    fun setTargetTotalLines(lines: Int) {
        val v = lines.coerceAtLeast(0)
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE).edit().putInt("target_total_lines", v).apply()
        _uiState.update { it.copy(targetTotalLines = v, calculatedTotalLines = v) }
        DesktopPaginationService.resetToStart(v)
        viewModelScope.launch { uploadClient.resetServerState(v) }
    }

    fun resetSession() {
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE).edit().putInt("target_total_lines", 0).apply()
        DesktopPaginationService.resetToStart(0)
        viewModelScope.launch {
            uploadClient.resetServerState(0)
            _uiState.update {
                it.copy(
                    targetTotalLines = 0,
                    calculatedTotalLines = 0,
                    currentPage = 1,
                    currentTopLine = 0,
                    currentBottomLine = 0,
                    uploadedFramesCount = 0,
                    workflowStatus = "Session reset to Page 1",
                    errorMessage = null
                )
            }
        }
    }

    fun setServerHost(host: String) {
        val t = host.trim()
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE).edit().putString("server_host", t).apply()
        uploadClient.serverHost = t
        _uiState.update { it.copy(serverHost = t) }
        viewModelScope.launch { _uiState.update { it.copy(isBackendConnected = uploadClient.testConnection()) } }
    }

    fun calibrateDocument() {
        val ps = DesktopPaginationService.instance ?: return run { _uiState.update { it.copy(errorMessage = "Accessibility Service not enabled.") } }
        acquireVmWakeLock()
        viewModelScope.launch {
            try {
                val dId = ps.resolveTargetDisplayId(_uiState.value.targetDisplay?.displayId)
                _uiState.update { it.copy(isWorkflowRunning = true, workflowStatus = "Calibrating line count...", errorMessage = null) }
                val measured = ps.performLineCalibration(dId) { SegmentRecorderService.instance?.getGutterTracker()?.getCalibrationSnapshot() }
                if (measured > 10) {
                    setTargetTotalLines(measured)
                    _uiState.update {
                        it.copy(isWorkflowRunning = false, workflowStatus = "Calibration complete: $measured lines.", targetTotalLines = measured, calculatedTotalLines = measured)
                    }
                } else {
                    _uiState.update { it.copy(isWorkflowRunning = false, workflowStatus = "Calibration completed. Lines: ${_uiState.value.targetTotalLines}") }
                }
            } finally {
                if (_uiState.value.orchestrationStatus != "RUNNING") releaseVmWakeLock()
            }
        }
    }

    fun stopWorkflow() = viewModelScope.launch {
        releaseVmWakeLock()
        DesktopPaginationService.instance?.stopPagination()
        SegmentRecorderService.instance?.stopWorkflow()
        _uiState.update { it.copy(isWorkflowRunning = false, workflowStatus = "Stopped by user.") }
    }

    override fun onCleared() {
        super.onCleared()
        displayListener?.let { listener ->
            runCatching { displayManager?.unregisterDisplayListener(listener) }
        }
        displayListener = null
        displayManager = null
        releaseVmWakeLock()
    }

    fun getNextPageLine() = viewModelScope.launch {
        _uiState.update { it.copy(workflowStatus = "Querying next page line...") }
        uploadClient.getNextPageLine().onSuccess { line ->
            _uiState.update { it.copy(workflowStatus = "Next page line: $line") }
            DesktopPaginationService.updateStatus("Next page line: $line")
        }.onFailure { err -> _uiState.update { it.copy(workflowStatus = "Error: ${err.message}") } }
    }

    fun alignAndCaptureNextPage() = viewModelScope.launch {
        val ps = DesktopPaginationService.instance ?: return@launch run { _uiState.update { it.copy(errorMessage = "Accessibility Service not enabled") } }
        val resolvedDev = DesktopPaginationService.deviceModel.value.resolve()
        val curPage = _uiState.value.currentPage.coerceAtLeast(1)
        val targetPage = curPage + 1
        val (expectedTop, expectedBot) = resolvedDev.expectedBounds(targetPage)
        _uiState.update { it.copy(workflowStatus = "Advancing to Page $targetPage (targeting Ln $expectedTop at top) via Arrow Keys...") }
        val dId = ps.resolveTargetDisplayId(_uiState.value.targetDisplay?.displayId)
        ps.advancePageWithArrowKeys(curPage, dId)
        delay(DesktopPaginationService.DWELL_TIME_MS)
        val snap = ps.captureScreenshot(dId) ?: return@launch run { _uiState.update { it.copy(workflowStatus = "Capture failed: Screen image was null") } }
        DesktopPaginationService.latestCapturedBitmap = snap
        _uiState.update {
            it.copy(
                currentPage = targetPage,
                currentTopLine = expectedTop,
                currentBottomLine = expectedBot,
                workflowStatus = "Uploading Page $targetPage (Lines $expectedTop-$expectedBot)..."
            )
        }
        val res = uploadClient.uploadFrame(snap, expectedTop, expectedBot, targetPage, sync = true)
        if (res.success) {
            _uiState.update { it.copy(uploadedFramesCount = it.uploadedFramesCount + 1, workflowStatus = "Page $targetPage (Ln $expectedTop–$expectedBot) aligned & uploaded") }
            DesktopPaginationService.updateStatus("Page $targetPage (Ln $expectedTop–$expectedBot) aligned & uploaded")
        } else {
            _uiState.update { it.copy(workflowStatus = "Upload failed: ${res.message}") }
        }
    }

    fun openAccessibilitySettings() = context.startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS).apply { flags = Intent.FLAG_ACTIVITY_NEW_TASK })

    fun setDeviceModel(model: DeviceModel) {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        prefs.edit().putString("device_model", model.id).apply()
        DesktopPaginationService.setDeviceModel(model)
        _uiState.update { it.copy(deviceModel = model) }
        DesktopPaginationService.updateStatus("Device set to: ${model.displayName} (${model.resolve().linesPerPage} lines/pg)")
    }

    private fun updateOrch(cmd: String, st: String) = viewModelScope.launch {
        _uiState.update {
            it.copy(
                orchestrationStatus = st,
                orchestrationInvokedBy = "Mobile App 📱",
                manualAttentionRequired = if (st == "RUNNING") false else it.manualAttentionRequired,
                errorMessage = if (st == "RUNNING") null else it.errorMessage
            )
        }
        uploadClient.sendOrchestrationCommand(cmd, "mobile").onFailure { err ->
            _uiState.update { it.copy(isBackendConnected = false, errorMessage = "Command $cmd failed: ${err.message}") }
        }
    }

    fun runDagCapture() {
        acquireVmWakeLock()
        updateOrch("RUN_DAG_CAPTURE", "RUNNING")
        _uiState.update { it.copy(isWorkflowRunning = true, workflowStatus = "Running DAG 2 (Capture)") }
    }

    fun runDagInit() {
        acquireVmWakeLock()
        updateOrch("RUN_DAG_INIT", "RUNNING")
        _uiState.update { it.copy(isWorkflowRunning = true, workflowStatus = "Running DAG 1 (Initialize)") }
    }

    fun beginOrchestration() {
        runDagCapture()
    }

    fun pauseOrchestration() {
        updateOrch("PAUSE", "PAUSED")
        _uiState.update { it.copy(isWorkflowRunning = false, workflowStatus = "DAG Paused") }
    }

    fun resumeOrchestration() {
        acquireVmWakeLock()
        updateOrch("RESUME", "RUNNING")
        _uiState.update { it.copy(isWorkflowRunning = true, workflowStatus = "DAG Resumed") }
    }

    fun endOrchestration() {
        updateOrch("END", "COMPLETED")
        _uiState.update { it.copy(isWorkflowRunning = false, workflowStatus = "DAG Stopped") }
        stopWorkflow()
    }

    fun restartOrchestration() {
        acquireVmWakeLock()
        updateOrch("RESTART", "RUNNING")
        _uiState.update { it.copy(currentPage = 1, currentTopLine = 1, currentBottomLine = 0, isWorkflowRunning = true, workflowStatus = "Restarting DAG 1 (Initialize)") }
    }

    data class UiState(
        val isWorkflowRunning: Boolean = false,
        val isAccessibilityActive: Boolean = false,
        val geminiApiKey: String = "",
        val serverHost: String = DEFAULT_SERVER_HOST,
        val isBackendConnected: Boolean = false,
        val uploadedFramesCount: Int = 0,
        val targetTotalLines: Int = 0,
        val workflowStatus: String = "Ready on Page 1",
        val calibrationStatus: String = "Uncalibrated",
        val calculatedTotalLines: Int = 0,
        val currentPage: Int = 1,
        val dwellCountdownMs: Long = 0L,
        val currentTopLine: Int = 1,
        val currentBottomLine: Int = 49,
        val linePitchPx: Float = 32f,
        val mobilePromptTokens: Int = 0,
        val mobileCandidatesTokens: Int = 0,
        val mobileTotalTokens: Int = 0,
        val autoTuneFactor: Float = 1.0f,
        val bottomToTopError: Int = 0,
        val wrappedLinesDetected: Int = 0,
        val targetDisplay: DisplayCaptureManager.ExternalDisplayInfo? = null,
        val recorderState: SegmentRecorderService.RecorderState = SegmentRecorderService.RecorderState(),
        val errorMessage: String? = null,
        val orchestrationStatus: String = "IDLE",
        val orchestrationInvokedBy: String = "Web Studio 💻",
        val orchestrationActiveStep: String = "START_READY",
        val orchestrationStepLabel: String = "Ready at Ln 1",
        val orchestrationNextTargetTop: Int? = null,
        val manualAttentionRequired: Boolean = false,
        val haltReason: String = "",
        val deviceModel: DeviceModel = DeviceModel.AUTO
    )

    companion object {
        const val PREFS_NAME = "matrix_capture_prefs"
        private const val DEFAULT_SERVER_HOST = "192.168.86.83:8000"
        private const val WAKE_LOCK_TIMEOUT_MS = 60L * 60L * 1000L
    }
}
