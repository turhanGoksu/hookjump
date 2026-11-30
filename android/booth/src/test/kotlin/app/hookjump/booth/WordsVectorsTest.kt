package app.hookjump.booth

import app.hookjump.core.Favorite
import app.hookjump.core.JumpResult
import app.hookjump.core.Pin
import app.hookjump.core.Status
import app.hookjump.player.Landing
import app.hookjump.player.Reading
import java.io.File
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.boolean
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.DynamicTest
import org.junit.jupiter.api.TestFactory

private val SONG = Reading(0, "spotify:track:1", "Sorma", "Pinhani", 279267, true, 61000)

/**
 * What hookjump says, against spec/vectors/words.json: the same words as the
 * Mac (tests/test_words_vectors.py) and Windows say.
 */
class WordsVectorsTest {
    @TestFactory
    fun words(): List<DynamicTest> {
        val dir = File(System.getProperty("spec.vectors") ?: error("spec.vectors is not set"))
        val cases = Json.parseToJsonElement(File(dir, "words.json").readText()).jsonObject.getValue("cases").jsonArray
        return cases.map { it.jsonObject }.map { case ->
            DynamicTest.dynamicTest(case.getValue("name").jsonPrimitive.content) {
                assertEquals(expected(case.getValue("expected")), say(case))
            }
        }
    }

    /** The expected answer as plain Kotlin: a sentence, a list of lines, a label and detail, or null. */
    private fun expected(json: JsonElement): Any? = when (json) {
        is JsonNull -> null
        is JsonPrimitive -> json.content
        is JsonArray -> json.map { it.jsonPrimitive.content }
        is JsonObject -> json.mapValues { it.value.jsonPrimitive.content }
    }

    private fun say(case: JsonObject): Any? = when (val kind = case.text("say")) {
        "clock" -> clock(case.long("ms")!!)
        "jump" -> {
            val status = Status.entries.first { it.value == case.text("status") }
            val landing = case.textOrNull("landing")?.let { Landing.valueOf(it.uppercase()) }
            describeJump(Jumped(JumpResult(status, case.long("target_ms")), landing))
        }
        "pin" -> describePin(case.long("pinned_ms"), case.flag("exact"))
        "remove_pin" -> describeUnpin(case.flag("done"))
        "forget_song" -> describeForget(case.flag("done"))
        "forget_learned" -> describeForgetLearned(case.flag("every_song"))
        "ignore" -> describeIgnore(case.flag("done"))
        "track_again" -> describeTrackAgain(case.flag("done"))
        "pause" -> describePause(case.flag("paused"))
        "delete_everything" -> FORGOT_EVERYTHING
        "typed_time" -> typedTimeProblem(case.long("ms"), case.long("duration_ms")!!)
        "song_changed" -> SONG_CHANGED
        "hook" -> {
            val chart = chartFor(SONG, pin(case), favorite(case), emptyList(), case.flag("ignored"), case.flag("learning_paused"))!!
            mapOf("label" to chart.hookLabel, "detail" to chart.hookDetail)
        }
        "record" -> describeRecord(
            Record("Sorma", "Pinhani", pin(case), favorite(case), case.int("seeks"), case.int("listens"), case.flag("ignored")),
        )
        else -> error("no sentence called $kind")
    }

    private fun pin(case: JsonObject): Pin? = case.objectOrNull("pin")?.let { Pin(it.long("at_ms")!!, it.flag("typed")) }

    private fun favorite(case: JsonObject): Favorite? =
        case.objectOrNull("favorite")?.let { Favorite(it.long("target_ms")!!, it.int("points"), it.int("listens")) }

    private fun JsonObject.textOrNull(key: String): String? = (this[key] as? JsonPrimitive)?.takeUnless { it is JsonNull }?.content
    private fun JsonObject.text(key: String): String = textOrNull(key) ?: error("$key is missing")
    private fun JsonObject.long(key: String): Long? = (this[key] as? JsonPrimitive)?.takeUnless { it is JsonNull }?.long
    private fun JsonObject.int(key: String): Int = getValue(key).jsonPrimitive.int
    private fun JsonObject.flag(key: String): Boolean = getValue(key).jsonPrimitive.boolean
    private fun JsonObject.objectOrNull(key: String): JsonObject? = this[key] as? JsonObject
}
