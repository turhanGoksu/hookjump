package app.hookjump.booth

import androidx.sqlite.driver.bundled.BundledSQLiteDriver
import app.hookjump.core.Pin
import app.hookjump.core.PlaybackSample
import app.hookjump.core.SeekEvent
import app.hookjump.core.Status
import app.hookjump.player.FakeTurntable
import app.hookjump.player.Landing
import app.hookjump.player.Reading
import app.hookjump.storage.Store
import java.io.File
import org.junit.jupiter.api.AfterEach
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir

private const val HOUR_MS = 60 * 60 * 1000L
private const val DAY_MS = 24 * HOUR_MS
private val REWIND = listOf(130000L, 131000, 105000, 106000) // one rewind to 1:45

/** The booth, end to end on a fake turntable and a real store. */
class BoothTest {
    @TempDir
    lateinit var dir: File
    private val driver = BundledSQLiteDriver()
    private lateinit var path: String
    private lateinit var store: Store
    private val player = FakeTurntable("a", 30000)
    private var now = 1_700_000_000_000L
    private lateinit var booth: Booth
    private var jumped: Jumped? = null

    @BeforeEach
    fun open() {
        path = File(dir, "hookjump.db").path
        store = Store(driver, path)
        booth = Booth(store, player) { now }
    }

    @AfterEach
    fun close() = store.close()

    /** The player reports [track] at each of these positions, one second apart. */
    private fun play(track: String?, positions: List<Long>) {
        player.track = track
        for (position in positions) report(position)
    }

    /** One report, as Spotify on Android sends when something changes. */
    private fun report(positionMs: Long, playing: Boolean = true) {
        player.positionMs = positionMs
        player.playing = playing
        player.atMs = now
        booth.heard()
        now += 1000
    }

    /** Spotify confirms a move a moment later. */
    private fun confirm() {
        player.atMs = now + 150
        booth.heard()
    }

    private fun jump() = booth.jump { jumped = it }

    private fun samples(track: String) = driver.open(path).use { db ->
        db.prepare("SELECT COUNT(*) FROM samples WHERE track_id = ?").use { it.bindText(1, track); it.step(); it.getLong(0) }
    }

    @Test
    fun `a rewind is learned when the track changes`() {
        play("a", REWIND)
        assertEquals(emptyList<SeekEvent>(), store.seeks("a")) // the listen is still going on
        play("b", listOf(5000))
        assertEquals(listOf(105000L), store.seeks("a").map { it.toMs })
    }

    @Test
    fun `a skip right after a track starts is not lost`() {
        play("a", listOf(10000))
        play("b", listOf(0, 60000, 61000))
        play("c", listOf(0))
        assertEquals(listOf(60000L), store.seeks("b").map { it.toMs })
    }

    @Test
    fun `moves taken in late each count, at their own moments`() {
        // HyperOS held hookjump back: a skip and a rewind 2 s apart are taken
        // in together, seconds later, each report as it was said.
        val start = now
        now = start + 10000
        for ((atMs, positionMs) in listOf(0L to 0L, 3000L to 130000L, 5000L to 105000L)) {
            booth.heard(Reading(start + atMs, "a", "Title", "Artist", 240000, true, positionMs))
        }
        play("b", listOf(0))
        assertEquals(listOf(130000L, 105000L), store.seeks("a").map { it.toMs })
    }

    @Test
    fun `sparse reports, as on Android, still learn a rewind at its moment`() {
        report(30000) // playing from 0:30, then nothing for 70 s
        now += 69000
        report(60000) // rewound to 1:00 from 1:40
        now += 20000
        play("b", listOf(0))
        assertEquals(listOf(SeekEvent("a", 1, 99999, 60000)), store.seeks("a"))
    }

    @Test
    fun `nothing known is no data and nothing moves`() {
        play("a", listOf(30000))
        jump()
        assertEquals(Jumped(app.hookjump.core.JumpResult(Status.NO_DATA), null), jumped)
        assertEquals(0, player.places)
        assertFalse(booth.spotKnown())
    }

    @Test
    fun `two listens teach the favorite, and the jump lands when Spotify confirms`() {
        repeat(2) {
            play("a", REWIND)
            play("b", listOf(5000, 6000))
        }
        play("a", listOf(30000))
        assertTrue(booth.spotKnown())
        jump()
        assertNull(jumped) // waiting for Spotify
        confirm()
        assertEquals(Status.PERSONAL, jumped!!.result.status)
        assertEquals(103500L, jumped!!.result.targetMs)
        assertEquals(Landing.LANDED, jumped!!.landing)
        assertEquals(103500L, player.positionMs)
    }

    @Test
    fun `a pin wins and its jump is never learned`() {
        play("a", listOf(50000))
        assertEquals(Pin(51000, typed = false), booth.pin().pin) // a second has passed since the report
        play("a", listOf(80000)) // a seek, but the pin will win
        jump()
        confirm()
        assertEquals(Pin(51000, false), store.pin("a"))
        assertEquals(49500L, player.positionMs) // 1.5 s before the pin
        assertEquals(Landing.LANDED, jumped!!.landing)
        play("a", listOf(49500 + 1000L))
        play("b", listOf(0))
        assertEquals(listOf(80000L), store.seeks("a").map { it.toMs }) // the listener's seek only
    }

    @Test
    fun `a pin counts the time since the last report only while playing`() {
        report(60000)
        now += 4000
        assertEquals(65000L, booth.pin().pin!!.atMs) // the report was 5 s ago
        report(70000, playing = false)
        now += 4000
        assertEquals(70000L, booth.pin().pin!!.atMs)
    }

    @Test
    fun `the decision tells what a jump would do, without moving`() {
        assertEquals(Status.PLAYER_UNAVAILABLE, booth.decision().status) // nothing heard yet
        play("a", listOf(30000))
        assertEquals(Status.NO_DATA, booth.decision().status)
        booth.pinAt(83000)
        assertEquals(app.hookjump.core.JumpResult(Status.PINNED, 83000), booth.decision())
        assertEquals(0, player.places)
    }

    @Test
    fun `the chart shows what was learned on the playing song`() {
        assertNull(booth.chart()) // nothing heard yet
        repeat(2) {
            play("a", REWIND)
            play("b", listOf(5000, 6000))
        }
        play("a", listOf(30000))
        val chart = booth.chart()!!
        assertEquals(105000L, chart.hookMs)
        assertEquals(listOf(105000L, 105000L), chart.rewinds)
    }

    @Test
    fun `a removed pin gives the jump back to what was learned`() {
        repeat(2) {
            play("a", REWIND)
            play("b", listOf(5000, 6000))
        }
        play("a", listOf(30000))
        booth.pinAt(60000)
        assertEquals(Status.PINNED, booth.decision().status)
        assertTrue(booth.unpin())
        assertNull(store.pin("a"))
        assertEquals(app.hookjump.core.JumpResult(Status.PERSONAL, 103500), booth.decision())
        assertFalse(booth.unpin()) // nothing left to remove
    }

    @Test
    fun `forgetting the song keeps the others`() {
        repeat(2) {
            play("a", REWIND)
            play("b", REWIND)
        }
        play("a", listOf(30000))
        booth.pinAt(60000)
        assertTrue(booth.forgetSong())
        assertNull(store.pin("a"))
        assertEquals(emptyList<SeekEvent>(), store.seeks("a"))
        assertEquals(2, store.seeks("b").size)
    }

    @Test
    fun `forgetting what was learned keeps the pin and learns again`() {
        repeat(2) {
            play("a", REWIND)
            play("b", REWIND)
        }
        play("a", listOf(30000))
        assertEquals(app.hookjump.core.JumpResult(Status.PERSONAL, 103500), booth.decision())
        assertTrue(booth.forgetLearnedFromSong())
        assertEquals(app.hookjump.core.JumpResult(Status.NO_DATA), booth.decision()) // the learned spot is gone
        assertEquals(2, store.seeks("b").size) // the other song keeps what it taught

        booth.pinAt(60000)
        assertTrue(booth.forgetLearnedFromSong())
        assertEquals(Pin(60000, typed = true), store.pin("a")) // a pin is a choice, not learning
        booth.unpin()
        play("b", listOf(5000)) // a's listen ends: learned again from here on
        play("a", REWIND)
        play("b", listOf(5000))
        assertTrue(store.seeks("a").isNotEmpty())
    }

    @Test
    fun `forgetting all that was learned keeps every pin`() {
        repeat(2) {
            play("a", REWIND)
            play("b", REWIND)
        }
        booth.pinAt(1000) // b
        booth.forgetAllLearned()
        assertEquals(emptyList<SeekEvent>(), store.seeks("a"))
        assertEquals(emptyList<SeekEvent>(), store.seeks("b"))
        assertEquals(Pin(1000, typed = true), store.pin("b"))
    }

    @Test
    fun `an ignored song keeps its pin, learns nothing, and can be tracked again`() {
        play("a", REWIND)
        play("b", listOf(5000))
        play("a", listOf(30000))
        booth.pinAt(60000)
        assertTrue(booth.ignoreSong())
        val chart = booth.chart()!!
        assertTrue(chart.ignored)
        assertEquals(60000L, chart.hookMs) // the pin stays
        assertEquals(emptyList<SeekEvent>(), store.seeks("a"))
        play("a", REWIND)
        play("b", listOf(5000))
        assertEquals(emptyList<SeekEvent>(), store.seeks("a")) // nothing learned while ignored
        play("a", listOf(30000))
        assertTrue(booth.trackSongAgain())
        assertFalse(booth.chart()!!.ignored)
    }

    @Test
    fun `paused learning shows on the chart and learns nothing`() {
        booth.setLearningPaused(true)
        play("a", REWIND)
        play("b", listOf(5000))
        assertEquals(emptyList<SeekEvent>(), store.seeks("a"))
        assertTrue(booth.chart()!!.learningPaused)
        booth.setLearningPaused(false)
        assertFalse(booth.chart()!!.learningPaused)
    }

    @Test
    fun `forgetting everything leaves nothing`() {
        repeat(2) {
            play("a", REWIND)
            play("b", REWIND)
        }
        booth.pinAt(1000)
        booth.setLearningPaused(true)
        booth.forgetEverything()
        assertNull(store.pin("b"))
        assertEquals(emptyList<SeekEvent>(), store.seeks("a"))
        assertFalse(store.learningPaused())
    }

    @Test
    fun `the logbook acts on the song on screen, even when the player stops listing it`() {
        // Spotify can drop a long-paused session from the active ones without
        // a word; the screen still shows that song, and the logbook acts on it.
        play("a", listOf(30000))
        player.running = false // no report: booth.heard() is not called
        assertTrue(booth.ignoreSong())
        assertTrue(store.isIgnored("a"))
        assertEquals(Pin(60000, typed = true), booth.pinAt(60000).pin)
        assertTrue(booth.unpin())
    }

    @Test
    fun `with nothing playing the logbook has no song to act on`() {
        player.running = false
        booth.heard()
        assertFalse(booth.forgetSong())
        assertFalse(booth.forgetLearnedFromSong())
        assertFalse(booth.ignoreSong())
        assertFalse(booth.trackSongAgain())
    }

    @Test
    fun `the booth names songs only once something is kept`() {
        play("a", REWIND) // a rewind: a's listen is learned when b starts
        play("b", listOf(5000, 6000)) // only listened to
        play("c", listOf(1000))
        assertEquals(listOf("Title"), booth.records().map { it.title })
        booth.pin() // c, pinned while it plays
        assertEquals(2, booth.records().size)
        assertEquals(setOf("a", "c"), store.kept().map { it.trackId }.toSet())
    }

    @Test
    fun `records tell what is kept about each song`() {
        repeat(2) {
            play("a", REWIND)
            play("b", listOf(5000, 6000))
        }
        play("c", listOf(1000))
        booth.ignoreSong()
        val (a, c) = booth.records().sortedBy { it.ignored }
        assertEquals(Triple(2, 2, 105000L), Triple(a.seeks, a.listens, a.favorite?.targetMs))
        assertTrue(c.ignored)
    }

    @Test
    fun `a typed pin is exact`() {
        play("a", listOf(30000))
        assertEquals(Pin(83000, typed = true), booth.pinAt(83000).pin)
        jump()
        confirm()
        assertEquals(83000L, player.positionMs)
    }

    @Test
    fun `a time typed for a song that has changed is not pinned`() {
        play("a", listOf(30000))
        play("b", listOf(1000)) // the song changed while the time was typed
        val pinned = booth.pinAt(83000, forTrack = "a")
        assertEquals(Pinned(null, songChanged = true), pinned)
        assertNull(store.pin("a"))
        assertNull(store.pin("b"))
        assertEquals(Pin(83000, typed = true), booth.pinAt(83000, forTrack = "b").pin)
    }

    @Test
    fun `a jump Spotify ignores twice is reported as slipped`() {
        play("a", listOf(30000))
        booth.pinAt(83000)
        player.ignores = 2
        jump()
        confirm()
        confirm()
        assertEquals(Landing.SLIPPED, jumped!!.landing)
        assertEquals(2, player.places)
    }

    @Test
    fun `with Spotify closed nothing happens and it says so`() {
        player.running = false
        booth.heard()
        jump()
        assertEquals(Status.PLAYER_UNAVAILABLE, jumped!!.result.status)
        assertNull(jumped!!.landing)
        assertNull(booth.pin().pin)
        assertNull(booth.pinAt(1000).pin)
        assertEquals(0, player.places)
    }

    @Test
    fun `leftovers of the last run are learned at start`() {
        listOf(130000L, 131000, 105000, 106000).forEachIndexed { i, position ->
            store.addSample(PlaybackSample(now + i * 1000, "a", true, position))
        }
        Booth(store, player) { now }
        assertEquals(listOf(105000L), store.seeks("a").map { it.toMs })
    }

    @Test
    fun `old samples are purged once an hour`() {
        val old = now - 8 * DAY_MS
        store.addSample(PlaybackSample(old, "x", true, 1000))
        store.process()
        booth.heard() // the first report purges
        assertEquals(0L, samples("x"))
        store.addSample(PlaybackSample(old, "y", true, 1000))
        store.process()
        now += HOUR_MS - 2000
        booth.heard()
        assertEquals(1L, samples("y")) // not within the hour
        now += 2000
        booth.heard()
        assertEquals(0L, samples("y"))
    }
}
