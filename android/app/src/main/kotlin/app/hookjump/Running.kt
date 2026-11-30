package app.hookjump

import android.content.Context
import android.provider.Settings

/**
 * When hookjump runs, as Open at Login decides on the Mac and Windows: from
 * the moment it is opened until Quit or the phone restarts, or, with "Start
 * with the phone" on, from every start of the phone.
 *
 * Android binds a listener that has notification access at every start of the
 * phone by itself; one bound so while this is off lets go at once (Listener).
 * Kept on the phone apart from what hookjump learns, as the Mac keeps Open at
 * Login in macOS: Delete everything leaves it.
 */
object Running {
    private const val FILE = "running"
    private const val WITH_PHONE = "start_with_phone"
    private const val OPENED_IN_BOOT = "opened_in_boot" // the phone's start count when hookjump was last opened

    fun startsWithPhone(context: Context): Boolean = prefs(context).getBoolean(WITH_PHONE, false)

    fun setStartsWithPhone(context: Context, on: Boolean) {
        prefs(context).edit().putBoolean(WITH_PHONE, on).apply()
    }

    /** hookjump was opened: it may run until Quit or until the phone restarts. */
    fun opened(context: Context) {
        prefs(context).edit().putInt(OPENED_IN_BOOT, boot(context)).apply()
    }

    /** Whether the listener may run now: it starts with the phone, or was opened since the phone started. */
    fun allowed(context: Context): Boolean =
        startsWithPhone(context) || prefs(context).getInt(OPENED_IN_BOOT, -1) == boot(context)

    // Counts the phone's starts (Android 7 and later); hookjump needs Android 8.
    private fun boot(context: Context): Int = Settings.Global.getInt(context.contentResolver, Settings.Global.BOOT_COUNT, 0)

    private fun prefs(context: Context) = context.getSharedPreferences(FILE, Context.MODE_PRIVATE)
}
