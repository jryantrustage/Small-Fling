package com.rehydrate.app.monitor

import android.content.Context
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import org.json.JSONArray
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/**
 * On-device persistent store for Rehydrate notifications, latest broadcast telemetry,
 * discovered backend URL (auto-pushed via ADB broadcasts), and notification-tap deep links.
 *
 * Ensures that tapping any notification on Pixel 10 immediately reveals rich status &
 * full notification history even on cold start or temporary LAN disconnects.
 */
object MonitorEventStore {
    private const val PREFS_NAME = "rehydrate_monitor_prefs"
    private const val LEGACY_PREFS_NAME = "rehydrate_prefs"
    private const val KEY_BACKEND_URL = "backend_url"
    private const val KEY_CUSTOM_HOST = "custom_server_host"
    private const val KEY_NOTIFICATIONS_JSON = "notifications_json"
    private const val KEY_LAST_SNAPSHOT_JSON = "last_broadcast_snapshot_json"
    private const val KEY_DISMISSED_ALERT_KEYS = "dismissed_alert_keys_json"
    private const val KEY_ESCALATED_ALERTS = "escalated_alert_priorities_json"
    private const val KEY_HIDE_ARCH_ON_LAUNCH = "hide_arch_dashboard_on_launch"
    private const val KEY_VPN_SEEN_ALERT_KEYS = "vpn_seen_alert_keys_json"
    private const val KEY_VPN_BASELINE_READY = "vpn_baseline_ready"
    private const val MAX_LOCAL_NOTIFICATIONS = 50
    private const val MAX_PERSISTED_DISMISSED = 250
    private const val MAX_PERSISTED_VPN_SEEN = 300
    const val DEFAULT_LAN_HOST = "192.168.86.97:8000"
    const val DEFAULT_TAILSCALE_HOST = "100.122.63.74:8000"
    const val DEFAULT_TAILSCALE_DNS_HOST = "reframer.tail4688ee.ts.net:8000"
    const val ADB_REVERSE_HOST = "127.0.0.1:8000"

    private val lock = Any()
    @Volatile
    private var initialized = false

    private val _localNotifications = MutableStateFlow<List<NotificationRecord>>(emptyList())
    val localNotifications = _localNotifications.asStateFlow()

    private val _dismissedAlertKeys = MutableStateFlow<Set<String>>(emptySet())
    val dismissedAlertKeys = _dismissedAlertKeys.asStateFlow()

    private val _escalatedPriorities = MutableStateFlow<Map<String, AlertPriority>>(emptyMap())
    val escalatedPriorities = _escalatedPriorities.asStateFlow()

    private val _lastBroadcastSession = MutableStateFlow<SessionDetail?>(null)
    val lastBroadcastSession = _lastBroadcastSession.asStateFlow()

    private val _discoveredBackendUrl = MutableStateFlow("http://$DEFAULT_LAN_HOST")
    val discoveredBackendUrl = _discoveredBackendUrl.asStateFlow()

    private val _customServerHost = MutableStateFlow("")
    val customServerHost = _customServerHost.asStateFlow()

    private val _hideArchDashboardOnLaunch = MutableStateFlow(false)
    val hideArchDashboardOnLaunch = _hideArchDashboardOnLaunch.asStateFlow()

    private val _deepLink = MutableStateFlow<DeepLinkRequest?>(null)
    val deepLink = _deepLink.asStateFlow()

    fun initialize(context: Context) {
        if (initialized) return
        synchronized(lock) {
            if (initialized) return
            val appCtx = context.applicationContext
            val prefs = appCtx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            val savedUrl = prefs.getString(KEY_BACKEND_URL, null).orEmpty().trim()
            if (savedUrl.isNotBlank()) {
                _discoveredBackendUrl.value = normalizeUrl(savedUrl)
            }
            val customHost = prefs.getString(KEY_CUSTOM_HOST, null).orEmpty().trim()
            if (customHost.isNotBlank()) {
                _customServerHost.value = customHost
            }
            val notifJson = prefs.getString(KEY_NOTIFICATIONS_JSON, null)
            if (!notifJson.isNullOrBlank()) {
                _localNotifications.value = parseNotificationsJson(notifJson)
            }
            val snapJson = prefs.getString(KEY_LAST_SNAPSHOT_JSON, null)
            if (!snapJson.isNullOrBlank()) {
                _lastBroadcastSession.value = parseBroadcastSessionJson(snapJson)
            }
            val dismissedRaw = prefs.getString(KEY_DISMISSED_ALERT_KEYS, null)
            if (!dismissedRaw.isNullOrBlank()) {
                _dismissedAlertKeys.value = parseStringSetJson(dismissedRaw)
            }
            val escalatedRaw = prefs.getString(KEY_ESCALATED_ALERTS, null)
            if (!escalatedRaw.isNullOrBlank()) {
                _escalatedPriorities.value = parsePriorityMapJson(escalatedRaw)
            }
            _hideArchDashboardOnLaunch.value = prefs.getBoolean(KEY_HIDE_ARCH_ON_LAUNCH, false)
            initialized = true
        }
    }

    fun setHideArchDashboardOnLaunch(context: Context, hide: Boolean) {
        initialize(context)
        synchronized(lock) {
            _hideArchDashboardOnLaunch.value = hide
            context.applicationContext
                .getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                .edit()
                .putBoolean(KEY_HIDE_ARCH_ON_LAUNCH, hide)
                .apply()
        }
    }

    fun getLocalPersistenceSummary(context: Context): LocalDevicePersistenceSummary {
        initialize(context)
        val appCtx = context.applicationContext
        val prefsDir = java.io.File(appCtx.applicationInfo.dataDir, "shared_prefs")
        val monFile = java.io.File(prefsDir, "$PREFS_NAME.xml")
        val legFile = java.io.File(prefsDir, "$LEGACY_PREFS_NAME.xml")
        val monBytes = if (monFile.exists()) monFile.length() else 0L
        val legBytes = if (legFile.exists()) legFile.length() else 0L
        val monPrefs = appCtx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val legPrefs = appCtx.getSharedPreferences(LEGACY_PREFS_NAME, Context.MODE_PRIVATE)
        val keys = (monPrefs.all.keys + legPrefs.all.keys).sorted()
        val rt = Runtime.getRuntime()
        val usedHeapMb = ((rt.totalMemory() - rt.freeMemory()) / (1024L * 1024L)).toInt()
        val maxHeapMb = (rt.maxMemory() / (1024L * 1024L)).toInt()
        val snap = _lastBroadcastSession.value
        val snapSummary = snap?.let { s ->
            listOf(s.projectName, s.partLabel, s.lineLabel, s.status).filter { it.isNotBlank() }.joinToString(" · ")
        }.orEmpty()
        return LocalDevicePersistenceSummary(
            deviceModel = android.os.Build.MODEL.orEmpty(),
            androidVersion = android.os.Build.VERSION.RELEASE.orEmpty(),
            monitorPrefsBytes = monBytes,
            legacyPrefsBytes = legBytes,
            totalPrefsBytes = monBytes + legBytes,
            cachedNotificationsCount = _localNotifications.value.size,
            dismissedAlertsCount = _dismissedAlertKeys.value.size,
            escalatedAlertsCount = _escalatedPriorities.value.size,
            discoveredBackendUrl = _discoveredBackendUrl.value,
            customServerHost = _customServerHost.value,
            cachedSnapshotSummary = snapSummary,
            hideArchDashboardOnLaunch = _hideArchDashboardOnLaunch.value,
            keysPresent = keys,
            usedJavaHeapMb = usedHeapMb,
            maxJavaHeapMb = maxHeapMb
        )
    }

    fun updateDiscoveredBackendUrl(context: Context, rawUrl: String?) {
        val cleaned = rawUrl.orEmpty().trim()
        if (cleaned.isBlank()) return
        val normalized = normalizeUrl(cleaned)
        if (normalized == _discoveredBackendUrl.value && initialized) return
        synchronized(lock) {
            _discoveredBackendUrl.value = normalized
            val appCtx = context.applicationContext
            appCtx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_BACKEND_URL, normalized)
                .apply()
            // Keep legacy prefs in sync so Pixel 8 FloatingOverlayService also gets the live host!
            val hostPort = normalized.removePrefix("http://").removePrefix("https://").trimEnd('/')
            appCtx.getSharedPreferences(LEGACY_PREFS_NAME, Context.MODE_PRIVATE)
                .edit()
                .putString("server_host", hostPort)
                .apply()
        }
    }

    fun setCustomServerHost(context: Context, rawHost: String) {
        val cleaned = rawHost.trim()
        synchronized(lock) {
            _customServerHost.value = cleaned
            val appCtx = context.applicationContext
            appCtx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_CUSTOM_HOST, cleaned)
                .apply()
            if (cleaned.isNotBlank()) {
                val hostPort = cleaned.removePrefix("http://").removePrefix("https://").trimEnd('/')
                appCtx.getSharedPreferences(LEGACY_PREFS_NAME, Context.MODE_PRIVATE)
                    .edit()
                    .putString("server_host", hostPort)
                    .apply()
            }
        }
    }

    fun isSecondaryMonitorDevice(): Boolean {
        val sig = "${android.os.Build.MODEL.orEmpty()} ${android.os.Build.DEVICE.orEmpty()} ${android.os.Build.PRODUCT.orEmpty()}".lowercase(Locale.US)
        return sig.contains("pixel 10") || sig.contains("pixel_10") || sig.contains("mustang") || sig.contains("frankel")
    }

    fun isVpnBaselineReady(context: Context): Boolean {
        initialize(context)
        return context.applicationContext
            .getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .getBoolean(KEY_VPN_BASELINE_READY, false)
    }

    fun markVpnBaselineReady(context: Context) {
        initialize(context)
        context.applicationContext
            .getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putBoolean(KEY_VPN_BASELINE_READY, true)
            .apply()
    }

    fun getVpnSeenAlertKeys(context: Context): Set<String> {
        initialize(context)
        synchronized(lock) {
            val raw = context.applicationContext
                .getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                .getString(KEY_VPN_SEEN_ALERT_KEYS, null)
            return if (raw.isNullOrBlank()) emptySet() else parseStringSetJson(raw)
        }
    }

    fun markVpnAlertKeysSeen(context: Context, keys: Collection<String>) {
        if (keys.isEmpty()) return
        initialize(context)
        synchronized(lock) {
            val prefs = context.applicationContext.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            val current = LinkedHashSet(
                prefs.getString(KEY_VPN_SEEN_ALERT_KEYS, null)?.takeIf { it.isNotBlank() }?.let { parseStringSetJson(it) }
                    ?: emptySet()
            )
            var changed = false
            for (k in keys) {
                val clean = k.trim()
                if (clean.isNotBlank() && current.add(clean)) {
                    changed = true
                }
            }
            if (!changed) return
            val trimmed = if (current.size > MAX_PERSISTED_VPN_SEEN) {
                current.toList().takeLast(MAX_PERSISTED_VPN_SEEN).toSet()
            } else {
                current.toSet()
            }
            prefs.edit()
                .putString(KEY_VPN_SEEN_ALERT_KEYS, serializeStringSetJson(trimmed))
                .apply()
        }
    }

    fun wasRecentlyNotifiedByBroadcast(record: NotificationRecord, windowMs: Long = 45_000L): Boolean {
        val local = _localNotifications.value
        return local.any { loc ->
            loc.source == "broadcast" &&
                loc.eventKind.equals(record.eventKind, ignoreCase = true) &&
                (
                    loc.title.equals(record.title, ignoreCase = true) ||
                        (loc.sessionId == record.sessionId && kotlin.math.abs(loc.timestampMs - record.timestampMs) < windowMs)
                    ) &&
                kotlin.math.abs(loc.timestampMs - record.timestampMs) < windowMs
        }
    }

    fun getCandidateBaseUrls(): List<String> {
        val out = LinkedHashSet<String>()
        val custom = _customServerHost.value.trim()
        if (custom.isNotBlank()) out.add(normalizeUrl(custom))
        val preferTailscale = isSecondaryMonitorDevice()
        if (preferTailscale) {
            out.add("http://$DEFAULT_TAILSCALE_HOST")
            out.add("http://$DEFAULT_TAILSCALE_DNS_HOST")
        }
        val discovered = _discoveredBackendUrl.value.trim()
        if (discovered.isNotBlank()) out.add(normalizeUrl(discovered))
        out.add("http://$ADB_REVERSE_HOST")
        out.add("http://$DEFAULT_LAN_HOST")
        if (!preferTailscale) {
            out.add("http://$DEFAULT_TAILSCALE_HOST")
            out.add("http://$DEFAULT_TAILSCALE_DNS_HOST")
        }
        return out.toList()
    }

    fun recordNotification(context: Context, record: NotificationRecord) {
        initialize(context)
        synchronized(lock) {
            val current = _localNotifications.value.toMutableList()
            // Deduplicate identical recent events within 3 seconds
            val dupIdx = current.indexOfFirst {
                it.eventKind == record.eventKind &&
                    it.title == record.title &&
                    it.message == record.message &&
                    kotlin.math.abs(it.timestampMs - record.timestampMs) < 3_000L
            }
            if (dupIdx >= 0) {
                current[dupIdx] = record
            } else {
                current.add(0, record)
            }
            val trimmed = current.take(MAX_LOCAL_NOTIFICATIONS)
            _localNotifications.value = trimmed
            context.applicationContext
                .getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_NOTIFICATIONS_JSON, serializeNotificationsJson(trimmed))
                .apply()
        }
    }

    fun clearLocalNotifications(context: Context) {
        synchronized(lock) {
            _localNotifications.value = emptyList()
            context.applicationContext
                .getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                .edit()
                .remove(KEY_NOTIFICATIONS_JSON)
                .apply()
        }
    }

    fun dismissAlert(context: Context, record: NotificationRecord) {
        initialize(context)
        val stableKey = record.stableAlertKey()
        synchronized(lock) {
            val nextDismissed = LinkedHashSet(_dismissedAlertKeys.value)
            nextDismissed.add(stableKey)
            nextDismissed.add(record.id)
            val trimmed = if (nextDismissed.size > MAX_PERSISTED_DISMISSED) {
                nextDismissed.toList().takeLast(MAX_PERSISTED_DISMISSED).toSet()
            } else {
                nextDismissed.toSet()
            }
            _dismissedAlertKeys.value = trimmed

            val nextLocal = _localNotifications.value.filterNot {
                it.id == record.id || it.stableAlertKey() == stableKey
            }
            _localNotifications.value = nextLocal

            context.applicationContext
                .getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_DISMISSED_ALERT_KEYS, serializeStringSetJson(trimmed))
                .putString(KEY_NOTIFICATIONS_JSON, serializeNotificationsJson(nextLocal))
                .apply()
        }
    }

    fun dismissAlerts(context: Context, records: List<NotificationRecord>) {
        if (records.isEmpty()) return
        initialize(context)
        val keys = records.flatMap { listOf(it.id, it.stableAlertKey()) }.toSet()
        synchronized(lock) {
            val nextDismissed = LinkedHashSet(_dismissedAlertKeys.value)
            nextDismissed.addAll(keys)
            val trimmed = if (nextDismissed.size > MAX_PERSISTED_DISMISSED) {
                nextDismissed.toList().takeLast(MAX_PERSISTED_DISMISSED).toSet()
            } else {
                nextDismissed.toSet()
            }
            _dismissedAlertKeys.value = trimmed

            val nextLocal = _localNotifications.value.filterNot {
                it.id in keys || it.stableAlertKey() in keys
            }
            _localNotifications.value = nextLocal

            context.applicationContext
                .getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_DISMISSED_ALERT_KEYS, serializeStringSetJson(trimmed))
                .putString(KEY_NOTIFICATIONS_JSON, serializeNotificationsJson(nextLocal))
                .apply()
        }
    }

    fun restoreDismissedAlert(context: Context, record: NotificationRecord) {
        initialize(context)
        val stableKey = record.stableAlertKey()
        synchronized(lock) {
            val nextDismissed = _dismissedAlertKeys.value - setOf(record.id, stableKey)
            _dismissedAlertKeys.value = nextDismissed
            val curLocal = _localNotifications.value.toMutableList()
            if (record.source == "broadcast" && curLocal.none { it.id == record.id || it.stableAlertKey() == stableKey }) {
                curLocal.add(0, record)
                _localNotifications.value = curLocal.take(MAX_LOCAL_NOTIFICATIONS)
            }
            context.applicationContext
                .getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_DISMISSED_ALERT_KEYS, serializeStringSetJson(nextDismissed))
                .putString(KEY_NOTIFICATIONS_JSON, serializeNotificationsJson(_localNotifications.value))
                .apply()
        }
    }

    fun setAlertPriority(context: Context, record: NotificationRecord, priority: AlertPriority) {
        initialize(context)
        val stableKey = record.stableAlertKey()
        synchronized(lock) {
            val nextMap = LinkedHashMap(_escalatedPriorities.value)
            nextMap[stableKey] = priority
            nextMap[record.id] = priority
            _escalatedPriorities.value = nextMap.toMap()
            context.applicationContext
                .getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_ESCALATED_ALERTS, serializePriorityMapJson(nextMap))
                .apply()
        }
    }

    fun isDismissed(record: NotificationRecord, dismissed: Set<String> = _dismissedAlertKeys.value): Boolean =
        record.id in dismissed || record.stableAlertKey() in dismissed

    fun resolvePriority(
        record: NotificationRecord,
        overrides: Map<String, AlertPriority> = _escalatedPriorities.value
    ): Pair<AlertPriority, Boolean> {
        val over = overrides[record.stableAlertKey()] ?: overrides[record.id]
        return if (over != null) {
            over to true
        } else {
            AlertPriority.defaultFor(record.eventKind, record.severity) to false
        }
    }

    fun recordBroadcastSessionState(
        context: Context,
        sessionId: String,
        sessionName: String,
        projectName: String,
        partLabel: String,
        fileName: String,
        filePath: String,
        fileType: String,
        lineLabel: String,
        dagNode: String,
        stage: String,
        activityHeadline: String,
        status: String,
        completionPct: Int,
        isRunning: Boolean,
        isStalled: Boolean,
        stallSource: String = "none",
        stallReason: String = "",
        rootCause: String = "",
        delaySeconds: Int = 0,
        resolutionSummary: String = "",
        mapSummary: String = "",
        actionRequired: String = ""
    ) {
        initialize(context)
        val prev = _lastBroadcastSession.value
        val parsedNums = parseLineProgress(lineLabel, activityHeadline)
        val isHalted = status.equals("HALTED", ignoreCase = true) ||
            stallSource.equals("pipeline_halted", ignoreCase = true)
        val resolvedStatus = when {
            isHalted -> "HALTED"
            status.isNotBlank() -> status
            isStalled -> "STALLED"
            isRunning -> "RUNNING"
            else -> "IDLE"
        }
        val detail = SessionDetail(
            sessionId = sessionId.ifBlank { prev?.sessionId ?: "default" },
            sessionName = sessionName.ifBlank { prev?.sessionName ?: "Primary Session" },
            isDefault = sessionId.isBlank() || sessionId == "default",
            status = resolvedStatus,
            isRunning = isRunning,
            isStalled = isStalled || isHalted,
            isHalted = isHalted,
            severity = if (isHalted) "critical" else if (isStalled) "error" else "normal",
            haltedNodeLabel = if (isHalted) dagNode.ifBlank { prev?.haltedNodeLabel ?: "" } else "",
            haltError = if (isHalted) rootCause.ifBlank { stallReason } else "",
            haltActionRequired = if (isHalted) actionRequired else "",
            projectName = projectName.ifBlank { prev?.projectName ?: "Rehydrate" },
            partLabel = partLabel.ifBlank { prev?.partLabel ?: "" },
            lineLabel = lineLabel.ifBlank { prev?.lineLabel ?: "" },
            stallSource = stallSource,
            stallReason = stallReason,
            rootCause = rootCause,
            delaySeconds = delaySeconds.toDouble(),
            lastResolutionSummary = resolutionSummary.ifBlank { prev?.lastResolutionSummary ?: "" },
            mapSummary = mapSummary.ifBlank { prev?.mapSummary ?: "" },
            activity = ActivitySnapshot(
                kind = when {
                    isHalted -> "HALTED"
                    activityHeadline.contains("Map", ignoreCase = true) -> "MAP_CAPTURE"
                    dagNode.contains("OCR", ignoreCase = true) -> "PART_OCR"
                    isRunning -> "PART_CAPTURE"
                    status.equals("COMPLETED", ignoreCase = true) -> "COMPLETED"
                    else -> "IDLE"
                },
                label = when {
                    isHalted -> "PIPELINE HALTED"
                    activityHeadline.contains("Map", ignoreCase = true) -> "Map Image Capture"
                    dagNode.contains("OCR", ignoreCase = true) -> "Batch OCR Scan"
                    isRunning -> "Live Pipeline"
                    else -> status.ifBlank { "Standby" }
                },
                headline = activityHeadline.ifBlank {
                    listOfNotNull(
                        dagNode.takeIf { it.isNotBlank() },
                        fileName.takeIf { it.isNotBlank() },
                        lineLabel.takeIf { it.isNotBlank() }
                    ).joinToString(" · ").ifBlank { "Waiting for live connection" }
                },
                subjectFile = fileName.ifBlank { prev?.activity?.subjectFile ?: "" },
                currentLine = parsedNums.first,
                totalLines = parsedNums.second,
                percent = completionPct.coerceIn(0, 100),
                stageDetail = stage.ifBlank { prev?.activity?.stageDetail ?: "" },
                dagNodeLabel = dagNode.ifBlank { prev?.activity?.dagNodeLabel ?: "Standby" }
            ),
            fileAtLine = MappedFileAtLine(
                fileName = fileName.ifBlank { prev?.fileAtLine?.fileName ?: "" },
                filePath = filePath.ifBlank { fileName.ifBlank { prev?.fileAtLine?.filePath ?: "" } },
                fileType = fileType.substringAfter("·", fileType).trim(),
                typeLabel = fileType.ifBlank { prev?.fileAtLine?.typeLabel ?: "" },
                matchSource = "broadcast"
            )
        )
        synchronized(lock) {
            _lastBroadcastSession.value = detail
            context.applicationContext
                .getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_LAST_SNAPSHOT_JSON, serializeBroadcastSessionJson(detail))
                .apply()
        }
    }

    fun requestDeepLink(tab: MonitorTab, sessionId: String? = null, eventId: String? = null) {
        _deepLink.value = DeepLinkRequest(tab = tab, sessionId = sessionId?.takeIf { it.isNotBlank() }, eventId = eventId)
    }

    fun consumeDeepLink(nonce: Long) {
        if (_deepLink.value?.nonce == nonce) {
            _deepLink.value = null
        }
    }

    fun nowIso(): String =
        SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss", Locale.US).format(Date())

    fun normalizeUrl(raw: String): String {
        val t = raw.trim().trimEnd('/')
        return if (t.startsWith("http://") || t.startsWith("https://")) t else "http://$t"
    }

    private fun parseLineProgress(lineLabel: String, headline: String): Pair<Int, Int> {
        val src = listOf(lineLabel, headline).firstOrNull { it.isNotBlank() }.orEmpty()
        val slashMatch = Regex("""(\d[\d,]*)\s*(?:/|of)\s*(\d[\d,]*)""", RegexOption.IGNORE_CASE).find(src)
        if (slashMatch != null) {
            val cur = slashMatch.groupValues[1].replace(",", "").toIntOrNull() ?: 0
            val tot = slashMatch.groupValues[2].replace(",", "").toIntOrNull() ?: 0
            return cur to tot
        }
        val singleMatch = Regex("""(?:Ln|Line)\s*(\d[\d,]*)""", RegexOption.IGNORE_CASE).find(src)
        val cur = singleMatch?.groupValues?.getOrNull(1)?.replace(",", "")?.toIntOrNull() ?: 0
        return cur to 0
    }

    private fun serializeNotificationsJson(items: List<NotificationRecord>): String {
        val arr = JSONArray()
        for (n in items) {
            arr.put(
                JSONObject().apply {
                    put("id", n.id)
                    put("timestampIso", n.timestampIso)
                    put("timestampMs", n.timestampMs)
                    put("eventKind", n.eventKind)
                    put("title", n.title)
                    put("message", n.message)
                    put("rootCause", n.rootCause)
                    put("resolutionSummary", n.resolutionSummary)
                    put("severity", n.severity)
                    put("actionRequired", n.actionRequired)
                    put("sessionId", n.sessionId)
                    put("sessionName", n.sessionName)
                    put("projectName", n.projectName)
                    put("partLabel", n.partLabel)
                    put("fileName", n.fileName)
                    put("fileType", n.fileType)
                    put("lineLabel", n.lineLabel)
                    put("dagNode", n.dagNode)
                    put("activityHeadline", n.activityHeadline)
                    put("stallSource", n.stallSource)
                    put("delaySeconds", n.delaySeconds)
                    put("downtimeSeconds", n.downtimeSeconds)
                    put("isTest", n.isTest)
                    put("source", n.source)
                }
            )
        }
        return arr.toString()
    }

    private fun parseNotificationsJson(raw: String): List<NotificationRecord> = runCatching {
        val arr = JSONArray(raw)
        (0 until arr.length()).map { i ->
            val o = arr.getJSONObject(i)
            NotificationRecord(
                id = o.optString("id", "local_$i"),
                timestampIso = o.optString("timestampIso", ""),
                timestampMs = o.optLong("timestampMs", 0L),
                eventKind = o.optString("eventKind", "progress"),
                title = o.optString("title", ""),
                message = o.optString("message", ""),
                rootCause = o.optString("rootCause", ""),
                resolutionSummary = o.optString("resolutionSummary", ""),
                severity = o.optString("severity", "normal"),
                actionRequired = o.optString("actionRequired", ""),
                sessionId = o.optString("sessionId", "default"),
                sessionName = o.optString("sessionName", "Primary Session"),
                projectName = o.optString("projectName", ""),
                partLabel = o.optString("partLabel", ""),
                fileName = o.optString("fileName", ""),
                fileType = o.optString("fileType", ""),
                lineLabel = o.optString("lineLabel", ""),
                dagNode = o.optString("dagNode", ""),
                activityHeadline = o.optString("activityHeadline", ""),
                stallSource = o.optString("stallSource", ""),
                delaySeconds = o.optInt("delaySeconds", 0),
                downtimeSeconds = o.optInt("downtimeSeconds", 0),
                isTest = o.optBoolean("isTest", false),
                source = o.optString("source", "broadcast")
            )
        }
    }.getOrDefault(emptyList())

    private fun serializeBroadcastSessionJson(d: SessionDetail): String = JSONObject().apply {
        put("sessionId", d.sessionId)
        put("sessionName", d.sessionName)
        put("status", d.status)
        put("isRunning", d.isRunning)
        put("isStalled", d.isStalled)
        put("isHalted", d.isHalted)
        put("severity", d.severity)
        put("haltedNodeLabel", d.haltedNodeLabel)
        put("haltError", d.haltError)
        put("haltActionRequired", d.haltActionRequired)
        put("projectName", d.projectName)
        put("partLabel", d.partLabel)
        put("lineLabel", d.lineLabel)
        put("stallSource", d.stallSource)
        put("stallReason", d.stallReason)
        put("rootCause", d.rootCause)
        put("delaySeconds", d.delaySeconds)
        put("lastResolutionSummary", d.lastResolutionSummary)
        put("mapSummary", d.mapSummary)
        put("activityKind", d.activity.kind)
        put("activityLabel", d.activity.label)
        put("activityHeadline", d.activity.headline)
        put("activityPercent", d.activity.percent)
        put("stageDetail", d.activity.stageDetail)
        put("dagNodeLabel", d.activity.dagNodeLabel)
        put("fileName", d.fileAtLine.fileName)
        put("filePath", d.fileAtLine.filePath)
        put("fileType", d.fileAtLine.typeLabel)
    }.toString()

    private fun serializeStringSetJson(items: Set<String>): String {
        val arr = JSONArray()
        for (s in items) arr.put(s)
        return arr.toString()
    }

    private fun parseStringSetJson(raw: String): Set<String> = runCatching {
        val arr = JSONArray(raw)
        val out = LinkedHashSet<String>()
        for (i in 0 until arr.length()) {
            arr.optString(i, "").takeIf { it.isNotBlank() }?.let { out.add(it) }
        }
        out.toSet()
    }.getOrDefault(emptySet())

    private fun serializePriorityMapJson(map: Map<String, AlertPriority>): String {
        val obj = JSONObject()
        for ((k, v) in map) obj.put(k, v.key)
        return obj.toString()
    }

    private fun parsePriorityMapJson(raw: String): Map<String, AlertPriority> = runCatching {
        val obj = JSONObject(raw)
        val out = LinkedHashMap<String, AlertPriority>()
        val keys = obj.keys()
        while (keys.hasNext()) {
            val k = keys.next()
            val pri = AlertPriority.fromKey(obj.optString(k, ""))
            if (pri != null) out[k] = pri
        }
        out.toMap()
    }.getOrDefault(emptyMap())

    private fun parseBroadcastSessionJson(raw: String): SessionDetail? = runCatching {
        val o = JSONObject(raw)
        val fn = o.optString("fileName", "")
        val ft = o.optString("fileType", "")
        SessionDetail(
            sessionId = o.optString("sessionId", "default"),
            sessionName = o.optString("sessionName", "Primary Session"),
            status = o.optString("status", "IDLE"),
            isRunning = o.optBoolean("isRunning", false),
            isStalled = o.optBoolean("isStalled", false),
            isHalted = o.optBoolean("isHalted", false) || o.optString("status", "").equals("HALTED", ignoreCase = true),
            severity = o.optString("severity", "normal"),
            haltedNodeLabel = o.optString("haltedNodeLabel", ""),
            haltError = o.optString("haltError", ""),
            haltActionRequired = o.optString("haltActionRequired", ""),
            projectName = o.optString("projectName", ""),
            partLabel = o.optString("partLabel", ""),
            lineLabel = o.optString("lineLabel", ""),
            stallSource = o.optString("stallSource", "none"),
            stallReason = o.optString("stallReason", ""),
            rootCause = o.optString("rootCause", ""),
            delaySeconds = o.optDouble("delaySeconds", 0.0),
            lastResolutionSummary = o.optString("lastResolutionSummary", ""),
            mapSummary = o.optString("mapSummary", ""),
            activity = ActivitySnapshot(
                kind = o.optString("activityKind", "IDLE"),
                label = o.optString("activityLabel", "Standby"),
                headline = o.optString("activityHeadline", ""),
                subjectFile = fn,
                percent = o.optInt("activityPercent", 0),
                stageDetail = o.optString("stageDetail", ""),
                dagNodeLabel = o.optString("dagNodeLabel", "Standby")
            ),
            fileAtLine = MappedFileAtLine(
                fileName = fn,
                filePath = o.optString("filePath", fn),
                fileType = ft.substringAfter("·", ft).trim(),
                typeLabel = ft,
                matchSource = "broadcast"
            )
        )
    }.getOrNull()
}
