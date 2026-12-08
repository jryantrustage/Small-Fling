package com.matrixcapture.app.capture

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Rect
import android.util.Log
import com.matrixcapture.app.data.EngineMode
import com.matrixcapture.app.data.SettingsRepository
import com.matrixcapture.app.ocr.*
import com.matrixcapture.app.service.DesktopPaginationService
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.combine
import java.util.concurrent.atomic.AtomicBoolean

open class GutterOcrTracker(
    protected val scope: CoroutineScope,
    context: Context? = null,
    var ocrEngine: OcrEngine = MlKitOcrEngine()
) {
    private val isProcessingFrame = AtomicBoolean(false)
    private val _gutterState = MutableStateFlow(GutterState())
    val gutterState = _gutterState.asStateFlow()
    private var frameCounter = 0
    @Volatile var isPaused = false

    private var gutterBitmapBuffer: Bitmap? = null
    private var gutterCanvas: Canvas? = null
    private val srcRect = Rect()
    private val dstRect = Rect()
    private val bufferLock = Any()
    private val engineLock = Any()
    private var lastServerHost: String = SettingsRepository.DEFAULT_SERVER_HOST
    private var settingsJob: Job? = null

    init {
        context?.let { ctx ->
            settingsJob = scope.launch {
                val repo = SettingsRepository.getInstance(ctx)
                combine(repo.engineMode, repo.serverHost) { mode, host -> mode to host }
                    .collect { (mode, host) ->
                        setEngineMode(mode, host)
                    }
            }
        }
    }

    fun setEngineMode(mode: EngineMode, serverHost: String = SettingsRepository.DEFAULT_SERVER_HOST) {
        val normalizedHost = serverHost.trim().ifEmpty { SettingsRepository.DEFAULT_SERVER_HOST }
        val hostOnly = normalizedHost
            .removePrefix("http://")
            .removePrefix("https://")
            .substringBefore("/")
            .substringBefore(":")
            .ifEmpty { "192.168.86.83" }

        synchronized(engineLock) {
            val needsHostRefresh = mode != EngineMode.CLOUD_GEMINI && normalizedHost != lastServerHost
            if (ocrEngine.engineType != mode.toOcrEngineType() || needsHostRefresh) {
                ocrEngine.close()
                ocrEngine = when (mode) {
                    EngineMode.CLOUD_GEMINI -> GeminiCloudEngine()
                    EngineMode.LOCAL_OLLAMA -> OllamaLocalEngine("$hostOnly:11434")
                    EngineMode.HYBRID_AUTO -> HybridOcrEngine(MlKitOcrEngine(), ServerOcrEngine(normalizedHost))
                }
                lastServerHost = normalizedHost
                Log.i(TAG, "GutterOcrTracker switched OCR engine to: ${ocrEngine.engineType} (host=$normalizedHost)")
            }
        }
    }

    fun onFrameCaptured(bitmap: Bitmap) {
        if (isPaused || bitmap.isRecycled || ++frameCounter % 3 != 0 || isProcessingFrame.get()) return
        if (isProcessingFrame.compareAndSet(false, true)) {
            scope.launch(Dispatchers.Default) {
                try {
                    processGutterBitmap(bitmap)
                } catch (e: Exception) {
                    Log.e(TAG, "Error in gutter OCR", e)
                } finally {
                    isProcessingFrame.set(false)
                }
            }
        }
    }

    private suspend fun processGutterBitmap(fullFrame: Bitmap) {
        if (fullFrame.isRecycled) return
        val w = fullFrame.width
        val h = fullFrame.height
        if (w <= 0 || h <= 0) return
        val maxGw = (w / 2).coerceAtLeast(1)
        val minGw = 80.coerceAtMost(maxGw)
        val gw = (w * GUTTER_WIDTH_RATIO).toInt().coerceIn(minGw, maxGw)
        val targetBitmap = synchronized(bufferLock) {
            if (isPaused || fullFrame.isRecycled) return
            var buf = gutterBitmapBuffer
            if (buf == null || buf.isRecycled || buf.width != gw || buf.height != h) {
                buf?.recycle()
                buf = Bitmap.createBitmap(gw, h, Bitmap.Config.ARGB_8888)
                gutterBitmapBuffer = buf
                gutterCanvas = Canvas(buf)
            }
            srcRect.set(0, 0, gw, h)
            dstRect.set(0, 0, gw, h)
            gutterCanvas?.drawBitmap(fullFrame, srcRect, dstRect, null)
            buf
        }
        val engine = synchronized(engineLock) { ocrEngine }
        val result = engine.recognizeText(targetBitmap)
        parseGutterLines(result, h)
    }

    suspend fun analyzeFrameSync(fullFrame: Bitmap): GutterState? = withContext(Dispatchers.Default) {
        if (fullFrame.isRecycled) return@withContext null
        val w = fullFrame.width
        val h = fullFrame.height
        if (w <= 0 || h <= 0) return@withContext null
        val maxGw = (w / 2).coerceAtLeast(1)
        val minGw = 80.coerceAtMost(maxGw)
        val gw = (w * GUTTER_WIDTH_RATIO).toInt().coerceIn(minGw, maxGw)
        val gutterBmp = runCatching { Bitmap.createBitmap(fullFrame, 0, 0, gw, h) }.getOrNull() ?: return@withContext null
        try {
            val engine = synchronized(engineLock) { ocrEngine }
            val result = engine.recognizeText(gutterBmp)
            parseGutterLines(result, h)
        } catch (e: Exception) {
            Log.e(TAG, "Error in analyzeFrameSync", e)
            null
        } finally {
            gutterBmp.recycle()
        }
    }

    fun parseGutterLines(result: OcrResult, viewportHeight: Int): GutterState? {
        val detected = mutableListOf<DetectedGutterLine>()
        val topThresh = (viewportHeight * 0.05f).toInt()
        val botThresh = (viewportHeight * 0.95f).toInt()
        for (line in result.lines) {
            val num = line.lineNumber
            val box = line.box
            if (num != null && num > 0 && box.top >= topThresh && box.bottom <= botThresh) {
                detected.add(DetectedGutterLine(num, box.centerY, box.top, box.bottom))
            }
        }
        if (detected.isEmpty()) return null
        detected.sortBy { it.topY }

        val validLines = mutableListOf<DetectedGutterLine>()
        for (d in detected) {
            if (validLines.isEmpty() || (d.topY > validLines.last().topY && d.lineNumber >= validLines.last().lineNumber)) {
                validLines.add(d)
            }
        }
        if (validLines.isEmpty()) return null

        // Compute line pitch (dY / dL) dynamically across consecutive gutter numbers
        var totalPitch = 0f
        var pitchSamples = 0
        for (i in 0 until validLines.size - 1) {
            val dL = validLines[i + 1].lineNumber - validLines[i].lineNumber
            val dY = validLines[i + 1].centerY - validLines[i].centerY
            if (dL in 1..5 && dY > 0) {
                val samplePitch = dY.toFloat() / dL
                if (samplePitch in 14f..100f) {
                    totalPitch += samplePitch
                    pitchSamples++
                }
            }
        }
        val prevPitch = _gutterState.value.linePitchPx
        val avgPitch = if (pitchSamples > 0) {
            val measured = totalPitch / pitchSamples
            if (prevPitch > 10f) (measured * 0.8f + prevPitch * 0.2f) else measured
        } else if (prevPitch > 10f) prevPitch else 32f

        var wrapped = 0
        for (i in 0 until validLines.size - 1) {
            if (validLines[i + 1].lineNumber == validLines[i].lineNumber + 1) {
                val rows = Math.round((validLines[i + 1].centerY - validLines[i].centerY) / avgPitch)
                if (rows > 1) {
                    validLines[i].isWrapped = true
                    validLines[i].wrappedVisualLines = rows
                    wrapped++
                }
            }
        }

        val gState = GutterState(
            currentTopLine = validLines.first().lineNumber,
            currentBottomLine = validLines.last().lineNumber,
            highestDetectedY = validLines.first().topY,
            lowestDetectedY = validLines.last().bottomY,
            linePitchPx = avgPitch,
            viewportHeight = viewportHeight,
            wrappedLinesCount = wrapped
        )
        _gutterState.value = gState

        // Zero-latency pipe into DesktopPaginationService for real-time auto-swipe pacer calculations
        DesktopPaginationService.updateGutterMetrics(
            topLine = gState.currentTopLine,
            bottomLine = gState.currentBottomLine,
            linePitchPx = gState.linePitchPx,
            wrappedLinesCount = gState.wrappedLinesCount
        )
        return gState
    }

    fun getCalibrationSnapshot(): DesktopPaginationService.GutterMetricsSnapshot? {
        val s = _gutterState.value
        return if (s.currentBottomLine > 0) DesktopPaginationService.GutterMetricsSnapshot(s.currentBottomLine, s.lowestDetectedY, s.linePitchPx) else null
    }

    fun reset() {
        frameCounter = 0
        _gutterState.value = GutterState()
    }

    open fun close() {
        isPaused = true
        settingsJob?.cancel()
        settingsJob = null
        isProcessingFrame.set(false)
        synchronized(bufferLock) {
            gutterBitmapBuffer?.recycle()
            gutterBitmapBuffer = null
            gutterCanvas = null
        }
        synchronized(engineLock) {
            ocrEngine.close()
        }
    }

    data class DetectedGutterLine(val lineNumber: Int, val centerY: Int, val topY: Int, val bottomY: Int, var isWrapped: Boolean = false, var wrappedVisualLines: Int = 1)
    data class GutterState(val currentTopLine: Int = 0, val currentBottomLine: Int = 0, val highestDetectedY: Int = 0, val lowestDetectedY: Int = 0, val linePitchPx: Float = 32f, val viewportHeight: Int = 1080, val wrappedLinesCount: Int = 0)

    companion object {
        private const val TAG = "GutterOcrTracker"
        const val GUTTER_WIDTH_RATIO = 0.12f
    }
}

