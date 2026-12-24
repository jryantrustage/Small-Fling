package com.matrixcapture.app.monitor

enum class MonitorTab(val key: String, val label: String) {
    LIVE("live", "Live"),
    CAPTURES("captures", "Captures"),
    ALERTS("alerts", "Alerts"),
    MAP_FILES("map", "Map Files");

    companion object {
        fun fromKey(raw: String?): MonitorTab =
            entries.firstOrNull { it.key.equals(raw?.trim(), ignoreCase = true) } ?: LIVE
    }
}

enum class ConnectionMode(val badge: String) {
    LIVE_WS("LIVE"),
    LIVE_HTTP("HTTP"),
    LOCAL_CACHE("CACHE"),
    OFFLINE("OFFLINE")
}

data class SessionSummary(
    val sessionId: String,
    val name: String,
    val isDefault: Boolean = false,
    val status: String = "IDLE",
    val isRunning: Boolean = false,
    val isStalled: Boolean = false,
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
    val fileIndex: Int = 0,
    val totalFilesInPart: Int = 0,
    val matchSource: String = "none"
)

data class MappedPartFile(
    val index: Int,
    val fileName: String,
    val filePath: String,
    val extension: String,
    val fileType: String,
    val typeLabel: String,
    val category: String,
    val startLine: Int,
    val endLine: Int,
    val declaredLines: Int,
    val declaredBytes: Int,
    val isActive: Boolean
)

data class MapMetadataInfo(
    val mapFileName: String = "",
    val mapEofTotalLines: Int = 0,
    val mapFramesCaptured: Int = 0,
    val auditPassed: Boolean? = null,
    val auditPct: Int = 0,
    val totalParts: Int = 1,
    val totalFilesInPart: Int = 0,
    val expectedPartLines: Int = 0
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

data class CapturedFramePreview(
    val frameId: String,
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
    val projectName: String = "",
    val partLabel: String = "",
    val partFileName: String = "",
    val targetTotalLines: Int = 0,
    val isRunning: Boolean = false,
    val isMapCaptures: Boolean = false,
    val totalFramesCount: Int = 0,
    val returnedCount: Int = 0,
    val newestFrameId: String = "",
    val textCaptureHealth: TextCaptureHealth = TextCaptureHealth(),
    val frames: List<CapturedFramePreview> = emptyList()
)

data class SessionDetail(
    val sessionId: String = "default",
    val sessionName: String = "Primary Session",
    val isDefault: Boolean = true,
    val wsConnections: Int = 0,
    val runningGroupCodes: List<String> = emptyList(),
    val status: String = "IDLE",
    val isRunning: Boolean = false,
    val isStalled: Boolean = false,
    val projectId: String = "",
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
    val mappedFilesTotal: Int = 0,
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
    val source: String = "backend" // "backend" or "broadcast"
)

data class MobileDashboardSnapshot(
    val serverTimeIso: String = "",
    val backendUrl: String = "",
    val activeSessionCount: Int = 0,
    val runningSessionCount: Int = 0,
    val stalledSessionCount: Int = 0,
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
