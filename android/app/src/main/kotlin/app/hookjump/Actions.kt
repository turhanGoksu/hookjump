package app.hookjump

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/** The notification's Jump, Pin and Quit buttons. */
class Actions : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        when (intent.action) {
            JUMP -> Listener.jump(context)
            PIN -> Listener.pin(context)
            QUIT -> Listener.quit(context)
        }
    }

    companion object {
        const val JUMP = "app.hookjump.JUMP"
        const val PIN = "app.hookjump.PIN"
        const val QUIT = "app.hookjump.QUIT"
    }
}
