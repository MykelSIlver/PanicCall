# Background daemon (wake-up architecture)

The emergency use case requires receiving calls **without the app open**.
This is solved by moving engine ownership into a background daemon.

## Architecture

- `harbour-paniccall-daemon` (systemd user service) **owns** the
  WebSocket connection and both audio pipelines, permanently. Calls
  arrive and auto-answer even with the UI closed.
- The UI app detects at startup whether the daemon's D-Bus service
  (`com.mykelsilver.PanicCall`) is registered. If yes, it becomes a thin
  remote control (`DaemonProxy`); if no, it runs the engine embedded as
  before. The QML is identical in both modes.
- On an incoming call the daemon additionally launches the UI via
  `invoker` — cosmetic; audio never depends on it.
- Configuration is shared through dconf: the app's settings dialog
  writes `/apps/harbour-paniccall/*`, the daemon reads the same keys via
  mlite and follows changes live.
- The service name equals the app's Sailjail identity
  (OrganizationName + ApplicationName), so the sandboxed app is allowed
  to talk to the unsandboxed daemon. **Confirmed working**: an
  invoker-launched, sandboxed app detects the daemon and switches to
  proxy mode.

**Rule to remember:** when the daemon is enabled, the app must not run
in standalone mode (two connections with one token fight via close
4003). The auto-detection handles this as long as the daemon is running
before the app starts. `systemctl --user stop` the daemon if you want
the old standalone behaviour.

## Status on real hardware

Verified on a Jolla Phone (2026), Sailfish OS 5.2.0.23, January 2027:

- rings with the screen off and the app closed; the UI opens by itself
- auto-answers while the phone is locked
- starts by itself after a reboot
- reconnects after switching between Wi-Fi networks

Not measured yet: battery cost and overnight stability.

## Enable

```bash
systemctl --user daemon-reload
systemctl --user enable --now harbour-paniccall-daemon
systemctl --user status harbour-paniccall-daemon
```

Configure URL/token/name once via the app's settings (writes dconf; the
daemon picks it up immediately).

Installing a new package does not restart a running daemon. Do it by
hand, or reboot the phone:

```bash
systemctl --user restart harbour-paniccall-daemon
```

Over SSH, `systemctl --user` and `dbus-send --session` first need to know
where the user session lives:

```bash
export XDG_RUNTIME_DIR=/run/user/$(id -u)
export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/dbus/user_bus_socket
```

## Poking it over D-Bus

```bash
dbus-send --session --print-reply --dest=com.mykelsilver.PanicCall \
    / com.mykelsilver.PanicCall.Engine.State
dbus-send --session --print-reply --dest=com.mykelsilver.PanicCall \
    / com.mykelsilver.PanicCall.Engine.StartCall
dbus-send --session --dest=com.mykelsilver.PanicCall \
    / com.mykelsilver.PanicCall.Engine.Hangup
dbus-monitor "sender='com.mykelsilver.PanicCall'"
```

## The wake-up test (emulator, no device needed)

1. Deploy, enable the daemon, configure via the app, then **close the
   app completely**.
2. On the desktop, let the peer initiate the call:
   ```bash
   python3 client/tools/echo_peer.py wss://your-server.example/panic/ws \
       <OTHER_TOKEN> --call
   ```
3. Expected: the daemon auto-answers (audio opens; with
   `PANICCALL_TESTTONE=1` on the daemon you hear the tone), the UI pops
   up via invoker, and the journal shows `METRIC call_setup_ms=<n>`.

Watch it live (emulator):

```bash
journalctl --user -fu harbour-paniccall-daemon
# or, when running the daemon manually for a quick dev loop:
systemctl --user stop harbour-paniccall-daemon
PANICCALL_TESTTONE=1 harbour-paniccall-daemon
```

On the Jolla Phone, `defaultuser` may not read the journal. Run the
daemon in the foreground instead, with Qt logging sent to the terminal:

```bash
systemctl --user stop harbour-paniccall-daemon
QT_LOGGING_TO_CONSOLE=1 harbour-paniccall-daemon
# Ctrl+C when done, then:
systemctl --user start harbour-paniccall-daemon
```

## Metrics

Everything measurable is one grep away:

```bash
journalctl --user -u harbour-paniccall-daemon | grep METRIC
```

- `METRIC alive uptime_s=… state=… reconnects=… wakeups=…` every 5 min —
  connection stability over time.
- `METRIC call_setup_ms=…` — incoming call to audio-open latency (the
  "emergency second").
- `METRIC wakeup n=…` — each time the daemon holds the phone awake:
  the periodic KeepAlive wakeup, startup, or a lost connection (device
  only).

The open measurement is an overnight run on battery: how many
reconnects per night, and what the 2.5-minute wakeup costs.

## Staying connected

- **Connection attempts have a deadline.** No welcome from the relay
  within 10 seconds means: abort and retry (after 1, 2, then 5 seconds).
  `QWebSocket` has no timeout of its own.
- **Dead links are detected.** The engine sends a WebSocket ping every
  30 seconds while the phone is awake, and at every KeepAlive wakeup. No
  pong within 10 seconds drops the connection and reconnects.
- **Timers stand still during suspend.** A `QTimer` alone is therefore
  not enough: every wakeup re-checks the deadlines against the wall
  clock (`CallEngine::checkConnection()`).
- **Bounded time awake.** When a working connection is lost, the daemon
  keeps the phone awake to reconnect, for at most 20 seconds. After that
  it tries again at the next periodic wakeup, so a phone without
  coverage does not drain its battery.

Worst case, a link that dies silently during sleep is noticed at the next
wakeup, about 2.5 minutes later. Calls do not get through until then.

If the phone stays on `connecting` on your home Wi-Fi only, suspect
hairpin NAT: the relay's public address is often unreachable from inside
the same network. Use a local DNS server that returns the relay's LAN
address.

## KeepAlive (device builds)

`pkgconfig(keepalive)` is a BuildRequires in the spec, so `sfdk build`
installs it and device builds always include the suspend wakeups. The
wakeup frequency is fixed at 2.5 minutes; making it configurable is part
of the planned battery-vs-latency tuning knob.

## Known limitations of this skeleton

- Without auto-answer, the phone must be unlocked before you can pick
  up. Answering from the lock screen is not built.
- The daemon is not sandboxed (systemd-launched, outside Sailjail) —
  usual for daemons, but worth revisiting.
- If daemon and standalone app ever run simultaneously they fight over
  the token (by design of the reconnect takeover); the detection order
  described above avoids it in practice.
