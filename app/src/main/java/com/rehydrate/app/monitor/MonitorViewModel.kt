package com.rehydrate.app.monitor

import android.app.Application
import android.graphics.Bitmap
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import okhttp3.WebSocket
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

class MonitorViewModel(application: Application) : AndroidViewModel(application) {
    private val appCtx = application.applicationContext
    private val api = RehydrateApiClient()

    private val _uiState = MutableStateFlow(MonitorUiState())
    val uiState = _uiState.asStateFlow()

    private var activeWs: WebSocket? = null
    private var wsBaseUrl: String = ""
    private var wsSessionId: String = ""
    private var wsRefreshDebounceJob: Job? = null
    private var wsCapturesDebounceJob: Job? = null
    private var capturesPollJob: Job? = null
    private var lastFallbackPreviewMs: Long = 0L
    private var lastTreeAutoSyncMs: Long = 0L
    private var lastTreeSessionId: String = ""
    private var isAppInForeground: Boolean = true
    private var isDesktopModeActive: Boolean = false
    private var lastBackendNotifications: List<NotificationRecord> = emptyList()
    private val refreshInFlight = java.util.concurrent.atomic.AtomicBoolean(false)
    private val treeFetchInFlight = java.util.concurrent.atomic.AtomicBoolean(false)
    private val capturesFetchInFlight = java.util.concurrent.atomic.AtomicBoolean(false)

    init {
        MonitorEventStore.initialize(appCtx)
        val hideArchOnLaunch = MonitorEventStore.hideArchDashboardOnLaunch.value
        val localPersist = MonitorEventStore.getLocalPersistenceSummary(appCtx)
        _uiState.update {
            it.copy(
                customServerHost = MonitorEventStore.customServerHost.value,
                discoveredBackendUrl = MonitorEventStore.discoveredBackendUrl.value,
                hideArchDashboardOnLaunch = hideArchOnLaunch,
                showArchitectureDashboard = !hideArchOnLaunch,
                localDevicePersistence = localPersist
            )
        }
        if (!hideArchOnLaunch) {
            refreshArchitectureDashboard(forceRefresh = false)
        }

        // Observe local on-device ADB broadcast notifications, dismissals, escalations & fallback telemetry
        viewModelScope.launch {
            MonitorEventStore.localNotifications.collect { localList ->
                val merged = mergeNotifications(lastBackendNotifications, localList)
                _uiState.update { it.copy(notifications = merged) }
            }
        }
        viewModelScope.launch {
            MonitorEventStore.dismissedAlertKeys.collect {
                val merged = mergeNotifications(lastBackendNotifications, MonitorEventStore.localNotifications.value)
                _uiState.update { it.copy(notifications = merged) }
            }
        }
        viewModelScope.launch {
            MonitorEventStore.escalatedPriorities.collect {
                val merged = mergeNotifications(lastBackendNotifications, MonitorEventStore.localNotifications.value)
                _uiState.update { it.copy(notifications = merged) }
            }
        }
        viewModelScope.launch {
            MonitorEventStore.lastBroadcastSession.collect { fallback ->
                if (fallback != null && !_uiState.value.hasLiveDashboard) {
                    applyBroadcastFallback(fallback)
                }
            }
        }
        viewModelScope.launch {
            MonitorEventStore.discoveredBackendUrl.collect { url ->
                _uiState.update { it.copy(discoveredBackendUrl = url) }
            }
        }
        viewModelScope.launch {
            MonitorEventStore.deepLink.collect { req ->
                if (req != null) {
                    handleDeepLink(req)
                    MonitorEventStore.consumeDeepLink(req.nonce)
                }
            }
        }

        // Continuous real-time sync loop (fast 2s poll + instant WebSocket event triggers)
        viewModelScope.launch {
            while (isActive) {
                refreshNow(silent = true)
                delay(if (_uiState.value.wsConnected) 3_000L else 1_800L)
            }
        }
    }

    fun selectTab(tab: MonitorTab) {
        _uiState.update { it.copy(activeTab = tab) }
        reconcileCapturesPolling()
        val cur = _uiState.value
        val curSid = cur.requestedSessionId ?: cur.selectedSessionId
        val treeStale = cur.projectsTree.bundles.isEmpty() || cur.projectsTree.sessionId != curSid
        if (tab == MonitorTab.MAP_FILES || tab == MonitorTab.LIVE || (tab == MonitorTab.CAPTURES && treeStale)) {
            refreshProjectsTree(silent = !treeStale)
        }
    }

    /**
     * Reconciles cascading selection whenever a session's Projects Tree updates:
     *   Selected Session -> Unique Project (Bundle) -> Unique Part -> Unique Files
     */
    private fun reconcileCascadeSelection(
        tree: ProjectsTreeSnapshot,
        currentBundleId: String,
        currentPartKey: String
    ): Pair<String, String> {
        val bundles = tree.bundles
        if (bundles.isEmpty()) return "" to ""
        val chosenBundle = bundles.firstOrNull { it.bundleId == currentBundleId }
            ?: bundles.firstOrNull { tree.activeBundleId.isNotBlank() && it.bundleId == tree.activeBundleId }
            ?: bundles.firstOrNull { it.isActiveInSession }
            ?: bundles.first()
        val parts = chosenBundle.parts
        val chosenPart = parts.firstOrNull { it.stableKey == currentPartKey }
            ?: parts.firstOrNull { tree.activeProjectId.isNotBlank() && it.projectId == tree.activeProjectId }
            ?: parts.firstOrNull { it.isActiveInSession }
            ?: parts.firstOrNull()
        return chosenBundle.bundleId to (chosenPart?.stableKey.orEmpty())
    }

    /** Cascades UI selection from a chosen unique Project (Bundle) to its unique Parts & Files. */
    fun selectCascadeProject(bundleId: String) {
        val cleaned = bundleId.trim()
        if (cleaned.isBlank()) return
        _uiState.update { cur ->
            val bundle = cur.projectsTree.bundles.firstOrNull { it.bundleId == cleaned }
            val nextPart = bundle?.parts?.firstOrNull { it.isActiveInSession }
                ?: bundle?.parts?.firstOrNull()
            cur.copy(
                selectedBundleId = cleaned,
                selectedPartKey = nextPart?.stableKey.orEmpty(),
                expandedFileKey = ""
            )
        }
    }

    /** Cascades UI selection from a chosen unique Part to its unique Files. */
    fun selectCascadePart(partKey: String) {
        val cleaned = partKey.trim()
        if (cleaned.isBlank()) return
        _uiState.update { cur ->
            cur.copy(
                selectedPartKey = cleaned,
                expandedFileKey = ""
            )
        }
    }

    /** Expands or collapses fine-grained attribute & progress breakdown for a unique File. */
    fun toggleCascadeFileExpanded(fileKey: String) {
        _uiState.update { cur ->
            cur.copy(expandedFileKey = if (cur.expandedFileKey == fileKey) "" else fileKey)
        }
    }

    fun selectFileStatusFilter(filter: String) {
        _uiState.update { it.copy(fileStatusFilter = filter) }
    }

    fun refreshProjectsTree(silent: Boolean = false, overrideSessionId: String? = null) {
        if (silent && !treeFetchInFlight.compareAndSet(false, true)) return
        if (!silent) treeFetchInFlight.set(true)
        viewModelScope.launch {
            try {
                val targetSid = overrideSessionId?.trim()?.takeIf { it.isNotBlank() }
                    ?: _uiState.value.requestedSessionId
                    ?: _uiState.value.selectedSessionId
                if (!silent) {
                    _uiState.update { it.copy(isLoadingProjectsTree = true, projectsTreeError = null) }
                }
                val res = api.fetchProjectsTree(targetSid)
                res.onSuccess { fetched ->
                    lastTreeAutoSyncMs = System.currentTimeMillis()
                    lastTreeSessionId = targetSid
                    _uiState.update { cur ->
                        // Guard against stale async responses after rapid session switching
                        val expectedSid = cur.requestedSessionId ?: cur.selectedSessionId
                        if (expectedSid.isNotBlank() && expectedSid != targetSid && fetched.snapshot.sessionId != expectedSid) {
                            return@update cur.copy(isLoadingProjectsTree = false)
                        }
                        val sameSess = cur.projectsTree.sessionId == fetched.snapshot.sessionId
                        val (nextBid, nextPartKey) = reconcileCascadeSelection(
                            tree = fetched.snapshot,
                            currentBundleId = if (sameSess) cur.selectedBundleId else "",
                            currentPartKey = if (sameSess) cur.selectedPartKey else ""
                        )
                        cur.copy(
                            isLoadingProjectsTree = false,
                            projectsTreeError = null,
                            projectsTree = fetched.snapshot,
                            selectedBundleId = nextBid,
                            selectedPartKey = nextPartKey,
                            expandedFileKey = if (sameSess && cur.selectedPartKey == nextPartKey) cur.expandedFileKey else ""
                        )
                    }
                }.onFailure { err ->
                    _uiState.update {
                        it.copy(
                            isLoadingProjectsTree = false,
                            projectsTreeError = err.message ?: "Unable to load projects tree"
                        )
                    }
                }
            } finally {
                treeFetchInFlight.set(false)
            }
        }
    }

    /**
     * Strictly READ-ONLY browse of `_map.md` captures for any bundle.
     * Never alters the Web UI session or active capture/OCR process.
     */
    fun browseMapCaptures(
        bundleId: String,
        mapFileName: String,
        label: String = "",
        anchorLine: Int? = null,
        anchorPage: Int? = null,
        openOcrOnLoad: Boolean = false
    ) {
        val effLine = anchorLine?.takeIf { it > 0 }
        val effPage = anchorPage?.takeIf { it > 0 }
        val nextTarget = CaptureBrowseTarget(
            source = "map",
            bundleId = bundleId.trim(),
            mapFileName = mapFileName.trim(),
            label = label.ifBlank { mapFileName.ifBlank { "_map.md" } },
            anchorLine = effLine,
            anchorPage = effPage
        )
        _uiState.update {
            it.copy(
                activeTab = MonitorTab.CAPTURES,
                captureTarget = nextTarget,
                capturesError = null,
                pendingLightboxOpenNonce = if (openOcrOnLoad) System.nanoTime() else it.pendingLightboxOpenNonce,
                pendingLightboxAnchorLine = if (openOcrOnLoad) (effLine ?: effPage) else it.pendingLightboxAnchorLine
            )
        }
        reconcileCapturesPolling()
        viewModelScope.launch { fetchCapturesOnce(showSpinner = true, bumpFocus = true) }
    }

    /**
     * Strictly READ-ONLY browse of any markdown part's captures (optionally jumping straight to
     * a specific file's `anchorLine`). Never alters the Web UI session or capture/OCR process.
     */
    fun browsePartCaptures(
        projectId: String,
        bundleId: String = "",
        label: String = "",
        anchorLine: Int? = null,
        openOcrOnLoad: Boolean = false
    ) {
        val effLine = anchorLine?.takeIf { it > 0 }
        val nextTarget = CaptureBrowseTarget(
            source = "part",
            projectId = projectId.trim(),
            bundleId = bundleId.trim(),
            label = label,
            anchorLine = effLine
        )
        _uiState.update {
            it.copy(
                activeTab = MonitorTab.CAPTURES,
                captureTarget = nextTarget,
                capturesError = null,
                pendingLightboxOpenNonce = if (openOcrOnLoad) System.nanoTime() else it.pendingLightboxOpenNonce,
                pendingLightboxAnchorLine = if (openOcrOnLoad) effLine else it.pendingLightboxAnchorLine
            )
        }
        reconcileCapturesPolling()
        viewModelScope.launch { fetchCapturesOnce(showSpinner = true, bumpFocus = true) }
    }

    fun jumpCapturesToLine(lineNumber: Int) {
        if (lineNumber <= 0) return
        val cur = _uiState.value
        val snap = cur.recentCaptures
        val curT = cur.captureTarget
        val effSource = if (curT.source == "auto") snap.source.ifBlank { if (snap.isMapCaptures) "map" else "part" } else curT.source
        val nextTarget = curT.copy(
            source = effSource,
            projectId = curT.projectId.ifBlank { snap.projectId },
            bundleId = curT.bundleId.ifBlank { snap.bundleId },
            mapFileName = curT.mapFileName.ifBlank { snap.mapFileName },
            anchorLine = lineNumber,
            anchorPage = null,
            offset = 0
        )
        _uiState.update {
            it.copy(
                activeTab = MonitorTab.CAPTURES,
                captureTarget = nextTarget,
                capturesError = null
            )
        }
        reconcileCapturesPolling()
        viewModelScope.launch { fetchCapturesOnce(showSpinner = true, bumpFocus = true) }
    }

    fun openAlertMapTarget(target: AlertMapTarget, sessionId: String? = null) {
        val targetSid = sessionId?.trim().takeIf { !it.isNullOrBlank() }
        if (targetSid != null && targetSid != _uiState.value.selectedSessionId) {
            selectSession(targetSid)
        }
        val cur = _uiState.value
        val norm: (String) -> String = { s -> s.lowercase().replace(Regex("[^a-z0-9]+"), "") }
        val tgtToks = listOf(
            norm(target.bundleId),
            norm(target.bundleId.replace(Regex("^bundle_", RegexOption.IGNORE_CASE), "")),
            norm(target.bundleName),
            norm(target.mapFileName.replace(Regex("_?map\\.md$", RegexOption.IGNORE_CASE), ""))
        ).filter { it.isNotBlank() }

        val matchedBundle = cur.projectsTree.bundles.firstOrNull { b ->
            val bToks = listOf(
                norm(b.bundleId),
                norm(b.bundleId.replace(Regex("^bundle_", RegexOption.IGNORE_CASE), "")),
                norm(b.bundleName),
                norm(b.mapFile.mapFileName.replace(Regex("_?map\\.md$", RegexOption.IGNORE_CASE), ""))
            ).filter { it.isNotBlank() }
            tgtToks.any { it in bToks }
        }
        val effBid = target.bundleId.ifBlank { matchedBundle?.bundleId.orEmpty() }
            .ifBlank { cur.selectedSession.bundleId }
            .ifBlank { cur.selectedSession.mapInfo.bundleId }
        val effMfn = target.mapFileName.ifBlank { matchedBundle?.mapFile?.mapFileName.orEmpty() }
            .ifBlank { cur.selectedSession.mapInfo.mapFileName }
            .ifBlank { target.bundleName.takeIf { it.isNotBlank() }?.let { "${it}_map.md" }.orEmpty() }
        browseMapCaptures(
            bundleId = effBid,
            mapFileName = effMfn,
            label = effMfn.ifBlank { "_map.md" },
            anchorLine = target.lineNumber,
            anchorPage = target.pageIndex,
            openOcrOnLoad = true
        )
    }

    fun openAlertPartTarget(target: AlertPartTarget, sessionId: String? = null) {
        val targetSid = sessionId?.trim().takeIf { !it.isNullOrBlank() }
        if (targetSid != null && targetSid != _uiState.value.selectedSessionId) {
            selectSession(targetSid)
        }
        val cur = _uiState.value
        val norm: (String) -> String = { s -> s.lowercase().replace(Regex("[^a-z0-9]+"), "") }
        val tgtToks = listOf(
            norm(target.bundleId),
            norm(target.bundleId.replace(Regex("^bundle_", RegexOption.IGNORE_CASE), "")),
            norm(target.bundleName),
            norm(target.partFileName.replace(Regex("_part\\d+\\.md$", RegexOption.IGNORE_CASE), ""))
        ).filter { it.isNotBlank() }

        val matchedBundle = cur.projectsTree.bundles.firstOrNull { b ->
            val bToks = listOf(
                norm(b.bundleId),
                norm(b.bundleId.replace(Regex("^bundle_", RegexOption.IGNORE_CASE), "")),
                norm(b.bundleName)
            ).filter { it.isNotBlank() }
            tgtToks.any { it in bToks }
        }
        val matchedPart = matchedBundle?.parts?.firstOrNull { pt ->
            (target.projectId.isNotBlank() && pt.projectId == target.projectId) ||
                (target.partFileName.isNotBlank() && pt.partFileName.equals(target.partFileName, ignoreCase = true)) ||
                (target.partNumber != null && pt.partNumber == target.partNumber)
        } ?: cur.projectsTree.bundles.flatMap { it.parts }.firstOrNull { pt ->
            (target.projectId.isNotBlank() && pt.projectId == target.projectId) ||
                (target.partFileName.isNotBlank() && pt.partFileName.equals(target.partFileName, ignoreCase = true))
        }
        val effPid = target.projectId.ifBlank { matchedPart?.projectId.orEmpty() }
            .ifBlank { cur.selectedSession.projectId }
        val effBid = target.bundleId.ifBlank { matchedBundle?.bundleId.orEmpty() }
            .ifBlank { matchedPart?.bundleId.orEmpty() }
            .ifBlank { cur.selectedSession.bundleId }
        val effLabel = target.partFileName.ifBlank { matchedPart?.partFileName.orEmpty() }
            .ifBlank { target.partNumber?.let { "Part $it" }.orEmpty() }
            .ifBlank { cur.selectedSession.partFileName.ifBlank { cur.selectedSession.partLabel } }
        browsePartCaptures(
            projectId = effPid,
            bundleId = effBid,
            label = effLabel,
            anchorLine = target.lineNumber,
            openOcrOnLoad = true
        )
    }

    fun consumePendingLightboxOpen() {
        _uiState.update { it.copy(pendingLightboxOpenNonce = 0L) }
    }

    suspend fun loadFrameOcrLines(frame: CapturedFramePreview): FrameOcrLinesResult? {
        val cur = _uiState.value
        val snap = cur.recentCaptures
        val targetSid = cur.requestedSessionId ?: cur.selectedSessionId
        val effBid = snap.bundleId.ifBlank { cur.captureTarget.bundleId }.ifBlank { cur.selectedSession.bundleId }
        val effMfn = snap.mapFileName.ifBlank { cur.captureTarget.mapFileName }.ifBlank { cur.selectedSession.mapInfo.mapFileName }
        val effPid = snap.projectId.ifBlank { cur.captureTarget.projectId }.ifBlank { cur.selectedSession.projectId }
        return api.fetchFrameOcrLines(
            frame = frame,
            bundleId = effBid,
            mapFileName = effMfn,
            projectId = effPid,
            sessionId = targetSid
        ).getOrNull()
    }

    /** Returns Captures view to live auto-following of the selected session (still read-only). */
    fun followLiveSessionCaptures() {
        _uiState.update {
            it.copy(
                captureTarget = CaptureBrowseTarget(source = "auto"),
                capturesError = null
            )
        }
        reconcileCapturesPolling()
        viewModelScope.launch { fetchCapturesOnce(showSpinner = true, bumpFocus = true) }
    }

    /**
     * Jumps the CoverFlow window to any newest-first index from the interactive Mini-Map.
     * Only fetches from backend if the chosen capture is outside the currently loaded 36-frame window.
     */
    fun jumpCaptureToMiniMapIndex(newestIndex: Int) {
        val snap = _uiState.value.recentCaptures
        val total = snap.totalFramesCount
        if (total <= 0) return
        val clamped = newestIndex.coerceIn(0, total - 1)
        val winStart = snap.windowOffset
        val winEnd = winStart + snap.frames.size
        if (clamped in winStart until winEnd) {
            _uiState.update {
                it.copy(
                    recentCaptures = it.recentCaptures.copy(focusIndexInWindow = clamped - winStart),
                    captureFocusNonce = System.nanoTime()
                )
            }
            return
        }
        val curT = _uiState.value.captureTarget
        val effSource = if (curT.source == "auto") snap.source.ifBlank { "part" } else curT.source
        val targetOffset = (clamped - 18).coerceIn(0, (total - 36).coerceAtLeast(0))
        val nextTarget = curT.copy(
            source = effSource,
            projectId = curT.projectId.ifBlank { snap.projectId },
            bundleId = curT.bundleId.ifBlank { snap.bundleId },
            mapFileName = curT.mapFileName.ifBlank { snap.mapFileName },
            anchorLine = null,
            offset = targetOffset
        )
        _uiState.update { it.copy(captureTarget = nextTarget) }
        reconcileCapturesPolling()
        viewModelScope.launch {
            fetchCapturesOnce(showSpinner = false, bumpFocus = true, requestedNewestIndex = clamped)
        }
    }

    fun setAppInForeground(inForeground: Boolean) {
        if (isAppInForeground == inForeground) return
        isAppInForeground = inForeground
        reconcileCapturesPolling()
    }

    /**
     * Enables simultaneous Projects Tree hydration and live Captures polling whenever the
     * 3-pane Desktop Mode 1080p workbench is active (since Explorer, Captures, Live, and
     * Alerts/OCR are all visible side-by-side at once).
     */
    fun setDesktopModeActive(active: Boolean) {
        if (isDesktopModeActive == active) return
        isDesktopModeActive = active
        reconcileCapturesPolling()
        if (active) {
            val cur = _uiState.value
            val curSid = cur.requestedSessionId ?: cur.selectedSessionId
            if (cur.projectsTree.bundles.isEmpty() || cur.projectsTree.sessionId != curSid) {
                refreshProjectsTree(silent = cur.projectsTree.bundles.isNotEmpty())
            }
            if (cur.recentCaptures.frames.isEmpty() && !cur.isLoadingCaptures) {
                viewModelScope.launch { fetchCapturesOnce(showSpinner = true, bumpFocus = false) }
            }
        }
    }

    fun toggleCapturesPollingPaused() {
        _uiState.update { it.copy(capturesPollPaused = !it.capturesPollPaused) }
        reconcileCapturesPolling()
    }

    private fun isLiveTrackingCapturesTarget(state: MonitorUiState = _uiState.value): Boolean {
        val t = state.captureTarget
        if (t.isLiveAuto) return true
        // Keep live polling enabled when viewing `_map.md` while G1 is actively capturing that map!
        val sel = state.selectedSession
        val mapCapturingNow = sel.mapInfo.liveCapturing ||
            (sel.isRunning && sel.activity.kind in setOf("MAP_CAPTURE", "MAP_OCR")) ||
            state.recentCaptures.liveCapturing
        if (mapCapturingNow && t.source == "map" && t.offset == 0 && t.anchorLine == null && t.anchorPage == null) {
            val activeBid = sel.bundleId.ifBlank { sel.mapInfo.bundleId }
            val activeMfn = sel.mapInfo.mapFileName
            if (t.bundleId.isBlank() || activeBid.isBlank() || t.bundleId.equals(activeBid, ignoreCase = true)) {
                return true
            }
            if (t.mapFileName.isNotBlank() && activeMfn.isNotBlank() && t.mapFileName.equals(activeMfn, ignoreCase = true)) {
                return true
            }
        }
        return false
    }

    /**
     * Strictly lazy on-demand polling for Image Captures:
     * - Runs ONLY when `activeTab == MonitorTab.CAPTURES`, the app is in the foreground,
     *   and the user has not paused polling.
     * - Follows BOTH `source="auto"` AND active live-capturing `_map.md` runs in real time.
     * - Cancels immediately when navigating to Live / Alerts / Map Files or backgrounding,
     *   ensuring zero extra network/disk load on the desktop capture process.
     */
    private fun reconcileCapturesPolling() {
        val cur = _uiState.value
        val capturesVisible = cur.activeTab == MonitorTab.CAPTURES || isDesktopModeActive
        val shouldPoll = capturesVisible &&
            isAppInForeground &&
            !cur.capturesPollPaused &&
            isLiveTrackingCapturesTarget(cur)

        if (!shouldPoll) {
            capturesPollJob?.cancel()
            capturesPollJob = null
            _uiState.update { it.copy(capturesPollingActive = false) }
            return
        }

        if (capturesPollJob?.isActive == true) return
        _uiState.update { it.copy(capturesPollingActive = true) }
        capturesPollJob = viewModelScope.launch {
            while (isActive) {
                fetchCapturesOnce(showSpinner = _uiState.value.recentCaptures.frames.isEmpty(), bumpFocus = false)
                val isActivelyCapturing = _uiState.value.selectedSession.isRunning ||
                    _uiState.value.selectedSession.mapInfo.liveCapturing ||
                    _uiState.value.recentCaptures.liveCapturing
                delay(if (isActivelyCapturing) CAPTURES_LIVE_POLL_INTERVAL_MS else CAPTURES_POLL_INTERVAL_MS)
            }
        }
    }

    fun refreshCapturesNow() {
        viewModelScope.launch {
            fetchCapturesOnce(showSpinner = true, bumpFocus = false)
        }
    }

    private suspend fun fetchCapturesOnce(
        showSpinner: Boolean,
        bumpFocus: Boolean = false,
        requestedNewestIndex: Int? = null
    ) {
        if (!showSpinner && !bumpFocus && !capturesFetchInFlight.compareAndSet(false, true)) return
        if (showSpinner || bumpFocus) capturesFetchInFlight.set(true)
        try {
            if (showSpinner) {
                _uiState.update { it.copy(isLoadingCaptures = true) }
            }
            val curState = _uiState.value
            val targetSid = curState.requestedSessionId ?: curState.selectedSessionId
            val fallbackBid = curState.selectedSession.bundleId
                .ifBlank { curState.selectedSession.mapInfo.bundleId }
                .ifBlank { curState.projectsTree.bundles.firstOrNull { it.isActiveInSession }?.bundleId.orEmpty() }
            val fallbackMfn = curState.selectedSession.mapInfo.mapFileName
            val result = api.fetchRecentCaptures(
                targetSessionId = targetSid,
                target = curState.captureTarget,
                limit = 36,
                fallbackBundleId = fallbackBid,
                fallbackMapFileName = fallbackMfn
            )
            result.onSuccess { fetched ->
                val timeLabel = SimpleDateFormat("HH:mm:ss", Locale.US).format(Date())
                val rawSnap = fetched.snapshot
                val adjustedSnap = if (requestedNewestIndex != null && rawSnap.frames.isNotEmpty()) {
                    val idxInWin = (requestedNewestIndex - rawSnap.windowOffset).coerceIn(0, rawSnap.frames.lastIndex)
                    rawSnap.copy(focusIndexInWindow = idxInWin)
                } else {
                    rawSnap
                }
                _uiState.update { cur ->
                    cur.copy(
                        isLoadingCaptures = false,
                        capturesError = null,
                        capturesLastSyncLabel = timeLabel,
                        capturesBaseUrl = fetched.baseUrl,
                        recentCaptures = adjustedSnap,
                        captureFocusNonce = if (bumpFocus) System.nanoTime() else cur.captureFocusNonce
                    )
                }
            }.onFailure { err ->
                _uiState.update { cur ->
                    cur.copy(
                        isLoadingCaptures = false,
                        capturesError = err.message ?: "Unable to fetch recent captures"
                    )
                }
            }
        } finally {
            capturesFetchInFlight.set(false)
        }
    }

    fun getCachedFrameBitmap(cacheKey: String, fullRes: Boolean = false): Bitmap? =
        api.getCachedFrameBitmap(cacheKey, fullRes)

    suspend fun loadFrameBitmap(url: String, cacheKey: String, fullRes: Boolean = false): Bitmap? {
        val base = _uiState.value.capturesBaseUrl.ifBlank { _uiState.value.activeEndpoint }
        return api.fetchFrameBitmap(base, url, cacheKey, fullRes)
    }

    fun selectAlertFilter(filter: String) {
        _uiState.update { it.copy(alertFilter = filter) }
    }

    fun selectAlertPriorityFilter(filter: AlertPriorityFilter) {
        _uiState.update { it.copy(alertPriorityFilter = filter) }
    }

    fun selectAlertSortOrder(order: AlertSortOrder) {
        _uiState.update { it.copy(alertSortOrder = order) }
    }

    fun cycleAlertSortOrder() {
        _uiState.update { it.copy(alertSortOrder = it.alertSortOrder.next()) }
    }

    fun setAlertScopeAllSessions(allSessions: Boolean) {
        _uiState.update { it.copy(alertScopeAllSessions = allSessions) }
    }

    fun dismissAlertBySwipe(record: NotificationRecord) {
        MonitorEventStore.dismissAlert(appCtx, record)
        val merged = mergeNotifications(lastBackendNotifications, MonitorEventStore.localNotifications.value)
        _uiState.update {
            it.copy(
                notifications = merged,
                lastClearedAlert = record,
                lastAlertActionBanner = "Cleared: ${record.title.ifBlank { record.eventKind }}"
            )
        }
    }

    fun undoLastClearedAlert() {
        val target = _uiState.value.lastClearedAlert ?: return
        MonitorEventStore.restoreDismissedAlert(appCtx, target)
        val merged = mergeNotifications(lastBackendNotifications, MonitorEventStore.localNotifications.value)
        _uiState.update {
            it.copy(
                notifications = merged,
                lastClearedAlert = null,
                lastAlertActionBanner = ""
            )
        }
    }

    fun dismissAlertBanner() {
        _uiState.update { it.copy(lastClearedAlert = null, lastAlertActionBanner = "") }
    }

    fun escalateAlertBySwipe(record: NotificationRecord) {
        val nextPriority = record.priority.escalated()
        MonitorEventStore.setAlertPriority(appCtx, record, nextPriority)
        val merged = mergeNotifications(lastBackendNotifications, MonitorEventStore.localNotifications.value)
        _uiState.update {
            it.copy(
                notifications = merged,
                lastClearedAlert = null,
                lastAlertActionBanner = "⬆ Escalated to ${nextPriority.label} priority"
            )
        }
    }

    fun clearSessionAlerts(records: List<NotificationRecord>) {
        if (records.isEmpty()) return
        MonitorEventStore.dismissAlerts(appCtx, records)
        val merged = mergeNotifications(lastBackendNotifications, MonitorEventStore.localNotifications.value)
        _uiState.update {
            it.copy(
                notifications = merged,
                lastClearedAlert = null,
                lastAlertActionBanner = "Cleared ${records.size} alert${if (records.size == 1) "" else "s"}"
            )
        }
    }

    fun selectSession(sessionId: String) {
        val cleaned = sessionId.trim()
        if (cleaned.isBlank()) return
        // Immediately cascade session switch across Projects -> Parts -> Files, Captures, and Alerts!
        _uiState.update {
            it.copy(
                requestedSessionId = cleaned,
                selectedSessionId = cleaned,
                isSwitchingSession = true,
                alertScopeAllSessions = false,
                lastClearedAlert = null,
                lastAlertActionBanner = "",
                selectedBundleId = "",
                selectedPartKey = "",
                expandedFileKey = "",
                fileStatusFilter = "all",
                isLoadingProjectsTree = true,
                projectsTreeError = null,
                projectsTree = ProjectsTreeSnapshot(sessionId = cleaned),
                captureTarget = CaptureBrowseTarget(source = "auto"),
                recentCaptures = RecentCapturesSnapshot(sessionId = cleaned)
            )
        }
        reconcileCapturesPolling()
        viewModelScope.launch {
            refreshNow(silent = false)
            refreshProjectsTree(silent = false, overrideSessionId = cleaned)
            if (_uiState.value.activeTab == MonitorTab.CAPTURES) {
                fetchCapturesOnce(showSpinner = true, bumpFocus = true)
            }
            _uiState.update { it.copy(isSwitchingSession = false) }
        }
    }

    fun handleDeepLink(req: DeepLinkRequest) {
        _uiState.update {
            it.copy(
                activeTab = req.tab,
                requestedSessionId = req.sessionId ?: it.requestedSessionId
            )
        }
        reconcileCapturesPolling()
        viewModelScope.launch { refreshNow(silent = false) }
    }

    fun refreshNow(silent: Boolean = false) {
        if (silent && !refreshInFlight.compareAndSet(false, true)) return
        if (!silent) refreshInFlight.set(true)
        viewModelScope.launch {
            try {
                if (!silent) {
                    _uiState.update { it.copy(isRefreshing = true) }
                }
                val targetSid = _uiState.value.requestedSessionId
                val result = api.fetchMobileDashboard(targetSid)
                result.onSuccess { res ->
                    val snap = res.snapshot
                    if (snap.backendUrl.isNotBlank()) {
                        MonitorEventStore.updateDiscoveredBackendUrl(appCtx, snap.backendUrl)
                    }
                    lastBackendNotifications = snap.notifications
                    val mergedNotifs = mergeNotifications(snap.notifications, MonitorEventStore.localNotifications.value)
                    val timeLabel = SimpleDateFormat("HH:mm:ss", Locale.US).format(Date())

                    val mergedSelectedSession = if (snap.selectedSession.latestCapture != null) {
                        snap.selectedSession
                    } else {
                        val prevCap = _uiState.value.selectedSession.latestCapture
                        val sameSess = _uiState.value.selectedSession.sessionId == snap.selectedSession.sessionId &&
                            _uiState.value.selectedSession.projectId == snap.selectedSession.projectId &&
                            _uiState.value.selectedSession.bundleId == snap.selectedSession.bundleId
                        if (sameSess && prevCap != null) snap.selectedSession.copy(latestCapture = prevCap) else snap.selectedSession
                    }

                    _uiState.update { cur ->
                        cur.copy(
                            hasLiveDashboard = true,
                            isRefreshing = false,
                            connectionMode = if (cur.wsConnected) ConnectionMode.LIVE_WS else ConnectionMode.LIVE_HTTP,
                            activeEndpoint = res.baseUrl,
                            capturesBaseUrl = cur.capturesBaseUrl.ifBlank { res.baseUrl },
                            lastSyncLabel = timeLabel,
                            lastError = null,
                            activeSessionCount = snap.activeSessionCount,
                            runningSessionCount = snap.runningSessionCount,
                            stalledSessionCount = snap.stalledSessionCount,
                            haltedSessionCount = snap.haltedSessionCount,
                            selectedSessionId = snap.selectedSessionId,
                            requestedSessionId = snap.selectedSessionId,
                            sessions = snap.sessions,
                            selectedSession = mergedSelectedSession,
                            notifications = mergedNotifs
                        )
                    }
                    // Only open `/ws?lite=1` when the backend supports lite envelopes (avoids 12MB+ Web UI broadcasts causing OOM!)
                    if (snap.wsLiteSupported) {
                        ensureWebSocketConnected(res.baseUrl, snap.selectedSessionId)
                    } else {
                        closeWebSocket()
                    }
                    reconcileCapturesPolling()

                    // Keep the selected session's cascading Projects -> Parts -> Files hierarchy continuously synced!
                    val nowSyncMs = System.currentTimeMillis()
                    val sessChangedForTree = lastTreeSessionId != snap.selectedSessionId ||
                        _uiState.value.projectsTree.sessionId != snap.selectedSessionId
                    val treeRefreshIntervalMs = if (_uiState.value.activeTab == MonitorTab.MAP_FILES || isDesktopModeActive) 3_500L else 5_500L
                    if (sessChangedForTree || (nowSyncMs - lastTreeAutoSyncMs >= treeRefreshIntervalMs)) {
                        refreshProjectsTree(
                            silent = !sessChangedForTree || _uiState.value.projectsTree.bundles.isNotEmpty(),
                            overrideSessionId = snap.selectedSessionId
                        )
                    }

                    // Compatibility fallback when backend has not yet restarted to emit `latest_capture`:
                    // fetch just the newest 1 frame so Live tab still displays `_map.md`/part captures immediately!
                    val selNow = snap.selectedSession
                    val hasCapturesToPreview = selNow.mapInfo.mapFramesCaptured > 0 ||
                        selNow.capturedFramesCount > 0 ||
                        selNow.activity.kind in setOf("MAP_CAPTURE", "MAP_OCR", "PART_CAPTURE")
                    val nowMs = System.currentTimeMillis()
                    if (selNow.latestCapture == null &&
                        hasCapturesToPreview &&
                        !isDesktopModeActive &&
                        _uiState.value.activeTab == MonitorTab.LIVE &&
                        isAppInForeground &&
                        (nowMs - lastFallbackPreviewMs >= 3_000L)
                    ) {
                        lastFallbackPreviewMs = nowMs
                        viewModelScope.launch {
                            val fb = api.fetchRecentCaptures(
                                targetSessionId = snap.selectedSessionId,
                                target = CaptureBrowseTarget(source = "auto"),
                                limit = 1,
                                fallbackBundleId = selNow.bundleId.ifBlank { selNow.mapInfo.bundleId },
                                fallbackMapFileName = selNow.mapInfo.mapFileName
                            )
                            fb.onSuccess { fetched ->
                                val newest = fetched.snapshot.frames.firstOrNull() ?: return@onSuccess
                                val preview = LatestCapturePreview(
                                    frameId = newest.frameId,
                                    pageIndex = newest.pageIndex,
                                    topLine = newest.topLine,
                                    bottomLine = newest.bottomLine,
                                    createdAt = newest.createdAt,
                                    isMapFrame = newest.isMapFrame || fetched.snapshot.isMapCaptures,
                                    liveCapturing = fetched.snapshot.liveCapturing ||
                                        (selNow.isRunning && selNow.activity.kind in setOf("MAP_CAPTURE", "MAP_OCR", "PART_CAPTURE")),
                                    mapFileName = fetched.snapshot.mapFileName.ifBlank { fetched.snapshot.partFileName },
                                    totalFramesCount = fetched.snapshot.totalFramesCount,
                                    thumbnailUrl = newest.thumbnailUrl,
                                    imageUrl = newest.imageUrl
                                )
                                _uiState.update { cur ->
                                    if (cur.selectedSession.sessionId == snap.selectedSessionId && cur.selectedSession.latestCapture?.frameId != preview.frameId) {
                                        cur.copy(
                                            capturesBaseUrl = cur.capturesBaseUrl.ifBlank { fetched.baseUrl },
                                            selectedSession = cur.selectedSession.copy(latestCapture = preview)
                                        )
                                    } else cur
                                }
                            }
                        }
                    }
                }.onFailure { err ->
                    val fallback = MonitorEventStore.lastBroadcastSession.value
                    val mode = if (fallback != null || MonitorEventStore.localNotifications.value.isNotEmpty()) {
                        ConnectionMode.LOCAL_CACHE
                    } else {
                        ConnectionMode.OFFLINE
                    }
                    _uiState.update { cur ->
                        cur.copy(
                            isRefreshing = false,
                            wsConnected = false,
                            connectionMode = mode,
                            lastError = err.message ?: "Unable to reach Rehydrate backend"
                        )
                    }
                    if (fallback != null && !_uiState.value.hasLiveDashboard) {
                        applyBroadcastFallback(fallback)
                    }
                }
            } finally {
                refreshInFlight.set(false)
            }
        }
    }

    fun saveCustomServerHost(host: String) {
        MonitorEventStore.setCustomServerHost(appCtx, host)
        _uiState.update { it.copy(customServerHost = host.trim(), hostTestResult = null) }
        closeWebSocket()
        refreshNow(silent = false)
    }

    fun testCustomServerHost(host: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(hostTestResult = "Testing...") }
            val ok = api.testHost(host)
            _uiState.update {
                it.copy(hostTestResult = if (ok) "Connected ✔" else "Unreachable — check IP / ADB reverse")
            }
        }
    }

    fun clearLocalAlerts() {
        MonitorEventStore.clearLocalNotifications(appCtx)
        val merged = mergeNotifications(lastBackendNotifications, emptyList())
        _uiState.update { it.copy(notifications = merged) }
    }

    fun openArchitectureDashboard() {
        val localPersist = MonitorEventStore.getLocalPersistenceSummary(appCtx)
        _uiState.update {
            it.copy(
                showArchitectureDashboard = true,
                localDevicePersistence = localPersist
            )
        }
        refreshArchitectureDashboard(forceRefresh = false)
    }

    fun dismissArchitectureDashboard() {
        _uiState.update { it.copy(showArchitectureDashboard = false) }
    }

    fun setHideArchDashboardOnLaunch(hide: Boolean) {
        MonitorEventStore.setHideArchDashboardOnLaunch(appCtx, hide)
        val localPersist = MonitorEventStore.getLocalPersistenceSummary(appCtx)
        _uiState.update {
            it.copy(
                hideArchDashboardOnLaunch = hide,
                localDevicePersistence = localPersist
            )
        }
    }

    fun refreshArchitectureDashboard(forceRefresh: Boolean = true) {
        viewModelScope.launch {
            val localPersist = MonitorEventStore.getLocalPersistenceSummary(appCtx)
            _uiState.update {
                it.copy(
                    isLoadingArchDashboard = true,
                    archDashboardError = null,
                    localDevicePersistence = localPersist
                )
            }
            val res = api.fetchArchitectureDashboard(forceRefresh = forceRefresh)
            res.onSuccess { snap ->
                _uiState.update {
                    it.copy(
                        isLoadingArchDashboard = false,
                        archDashboardError = null,
                        architectureDashboard = snap,
                        localDevicePersistence = MonitorEventStore.getLocalPersistenceSummary(appCtx)
                    )
                }
            }.onFailure { err ->
                // Graceful live synthesis from already-loaded mobile dashboard + on-device MonitorEventStore
                val cur = _uiState.value
                val synth = synthesizeArchitectureFallback(cur, localPersist, err.message.orEmpty())
                _uiState.update {
                    it.copy(
                        isLoadingArchDashboard = false,
                        archDashboardError = null,
                        architectureDashboard = synth,
                        localDevicePersistence = localPersist
                    )
                }
            }
        }
    }

    private fun synthesizeArchitectureFallback(
        cur: MonitorUiState,
        localPersist: LocalDevicePersistenceSummary,
        reason: String
    ): ArchitectureDashboardSnapshot {
        val sel = cur.selectedSession
        val backends = cur.sessions.map { it.dbBackend.lowercase() }.filter { it.isNotBlank() }.toSet()
        val isPg = "postgres" in backends
        val driver = if (isPg) "postgres" else "sqlite"
        val p8Caps = listOf(
            "Primary Markdown Source Host: Teams / OneDrive on External Desktop Display",
            "ADB / HID Pagination & Screencap Target for G1 Map Scan & G3 Capture",
            "Display #0 Floating HUD Overlay (FloatingOverlayService) with red stall flash",
            "KioskPresentationActivity, DesktopPaginationService & Broadcast RPC"
        )
        val p10Caps = listOf(
            "Adaptive Phone View + 1080p Desktop Mode 3-Pane Studio",
            "Strictly Read-Only CoverFlow, Interactive Mini-Map & Go L# jump",
            "Side-by-Side OCR Line Inspector & 1-Tap Stall Alert Jump Links",
            "Priority Swipe Triage, Remote File Skip/Unskip & phone/deploy10.ps1"
        )
        return ArchitectureDashboardSnapshot(
            generatedAtIso = MonitorEventStore.nowIso(),
            fallbackSynthesized = true,
            elephantSeverity = if (isPg) "ok" else "warning",
            elephantTitle = if (isPg) {
                "PostgreSQL Active (Restart server/main.py for deep table & Pixel 8/10 ADB prefs probe)"
            } else {
                "Active Session Driver: ${driver.uppercase()} (Restart server/main.py for live PostgreSQL & ADB SharedPreferences probe)"
            },
            elephantDetail = "Live session telemetry and on-device Pixel 10 SharedPreferences (${localPersist.totalPrefsBytes} B) are displayed below. Restart FastAPI backend to activate /api/architecture/dashboard ($reason).",
            backendUrl = cur.activeEndpoint.ifBlank { cur.discoveredBackendUrl },
            wsClientsTotal = cur.sessions.sumOf { it.wsConnections },
            wsClientsWebFull = cur.sessions.sumOf { it.wsConnections },
            wsClientsMobileLite = if (cur.wsConnected) 1 else 0,
            sessionsTotal = maxOf(cur.activeSessionCount, cur.sessions.size),
            sessionsRunning = cur.runningSessionCount,
            sessionsStalled = cur.stalledSessionCount,
            activeProjectName = sel.projectName,
            activeStage = sel.activity.headline.ifBlank { sel.status },
            activeLineLabel = sel.lineLabel,
            activeDriver = driver,
            configuredBackend = "auto",
            pgReachable = isPg,
            pgError = if (isPg) "" else "Restart FastAPI server to run live PostgreSQL probe",
            coreProjectsCount = cur.sessions.sumOf { it.projectsCount },
            coreFramesCount = sel.capturedFramesCount,
            coreDocumentLinesCount = sel.verifiedLinesCount,
            coreSessionsCount = maxOf(cur.activeSessionCount, cur.sessions.size),
            controlRegistryCount = maxOf(cur.activeSessionCount, cur.sessions.size),
            pixel8 = ArchDeviceNodeInfo(
                deviceKey = "pixel_8",
                displayName = "Pixel 8 Pro",
                codename = "husky",
                role = "Primary Capture Target & Display 0 HUD",
                roleBadge = "PRIMARY SOURCE + HUD",
                connected = true,
                serial = "Primary Device",
                androidVersion = "17",
                activeDisplayLabels = listOf("Phone Display 0", "External Desktop"),
                runningServices = listOf("FloatingOverlayService"),
                overlayHudRunning = true,
                totalPrefsBytes = 0L,
                monitorPrefsBytes = 0L,
                legacyPrefsBytes = 0L,
                discoveredBackendUrl = cur.activeEndpoint,
                cachedNotificationsCount = 0,
                dismissedAlertsCount = 0,
                escalatedAlertsCount = 0,
                cachedSnapshotSummary = listOf(sel.projectName, sel.partLabel, sel.status).filter { it.isNotBlank() }.joinToString(" · "),
                keysPresent = listOf("backend_url", "last_broadcast_snapshot_json", "server_host"),
                capabilities = p8Caps
            ),
            pixel10 = ArchDeviceNodeInfo(
                deviceKey = "pixel_10",
                displayName = "Pixel 10 Pro XL",
                codename = "mustang",
                role = "Secondary Companion Monitor & 1080p Studio",
                roleBadge = "MONITOR + 1080p STUDIO",
                connected = true,
                serial = "This Device",
                androidVersion = localPersist.androidVersion.ifBlank { "17" },
                activeDisplayLabels = listOf("Phone Display 0", "1920x1080 External"),
                runningServices = emptyList(),
                overlayHudRunning = false,
                totalPrefsBytes = localPersist.totalPrefsBytes,
                monitorPrefsBytes = localPersist.monitorPrefsBytes,
                legacyPrefsBytes = localPersist.legacyPrefsBytes,
                discoveredBackendUrl = localPersist.discoveredBackendUrl,
                cachedNotificationsCount = localPersist.cachedNotificationsCount,
                dismissedAlertsCount = localPersist.dismissedAlertsCount,
                escalatedAlertsCount = localPersist.escalatedAlertsCount,
                cachedSnapshotSummary = localPersist.cachedSnapshotSummary,
                keysPresent = localPersist.keysPresent,
                capabilities = p10Caps
            ),
            interfaces = listOf(
                ArchInterfaceRow(
                    id = "web_ui",
                    name = "Web UI Studio",
                    platform = "React 19 + Vite",
                    role = "Primary Control Plane & IDE",
                    authority = "Full Read / Write",
                    transport = "HTTP + Full /ws",
                    persistedData = "Browser localStorage (layout, session ID, OCR state, touch lock, startup pref)",
                    capabilities = listOf("5-Pane Workbench (Explorer, DAG, Capture, OCR, Sandbox) + Platform Master", "Full G1–G5 orchestration, Stall Jump Links & Unload Protection")
                ),
                ArchInterfaceRow(
                    id = "backend_persistence",
                    name = "FastAPI Backend & Dual-Driver DB",
                    platform = "FastAPI :8000 · ${driver.uppercase()}",
                    role = "Orchestrator & Source of Truth",
                    authority = "Authoritative Persistence",
                    transport = "REST + /ws + /ws?lite=1 + ADB/HID",
                    persistedData = "PostgreSQL (rehydrate_control + rehydrate_sess_*) with SQLite WAL auto-fallback + disk frames",
                    capabilities = listOf("Per-session isolated DBs & per-project prj_* tables with PNG/WebP BLOBs", "Data-driven stall monitor pushing broadcasts to Pixel 8 & Pixel 10")
                ),
                ArchInterfaceRow(
                    id = "pixel_8",
                    name = "Pixel 8 Pro",
                    platform = "Android 17 · husky",
                    role = "Primary Capture Host + Display 0 HUD",
                    authority = "Capture Source + Passive HUD",
                    transport = "ADB Wireless/USB + Broadcast RPC",
                    persistedData = "SharedPreferences (rehydrate_monitor_prefs.xml + rehydrate_prefs.xml) + Teams Markdown target",
                    capabilities = p8Caps
                ),
                ArchInterfaceRow(
                    id = "pixel_10",
                    name = "Pixel 10 Pro XL",
                    platform = "Android ${localPersist.androidVersion.ifBlank { "17" }} · mustang",
                    role = "Companion Monitor & 1080p Studio",
                    authority = "Read-Only + Alert Triage & Skip",
                    transport = "ADB Reverse (:8000) / LAN + /ws?lite=1",
                    persistedData = "SharedPreferences (${localPersist.totalPrefsBytes} B: ${localPersist.cachedNotificationsCount} alerts, ${localPersist.dismissedAlertsCount} dismissed, ${localPersist.escalatedAlertsCount} escalated) + 28MB Bitmap LRU",
                    capabilities = p10Caps
                )
            )
        )
    }

    fun dismissSkipActionBanner() {
        _uiState.update { it.copy(skipActionBanner = "", skipActionIsError = false) }
    }

    /**
     * Triggers a data-driven file skip/unskip from the Pixel 10 Rehydrate.
     * Persists the flag on the backend, broadcasts immediate SKIPPED highlight to the Web UI
     * left sidebar, and causes the live G3 capture loop to jump directly to the next non-skipped
     * file's `_map.md` start line (or advance to the next part if all remaining files are skipped).
     */
    fun toggleSkipFile(
        filePath: String,
        fileName: String,
        fileNumber: Int,
        skipped: Boolean,
        projectId: String = "",
        bundleId: String = "",
        partNumber: Int = 0
    ) {
        val effPath = filePath.trim()
        val effName = fileName.trim().ifBlank { effPath.substringAfterLast('/') }
        if (effPath.isBlank() && fileNumber <= 0) return

        val curState = _uiState.value
        val sel = curState.selectedSession
        val targetSid = curState.requestedSessionId ?: curState.selectedSessionId
        val effPid = projectId.trim().ifBlank { sel.projectId }
        val effBid = bundleId.trim().ifBlank { sel.bundleId.ifBlank { sel.mapInfo.bundleId } }
        val effPartNo = if (partNumber > 0) partNumber else sel.partNumber
        val key = "${effPid}|${effPartNo}|${effPath.lowercase()}|$fileNumber"

        _uiState.update {
            it.copy(
                skippingFileKey = key,
                skipActionBanner = if (skipped) "Flagging $effName to skip..." else "Restoring $effName...",
                skipActionIsError = false
            )
        }

        viewModelScope.launch {
            val res = api.toggleSkipFile(
                sessionId = targetSid,
                projectId = effPid,
                bundleId = effBid,
                partNumber = effPartNo,
                filePath = effPath,
                fileNumber = fileNumber,
                skipped = skipped,
                reason = if (skipped) "Skipped from Rehydrate (mobile)" else ""
            )
            res.onSuccess { info ->
                _uiState.update {
                    it.copy(
                        skippingFileKey = null,
                        skipActionBanner = info.message.ifBlank {
                            if (skipped) "Skipped $effName" else "Restored $effName"
                        },
                        skipActionIsError = false
                    )
                }
                refreshNow(silent = true)
                refreshProjectsTree(silent = true)
                if (_uiState.value.activeTab == MonitorTab.CAPTURES) {
                    fetchCapturesOnce(showSpinner = false, bumpFocus = false)
                }
            }.onFailure { err ->
                _uiState.update {
                    it.copy(
                        skippingFileKey = null,
                        skipActionBanner = "Skip failed: ${err.message ?: "Server unreachable"}",
                        skipActionIsError = true
                    )
                }
            }
        }
    }

    fun retryContinueDag(
        sessionId: String? = null,
        projectId: String? = null,
        isPinAlert: Boolean = false,
        verifyScreenFirst: Boolean = true
    ) {
        val cur = _uiState.value
        if (cur.retryingContinueDag) return
        val targetSid = sessionId?.takeIf { it.isNotBlank() }
            ?: cur.selectedSession.sessionId.ifBlank { cur.selectedSessionId }
        val targetPid = projectId?.takeIf { it.isNotBlank() }
            ?: cur.selectedSession.projectId
        val startBanner = if (isPinAlert) {
            if (verifyScreenFirst) "Verifying Pixel 8 unlock & continuing DAG..."
            else "Clearing PIN guard & forcing DAG continue..."
        } else {
            "Retrying & continuing DAG flow..."
        }

        _uiState.update {
            it.copy(
                retryingContinueDag = true,
                skipActionBanner = startBanner,
                skipActionIsError = false,
                lastAlertActionBanner = startBanner
            )
        }

        viewModelScope.launch {
            val res = api.retryContinueDag(
                sessionId = targetSid,
                projectId = targetPid,
                resetPinLockout = true,
                verifyScreenFirst = verifyScreenFirst,
                resumeMode = if (isPinAlert) "continue_dag_pin_resolved" else "continue_dag",
                triggerSource = if (verifyScreenFirst) "mobile_stall_notice_retry_continue" else "mobile_stall_notice_force_continue"
            )
            res.onSuccess { info ->
                val stillLocked = info.pinStillRequired || info.status.equals("still_locked", ignoreCase = true)
                val ok = info.recovered || info.status.equals("resumed", ignoreCase = true)
                val bannerText = info.message.ifBlank {
                    if (stillLocked) "Teams PIN screen still visible on Pixel 8 — unlock Teams first."
                    else if (ok) "DAG flow resumed from frontier ✔"
                    else "Retry completed (${info.status})"
                }
                _uiState.update {
                    it.copy(
                        retryingContinueDag = false,
                        retryContinueStillLocked = stillLocked,
                        skipActionBanner = bannerText,
                        skipActionIsError = !ok,
                        lastAlertActionBanner = bannerText
                    )
                }
                if (ok) {
                    refreshNow(silent = true)
                    refreshProjectsTree(silent = true)
                }
            }.onFailure { err ->
                val errMsg = "Continue DAG failed: ${err.message ?: "Server unreachable"}"
                _uiState.update {
                    it.copy(
                        retryingContinueDag = false,
                        skipActionBanner = errMsg,
                        skipActionIsError = true,
                        lastAlertActionBanner = errMsg
                    )
                }
            }
        }
    }

    private fun applyBroadcastFallback(detail: SessionDetail) {
        val card = SessionSummary(
            sessionId = detail.sessionId,
            name = detail.sessionName,
            isDefault = detail.isDefault,
            status = detail.status,
            isRunning = detail.isRunning,
            isStalled = detail.isStalled,
            isHalted = detail.isHalted || detail.status.equals("HALTED", ignoreCase = true),
            severity = detail.severity,
            haltedNodeLabel = detail.haltedNodeLabel,
            haltError = detail.haltError,
            projectName = detail.projectName,
            partLabel = detail.partLabel,
            activityKind = detail.activity.kind,
            activityLabel = detail.activity.label,
            activityHeadline = detail.activity.headline,
            percent = detail.activity.percent,
            activeFileName = detail.fileAtLine.fileName,
            activeFileType = detail.fileAtLine.typeLabel,
            dagNodeLabel = detail.activity.dagNodeLabel,
            stallReason = detail.stallReason,
            delaySeconds = detail.delaySeconds
        )
        _uiState.update { cur ->
            cur.copy(
                connectionMode = ConnectionMode.LOCAL_CACHE,
                activeSessionCount = maxOf(1, cur.activeSessionCount),
                runningSessionCount = if (detail.isRunning) 1 else 0,
                stalledSessionCount = if (detail.isStalled) 1 else 0,
                haltedSessionCount = if (detail.isHalted || detail.status.equals("HALTED", ignoreCase = true)) 1 else 0,
                selectedSessionId = detail.sessionId,
                sessions = listOf(card),
                selectedSession = detail
            )
        }
    }

    private fun ensureWebSocketConnected(baseUrl: String, sessionId: String) {
        val effSid = sessionId.ifBlank { "default" }
        if (activeWs != null && wsBaseUrl == baseUrl && wsSessionId == effSid) {
            return
        }
        closeWebSocket()
        wsBaseUrl = baseUrl
        wsSessionId = effSid
        activeWs = api.connectWebSocket(
            baseUrl = baseUrl,
            sessionId = effSid,
            onConnected = {
                _uiState.update { it.copy(wsConnected = true, connectionMode = ConnectionMode.LIVE_WS) }
            },
            onEvent = { evType ->
                if (evType in LIVE_REFRESH_EVENTS) {
                    scheduleDebouncedRefresh()
                }
                if (evType in CAPTURE_STREAM_EVENTS) {
                    scheduleDebouncedCapturesRefresh()
                }
            },
            onDisconnected = {
                activeWs = null
                _uiState.update { cur ->
                    cur.copy(
                        wsConnected = false,
                        connectionMode = if (cur.hasLiveDashboard) ConnectionMode.LIVE_HTTP else cur.connectionMode
                    )
                }
            }
        )
    }

    private fun scheduleDebouncedRefresh() {
        if (wsRefreshDebounceJob?.isActive == true) return
        wsRefreshDebounceJob = viewModelScope.launch {
            delay(350L)
            refreshNow(silent = true)
        }
    }

    private fun scheduleDebouncedCapturesRefresh() {
        val cur = _uiState.value
        val capturesVisible = cur.activeTab == MonitorTab.CAPTURES || isDesktopModeActive
        if (!capturesVisible || !isAppInForeground || cur.capturesPollPaused) return
        if (!isLiveTrackingCapturesTarget(cur)) return
        if (wsCapturesDebounceJob?.isActive == true) return
        wsCapturesDebounceJob = viewModelScope.launch {
            delay(280L)
            val now = _uiState.value
            if ((now.activeTab == MonitorTab.CAPTURES || isDesktopModeActive) && isAppInForeground && !now.capturesPollPaused) {
                fetchCapturesOnce(showSpinner = false, bumpFocus = false)
            }
        }
    }

    private fun closeWebSocket() {
        runCatching { activeWs?.close(1000, "switch") }
        activeWs = null
        wsBaseUrl = ""
        wsSessionId = ""
    }

    private fun mergeNotifications(
        backend: List<NotificationRecord>,
        local: List<NotificationRecord>
    ): List<NotificationRecord> {
        val dismissed = MonitorEventStore.dismissedAlertKeys.value
        val overrides = MonitorEventStore.escalatedPriorities.value

        fun hydrate(r: NotificationRecord): NotificationRecord {
            val (pri, esc) = MonitorEventStore.resolvePriority(r, overrides)
            return r.copy(priority = pri, isEscalated = esc)
        }

        val combined = ArrayList<NotificationRecord>(backend.size + local.size)
        for (b in backend) {
            if (!MonitorEventStore.isDismissed(b, dismissed)) {
                combined.add(hydrate(b))
            }
        }
        for (loc in local) {
            if (MonitorEventStore.isDismissed(loc, dismissed)) continue
            val dup = combined.any { b ->
                b.eventKind == loc.eventKind &&
                    b.title == loc.title &&
                    kotlin.math.abs(b.timestampMs - loc.timestampMs) < 15_000L
            }
            if (!dup) combined.add(hydrate(loc))
        }
        return combined.sortedByDescending { it.timestampMs }.take(80)
    }

    override fun onCleared() {
        super.onCleared()
        capturesPollJob?.cancel()
        closeWebSocket()
    }

    data class MonitorUiState(
        val activeTab: MonitorTab = MonitorTab.LIVE,
        val alertFilter: String = "all", // all, stall, resolved, milestone
        val alertPriorityFilter: AlertPriorityFilter = AlertPriorityFilter.ALL,
        val alertSortOrder: AlertSortOrder = AlertSortOrder.PRIORITY_DESC,
        val alertScopeAllSessions: Boolean = false,
        val lastClearedAlert: NotificationRecord? = null,
        val lastAlertActionBanner: String = "",
        val hasLiveDashboard: Boolean = false,
        val isRefreshing: Boolean = false,
        val isSwitchingSession: Boolean = false,
        val wsConnected: Boolean = false,
        val connectionMode: ConnectionMode = ConnectionMode.OFFLINE,
        val activeEndpoint: String = "",
        val discoveredBackendUrl: String = "",
        val customServerHost: String = "",
        val hostTestResult: String? = null,
        val lastSyncLabel: String = "",
        val lastError: String? = null,
        val activeSessionCount: Int = 0,
        val runningSessionCount: Int = 0,
        val stalledSessionCount: Int = 0,
        val haltedSessionCount: Int = 0,
        val requestedSessionId: String? = null,
        val selectedSessionId: String = "default",
        val sessions: List<SessionSummary> = emptyList(),
        val selectedSession: SessionDetail = SessionDetail(),
        val notifications: List<NotificationRecord> = emptyList(),
        // Strictly on-demand Image Captures & Read-Only Projects Tree state
        val capturesPollingActive: Boolean = false,
        val capturesPollPaused: Boolean = false,
        val isLoadingCaptures: Boolean = false,
        val capturesError: String? = null,
        val capturesLastSyncLabel: String = "",
        val capturesBaseUrl: String = "",
        val captureTarget: CaptureBrowseTarget = CaptureBrowseTarget(),
        val captureFocusNonce: Long = 0L,
        val pendingLightboxOpenNonce: Long = 0L,
        val pendingLightboxAnchorLine: Int? = null,
        val recentCaptures: RecentCapturesSnapshot = RecentCapturesSnapshot(),
        val isLoadingProjectsTree: Boolean = false,
        val projectsTreeError: String? = null,
        val projectsTree: ProjectsTreeSnapshot = ProjectsTreeSnapshot(),
        // Cascading hierarchy selection: Session -> Unique Project -> Unique Part -> Unique File
        val selectedBundleId: String = "",
        val selectedPartKey: String = "",
        val expandedFileKey: String = "",
        val fileStatusFilter: String = "all",
        val skippingFileKey: String? = null,
        val retryingContinueDag: Boolean = false,
        val retryContinueStillLocked: Boolean = false,
        val skipActionBanner: String = "",
        val skipActionIsError: Boolean = false,
        val showArchitectureDashboard: Boolean = false,
        val hideArchDashboardOnLaunch: Boolean = false,
        val isLoadingArchDashboard: Boolean = false,
        val archDashboardError: String? = null,
        val architectureDashboard: ArchitectureDashboardSnapshot? = null,
        val localDevicePersistence: LocalDevicePersistenceSummary = LocalDevicePersistenceSummary()
    )

    companion object {
        private const val CAPTURES_LIVE_POLL_INTERVAL_MS = 2_500L
        private const val CAPTURES_POLL_INTERVAL_MS = 5_000L

        private val CAPTURE_STREAM_EVENTS = setOf(
            "map_frame_captured",
            "frame_processed",
            "multipart_transition_status"
        )

        private val LIVE_REFRESH_EVENTS = setOf(
            "dag_updated",
            "sessions_updated",
            "telemetry_updated",
            "codescan_index_updated",
            "frame_processed",
            "map_frame_captured",
            "multipart_transition_status",
            "project_switched",
            "rescan_all_frames_progress",
            "pipeline_stall_alert",
            "pipeline_stall_recovered",
            "pipeline_status_notification",
            "project_updated",
            "project_deleted"
        )
    }
}
