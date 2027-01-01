# Settings and calibration

Everything works without settings. Zero the gun first, as it makes the most
difference. Then change what bothers you.

## Zero the gun

The cursor goes where the camera points. A camera 1° off the barrel is about
3.5 cm off at 2 m, and most games hide the cursor. So zero once:

1. Stand where you play, and tap **Zero** on the phone.
2. Aim through the sights at each target and pull the trigger: four corners,
   then the centre. With on-screen markers the targets are drawn for you. With
   printed ones, shoot the corners of the picture.
3. Take the last shot from a metre closer or farther, if you can. That also
   corrects for the camera sitting beside the barrel. Otherwise tap **Done**:
   the zero is then exact only at the distance you stood at.

These shots never click the game. The zero is stored for that phone and used
again when it connects; **Reset** forgets it. Zero again after moving the
camera in its mount or changing its resolution.

Zeroing is started on the phone that aims. An ESP32-CAM has no way to start it
yet, and the Raspberry Pi gun can use a zero made by the server: see
[its guide](../deploy/pi/README.md).

## Calibrate the lens

Wide lenses bend straight lines, which spoils the aim most near the edges of
the picture. This measures the bend, once for each camera and resolution:

1. Open `/markers/charuco` on the server, and print the board at any size on
   something flat, or show it full-screen on a monitor.
2. While streaming, tap **Calibrate** on the phone. For a gun with no screen,
   ask the server instead:

        curl -X POST 'http://localhost:7331/calibration?token=choose-your-own' \
          -H 'Content-Type: application/json' -d '{}'

    With more than one gun streaming, name one by the `address` that
    `/sessions` lists: `-d '{"address": "192.168.1.37:52110"}'`.

3. Move the camera so that the board appears everywhere, right up to the edges
   and corners of the picture, tilted, near and far. After 20 different views
   the server works out the lens.

It accepts a result of 1.5 pixels or better; a good one is well under 1. The
correction applies from the next frame. To undo it, delete
`.boresight/lenses.json`.

## Less lag or less shake

Every camera's aim trembles a little. Boresight smooths it, more when you hold
still and less when you swing. Change that while you play, under **Aim
tuning** on the phone. It applies at once, and **Save settings** keeps it.

| Setting | Default | Range | Change it when |
| --- | --- | --- | --- |
| `min_cutoff` | 0.5 | 0.01 to 10 | The cursor creeps into place after you stop: raise it. A steady aim shakes: lower it |
| `beta` | 1.0 | 0 to 10 | A quick swing lags: raise it |
| `hold_s` | 0.75 | 0 to 5 | How many seconds the cursor stays when the markers are lost for a moment. 0 turns it off |
| `rel_scale` | 0 | 0 to 10000 | Leave it at 0. It also sends relative motion, for a game that ignores the cursor's position, and drifts into a corner in time: see [Games that ignore the cursor](how-it-works.md#games-that-ignore-the-cursor) |

Each can also be given at the start, by a flag (`--aim-min-cutoff`,
`--aim-beta`, `--aim-hold-s`, `--rel-scale`) or a variable
(`BORESIGHT_AIM_MIN_CUTOFF`, `BORESIGHT_AIM_BETA`, `BORESIGHT_AIM_HOLD_S`,
`BORESIGHT_REL_SCALE`). A flag wins over a variable, and a variable over the
file. The phone marks a value that is set this way.

## Choose the display

With several monitors, pick the one the gun aims at, under **Aim tuning** on
the phone, or with `--display HDMI-A-1`. It moves the cursor and the on-screen
markers together. Without a choice it is the primary one. `/displays` lists
their names.

On KDE Plasma and on X11 this works by itself. Plasma may save the choice in
its own settings. Other Wayland desktops have no way for a program to ask: map
the tablet named `boresight-cursor` to the monitor in their tablet settings.

## The side buttons

A gun with [side buttons](esp32-cam.md#wiring) says only which one is pressed.
What it does is set on the PC:

```toml
[buttons]
a = "right-click"
b = "r"
```

Each takes one of:

- `right-click`: the right mouse button, where the gun aims;
- a key: `a` to `z`, `0` to `9`, `f1` to `f12`, `space`, `enter`, `escape`,
  `tab`, `backspace`, `insert`, `delete`, `home`, `end`, `page-up`,
  `page-down`, `up`, `down`, `left`, `right`, `left-shift`, `right-shift`,
  `left-ctrl`, `right-ctrl`, `left-alt` or `right-alt`;
- `none`.

Unset, A is `right-click` and B is `none`. Restart the server after a change.
It stays down for as long as you hold the button, and is let go if the gun
disconnects or goes silent for 2 seconds.

- **To reload by pointing off the screen, use a key.** On Linux a right click,
  like the trigger, does nothing while no markers are in view. A key works
  wherever the gun points.
- **A key goes to the window with the keyboard focus**, as from a real
  keyboard.
- **Names are positions on a US keyboard.** With another layout the same
  position may type another character. Games mostly read the position.
- **On Wayland, some GTK programs take the right click for a middle click.**
  The cursor is a virtual pen, and they swap a pen's two buttons.

## Save what just happened

The server keeps each gun's last 10 seconds of pictures in memory. **Save last
few seconds** on the phone writes them to `.boresight/recordings/`, to see
later why an aim went wrong. For a gun with no screen:

    curl -X POST 'http://localhost:7331/recordings?token=choose-your-own'

Play one back without moving the cursor:

    uv run python -m boresight.pipeline .boresight/recordings/<timestamp> --dry-run

It uses the lens and zero the gun had, so the aim is what you saw;
`--no-calibration` leaves them out. A recording holds whatever the camera saw,
and never the token.

## The settings file

Options live in `.boresight/config.toml`, in the folder you start the server
from; `--config` names another. A flag wins over the file for that run.
Everything is optional:

```toml
[server]
host = "0.0.0.0"        # --host; default 127.0.0.1, this PC only
port = 7331             # --port
token = "choose-your-own"  # --token; keep it secret
token_auto = false      # --token-auto / --no-token-auto
tls = true              # --tls / --no-tls
qr = true               # --qr / --no-qr
announce = true         # --announce / --no-announce
# certfile, keyfile     # --certfile, --keyfile: a certificate of your own

[markers]
layout = "file"         # --markers: file, file:<path>, screen:<W>x<H>

[detection]
tracked = true          # --tracked-detection / --full-frame-detection
coarse_min_side_px = 36 # half-size search only while markers are this big
full_pass_every = 10    # a full search at least this often, in frames
backoff_frames = 10     # full searches after a half-size miss

[recording]
seconds = 10            # --record-seconds; 0 disables
max_mb = 64             # --record-max-mb

[buttons]
a = "right-click"       # --button-a
b = "none"              # --button-b

[view]
marker_source = "printed"  # or "screen"
display = "HDMI-A-1"    # --display

[tuning]
min_cutoff = 0.5        # --aim-min-cutoff
beta = 1.0              # --aim-beta
hold_s = 0.75           # --aim-hold-s
```

A wrong value, in the file or a flag, stops the server with a message that
names it. **Save settings** on the phone writes only `[view]` and `[tuning]`.
The other tables are kept as you wrote them, but comments are lost.

Zeroing and lens results are measurements, not settings. They are beside it,
in `zeroing.json` and `lenses.json`.
