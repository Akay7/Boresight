# Protocol

What a gun and the server say to each other, for anyone who writes another
client or a script.

## Access

If the server has a token, every address needs it, the web page and the frame
socket included. Without a valid one the answer is 401, or a refused
handshake. Give it in one of these ways:

- `?token=...` in the address. This is how a device connects its socket;
- `Authorization: Bearer ...`, for HTTP;
- the cookie that the server sets when a browser opens an address with the
  token. The page then takes the token out of its address. The cookie is
  HttpOnly, SameSite=Strict, and Secure under `--tls`. A request with only the
  cookie is refused if it comes from another site's page.

The server's log shows `token=***` in place of it, for wrong ones too. Only the
addresses printed at the start show it. A proxy in front of the server keeps
its own log.

## Frames

Connect a WebSocket to `/ws/frames`. Each picture is one binary message:

    [8 bytes: float64, little-endian, time of capture in ms][JPEG bytes...]

- The time may count from anything, but must only go forward. The server
  compares it with the same client's last one, and repeats it unchanged in its
  report, so that the client can work out the delay. Take it at the moment of
  capture, before encoding.
- A message may come in several WebSocket fragments.
- It is JPEG and not video because a video's pieces do not line up with
  pictures, and each picture is needed by itself.

## Messages to the server

Text messages are JSON, on the same socket. One that cannot be understood is
ignored.

Say who you are first. Only `client` is required. `frame_size` is used in the
logs, `camera` keeps lens calibrations of one device's cameras apart, and `id`
finds a stored zero again:

    {"type": "hello", "client": "my-gun", "version": "1.0", "frame_size": [1024, 768], "camera": "back", "id": "a1b2c3"}

The trigger, pressed and released. `frame_ms` is the time of the last picture
sent, so that the shot lands where the gun pointed then. Without `state` it is
a single click:

    {"type": "trigger", "state": "down", "frame_ms": 5123.4}
    {"type": "trigger", "state": "up"}

A side button, `a` or `b`. The message never says what the button does: that
is [the server's setting](settings.md#the-side-buttons).

    {"type": "button", "button": "a", "state": "down", "frame_ms": 5123.4}
    {"type": "button", "button": "a", "state": "up"}

Send something at least every 2 seconds while a button is held. Otherwise the
server lets go of it.

The others:

| Message | Meaning |
| --- | --- |
| `{"type": "rtt", "ms": 41.5}` | The delay this client measured, for the server to show |
| `{"type": "debug", "enabled": true}` | Add the found shapes to each report. Reports then grow to kilobytes |
| `{"type": "calibrate", "action": "start"}` | Start [lens calibration](settings.md#calibrate-the-lens), or `cancel` it |
| `{"type": "zeroing", "action": "start"}` | Start [zeroing](settings.md#zero-the-gun), or `finish`, `cancel` or `reset` it |
| `{"type": "record"}` | Save the last seconds. The answer has the type `recording` |

## Reports from the server

After each picture that is worked out, the server sends a `stats` message:

| Field | Meaning |
| --- | --- |
| `client_ms` | The picture's own time, unchanged |
| `x`, `y` | The aim, 0 to 1 across and down the screen, or null |
| `outcome` | How it went for this picture |
| `markers_detected` | How many tags were found |
| `inside_hull` | Whether the aim lies between the tags. False means extrapolated |
| `received`, `processed`, `dropped`, `failed` | Pictures so far |
| `decode_ms`, `solve_ms` | The server's own time for it |
| `round_trip_ms` | The delay last reported with `rtt` |
| `triggers`, `buttons` | Presses so far, as `3` and `{"a": 2, "b": 0}`. A side button counts whatever it is set to, so this shows whether it is wired right |
| `cursor` | `yours`, `other` or `free` |
| `zeroing`, `calibration`, `lens` | Their state, where there is one |
| `debug` | Only after asking for it |

## Addresses

| Address | What it does |
| --- | --- |
| `GET /` | The phone's page |
| `GET /sessions` | Every connected gun, with the fields above |
| `POST /cursor/move` | Put the cursor at `{"x": 0.5, "y": 0.5}` |
| `GET /markers` | The sheet to print. Takes `size_mm` and `ids` |
| `GET /markers/{marker_id}.svg` | One tag. Takes `size_mm` |
| `GET /markers/layout.toml` | The layout in use. Takes `size_mm` |
| `GET /markers/charuco` | The board for lens calibration |
| `GET /markers/charuco.svg` | The same, as a picture only. Takes `width_mm` |
| `GET /markers/source` | Whether printed or on-screen markers are in use |
| `POST /markers/source` | Switch: `{"source": "screen"}` or `"printed"` |
| `POST /markers/overlay-margin` | Move on-screen tags in: `{"extra_margin_px": 50}` |
| `GET /displays` | The monitors, and the one chosen |
| `POST /display` | Choose one: `{"name": "HDMI-A-1"}`, or `""` for the primary |
| `GET /settings` | The tuning values, their ranges and where each came from |
| `POST /settings/tuning` | Change any of them, as `{"beta": 1.5}` |
| `POST /settings/save` | Write them to the settings file |
| `GET /calibration` | The stored lenses |
| `POST /calibration` | Start for a gun: `{"address": "...", "action": "start"}` |
| `POST /recordings` | Save every gun's last seconds |
| `GET /debug` | Whether new connections start with debug on |
| `POST /debug` | Change that: `{"enabled": true}` |

A wrong value gives 422. A request that the machine cannot fulfil, such as
on-screen markers on a desktop that does not allow them, gives 409 with the
reason in `detail`.

## The announcement

A server that listens on the network announces `_boresight._tcp` by multicast
DNS, with its address and port, and `v`, `tls` (0 or 1) and `path` as text
records. The token is never in it. See
[How a gun finds the server](pc-setup.md#how-a-gun-finds-the-server).

## What the ESP32-CAM does

Worth copying in another client:

- It sends only the newest picture, at most 20 a second. One that cannot start
  sending within 200 ms is skipped and counted. One that fails halfway leaves
  half a message behind, so it reconnects.
- The trigger is debounced for 10 ms, and each press and release is sent once.
  A press while disconnected is thrown away, not sent later. A release is sent
  only on the connection that carried its press.
- It ignores reports too large to hold, as with debug on. Its LED and delay
  reports then pause, and its log says so.
