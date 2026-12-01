package app.hookjump

import android.app.Activity
import android.content.Intent
import android.os.Bundle

/**
 * What opening hookjump does: a jump while Spotify plays a song with a pin or
 * a learned spot, so the side key set to open hookjump works like the Mac's
 * jump key, and the screen otherwise: with nowhere to jump yet, the screen,
 * where a pin can be set, rather than a "No jump" that leaves no way in. The
 * notification opens the screen even while music plays.
 *
 * If hookjump is not running yet (it did not start with the phone, or it was
 * quit), opening it shows the screen, which starts it: the next press jumps.
 */
class LaunchActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val playing = SpotifyTurntable(this).read()?.playing == true
        if (!(playing && Listener.connected && Listener.canJump && Listener.jump(this))) {
            startActivity(Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        }
        finish()
    }
}
