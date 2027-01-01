# PanicCall

**One button. One person. Zero menus.**

A walkie-talkie style voice app for SailfishOS that connects you to one
pre-configured person the moment you press the big red button. No login, no
password, no contact list, no "press 1 for..." — you press, they hear you.

## Why does this exist?

Two reasons. One serious, one... field-tested.

**The serious one:** emergency lines keep getting slower. In some countries,
calling the emergency number now means answering a small quiz before you reach
an actual human — name, location, nature of emergency, please hold. In a real
panic, every menu is one menu too many. PanicCall is the opposite philosophy:
the person you trust most is one press away, with two-way audio open
*immediately*. Think baby monitor, dead-man's-switch, or "grandma fell"
button — but between two phones you already own.

**The field-tested one:** it is 2 AM. You have had precisely one beer more
than the amount at which your phone's lock screen stops being a phone and
starts being an IQ test. Your password contains a `%` and two capital letters
and you no longer believe in any of them. You just want to tell your best
friend that you love them and also that you cannot find your shoes. PanicCall
does not judge. PanicCall has one button, and the button is very large.

Both scenarios share the same requirement: **reaching a human must require
zero cognitive capacity.** That's the entire design brief.

## How it works (the one-paragraph version)

Both phones keep an *outbound* WebSocket connection to a small relay server
you host yourself (a Raspberry Pi is plenty). Voice is Opus at 24 kbit/s in
20 ms frames — about 4 kB/s per direction, works on terrible connections.
Because both sides connect outward, there is **no WebRTC, no STUN, no TURN,
no ICE, and no carrier-grade NAT misery on mobile data**. The relay just
copies frames between the two members of a pair, authenticated by pre-shared
tokens. The callee can auto-answer: audio opens the instant the call arrives.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the real explanation and
[docs/PROTOCOL.md](docs/PROTOCOL.md) for the wire format.

Beyond voice, either side can send one short canned message ("call me on
MeshChat instead") with a single tap — no keyboard, same zero-cognitive-load
philosophy as the call button itself. You can also type a free-text reply,
but only from the message history screen, never from the main screen (see
"Where the reins were loosened" below). If the other person is offline, the
relay holds the message and delivers it the moment they reconnect; each
device keeps its own local history of what it sent and received, with a
checkmark once a sent message is confirmed delivered.

## ⚠️ Alpha status — read this before trusting it with anything

This project is in its **very early infancy**. It works — voice flows crystal
clear through the whole chain in testing — but:

- **No end-to-end encryption.** TLS protects the wire; the relay sees your
  audio. Planned, not built. Do not use this for secrets.
- **Partial jitter mitigation only.** Playback waits for a few frames to
  buffer before starting (absorbs a brief stall right after answering),
  but there is no full mid-call jitter smoothing yet — that needs
  clock-synced playback against the seq/timestamp already in every
  frame, and prototyping found it isn't a simple property tweak (see
  [docs/CLIENT.md](docs/CLIENT.md)). Choppy networks mid-call will still
  sound choppy.
- **Background wake-up works on a real Sailfish phone.** A systemd
  daemon owns the connection and takes calls with the app closed; once
  enabled, it starts by itself. Tested on a Jolla Phone (2026) running
  Sailfish OS 5.2: it rings with the screen off, auto-answers while
  locked, and comes back by itself after a reboot or a Wi-Fi switch.
  Without auto-answer you have to unlock the phone before you can pick
  up. Battery cost and overnight stability have not been measured yet.
  See [docs/DAEMON.md](docs/DAEMON.md).
- **Recovery after losing the network can take a few minutes.** On
  Sailfish, a connection attempt is abandoned after 10 seconds and
  retried. A link that dies silently while the phone sleeps is noticed
  at the next wakeup, roughly every 2.5 minutes. Until then, calls do
  not get through.
- **Strict 1-on-1 pairs only.** One token talks to exactly one other token.
  A contacts model (one parent, multiple kids) is designed but not built.
- **The protocol may change without mercy** between versions. It is
  versioned (`proto`), so mismatched clients fail loudly instead of weirdly.
- Tested on real Sailfish and Android phones and, so far, in exactly
  zero real emergencies.
- **Text messages are a nudge, not a chat.** The main screen offers one
  configurable canned message per device and no keyboard — deliberately,
  see the zero-cognitive-load philosophy above. Free text exists, but
  only one screen deeper; see "Where the reins were loosened" below.
  Offline delivery is durable (a relay restart won't lose queued
  messages), but the *delivery receipt* itself isn't: if the sender happens to be offline at the
  exact moment their message arrives, the checkmark never comes, even
  though the message did. Sent/delivered only, no read receipts. Not
  encrypted either — same as everything else in v1.

- The **Android client** (see [docs/ANDROID.md](docs/ANDROID.md)) speaks
  the same protocol against the same relay, and has been tested working
  end to end on real hardware: a Google Pixel 8 Pro, a Samsung Galaxy
  S22 Ultra, and a colleague's Android 12 phone. Calls, auto-answer, and
  the background service all work — the one thing to know is that the
  lock screen shows it running in the background, same as any app with
  an active foreground service.
- **Android now starts at boot too, with no push service involved.** A
  boot receiver brings the foreground service up after a reboot, so
  quick messages and calls arrive with the app never opened — the same
  behaviour the Sailfish daemon has always had. This needed a trick:
  apps targeting Android 14+ may not start a *microphone* foreground
  service from a boot receiver, so the service starts in a
  `specialUse` standby mode that only holds the relay socket open, and
  takes on the microphone type separately before a call. **No Firebase,
  no UnifiedPush, no third-party push server** — the connection you
  already have is the notification channel. The mechanism, the reasons
  push was rejected, and the testing pitfalls are written up in
  [docs/ANDROID.md](docs/ANDROID.md).

If any of this excites rather than worries you: welcome.

## "Is it listening to me?"

On Android, PanicCall shows up under *Active apps* in the quick
settings panel, with a running hours counter next to it. That is
unavoidable for any app that keeps its own connection open instead of
routing through Google's push infrastructure, and it understandably
raises the question. You do not have to take the source code's word for
it — three things are checkable from outside the app:

**No microphone indicator when idle.** Since Android 12 the system
paints a green dot in the status bar whenever an app actually opens the
microphone. It is drawn by the OS, and no app can suppress it. Watch
that dot while PanicCall sits in standby: it is not there. It appears
when a call starts, and goes away when the call ends.

**The manifest says the same thing.** In standby the service runs as
`specialUse` — a foreground-service type that carries no microphone
permission at all — and only takes on the `microphone` type just before
a call. That is declared in `AndroidManifest.xml` and explained in
[docs/ANDROID.md](docs/ANDROID.md); it is a design constraint the app
cannot quietly work around, not a promise in a privacy policy.

**The battery figures agree.** Something recording continuously would
show it. Measured on a Google Pixel 8 Pro over a full discharge from
100% to 30%, with the service running for days without interruption,
PanicCall accounts for well under 1% of battery use. An open microphone
does not cost that little.

What the app does in standby is hold one WebSocket to *your* relay open
and wait. That is the whole reason it is visible in that list: there is
no third party doing the waiting on its behalf.

## Where the reins were loosened

Honesty about a deliberate exception to the philosophy above, because it
is a real one.

The zero-cognitive-load brief exists to protect one specific moment: a
person in trouble reaching for their phone. That moment is the main
screen — one big button, one canned message, no keyboard, no menus. That
has not changed and is not going to.

Replying to a message you have just read is not that moment. Nobody is
panicking; they are looking at a screen and want to answer. Until
v0.2.8, answering anything other than the canned text meant opening
settings, overwriting the canned message, saving, going back, and
sending — five steps to say "on my way", and it left the canned message
changed for the next emergency. That is worse than a keyboard, not
better.

So the history screen now has a reply field. It is one screen deep, on
the page you are already looking at when you read a message, and the
main screen is untouched. The exception is the placement, and the
placement is the point: capability where it costs nothing, restraint
where it matters.

One consequence worth stating plainly. A keyboard invites conversation,
and this relay was never built to be a conversation server — it held
exactly one pending message per person and overwrote it. Sending three
messages to someone whose phone was off meant two of them silently
disappeared. Since v0.2.8 the relay keeps a short queue instead
(`--max-pending`, default 5, oldest dropped when full). That makes the
common case work without pretending this is a messaging app: if you need
a real conversation, PanicCall's own suggested canned message says it
best — call the other person, or use something built for chatting.

## Repository layout

```
server/          Python relay (asyncio + websockets), Dockerfile, pairing tool, e2e tests
client/          Native SailfishOS app (C++/QML, GStreamer, QWebSocket)
client-android/  Android app (Kotlin/Compose, OkHttp, Concentus Opus)
docs/            Protocol spec, architecture, build & test guides
```

## Quick start

**Server** (any Linux box with Python ≥ 3.10 or Docker):

```bash
cd server
pip install "websockets>=12"
python3 gen_pair.py contact1 Alice Bob     # prints two tokens + a JSON snippet
# paste the snippet into pairs.json (see pairs.example.json for the shape)
python3 relay_server.py --pairs pairs.json
python3 test_e2e.py                       # 13 checks, all green = good
```

Put nginx with TLS in front for production; config in
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

**Client** (Sailfish SDK):

```bash
cd client
sfdk build
sfdk deploy --sdk
```

Then open the app → pull down → Settings → enter your relay URL, your
token and your name (names live on the devices; the server config only
holds fallbacks). The UI follows the phone's language (English source,
Dutch translation included; more welcome). Press the button. Details, pitfalls and the test plan (including how
to test alone with an echo peer): [docs/CLIENT.md](docs/CLIENT.md) and
[docs/TESTING.md](docs/TESTING.md).

**Android client** — signed APKs are attached to
[Releases](https://github.com/MykelSIlver/PanicCall/releases); no Play
Store, no Google account. Install the APK, open the app once (a
freshly installed Android app receives no boot broadcast until it has
been launched by hand), enter relay URL + token + name, and grant the
microphone and notification permissions plus the battery-optimization
exemption. On Samsung devices also exclude it from "deep sleep" under
Battery → Background usage limits, or the OS will stop it regardless of
what the app asks for. After that it survives reboots on its own.
Build instructions and the release process: [docs/ANDROID.md](docs/ANDROID.md).

## Roadmap

Roughly in order:

1. **Background wake-up** — done on both platforms and verified on real
   hardware. Android uses a boot receiver and a two-mode foreground
   service (see [docs/ANDROID.md](docs/ANDROID.md)); Sailfish uses a
   systemd daemon that owns the engine, with the UI as a D-Bus remote
   control (see [docs/DAEMON.md](docs/DAEMON.md)). Remaining on
   Sailfish: measuring battery cost and overnight stability, and
   answering from the lock screen.
2. **v2 contacts model** — one token per device, multiple peers per device,
   one button per contact on the caller side (proto 2).
3. **Full jitter buffer** — clock-synced playback against the seq/
   timestamp already in every frame. Prototyping (see
   [docs/CLIENT.md](docs/CLIENT.md)) found the naive approaches (queue
   threshold alone; PTS + sync=true on a test sink) don't smooth ongoing
   jitter as expected -- needs real testing against a live pulsesink,
   not just a headless sandbox, before shipping. A small proven-safe
   start-of-call prebuffer is in place in the meantime.
4. **Speaker routing on Sailfish (done on Android), reconnect
   indicator.** Ringtones are done on both: Sailfish plays a synthesized
   SID-style arpeggio (see [docs/CLIENT.md](docs/CLIENT.md)), Android
   uses the phone's own ringtone.
5. **Application-level encryption.**

## License

MIT — see [LICENSE](LICENSE).

Built for the Commodore Callback 8020, tested against a Raspberry Pi in a
Dutch broom closet. No shoes were found during the development of this
software.
