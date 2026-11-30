package app.hookjump

import android.content.ComponentName
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.service.notification.NotificationListenerService
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.mutableStateOf
import app.hookjump.booth.Chart
import app.hookjump.booth.FORGOT_EVERYTHING
import app.hookjump.booth.NO_SONG
import app.hookjump.booth.Record
import app.hookjump.booth.SONG_CHANGED
import app.hookjump.booth.describeForget
import app.hookjump.booth.describeForgetLearned
import app.hookjump.booth.describeIgnore
import app.hookjump.booth.describePause
import app.hookjump.booth.describePin
import app.hookjump.booth.describeTrackAgain

/** The screen: the playing song as a fishing line, with Jump and Pin. */
class MainActivity : ComponentActivity() {
    private val access = mutableStateOf(false)
    private val startsWithPhone = mutableStateOf(false)
    private val chart = mutableStateOf<Chart?>(null)
    private val records = mutableStateOf<List<Record>>(emptyList())
    private val handler = Handler(Looper.getMainLooper())

    // The listener holds what was learned; ask it for the chart now and then.
    private val refresh = object : Runnable {
        override fun run() {
            Listener.chart { chart.value = it }
            handler.postDelayed(this, REFRESH_MS)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        // The sea runs under the system bars, so their icons must be dark:
        // Android 15 and later draw every app under them, and the theme's
        // light icons were hard to read on the sea. (The ink is only for a
        // navigation bar that cannot have dark icons: none from Android 8.)
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.light(Color.TRANSPARENT, Color.TRANSPARENT),
            navigationBarStyle = SystemBarStyle.light(FOAM_SCRIM, INK),
        )
        super.onCreate(savedInstanceState)
        setContent {
            FishingLineScreen(
                access = access.value,
                chart = chart.value,
                onOpenAccess = { startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)) },
                onJump = { Listener.jump(this) },
                onPin = { Listener.pin(this) },
                onUnpin = { Listener.unpin(this) },
                onSong = { SpotifyTurntable(this).control(it) },
                onRequest = ::handle,
                records = records.value,
                onLoadRecords = { Listener.records { records.value = it } },
                startsWithPhone = startsWithPhone.value,
                onStartWithPhone = { on ->
                    Running.setStartsWithPhone(this, on)
                    startsWithPhone.value = on
                },
            )
        }
    }

    override fun onResume() {
        super.onResume()
        Running.opened(this) // so the listener runs, until Quit or the phone restarts
        startsWithPhone.value = Running.startsWithPhone(this)
        access.value = hasAccess()
        if (access.value && !Listener.connected) {
            // After Quit, or a start of the phone it does not start with, the
            // system keeps the listener unbound until asked, or holds it
            // bound but idle: then it is started here.
            val listener = ComponentName(this, Listener::class.java)
            NotificationListenerService.requestRebind(listener)
            if (!Listener.wake()) {
                // After a force stop or cleared data Android does not bind the
                // listener again by itself, even with access on. Turning the
                // service off and on tells it the app changed, and it binds again.
                for (state in listOf(PackageManager.COMPONENT_ENABLED_STATE_DISABLED, PackageManager.COMPONENT_ENABLED_STATE_ENABLED)) {
                    packageManager.setComponentEnabledSetting(listener, state, PackageManager.DONT_KILL_APP)
                }
            }
        }
        if (Build.VERSION.SDK_INT >= 33 &&
            checkSelfPermission("android.permission.POST_NOTIFICATIONS") != PackageManager.PERMISSION_GRANTED
        ) {
            requestPermissions(arrayOf("android.permission.POST_NOTIFICATIONS"), 1)
        }
        handler.post(refresh)
    }

    override fun onPause() {
        super.onPause()
        handler.removeCallbacks(refresh)
    }

    @Deprecated("Still the way to hear back from requestPermissions in a ComponentActivity without AndroidX activity results")
    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<String>, grantResults: IntArray) {
        @Suppress("DEPRECATION")
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        Listener.refresh(this) // the notification can show now
    }

    private fun handle(request: Request) {
        Listener.act(this) { booth ->
            when (request) {
                is Request.PinAt -> booth.pinAt(request.ms, request.exact, request.forTrack).let {
                    if (it.songChanged) SONG_CHANGED else describePin(it.pin?.atMs, request.exact)
                }
                Request.ForgetLearned -> if (booth.forgetLearnedFromSong()) describeForgetLearned(everySong = false) else NO_SONG
                Request.ForgetAllLearned -> describeForgetLearned(everySong = true).also { booth.forgetAllLearned() }
                Request.ForgetSong -> describeForget(booth.forgetSong())
                Request.IgnoreSong -> describeIgnore(booth.ignoreSong())
                Request.TrackAgain -> describeTrackAgain(booth.trackSongAgain())
                is Request.PauseLearning -> describePause(request.paused).also { booth.setLearningPaused(request.paused) }
                Request.ForgetEverything -> FORGOT_EVERYTHING.also { booth.forgetEverything() }
            }
        }
        Listener.chart { chart.value = it } // after the change, on the same thread
    }

    private fun hasAccess(): Boolean {
        val enabled = Settings.Secure.getString(contentResolver, "enabled_notification_listeners") ?: return false
        return ComponentName(this, Listener::class.java).flattenToString() in enabled.split(':')
    }

    companion object {
        const val REFRESH_MS = 1000L
        private val FOAM_SCRIM = Color.argb(0xE6, 0xF4, 0xF8, 0xF6) // the screen's Foam, nearly opaque
        private val INK = Color.rgb(0x12, 0x30, 0x4A) // the screen's Ink
    }
}
