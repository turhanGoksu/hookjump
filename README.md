# hookjump

Press a hotkey while a song plays in Spotify on macOS, and playback jumps to the
best part of the song: the part you pinned, or the part you keep going back to.

An Android app does the same with Spotify on the phone, and a Windows app on
the PC: see [Android](#android) and [Windows](#windows).

> **Status:** an early release, used daily on its author's Mac (Apple
> Silicon) and Android phone, and tried for a few days on a Windows PC; see
> each one's Compatibility for what has and has not been tried.

## How it finds "the best part"

1. **Your pick:** while a song plays in the background, press ⌥D to pin that
   spot (a chorus, a verse you love, a solo), or type a time such as `1:23`. A
   pinned spot always wins.
2. **Your own listening:** hookjump notes, on your Mac only, where you rewind
   to and where you skip to. Once the same place comes up in two different
   listens, ⌥F jumps there. Listening without touching anything teaches it
   nothing, and its own jumps never count.

When there is nothing to jump to, hookjump says so instead of jumping somewhere
random.

## Install

You need:

- macOS 13 or later, and the **Spotify desktop app** (not the web player);
- Python 3.10 or later. The `python3` that comes with macOS is 3.9, too old;
  the steps below get a newer one through Homebrew;
- for `hookjump.app` (open at login, permission in hookjump's own name):
  Apple's Command Line Tools. If you use Homebrew you already have them.

```sh
brew install pipx
pipx ensurepath          # then open a new terminal
pipx install hookjump
hookjump install         # builds ~/Applications/hookjump.app
open ~/Applications/hookjump.app
```

pipx gives hookjump a Python environment of its own, so nothing it needs
mixes with your other tools, and `pipx uninstall` removes all of it.
`uv tool install hookjump` does the same, if you use uv. The version in
development: `pipx install git+https://github.com/turhanGoksu/hookjump`.

`hookjump install` compiles a small launcher from its C source on your Mac
([launcher.c](src/hookjump/launcher/launcher.c), about 100 lines), so no
prebuilt binary is ever downloaded. Then choose **Open at Login** in the hook's
menu to start hookjump with your Mac.

Without the Command Line Tools, `hookjump install` says how to get them
(`xcode-select --install`). Until then, `hookjump run` in a terminal does the
same, for as long as the terminal stays open.

## Using it

A hook sits in the menu bar. It carries bait when hookjump knows a spot in the
playing song, is empty when it does not yet, and fades while learning is
paused.

| Keys | |
|---|---|
| ⌥F | jump to the best part (it lands 1.5 s early, so you hear the start) |
| ⌥D | pin the spot that is playing |

After a key, a line opens next to the hook for 3 seconds: `●` is where the song
is, `◆` where it jumps, `◉` both at once, `✕` nowhere to jump.

Click the hook for its menu. At the top, the song is drawn as a line with what
hookjump learned on it: ticks above where you rewound to, ticks below where you
skipped to, `◆` the hook, `●` playback. Click the line to pin that second.
Below it:

- **This Song:** pin at a typed time, remove the pin, forget the song, or stop
  learning from it (a pin still works);
- **Pause Learning**;
- **What hookjump Keeps:** every song it keeps something about, by name, and
  what: the pin, the spot it learned, or the seeks so far. Songs kept by 0.1
  get their name the next time they play: Spotify names only the playing song,
  and hookjump does not go online to ask;
- **Open at Login**;
- **Shortcuts:** change ⌥F and ⌥D. The recorder refuses keys you would miss:
  ones that type a character on your keyboard (on a Turkish keyboard ⌥Q is
  `@`), accent keys, and shortcuts every app uses, such as ⌘C;
- **Delete Everything…**

The same jump and pin work from a terminal or any tool that runs commands,
such as a keyboard shortcut made in the Shortcuts app:

```sh
hookjump jump    # Jumped to 1:43: the part you replay most.
hookjump pin     # Pinned 1:12. The jump lands 1.5 s before it.
```

## Permissions

hookjump asks for one permission: to control Spotify, so it can read which
song is playing and where, and move it. macOS asks the first time, in
hookjump's name. It needs no Accessibility or Input Monitoring permission: its
hotkeys use the same system call as other shortcut apps, which asks for none.

If hookjump runs from a folder macOS protects (Desktop, Documents, Downloads),
macOS also asks to let it read that folder. Installing with pipx avoids that.

## Privacy

Everything stays on your Mac. hookjump makes no network request at all.

What hookjump keeps, in one file in `~/Library/Application Support/hookjump/`:

- the spots you pin, and your shortcuts;
- where you rewound or skipped to in each song, for its last 10 listens with
  such a seek, with no dates or times;
- the raw playback positions it learns from, deleted after 7 days;
- the title and artist of the songs any of the above is about, and only
  those: a song you only listened to is never named. The menu's What hookjump
  Keeps lists them.

Pause Learning stops all recording; This Song › Forget, and Delete Everything,
erase it (deleted data is overwritten, not left in the file). The exact format
is in [spec/STORAGE.md](spec/STORAGE.md).

## Compatibility

| | |
|---|---|
| macOS 27, Apple Silicon | tried by hand on 27.2: recording, jumps, open at login |
| macOS 26 (Tahoe), Apple Silicon | used daily |
| macOS 15 (Sequoia), Apple Silicon and Intel | automatic tests only |
| macOS 15.0 and 15.1 | these refuse hotkeys with ⌥ alone, so hookjump falls back to ⌃⌥F and ⌃⌥D and says so in its menu |
| macOS 13 and 14 | not tried |
| Python 3.10 to 3.15 | 3.10 and 3.15 tested automatically; 3.15 used daily |
| Spotify 1.3 | used daily |

The automatic tests run on GitHub's machines with fake players: they check
hookjump's own code, not Spotify.

## Known limits

- **Spotify only**, on macOS through its AppleScript support, on Android
  through its media session, and on Windows through Windows' media controls.
  Apple Music is planned, not built.
- On Windows a song is known by its title, artist, album and track number, so
  a song Spotify renames is a new song to hookjump. The panel is drawn by
  hookjump, so screen readers do not see its buttons; all they do is also in
  the menu and on the hotkeys.
- Spotify playing on another device, such as a phone (Spotify Connect):
  hookjump learns from it and ⌥F moves it, while the Mac is awake with Spotify
  open. It cannot see what a phone plays offline, and a phone on mobile data
  has not been confirmed.
- A pin and what was learned belong to one Spotify track. The single and the
  album release of a song are separate tracks, so neither carries over.
- A hotkey another app also uses cannot be detected: macOS lets two apps
  register the same one. Change hookjump's under Shortcuts if they clash.
- The recorder treats a letter typed with ⌥ as rare, like ⌥F's `ƒ`. On
  keyboards that type their own letters with ⌥ (Polish Pro: ⌥A is `ą`), it
  would accept such a key and take that letter away.

## Uninstall

```sh
hookjump uninstall      # removes hookjump.app, its login item and permission
pipx uninstall hookjump
rm -r ~/Library/Application\ Support/hookjump    # what it learned
```

## Android

The Android app jumps Spotify on the phone the same way: to the spot you
pinned, or to the part you keep going back to. It learns only from your own
rewinds and skips, as on the Mac, and keeps what it learns on the phone. The
phone and the Mac share nothing.

### Install

You need Android 8.0 or later and the Spotify app.

1. Download `hookjump-android-0.1.0.apk` from
   [Releases](https://github.com/turhanGoksu/hookjump/releases) and open it.
   The first time, Android asks you to allow installing apps from your
   browser or file manager.
2. Open hookjump and tap **Allow access**. In the list that opens, turn on
   hookjump. Android warns that such an app can read your notifications;
   what hookjump does with the access is under [Privacy](#privacy-1) below.
3. On Android 13 and later the switch may be greyed out, with a "Restricted
   setting" message: Android blocks this access for apps installed from a
   downloaded file. Open Settings › Apps › hookjump, tap ⋮ at the top right,
   choose **Allow restricted settings** and confirm, then go back to step 2.
   The menu entry appears only after you have tried the switch once.
4. On Android 13 and later, allow hookjump's notification when asked: it
   carries the Jump and Pin buttons.

### Using it

- The screen draws the playing song as a fishing line going down into the
  water from 0:00: the float is where the song is, the red hook where Jump
  goes, ticks where you rewound to (right) and skipped to (left). Tap the
  line to pin that second.
- **Jump** and **Pin** are on the screen and in hookjump's notification,
  which works on the lock screen too.
- Opening hookjump while Spotify plays jumps instead of showing the screen.
  Set a key to open hookjump (on Samsung phones: Settings › Advanced
  features › Side button › Double press › Open app) and that key jumps.
  Samsung phones ask to unlock first; while locked, use the notification's
  Jump.
- The logbook (top right): pin at a typed time, forget the song or stop
  tracking it, pause learning, see what hookjump keeps, delete everything.
- Some phones stop apps in the background to save battery. If hookjump stops
  seeing songs, opening it once connects it again.

### Privacy

- The app asks for no internet permission, so Android itself keeps it
  offline.
- Notification access is how Android lets an app see which song a music app
  plays. hookjump reads only Spotify's song and position; it does not read
  your notifications.
- It keeps the same things as on the Mac (see [Privacy](#privacy)), in its
  own storage on the phone and out of cloud backups. Uninstalling hookjump
  deletes all of it.

### Compatibility

| | |
|---|---|
| Android 16, Samsung Galaxy A53 (One UI 8) | used daily, with Spotify |
| Android 14 to 17: Galaxy S26 Ultra, Galaxy A16, Pixel 11, Xiaomi 14, OPPO A79, OnePlus 11 | automatic checks on lab phones, with a stand-in for Spotify |
| Android 8 to 17 | automatic checks on emulators, with the same stand-in |

## Windows

The Windows app jumps Spotify on the PC the same way: Ctrl+Alt+F jumps to the
spot you pinned, or to the part you keep going back to, and Ctrl+Alt+D pins.
It learns only from your own rewinds and skips, and keeps what it learns on
the PC. The PC, the Mac and the phone share nothing.

### Install

You need Windows 11 on an x64 PC, and Spotify from the Microsoft Store or from
spotify.com.

1. Download `hookjump-windows-0.1.0-x64.zip` from
   [Releases](https://github.com/turhanGoksu/hookjump/releases) and unzip it
   into a folder of its own that stays where it is, such as
   `%LOCALAPPDATA%\Programs\hookjump`: Open at Login starts it from there.
   Nothing else needs installing; .NET is inside `hookjump.exe`.
2. Open `hookjump.exe`. The first time, Windows may say "Windows protected
   your PC", because hookjump is not signed with a paid certificate: choose
   **More info**, then **Run anyway**.
3. The hook appears by the clock (Windows may first put it under ^; drag it
   onto the taskbar to keep it in sight). To start hookjump with Windows,
   right-click the hook and choose **Open at Login**.

To check the download, compare its SHA-256 with the one in the release notes
(`Get-FileHash hookjump-windows-0.1.0-x64.zip` in PowerShell). GitHub also
attests that it built the zip from this repository; with the GitHub CLI:
`gh attestation verify hookjump-windows-0.1.0-x64.zip --repo turhanGoksu/hookjump`.

### Using it

- **Ctrl+Alt+F** jumps and **Ctrl+Alt+D** pins where the song is. For a few
  seconds a strip by the clock, on the screen you work on, shows what
  happened: the float slides to the hook, a new pin's hook comes down, or it
  says why there is nowhere to jump. It never takes the focus and stays away
  from full-screen games, films and presentations.
- If another app holds those keys, or they type a character on one of your
  keyboards (Ctrl+Alt is AltGr), hookjump takes Ctrl+Alt+Shift+F and D and
  says so in its menu.
- **Click the hook** for the panel: the song as a line through the water,
  where you rewound to above it, where you skipped to below it, the hook
  where Jump goes, the float where the song is. Click the line to pin that
  second. Jump, Pin and the song buttons (previous, play or pause, next) are
  there too; Tab, Enter and Space work them, and Esc closes it.
- **Right-click the hook** for the menu: **This Song** (pin at a typed time,
  remove the pin, forget what was learned from it or the whole song, stop
  tracking it), **Pause Learning**, **What hookjump Keeps**, **Shortcuts**
  (change Ctrl+Alt+F and Ctrl+Alt+D; keys that would take something away from
  you are refused, with why), **Open at Login**, **Forget Everything
  Learned…**, **Delete Everything…**.

### Privacy

- hookjump makes no network request at all.
- It sees Spotify through Windows' own media controls, which tell apps what
  is playing; it reads only Spotify's song and position. Windows gives no
  song id, so hookjump knows a song by a hash of its title, artist, album and
  track number ([spec/STORAGE.md](spec/STORAGE.md)).
- It keeps the same things as on the Mac (see [Privacy](#privacy)), in one
  file, `%LOCALAPPDATA%\hookjump\hookjump.db`, and writes nowhere else, but
  for its entry in the apps Windows starts at sign-in while Open at Login is
  on.

### Compatibility

| | |
|---|---|
| Windows 11 (build 26300), x64, at 125 % and 150 % scale | tried for a few days, with Spotify from the Microsoft Store (1.310) |
| Spotify from spotify.com | tried in Windows Sandbox: reading, pins, jumps |
| More than one screen | not tried |
| A hotkey pressed during a full-screen game or film | not tried |
| Windows on ARM | not tried (it would run the x64 app through emulation) |
| Windows 10 | not supported: hookjump says so and closes |

### Uninstall

1. Right-click the hook: turn **Open at Login** off, then **Quit hookjump**.
2. Delete hookjump's folder, and `%LOCALAPPDATA%\hookjump` with what it
   learned.

## Repository layout

- `src/hookjump/core/`: the platform-independent algorithms, pure functions
  using only the Python standard library.
- `src/hookjump/adapters/`: storage (SQLite), the Spotify turntable, hotkeys,
  the keyboard layout.
- `src/hookjump/`: the booth that joins them, the menu bar app, the commands.
- `spec/`: the algorithms and the storage format in plain language, plus JSON
  test vectors that every implementation (this one, a future Android one)
  must pass.
- `android/`: the Android app. Its emulator checks run against a test
  player that stands in for Spotify:
  `python3 android/emulators/check.py 26 30 37.0`. Most of them also run on
  real phones in a device lab, as an instrumentation test in
  `android/app/src/androidTest/`.
- `windows/`: the Windows app (C#, .NET 10, no UI framework). Its core passes
  the same spec/vectors, and its storage writes the same file as the Mac and
  the phone: in `windows/`, with exactly the .NET SDK that
  `windows/global.json` names, run `dotnet test --solution Hookjump.slnx`.
  Releases are built by CI from `windows-v*` tags, the same bytes on any
  machine: see `windows/release/RELEASING.md`.
- `eval/`: the best parts of 20 songs, labeled by hand, and the protocol
  they were labeled under.

## License

[Apache-2.0](LICENSE)
