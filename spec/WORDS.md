# What hookjump says

hookjump says what it did, in short plain sentences: after a jump, a pin, a
change in the menu or the logbook. The same thing done on the Mac, the phone
or the PC is said in the same words, so the three read as one app.

Each implementation builds its sentences in its own code (`words.py`,
`Words.kt`, `Words.cs`); nothing reads a shared file at run time. What holds
them together is `vectors/words.json`: for each sentence, its input and the
words expected, which every implementation's tests must give unchanged, as
for the other vectors.

Only what more than one platform says is here. A platform's own sentences,
such as the Mac's permission notes or the Windows shortcut refusals, stay with
that platform.

## The sentences

Each case names its sentence in `say`; its other fields are the input.

| `say` | Input | What it is |
|---|---|---|
| `clock` | `ms` | a time as players show it: minutes and seconds, the seconds cut, not rounded |
| `jump` | `status`, `target_ms`, `landing` | what a jump did; `landing` is `landed`, `slipped`, `track_changed`, `no_player`, or null when nothing moved |
| `pin` | `pinned_ms`, `exact` | what a pin did; null: nothing was playing |
| `remove_pin` | `done` | a pin removed, or none to remove |
| `forget_song` | `done` | one song forgotten: its pin and what was learned |
| `forget_learned` | `every_song` | what was learned forgotten, from one song or every song; pins stay |
| `ignore`, `track_again` | `done` | a song no longer tracked, or tracked again |
| `pause` | `paused` | learning paused, or going again |
| `delete_everything` | none | everything deleted |
| `typed_time` | `ms`, `duration_ms` | what is wrong with a typed time; null: nothing is |
| `song_changed` | none | the song changed while a time was being typed |
| `hook` | `pin`, `favorite`, `ignored`, `learning_paused` | what the hook is (`label`) and how the jump lands (`detail`), as the panel and the phone's screen say it |
| `record` | `pin`, `favorite`, `seeks`, `listens`, `ignored` | what is kept about one song, one line per fact, as What hookjump Keeps lists it |

`done` false means nothing was playing to do it to, except for `remove_pin`,
where it means the song had no pin.
