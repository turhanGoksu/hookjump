# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/). While the version is 0.x, minor
releases may change how it behaves.

A released version is never changed: fixes ship as a new version.

## [Unreleased]

## [0.3.1] - 2026-12-02

The app is the same as 0.3.0; this release brings its page up to date.

### Changed

- hookjump is finished and no longer developed: no new features or
  platforms are planned, and the package is marked Inactive. Apple Music is
  no longer planned.
- The description on PyPI is the current README: the Android 0.2.1 and
  Windows 0.2.0 apps, with their install and update steps.

## [0.3.0] - 2026-11-30

### Added

- The phone's colors and typefaces, Barlow Condensed and IBM Plex Mono
  (SIL Open Font License), shipped with the package and loaded for hookjump
  alone, so the Mac looks like the Android and Windows apps.
- Song buttons (previous, play or pause, next) in the sea panel.
- The sea moves in the panel as on the phone while the song plays: the
  contours swell and drift, the line bends with the current, the float bobs,
  tilts and glides after a seek, bubbles rise from the hook, a new pin is
  cast in and a removed one reeled out. Nothing moves with Reduce motion on.
- Forget What Was Learned (This Song) and Forget Everything Learned… (the
  menu), as on Windows: where you rewound or skipped to goes, with the
  playback positions it was learned from; pins, songs not tracked and
  settings stay, and learning goes on.

### Changed

- The default shortcuts are ⌃⌥F and ⌃⌥D, the Windows app's keys: ⌥F and ⌥D
  typed `ƒ` and `∂`. Shortcuts you chose stay; one that types a character on
  one of your keyboards, or that the recorder no longer accepts, is no longer
  registered, and the menu says so.
- The shortcut recorder refuses a combination that types any character, even
  a rare one like `ƒ`, on any keyboard turned on in System Settings, not only
  the one in use, as on Windows. Polish Pro's ⌥A (`ą`) is refused now.
- A shortcut ends in a letter or a digit, as on Windows: F1–F12, the arrows
  and Space each already do something (⌥← moves by a word in every text
  field). ⌘ alone with a key is refused too, as Ctrl alone is on Windows:
  nearly every one is some app's (⌘B, ⌘K).
- A click on the hook opens a sea panel, as on Windows: the song as a line
  through the phone's water, where you rewound to and skipped to, the hook
  and its words, with Jump, Pin and the song buttons; a click on the line
  pins that second. The menu opens with a right click or a Control-click,
  and the line at its top moved into the panel.
- What the menu says after a change is said in the phone's and the Windows
  app's words, such as "Forgot this song: its pin and what was learned." The
  sentences the three share are held equal by spec/vectors/words.json.
- Pin at a Time stays open with what is wrong, as on Windows: a time that is
  no time, or one past the song's end, which is no longer pinned.
- Return no longer confirms Delete Everything (or Forget Everything Learned);
  its button is red, and only a click on it deletes.
- After a jump or a pin, a strip of the phone's sea under the hook shows what
  happened, as on Windows: the float slides to the hook, a new pin's hook
  comes down, or the strip says why there is nowhere to jump. It replaces
  the line of symbols that opened next to the hook, so the menu bar stays
  narrow, also beside a MacBook's notch.

### Removed

- The fallback to ⌃⌥F and ⌃⌥D where macOS 15.0 and 15.1 refused ⌥ alone:
  the defaults hold ⌃ now.

### Fixed

- A click on the line at exactly half a second pins the later second, as
  on the phone and on Windows; it was rounded to even.

## [0.2.0] - 2026-11-09

### Added

- The title and artist of each song hookjump keeps something about (a pin,
  learned seeks, or "don't track"), so what it keeps can be listed by name. A
  song only listened to is never named, and a name goes when the last thing
  kept about its song goes. The data file becomes version 2; an older file is
  upgraded in place (spec/STORAGE.md), and 0.1 no longer opens it.
- What hookjump Keeps in the menu: each of those songs by name, with its pin,
  the spot learned from it, or its seeks so far. A song kept by 0.1 is named
  the next time it plays: Spotify names only the playing song, and hookjump
  does not go online to ask.

## [0.1.1] - 2026-10-31

### Removed

- The planned chorus guess, before it was built, and the lyrics parser that
  shipped unused for it in 0.1.0. hookjump jumps only to a spot the listener
  pinned or keeps going back to, and never goes online.

### Changed

- The README says what was tried: macOS 27.2 by hand, and Spotify playing on a
  phone, which hookjump learns from and ⌥F moves. It also names a limit: a
  single and the album release of a song are separate tracks.

## [0.1.0] - 2026-10-19

The first release: Spotify on macOS.

### Added

- ⌥F jumps to the best part of the song playing in Spotify, 1.5 s early so
  the start is heard; ⌥D pins the spot that is playing. A pin always wins.
- Learning from listening: where the listener rewinds or skips to, once the
  same place comes up in two different listens (the last 10 listens with such
  a seek count). Untouched listening and hookjump's own jumps teach nothing.
- No jump without a reason: with nothing pinned or learned, hookjump says so
  instead of jumping somewhere random.
- A menu bar app: a hook that shows whether the playing song's spot is known,
  a line after each hotkey that shows the jump, and a menu that draws the song
  with what was learned on it; a click on that line pins a second.
- Privacy controls: pause learning, forget a song, stop learning from a song,
  delete everything. Nothing leaves the Mac; raw positions are kept 7 days,
  and kept data has no dates or times (spec/STORAGE.md).
- Changeable shortcuts. The recorder refuses keys that would stop the
  listener typing a character on their keyboard, accent keys, and shortcuts
  every app uses. Where macOS refuses ⌥ alone (15.0 and 15.1), ⌃⌥F and ⌃⌥D.
- `hookjump install` builds ~/Applications/hookjump.app from source on the
  Mac: it opens at login, and macOS asks to control Spotify in hookjump's
  name, not Python's. `hookjump uninstall` removes it and its permission.
- `hookjump jump` and `hookjump pin` reach the running app without Carbon
  hotkeys, so a shortcut made in the Shortcuts app can trigger them.
- spec/: the algorithms, the storage format and JSON test vectors, for
  implementations on other platforms.

[Unreleased]: https://github.com/turhanGoksu/hookjump/compare/v0.3.1...HEAD
[0.3.1]: https://github.com/turhanGoksu/hookjump/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/turhanGoksu/hookjump/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/turhanGoksu/hookjump/compare/v0.1.1...v0.2.0
[0.1.1]: https://github.com/turhanGoksu/hookjump/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/turhanGoksu/hookjump/releases/tag/v0.1.0
