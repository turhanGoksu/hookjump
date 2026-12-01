using System;
using System.Linq;
using System.Text.Json.Nodes;
using Hookjump.Core;
using Hookjump.Core.Tests;
using Hookjump.Player;
using Xunit;

namespace Hookjump.Tests;

/// <summary>
/// What hookjump says, against spec/vectors/words.json: the same words as the
/// Mac (tests/test_words_vectors.py) and the phone (WordsVectorsTest.kt) say.
/// </summary>
public class WordsVectorsTest
{
    private static readonly Reading Song = new(0, "spotify:track:1", "Sorma", "Pinhani", 279267, true, 61000);

    public static TheoryData<VectorCase> Cases => SpecVectors.Cases("words.json");

    [Theory]
    [MemberData(nameof(Cases))]
    public void Words(VectorCase @case) =>
        Assert.Equal(SpecVectors.Canonical(@case.Data["expected"]), SpecVectors.Canonical(Say(@case.Data)));

    private static JsonNode? Say(JsonObject data) => (string)data["say"]! switch
    {
        "clock" => Hookjump.Words.Clock((long)data["ms"]!),
        "jump" => Hookjump.Words.DescribeJump(new Jumped(
            new JumpResult(Enum.GetValues<Status>().Single(s => s.Value() == (string)data["status"]!), (long?)data["target_ms"]),
            data["landing"] is { } landing ? Enum.Parse<Landing>(((string)landing!).Replace("_", ""), ignoreCase: true) : null)),
        "pin" => Hookjump.Words.DescribePin((long?)data["pinned_ms"], (bool)data["exact"]!),
        "remove_pin" => Hookjump.Words.DescribeUnpin((bool)data["done"]!),
        "forget_song" => Hookjump.Words.DescribeForget((bool)data["done"]!),
        "forget_learned" => (bool)data["every_song"]! ? Hookjump.Words.ForgotAllLearned : Hookjump.Words.DescribeForgetLearned(true),
        "ignore" => Hookjump.Words.DescribeIgnore((bool)data["done"]!),
        "track_again" => Hookjump.Words.DescribeTrackAgain((bool)data["done"]!),
        "pause" => Hookjump.Words.DescribePause((bool)data["paused"]!),
        "delete_everything" => Hookjump.Words.ForgotEverything,
        "typed_time" => Hookjump.Words.TypedTimeProblem((long?)data["ms"], (long)data["duration_ms"]!),
        "song_changed" => Hookjump.Words.SongChangedBeforePin,
        "hook" => Hook(data),
        "record" => new JsonArray(Hookjump.Words.DescribeRecord(new Record(
            "Sorma", "Pinhani", Pin(data), Favorite(data), (int)data["seeks"]!, (int)data["listens"]!, (bool)data["ignored"]!))
            .Select(line => (JsonNode)line).ToArray()),
        var kind => throw new InvalidOperationException($"no sentence called {kind}"),
    };

    private static JsonObject Hook(JsonObject data)
    {
        var chart = Chart.For(Song, Pin(data), Favorite(data), [], (bool)data["ignored"]!, (bool)data["learning_paused"]!)!;
        return new JsonObject { ["label"] = chart.HookLabel, ["detail"] = chart.HookDetail };
    }

    private static Pin? Pin(JsonObject data) =>
        data["pin"] is JsonObject pin ? new Pin((long)pin["at_ms"]!, (bool)pin["typed"]!) : null;

    private static Favorite? Favorite(JsonObject data) =>
        data["favorite"] is JsonObject f ? new Favorite((long)f["target_ms"]!, (int)f["points"]!, (int)f["listens"]!) : null;
}
