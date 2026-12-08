package com.matrixcapture.app.kiosk

import android.annotation.SuppressLint
import android.content.Intent
import android.os.Bundle
import android.util.Log
import android.view.KeyEvent
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.LockOpen
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat

private object KioskPalette {
    val BgCanvas = Color(0xFF0B0E14)
    val BgCard = Color(0xFF111620)
    val BgInset = Color(0xFF0E131B)
    val BorderSubtle = Color(0xFF1E2633)
    val BorderStrong = Color(0xFF2B3547)
    val TextPrimary = Color(0xFFE6EDF3)
    val TextSecondary = Color(0xFF94A3B8)
    val AccentEmerald = Color(0xFF34D399)
    val AccentEmeraldContainer = Color(0xFF1F6F50)
    val AccentSky = Color(0xFF60A5FA)
    val AccentAmber = Color(0xFFFBBF24)
    val AccentRose = Color(0xFFFB7185)
    val BorderRose = Color(0xFFBE3455)
}

/**
 * Dedicated Activity designed for external presentation displays in Kiosk Mode.
 * Enforces:
 * - FLAG_KEEP_SCREEN_ON
 * - Fullscreen immersive sticky bars (WindowInsetsControllerCompat)
 * - Hardware key interception (Alt+Tab, Meta/Super, Esc, App Switch)
 * - COSU Lock Task Mode execution
 */
class KioskPresentationActivity : ComponentActivity() {

    private var suppressHotkeys = true
    private var targetPackage by mutableStateOf<String?>(null)
    private var displayId by mutableIntStateOf(-1)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        KioskManager.setKioskActivity(this)

        // 1. Keep Screen On
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)

        // 2. Fullscreen Immersive Sticky Flags
        setupImmersiveFullscreen()

        // 3. Extract Intent extras
        applyIntentExtras(intent)

        Log.i(TAG, "KioskPresentationActivity created: displayId=$displayId, targetPackage=$targetPackage, suppressHotkeys=$suppressHotkeys")

        // 4. Enter Lock Task Mode
        try {
            startLockTask()
            Log.i(TAG, "startLockTask() initiated successfully")
        } catch (e: Exception) {
            Log.w(TAG, "startLockTask() could not be started immediately: ${e.message}")
        }

        setContent {
            KioskPresentationScreen(
                displayId = displayId,
                targetPackage = targetPackage ?: packageName,
                isDeviceOwner = KioskAdminReceiver.isDeviceOwner(this),
                onLaunchTarget = { launchTargetApp() },
                onReleaseLock = {
                    KioskManager.releaseLock(this)
                    finish()
                }
            )
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        applyIntentExtras(intent)
    }

    private fun applyIntentExtras(source: Intent?) {
        if (source == null) return
        targetPackage = source.getStringExtra(EXTRA_TARGET_PACKAGE)
        displayId = source.getIntExtra(EXTRA_DISPLAY_ID, -1)
        suppressHotkeys = source.getBooleanExtra(EXTRA_SUPPRESS_HOTKEYS, true)
    }

    override fun onResume() {
        super.onResume()
        setupImmersiveFullscreen()
        try {
            startLockTask()
        } catch (e: Exception) {
            Log.d(TAG, "Lock task check in onResume: ${e.message}")
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        KioskManager.setKioskActivity(null)
    }

    private fun setupImmersiveFullscreen() {
        WindowCompat.setDecorFitsSystemWindows(window, false)
        val controller = WindowCompat.getInsetsController(window, window.decorView)
        controller.hide(WindowInsetsCompat.Type.systemBars())
        controller.systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
    }

    /**
     * Peripheral & Hardware Input Interception:
     * Swallows unhandled hardware keys (KEYCODE_ESCAPE, KEYCODE_WINDOW, KEYCODE_APP_SWITCH, KEYCODE_TAB with modifiers)
     * while preserving necessary application inputs.
     */
    @SuppressLint("RestrictedApi")
    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        if (suppressHotkeys) {
            val keyCode = event.keyCode
            val isAlt = event.isAltPressed
            val isMeta = event.isMetaPressed
            val isCtrl = event.isCtrlPressed

            // Intercept Alt+Tab, Meta+Tab, Ctrl+Tab
            if (keyCode == KeyEvent.KEYCODE_TAB && (isAlt || isMeta || isCtrl)) {
                Log.d(TAG, "Swallowed global navigation key: TAB with modifiers")
                return true
            }

            // Intercept Meta / Windows / Super Key
            if (keyCode == KeyEvent.KEYCODE_WINDOW || keyCode == KeyEvent.KEYCODE_META_LEFT || keyCode == KeyEvent.KEYCODE_META_RIGHT) {
                Log.d(TAG, "Swallowed Meta/Super Windows key")
                return true
            }

            // Intercept Escape key
            if (keyCode == KeyEvent.KEYCODE_ESCAPE) {
                Log.d(TAG, "Swallowed Escape key")
                return true
            }

            // Intercept App Switch (Recent Apps) & Home
            if (keyCode == KeyEvent.KEYCODE_APP_SWITCH || keyCode == KeyEvent.KEYCODE_ALL_APPS) {
                Log.d(TAG, "Swallowed App Switch key")
                return true
            }

            // Intercept Taskbar / Launcher shortcuts
            if (isMeta || (isAlt && keyCode == KeyEvent.KEYCODE_SPACE)) {
                Log.d(TAG, "Swallowed launcher shortcut key")
                return true
            }
        }

        return super.dispatchKeyEvent(event)
    }

    private fun launchTargetApp() {
        val pkg = targetPackage ?: return
        if (pkg != packageName) {
            val launchIntent = packageManager.getLaunchIntentForPackage(pkg)
            if (launchIntent != null) {
                launchIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                startActivity(launchIntent)
            }
        }
    }

    companion object {
        private const val TAG = "KioskPresentationActivity"
        const val EXTRA_TARGET_PACKAGE = "extra_target_package"
        const val EXTRA_DISPLAY_ID = "extra_display_id"
        const val EXTRA_SUPPRESS_HOTKEYS = "extra_suppress_hotkeys"
    }
}

@Composable
fun KioskPresentationScreen(
    displayId: Int,
    targetPackage: String,
    isDeviceOwner: Boolean,
    onLaunchTarget: () -> Unit,
    onReleaseLock: () -> Unit
) {
    Surface(
        modifier = Modifier.fillMaxSize(),
        color = KioskPalette.BgCanvas
    ) {
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(32.dp),
            contentAlignment = Alignment.Center
        ) {
            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(20.dp),
                modifier = Modifier
                    .widthIn(max = 640.dp)
                    .background(KioskPalette.BgCard, RoundedCornerShape(16.dp))
                    .border(1.dp, KioskPalette.BorderStrong, RoundedCornerShape(16.dp))
                    .padding(28.dp)
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    Box(
                        modifier = Modifier
                            .size(10.dp)
                            .background(KioskPalette.AccentEmerald, CircleShape)
                    )
                    Text(
                        text = "SECURE EXTERNAL KIOSK MODE",
                        color = KioskPalette.AccentEmerald,
                        fontWeight = FontWeight.SemiBold,
                        fontFamily = FontFamily.Monospace,
                        fontSize = 16.sp,
                        letterSpacing = 0.8.sp
                    )
                }

                HorizontalDivider(color = KioskPalette.BorderSubtle)

                Column(
                    verticalArrangement = Arrangement.spacedBy(16.dp),
                    modifier = Modifier
                        .fillMaxWidth()
                        .background(KioskPalette.BgInset, RoundedCornerShape(12.dp))
                        .border(1.dp, KioskPalette.BorderSubtle, RoundedCornerShape(12.dp))
                        .padding(18.dp)
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            Text("TARGET DISPLAY", color = KioskPalette.TextSecondary, fontSize = 11.sp, fontWeight = FontWeight.SemiBold)
                            Text("Display #$displayId (External Monitor)", color = KioskPalette.TextPrimary, fontSize = 14.sp, fontWeight = FontWeight.Medium)
                        }
                        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            Text("LOCKED PACKAGE", color = KioskPalette.TextSecondary, fontSize = 11.sp, fontWeight = FontWeight.SemiBold)
                            Text(targetPackage, color = KioskPalette.AccentSky, fontSize = 14.sp, fontFamily = FontFamily.Monospace)
                        }
                    }

                    HorizontalDivider(color = KioskPalette.BorderSubtle)

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            Text("SECURITY CONTEXT", color = KioskPalette.TextSecondary, fontSize = 11.sp, fontWeight = FontWeight.SemiBold)
                            Text(
                                if (isDeviceOwner) "Device Owner (Full COSU)" else "Lock Task (Pinned App)",
                                color = KioskPalette.AccentEmerald,
                                fontSize = 13.sp
                            )
                        }
                        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            Text("PERIPHERAL STATUS", color = KioskPalette.TextSecondary, fontSize = 11.sp, fontWeight = FontWeight.SemiBold)
                            Text("Alt+Tab / Meta / Esc Intercepted", color = KioskPalette.AccentAmber, fontSize = 13.sp)
                        }
                    }
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    Button(
                        onClick = onLaunchTarget,
                        colors = ButtonDefaults.buttonColors(
                            containerColor = KioskPalette.AccentEmeraldContainer,
                            contentColor = KioskPalette.TextPrimary
                        ),
                        modifier = Modifier
                            .weight(1f)
                            .height(44.dp),
                        shape = RoundedCornerShape(10.dp)
                    ) {
                        Icon(Icons.Default.PlayArrow, contentDescription = null, modifier = Modifier.size(18.dp))
                        Spacer(modifier = Modifier.width(8.dp))
                        Text("FOCUS TARGET APP", fontWeight = FontWeight.SemiBold)
                    }

                    OutlinedButton(
                        onClick = onReleaseLock,
                        colors = ButtonDefaults.outlinedButtonColors(contentColor = KioskPalette.AccentRose),
                        modifier = Modifier.height(44.dp),
                        border = BorderStroke(1.dp, KioskPalette.BorderRose),
                        shape = RoundedCornerShape(10.dp)
                    ) {
                        Icon(Icons.Default.LockOpen, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(modifier = Modifier.width(6.dp))
                        Text("EMERGENCY EXIT", fontWeight = FontWeight.SemiBold)
                    }
                }
            }
        }
    }
}
