package com.matrixcapture.app

import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager
import android.graphics.Color

class MatrixCaptureApp : Application() {

    override fun onCreate() {
        super.onCreate()
        createNotificationChannels()
        com.matrixcapture.app.monitor.MonitorEventStore.initialize(this)
        com.matrixcapture.app.kiosk.KioskManager.initialize(this)
    }

    private fun createNotificationChannels() {
        val notificationManager = getSystemService(NotificationManager::class.java) ?: return
        val recorderChannel = NotificationChannel(
            CHANNEL_ID_RECORDER,
            "MatrixCapture Recorder & Overlay",
            NotificationManager.IMPORTANCE_LOW
        ).apply {
            description = "Foreground screen capture & Pixel phone live scan overlay"
        }
        val alertsChannel = NotificationChannel(
            CHANNEL_ID_ALERTS,
            "Small-Fling Pipeline Stall Alerts",
            NotificationManager.IMPORTANCE_HIGH
        ).apply {
            description = "High-priority alerts when image capture or data-driven DAG steps stall vs _map.md"
            enableVibration(true)
            vibrationPattern = longArrayOf(0, 350, 180, 350, 180, 500)
            enableLights(true)
            lightColor = Color.RED
            setShowBadge(true)
        }
        val statusChannel = NotificationChannel(
            CHANNEL_ID_STATUS,
            "Small-Fling Resolutions & Milestones",
            NotificationManager.IMPORTANCE_DEFAULT
        ).apply {
            description = "Alerts when a stall is resolved, specific issues auto-heal, or parts/bundles finish"
            enableVibration(true)
            vibrationPattern = longArrayOf(0, 120, 80, 120)
            enableLights(true)
            lightColor = Color.GREEN
            setShowBadge(true)
        }
        val progressChannel = NotificationChannel(
            CHANNEL_ID_PROGRESS,
            "Small-Fling Live Process Status",
            NotificationManager.IMPORTANCE_LOW
        ).apply {
            description = "Quiet live progress card showing current project, part, file, line, and DAG stage"
            enableVibration(false)
            setShowBadge(false)
        }
        notificationManager.createNotificationChannel(recorderChannel)
        notificationManager.createNotificationChannel(alertsChannel)
        notificationManager.createNotificationChannel(statusChannel)
        notificationManager.createNotificationChannel(progressChannel)
    }

    companion object {
        const val CHANNEL_ID_RECORDER = "matrix_capture_channel"
        const val CHANNEL_ID_ALERTS = "matrix_capture_stall_alerts"
        const val CHANNEL_ID_STATUS = "matrix_capture_status_resolutions"
        const val CHANNEL_ID_PROGRESS = "matrix_capture_live_progress"
        const val NOTIFICATION_ID_RECORDER = 1001
        const val NOTIFICATION_ID_OVERLAY = 1002
        const val NOTIFICATION_ID_STALL_ALERT = 2002
        const val NOTIFICATION_ID_RESOLUTION = 2003
        const val NOTIFICATION_ID_PROCESS_STATUS = 2004
    }
}
