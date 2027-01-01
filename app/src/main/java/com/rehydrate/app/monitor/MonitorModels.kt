package com.rehydrate.app.monitor

enum class MonitorTab(val key: String, val label: String) {
    LIVE("live", "Live"),
    CAPTURES("captures", "Captures"),
    MAP_FILES("map", "Map"),
    ALERTS("alerts", "Alerts");

    companion object {
        fun fromKey(raw: String?): MonitorTab =
            entries.firstOrNull { it.key.equals(raw?.trim(), ignoreCase = true) } ?: LIVE
    }
}

enum class AlertPriority(val key: String, val label: String, val rank: Int) {
    LOW("low", "LOW", 0),
    NORMAL("normal", "NORMAL", 1),
    HIGH("high", "HIGH", 2),
    CRITICAL("critical", "CRITICAL", 3);

    fun escalated(): AlertPriority = when (this) {
        LOW, NORMAL -> HIGH
        HIGH -> CRITICAL
        CRITICAL -> CRITICAL
    }

    companion object {
        fun fromKey(raw: String?): AlertPriority? =
            entries.firstOrNull { it.key.equals(raw?.trim(), ignoreCase = true) }

        fun defaultFor(eventKind: String, severity: String): AlertPriority {
            val sev = severity.trim().lowercase()
            val kind = eventKind.trim().lowercase()
            return when {
                kind == "pipeline_halted" || sev == "critical" -> CRITICAL
                sev == "high" -> HIGH
                kind == "stall" || sev == "error" || kind == "auto_recovering" -> NORMAL
                else -> LOW
            }
        }
    }
}

enum class AlertPriorityFilter(val key: String, val label: String) {
    ALL("all", "All Pri"),
    HIGH_PLUS("high_plus", "High+"),
    CRITICAL("critical", "Critical"),
    HIGH("high", "High"),
    NORMAL("normal", "Normal"),
    LOW("low", "Low");

    fun matches(priority: AlertPriority): Boolean = when (this) {
        ALL -> true
        HIGH_PLUS -> priority.rank >= AlertPriority.HIGH.rank
        CRITICAL -> priority == AlertPriority.CRITICAL
        HIGH -> priority == AlertPriority.HIGH
        NORMAL -> priority == AlertPriority.NORMAL
        LOW -> priority == AlertPriority.LOW
    }
}

enum class AlertSortOrder(val key: String, val label: String) {
    PRIORITY_DESC("priority_desc", "Priority ↓"),
    PRIORITY_ASC("priority_asc", "Priority ↑"),
    NEWEST("newest", "Newest"),
    OLDEST("oldest", "Oldest");

    fun next(): AlertSortOrder = when (this) {
        PRIORITY_DESC -> NEWEST
        NEWEST -> PRIORITY_ASC
        PRIORITY_ASC -> OLDEST
        OLDEST -> PRIORITY_DESC
    }
}

enum class ConnectionMode(val badge: String) {
    LIVE_WS("LIVE"),
    LIVE_HTTP("HTTP"),
    LOCAL_CACHE("CACHE"),
    OFFLINE("OFFLINE")
}

data class PhaseProgressMetric(
    val pct: Double = 0.0,
    val completed: Int = 0,
    val total: Int = 0,
    val framesCount: Int = 0,
    val recreated: Int = 0,
    val matched: Boolean = false,
    val status: String = "pending"
)

data class HierarchyPhases(
    val imageCapture: PhaseProgressMetric = PhaseProgressMetric(),
    val ocrInspect: PhaseProgressMetric = PhaseProgressMetric(),
    val sandboxIde: PhaseProgressMetric = PhaseProgressMetric()
)

data class SessionSummary(
    val sessionId: String,
    val name: String,
    val description: String = "",
    val shortDescription: String = "",
    val isDefault: Boolean = false,
    val dbBackend: String = "sqlite",
    val dbName: String = "",
    val deviceModel: String = "pixel_8",
    val projectsCount: Int = 0,
    val bundlesCount: Int = 0,
    val totalParts: Int = 0,
    val totalFiles: Int = 0,
    val overallCompletionPct: Double = 0.0,
    val capturePct: Double = 0.0,
    val ocrPct: Double = 0.0,
    val sandboxPct: Double = 0.0,
    val status: String = "IDLE",
    val isRunning: Boolean = false,
    val isStalled: Boolean = false,
    val isHalted: Boolean = false,
    val severity: String = "normal",
    val haltedNodeLabel: String = "",
    val haltError: String = "",
    val projectId: String = "",
    val projectName: String = "",
    val partLabel: String = "",
    val partFileName: String = "",
    val runningGroupCodes: List<String> = emptyList(),
    val wsConnections: Int = 0,
    val activityKind: String = "IDLE",
    val activityLabel: String = "Standby",
    val activityHeadline: String = "",
    val currentLine: Int = 0,
    val totalLines: Int = 0,
    val percent: Int = 0,
    val activeFileName: String = "",
    val activeFileType: String = "",
    val activeFileSkipped: Boolean = false,
    val dagNodeLabel: String = "Standby",
    val stallReason: String = "",
    val delaySeconds: Double = 0.0,
    val lastActiveAt: String = ""
)

data class ActivitySnapshot(
    val kind: String = "IDLE",
    val label: String = "Standby",
    val headline: String = "Standby · Waiting for session telemetry",
    val subjectFile: String = "",
    val topLine: Int = 0,
    val bottomLine: Int = 0,
    val currentLine: Int = 0,
    val totalLines: Int = 0,
    val percent: Int = 0,
    val currentPage: Int = 0,
    val totalPages: Int = 0,
    val stageDetail: String = "",
    val dagGroupCode: String = "",
    val dagNodeLabel: String = "Standby"
)

data class MappedFileAtLine(
    val fileNumber: Int = 0,
    val fileName: String = "",
    val filePath: String = "",
    val extension: String = "",
    val fileType: String = "",
    val typeLabel: String = "",
    val category: String = "other",
    val startLine: Int = 0,
    val endLine: Int = 0,
    val fileLineOffset: Int = 0,
    val declaredLines: Int = 0,
    val declaredBytes: Int = 0,
    val declaredChars: Int = 0,
    val fileIndex: Int = 0,
    val totalFilesInPart: Int = 0,
    val skipped: Boolean = false,
    val autoSkippedMaster: Boolean = false,
    val skipReason: String = "",
    val verificationStatus: String = "pending",
    val canSkip: Boolean = false,
    val nextFileName: String = "",
    val nextStartLine: Int = 0,
    val allRemainingSkipped: Boolean = false,
    val matchSource: String = "none"
)

data class MappedPartFile(
    val index: Int,
    val fileNumber: Int = index,
    val fileName: String,
    val filePath: String,
    val dirPath: String = "",
    val extension: String,
    val fileType: String,
    val typeLabel: String,
    val category: String,
    val tuningProfile: String = "",
    val startLine: Int,
    val endLine: Int,
    val declaredLines: Int,
    val declaredBytes: Int,
    val declaredChars: Int = 0,
    val ocrLines: Int = 0,
    val ocrBytes: Int = 0,
    val ocrChars: Int = 0,
    val sandboxLines: Int = 0,
    val sandboxBytes: Int = 0,
    val markersPaired: Boolean = false,
    val syntaxValid: Boolean? = null,
    val accuracyPct: Double = 0.0,
    val skipped: Boolean = false,
    val autoSkippedMaster: Boolean = false,
    val skipReason: String = "",
    val verificationStatus: String = "pending",
    val swarmStatus: String = verificationStatus,
    val mismatchReasons: List<String> = emptyList(),
    val isActive: Boolean,
    val overallPct: Double = 0.0,
    val phases: HierarchyPhases = HierarchyPhases()
) {
    val stableKey: String
        get() = "${fileNumber}|${filePath.lowercase()}"
}

data class SkipFileResult(
    val updated: Boolean = false,
    val skipped: Boolean = true,
    val fileName: String = "",
    val nextFileName: String = "",
    val nextStartLine: Int = 0,
    val allRemainingSkipped: Boolean = false,
    val message: String = ""
)

data class RetryContinueDagResult(
    val status: String = "",
    val recovered: Boolean = false,
    val pinStillRequired: Boolean = false,
    val pinLockoutCleared: Boolean = false,
    val workerSpawned: Boolean = false,
    val resumeTargetLine: Int = 0,
    val message: String = ""
)

data class MapMetadataInfo(
    val bundleId: String = "",
    val mapFileName: String = "",
    val mapEofTotalLines: Int = 0,
    val mapFramesCaptured: Int = 0,
    val liveCapturing: Boolean = false,
    val auditPassed: Boolean? = null,
    val auditPct: Int = 0,
    val totalParts: Int = 1,
    val totalFilesInPart: Int = 0,
    val skippedFilesCount: Int = 0,
    val expectedPartLines: Int = 0
)

data class LatestCapturePreview(
    val frameId: String = "",
    val pageIndex: Int = 0,
    val topLine: Int = 0,
    val bottomLine: Int = 0,
    val createdAt: String = "",
    val isMapFrame: Boolean = false,
    val liveCapturing: Boolean = false,
    val mapFileName: String = "",
    val totalFramesCount: Int = 0,
    val thumbnailUrl: String = "",
    val imageUrl: String = ""
)

data class DagGroupStatus(
    val id: String,
    val code: String,
    val label: String,
    val status: String,
    val percent: Int,
    val stage: String
)

data class TextCaptureHealth(
    val status: String = "idle", // ok, warning, not_capturing, idle
    val isCapturingText: Boolean = true,
    val trackingMode: String = "idle", // line_number, word_wrap, hybrid, idle
    val lineTrackingOk: Boolean = true,
    val wrapTrackingOk: Boolean = true,
    val issueCode: String = "none",
    val summary: String = "",
    val gapCount: Int = 0,
    val frozenCount: Int = 0,
    val emptyTextCount: Int = 0,
    val wrapOverlapLossCount: Int = 0,
    val framesChecked: Int = 0,
    val latestLineRange: String = "",
    val wrapPlaceStamp: String = "",
    val wrapTopAnchor: String = "",
    val wrapBottomAnchor: String = "",
    val wrapOverlapRows: Int? = null,
    val affectedFrameIds: List<String> = emptyList(),
    val latestFrameNotCapturing: Boolean = false
)

data class CaptureMiniMapEntry(
    val newestIndex: Int,
    val pageIndex: Int = 0,
    val topLine: Int = 0,
    val bottomLine: Int = 0,
    val status: String = "ok", // ok, warn, err
    val isWrap: Boolean = false
)

data class CaptureBrowseTarget(
    val source: String = "auto", // auto, map, part
    val projectId: String = "",
    val bundleId: String = "",
    val mapFileName: String = "",
    val label: String = "",
    val anchorLine: Int? = null,
    val anchorPage: Int? = null,
    val offset: Int = 0
) {
    val isLiveAuto: Boolean
        get() = source == "auto" &&
            projectId.isBlank() &&
            bundleId.isBlank() &&
            mapFileName.isBlank() &&
            anchorLine == null &&
            anchorPage == null &&
            offset == 0
}

data class FrameOcrLine(
    val lineNumber: Int,
    val text: String,
    val confidence: Double = 0.0,
    val frameId: String = "",
    val pageIndex: Int = 0
)

data class FrameOcrLinesResult(
    val frameId: String,
    val isMapFrame: Boolean,
    val bundleId: String = "",
    val mapFileName: String = "",
    val projectId: String = "",
    val pageIndex: Int = 0,
    val topLine: Int = 0,
    val bottomLine: Int = 0,
    val lines: List<FrameOcrLine> = emptyList()
)

data class AlertMapTarget(
    val bundleId: String = "",
    val bundleName: String = "",
    val mapFileName: String = "",
    val pageIndex: Int? = null,
    val lineNumber: Int? = null
)

data class AlertPartTarget(
    val bundleId: String = "",
    val projectId: String = "",
    val bundleName: String = "",
    val partNumber: Int? = null,
    val partFileName: String = "",
    val lineNumber: Int? = null
)

data class ProjectMapNode(
    val bundleId: String = "",
    val bundleName: String = "",
    val mapFileName: String = "",
    val mapFramesCount: Int = 0,
    val mapEofTotalLines: Int = 0,
    val auditPassed: Boolean? = null,
    val auditPct: Int = 0
)

data class ProjectPartNode(
    val projectId: String,
    val bundleId: String = "",
    val partNumber: Int = 1,
    val totalParts: Int = 1,
    val partFileName: String = "",
    val status: String = "idle",
    val isActiveInSession: Boolean = false,
    val frameCount: Int = 0,
    val targetTotalLines: Int = 0,
    val verifiedLinesCount: Int = 0,
    val declaredBytes: Int = 0,
    val declaredChars: Int = 0,
    val filesCount: Int = 0,
    val matchedFilesCount: Int = 0,
    val mismatchFilesCount: Int = 0,
    val skippedFilesCount: Int = 0,
    val directoriesCount: Int = 0,
    val overallPct: Double = 0.0,
    val phases: HierarchyPhases = HierarchyPhases(),
    val files: List<MappedPartFile> = emptyList()
) {
    val stableKey: String
        get() = projectId.ifBlank { "${bundleId}_pt_${partNumber}" }
}

data class ProjectBundleNode(
    val bundleId: String,
    val bundleName: String,
    val isActiveInSession: Boolean = false,
    val overallPct: Double = 0.0,
    val phases: HierarchyPhases = HierarchyPhases(),
    val totalParts: Int = 1,
    val createdParts: Int = 0,
    val completedParts: Int = 0,
    val totalFiles: Int = 0,
    val matchedFilesCount: Int = 0,
    val mismatchFilesCount: Int = 0,
    val skippedFilesCount: Int = 0,
    val totalLines: Int = 0,
    val verifiedLinesCount: Int = 0,
    val totalBytes: Int = 0,
    val totalChars: Int = 0,
    val totalPartFrames: Int = 0,
    val mapFramesCount: Int = 0,
    val totalCaptures: Int = 0,
    val fileTypesSummary: Map<String, Int> = emptyMap(),
    val updatedAt: String = "",
    val mapFile: ProjectMapNode = ProjectMapNode(),
    val parts: List<ProjectPartNode> = emptyList()
)

data class SessionHierarchySummary(
    val sessionId: String = "default",
    val sessionName: String = "Primary Session",
    val description: String = "",
    val shortDescription: String = "",
    val status: String = "IDLE",
    val isRunning: Boolean = false,
    val isHalted: Boolean = false,
    val isStalled: Boolean = false,
    val runningGroupCodes: List<String> = emptyList(),
    val dbBackend: String = "sqlite",
    val dbName: String = "",
    val deviceModel: String = "pixel_8",
    val overallPct: Double = 0.0,
    val uniqueProjectsCount: Int = 0,
    val totalParts: Int = 0,
    val completedParts: Int = 0,
    val totalFiles: Int = 0,
    val matchedFilesCount: Int = 0,
    val mismatchFilesCount: Int = 0,
    val skippedFilesCount: Int = 0,
    val totalLines: Int = 0,
    val verifiedLinesCount: Int = 0,
    val totalBytes: Int = 0,
    val totalFrames: Int = 0,
    val phases: HierarchyPhases = HierarchyPhases()
)

data class ProjectsTreeSnapshot(
    val sessionId: String = "default",
    val activeProjectId: String = "",
    val activeBundleId: String = "",
    val sessionSummary: SessionHierarchySummary = SessionHierarchySummary(),
    val bundles: List<ProjectBundleNode> = emptyList()
)

data class CapturedFramePreview(
    val frameId: String,
    val newestIndex: Int = 0,
    val pageIndex: Int = 0,
    val topLine: Int = 0,
    val bottomLine: Int = 0,
    val extractedLineCount: Int = 0,
    val createdAt: String = "",
    val deltaSeconds: Double? = null,
    val status: String = "captured",
    val modelUsed: String = "",
    val isMapFrame: Boolean = false,
    val isWrapFrame: Boolean = false,
    val wrapPlaceStamp: String = "",
    val wrapParentLine: Int = 0,
    val wrapPdFromParent: Int = 0,
    val wrapSubpage: Int = 0,
    val wrapEstCharStart: Int = 0,
    val wrapEstCharEnd: Int = 0,
    val wrapEstTotalChars: Int = 0,
    val wrapOverlapRows: Int? = null,
    val textPreviewTop: String = "",
    val textPreviewBottom: String = "",
    val gapBeforeLines: Int = 0,
    val gapFromLine: Int = 0,
    val gapToLine: Int = 0,
    val textCaptureStatus: String = "ok", // ok, warning, not_capturing
    val textCaptureIssueCode: String = "none",
    val textCaptureIssue: String = "",
    val thumbnailUrl: String = "",
    val imageUrl: String = ""
)

data class RecentCapturesSnapshot(
    val fetchedAtIso: String = "",
    val sessionId: String = "default",
    val sessionName: String = "Primary Session",
    val projectId: String = "",
    val bundleId: String = "",
    val projectName: String = "",
    val partNumber: Int = 0,
    val partLabel: String = "",
    val partFileName: String = "",
    val mapFileName: String = "",
    val source: String = "part", // map or part
    val readOnlyBrowse: Boolean = false,
    val targetTotalLines: Int = 0,
    val isRunning: Boolean = false,
    val isMapCaptures: Boolean = false,
    val liveCapturing: Boolean = false,
    val activeFile: MappedFileAtLine = MappedFileAtLine(),
    val mapFramesCount: Int = 0,
    val partFramesCount: Int = 0,
    val totalFramesCount: Int = 0,
    val windowOffset: Int = 0,
    val focusIndexInWindow: Int = 0,
    val returnedCount: Int = 0,
    val newestFrameId: String = "",
    val textCaptureHealth: TextCaptureHealth = TextCaptureHealth(),
    val minimap: List<CaptureMiniMapEntry> = emptyList(),
    val frames: List<CapturedFramePreview> = emptyList()
)

data class SessionDetail(
    val sessionId: String = "default",
    val sessionName: String = "Primary Session",
    val description: String = "",
    val shortDescription: String = "",
    val dbBackend: String = "sqlite",
    val dbName: String = "",
    val deviceModel: String = "pixel_8",
    val projectsCount: Int = 0,
    val bundlesCount: Int = 0,
    val totalPartsCount: Int = 0,
    val totalFilesCount: Int = 0,
    val overallCompletionPct: Double = 0.0,
    val capturePct: Double = 0.0,
    val ocrPct: Double = 0.0,
    val sandboxPct: Double = 0.0,
    val isDefault: Boolean = true,
    val wsConnections: Int = 0,
    val runningGroupCodes: List<String> = emptyList(),
    val status: String = "IDLE",
    val isRunning: Boolean = false,
    val isStalled: Boolean = false,
    val isHalted: Boolean = false,
    val severity: String = "normal",
    val haltedNodeId: String = "",
    val haltedNodeLabel: String = "",
    val haltError: String = "",
    val haltActionRequired: String = "",
    val pinLockoutActive: Boolean = false,
    val waitingForManualPinResolution: Boolean = false,
    val canRetryContinueDag: Boolean = false,
    val projectId: String = "",
    val bundleId: String = "",
    val projectName: String = "",
    val partNumber: Int = 1,
    val totalParts: Int = 1,
    val partLabel: String = "",
    val partFileName: String = "",
    val lineLabel: String = "",
    val capturedFramesCount: Int = 0,
    val verifiedLinesCount: Int = 0,
    val executionMode: String = "",
    val stallSource: String = "none",
    val stallReason: String = "",
    val rootCause: String = "",
    val delaySeconds: Double = 0.0,
    val captureIdleSeconds: Double = 0.0,
    val processIdleSeconds: Double = 0.0,
    val resolutionBanner: String = "",
    val lastResolutionSummary: String = "",
    val lastResolutionAtIso: String = "",
    val mapSummary: String = "",
    val activity: ActivitySnapshot = ActivitySnapshot(),
    val fileAtLine: MappedFileAtLine = MappedFileAtLine(),
    val mapInfo: MapMetadataInfo = MapMetadataInfo(),
    val dagGroups: List<DagGroupStatus> = emptyList(),
    val textCaptureHealth: TextCaptureHealth = TextCaptureHealth(),
    val latestCapture: LatestCapturePreview? = null,
    val mappedFilesTotal: Int = 0,
    val skippedFilesCount: Int = 0,
    val mappedFiles: List<MappedPartFile> = emptyList()
)

data class NotificationRecord(
    val id: String,
    val timestampIso: String,
    val timestampMs: Long,
    val eventKind: String, // stall, recovered, issue_resolved, auto_recovering, resumed, milestone, bundle_complete, status_test
    val title: String,
    val message: String,
    val rootCause: String = "",
    val resolutionSummary: String = "",
    val severity: String = "normal",
    val actionRequired: String = "",
    val sessionId: String = "default",
    val sessionName: String = "Primary Session",
    val projectName: String = "",
    val partLabel: String = "",
    val fileName: String = "",
    val fileType: String = "",
    val lineLabel: String = "",
    val dagNode: String = "",
    val activityHeadline: String = "",
    val stallSource: String = "",
    val delaySeconds: Int = 0,
    val downtimeSeconds: Int = 0,
    val isTest: Boolean = false,
    val source: String = "backend", // "backend" or "broadcast"
    val bundleId: String = "",
    val projectId: String = "",
    val mapFileName: String = "",
    val mapPage: Int = 0,
    val mapLine: Int = 0,
    val partNumber: Int = 0,
    val partFileName: String = "",
    val partLine: Int = 0,
    val priority: AlertPriority = AlertPriority.defaultFor(eventKind, severity),
    val isEscalated: Boolean = false
) {
    val resolvedMapTarget: AlertMapTarget?
        get() {
            val combined = listOf(title, message, rootCause, activityHeadline, fileName, lineLabel)
                .filter { it.isNotBlank() }
                .joinToString(" ")
            val mFile = mapFileName.ifBlank {
                Regex("""([A-Za-z0-9_.\-]+_map\.md)""", RegexOption.IGNORE_CASE)
                    .find(combined)?.groupValues?.getOrNull(1).orEmpty()
            }
            val scanPg = Regex("""Scanning\s+'[^']*_map\.md'\s*(\d+)\s*/\s*\d+""", RegexOption.IGNORE_CASE)
                .find(combined)?.groupValues?.getOrNull(1)?.toIntOrNull()
            val mapPgRegex = Regex("""\bMap\s+Pg\s*(\d+)\b""", RegexOption.IGNORE_CASE)
                .find(combined)?.groupValues?.getOrNull(1)?.toIntOrNull()
            val mapLnRegex = Regex("""\bMap\s+Ln\s*([\d,]+)""", RegexOption.IGNORE_CASE)
                .find(combined)?.groupValues?.getOrNull(1)?.replace(",", "")?.toIntOrNull()
            val effPg = mapPage.takeIf { it > 0 } ?: scanPg ?: mapPgRegex
            val effLn = mapLine.takeIf { it > 0 } ?: mapLnRegex ?: (if (mFile.isNotBlank()) effPg else null)
            val effBid = bundleId.trim()
            if (mFile.isBlank() && effBid.isBlank() && effPg == null && effLn == null) return null
            val bName = projectName.ifBlank {
                mFile.replace(Regex("""_?map\.md$""", RegexOption.IGNORE_CASE), "")
            }
            return AlertMapTarget(
                bundleId = effBid,
                bundleName = bName,
                mapFileName = mFile,
                pageIndex = effPg,
                lineNumber = effLn
            )
        }

    val resolvedPartTarget: AlertPartTarget?
        get() {
            val combined = listOf(title, message, rootCause, activityHeadline, fileName, lineLabel, partLabel)
                .filter { it.isNotBlank() }
                .joinToString(" ")
            val pfMatch = Regex("""([A-Za-z0-9_.\-]+_part(\d+)\.md)""", RegexOption.IGNORE_CASE).find(combined)
            val effPartFile = partFileName.ifBlank { pfMatch?.groupValues?.getOrNull(1).orEmpty() }
            val effPartNo = partNumber.takeIf { it > 0 }
                ?: pfMatch?.groupValues?.getOrNull(2)?.toIntOrNull()
                ?: Regex("""\bPart\s*(\d+)(?:\s*/\s*\d+)?\b""", RegexOption.IGNORE_CASE)
                    .find("$partLabel $combined")?.groupValues?.getOrNull(1)?.toIntOrNull()
            val effLn = partLine.takeIf { it > 0 }
                ?: Regex("""\bfrontier\s+Ln\s*([\d,]+)""", RegexOption.IGNORE_CASE)
                    .find(combined)?.groupValues?.getOrNull(1)?.replace(",", "")?.toIntOrNull()
                ?: Regex("""\bLn\s*([\d,]+)(?:\s*/\s*[\d,]+)?""", RegexOption.IGNORE_CASE)
                    .find(combined)?.groupValues?.getOrNull(1)?.replace(",", "")?.toIntOrNull()
            val effPid = projectId.trim()
            val effBid = bundleId.trim()
            if (effPid.isBlank() && effPartFile.isBlank() && (effBid.isBlank() || effPartNo == null) && (projectName.isBlank() || effPartNo == null)) {
                return null
            }
            return AlertPartTarget(
                bundleId = effBid,
                projectId = effPid,
                bundleName = projectName,
                partNumber = effPartNo,
                partFileName = effPartFile,
                lineNumber = effLn
            )
        }
    fun stableAlertKey(): String {
        val normTs = timestampIso.substringBefore(".").trim()
        return "${sessionId.trim()}|${eventKind.trim().lowercase()}|${title.trim().hashCode()}|${normTs.ifBlank { (timestampMs / 1000L).toString() }}"
    }

    fun belongsToSession(targetSessionId: String, targetSessionName: String, isTargetDefault: Boolean): Boolean {
        val sid = sessionId.trim()
        val tid = targetSessionId.trim()
        if (sid.isNotBlank() && tid.isNotBlank() && sid.equals(tid, ignoreCase = true)) return true
        val sName = sessionName.trim()
        val tName = targetSessionName.trim()
        if (sName.isNotBlank() && tName.isNotBlank() && sName.equals(tName, ignoreCase = true)) return true
        if (isTargetDefault && (sid.isBlank() || sid.equals("default", ignoreCase = true))) return true
        return false
    }
}

data class MobileDashboardSnapshot(
    val serverTimeIso: String = "",
    val backendUrl: String = "",
    val wsLiteSupported: Boolean = false,
    val activeSessionCount: Int = 0,
    val runningSessionCount: Int = 0,
    val stalledSessionCount: Int = 0,
    val haltedSessionCount: Int = 0,
    val selectedSessionId: String = "default",
    val sessions: List<SessionSummary> = emptyList(),
    val selectedSession: SessionDetail = SessionDetail(),
    val notifications: List<NotificationRecord> = emptyList(),
    val primaryDeviceSerial: String = "",
    val secondaryDeviceModel: String = ""
)

data class DeepLinkRequest(
    val tab: MonitorTab,
    val sessionId: String? = null,
    val eventId: String? = null,
    val nonce: Long = System.nanoTime()
)

data class LocalDevicePersistenceSummary(
    val deviceModel: String = "",
    val androidVersion: String = "",
    val monitorPrefsBytes: Long = 0L,
    val legacyPrefsBytes: Long = 0L,
    val totalPrefsBytes: Long = 0L,
    val cachedNotificationsCount: Int = 0,
    val dismissedAlertsCount: Int = 0,
    val escalatedAlertsCount: Int = 0,
    val discoveredBackendUrl: String = "",
    val customServerHost: String = "",
    val cachedSnapshotSummary: String = "",
    val hideArchDashboardOnLaunch: Boolean = false,
    val keysPresent: List<String> = emptyList(),
    val usedJavaHeapMb: Int = 0,
    val maxJavaHeapMb: Int = 0
)

data class ArchPgDatabaseInfo(
    val name: String,
    val role: String,
    val sizeMb: Double,
    val tableCount: Int,
    val totalRows: Int
)

data class ArchSessionDbInfo(
    val name: String,
    val sizeMb: Double,
    val tableCount: Int,
    val dynamicProjectTables: Int,
    val mapFiles: Int,
    val frameImages: Int,
    val fileVerificationRuns: Int
)

data class ArchDeviceNodeInfo(
    val deviceKey: String,
    val displayName: String,
    val codename: String,
    val role: String,
    val roleBadge: String,
    val connected: Boolean,
    val serial: String,
    val androidVersion: String,
    val activeDisplayLabels: List<String>,
    val runningServices: List<String>,
    val overlayHudRunning: Boolean,
    val totalPrefsBytes: Long,
    val monitorPrefsBytes: Long,
    val legacyPrefsBytes: Long,
    val discoveredBackendUrl: String,
    val cachedNotificationsCount: Int,
    val dismissedAlertsCount: Int,
    val escalatedAlertsCount: Int,
    val cachedSnapshotSummary: String,
    val keysPresent: List<String>,
    val capabilities: List<String>
)

data class ArchInterfaceRow(
    val id: String,
    val name: String,
    val platform: String,
    val role: String,
    val authority: String,
    val transport: String,
    val persistedData: String,
    val capabilities: List<String>
)

data class ArchitectureDashboardSnapshot(
    val generatedAtIso: String = "",
    val fallbackSynthesized: Boolean = false,
    val elephantSeverity: String = "warning",
    val elephantTitle: String = "",
    val elephantDetail: String = "",
    val backendUrl: String = "",
    val wsClientsTotal: Int = 0,
    val wsClientsWebFull: Int = 0,
    val wsClientsMobileLite: Int = 0,
    val sessionsTotal: Int = 0,
    val sessionsRunning: Int = 0,
    val sessionsStalled: Int = 0,
    val activeProjectName: String = "",
    val activeStage: String = "",
    val activeLineLabel: String = "",
    val activeDriver: String = "sqlite",
    val configuredBackend: String = "auto",
    val pgReachable: Boolean = false,
    val pgHost: String = "127.0.0.1",
    val pgPort: Int = 5432,
    val pgControlDb: String = "rehydrate_control",
    val pgSessionPrefix: String = "rehydrate_sess_",
    val pgTotalSizeMb: Double = 0.0,
    val pgTotalRows: Int = 0,
    val pgError: String = "",
    val pgDatabases: List<ArchPgDatabaseInfo> = emptyList(),
    val coreDbName: String = "rehydrate.db",
    val coreDbSizeMb: Double = 0.0,
    val coreDbTableCount: Int = 0,
    val coreProjectsCount: Int = 0,
    val coreFramesCount: Int = 0,
    val coreDocumentLinesCount: Int = 0,
    val coreVfsFilesCount: Int = 0,
    val corePlatformMasterCount: Int = 0,
    val coreAuditsCount: Int = 0,
    val coreSessionsCount: Int = 0,
    val coreDagNodesCount: Int = 0,
    val coreDagEdgesCount: Int = 0,
    val controlRegistryCount: Int = 0,
    val sessionDbFilesCount: Int = 0,
    val sessionDbsTotalGb: Double = 0.0,
    val totalSqliteSizeMb: Double = 0.0,
    val topSessionDbs: List<ArchSessionDbInfo> = emptyList(),
    val diskFramesCount: Int = 0,
    val diskFramesMb: Double = 0.0,
    val diskThumbsCount: Int = 0,
    val diskThumbsMb: Double = 0.0,
    val diskSandboxesCount: Int = 0,
    val pixel8: ArchDeviceNodeInfo? = null,
    val pixel10: ArchDeviceNodeInfo? = null,
    val interfaces: List<ArchInterfaceRow> = emptyList()
)
