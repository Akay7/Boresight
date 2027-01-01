# Aim with an ESP32-CAM

An AI-Thinker ESP32-CAM is a camera, Wi-Fi and a processor on one small
board. Inside a gun shell it is the barrel camera, and the shell's own
trigger is the trigger. It sends the same picture to the same server as a
phone does.

## What you need

| Part | Notes |
| --- | --- |
| ESP32-CAM, AI-Thinker | With its OV2640 camera |
| USB-serial adapter with 3.3 V signals | To put the firmware on it: the board has no USB port |
| 5 V supply, at least 1 A | The camera and radio draw current in bursts, and a weak supply resets the board |
| Capacitor, 470 to 1000 µF | Across 5V and GND at the board. Stops those resets |
| Push button or microswitch, normally open | The trigger. A jumper wire does for a first try |
| A shell | [The printed small gun](../hardware/case/small-gun.md), or an old light gun's shell with its own electronics taken out |

## Your first shot

### 1. Set up the PC

Follow [Set up the PC](pc-setup.md), with the `overlay` extra, and open port
7331 in the firewall. Then put this in `.boresight/config.toml`, with a token
of your own (letters, digits and `- . _ ~`):

```toml
[server]
host = "0.0.0.0"
token = "choose-your-own"

[view]
marker_source = "screen"
```

### 2. Flash the board

Do this before you solder anything to it. Wire the adapter as under
[Flashing wiring](#flashing-wiring), then open the
[flashing page](https://akay7.github.io/Boresight/flash/) in desktop Chrome,
Edge or Firefox, and follow it. [Other ways to flash](#other-ways-to-flash)
need no browser.

Then take the jumper off IO0, and power the board from 5 V.

### 3. Start the server

In your desktop session:

    uv run boresight

Eight tags appear round the screen.

### 4. Put the board on your Wi-Fi

A new board opens a network of its own, `Boresight-XXXX`. Join it from a
phone. On the page that opens, pick your Wi-Fi (2.4 GHz only), and type its
password and the token from step 1. Leave the address empty, and tap **Save
and restart**. About 20 seconds later it is streaming, and the server's log
names it:

    client identified: esp32-cam 192.168.1.37:52110 (version 0.2.0, frames 1024x768)

### 5. Aim and shoot

Point the camera at the screen. The red LED turns solid and the cursor
follows. The trigger, or a wire from IO13 to GND, is the left mouse button.
Run your game in a window or borderless, as exclusive fullscreen hides the
tags.

Then [calibrate its lens](settings.md#calibrate-the-lens). Zeroing, which
corrects a camera that does not point along the barrel, can so far be started
only from a phone that aims: fix the camera in the shell as straight as you
can.

## What the red LED says

| LED | Meaning | If it stays so |
| --- | --- | --- |
| Slow blink, once a second | Joining the Wi-Fi | Check the network's name and password, and that it has 2.4 GHz |
| Fast blink, 4 a second | Looking for the server | Check that it runs, the [firewall](pc-setup.md#open-the-firewall), and that both are on one network. Or enter the PC's address in setup mode |
| Three flashes, pause | A wrong setting, most often the token | Read the server's log, or the board's serial log |
| Brief flash each second | Streaming, but it sees no markers | Step back, or turn toward the screen |
| Solid | Streaming, and it knows where it aims | |
| Two flashes every 2 s | Setup mode | Join `Boresight-XXXX` from a phone |

The server knows more. Its log says why a token was refused, and
`/sessions` lists each gun with its frame counts, delay and button presses:

    curl 'http://192.168.1.20:7331/sessions?token=choose-your-own'

After a wrong token the board waits 30 seconds before it tries again. After a
lost network or a restarted server it tries after 1 second, and then less
often, up to every 30.

## Wiring

| Connection | Pins | Notes |
| --- | --- | --- |
| Trigger | GPIO13 and GND | Two wires and no resistor |
| Side button A | GPIO14 and GND | Optional. A right click unless [you set it otherwise](settings.md#the-side-buttons) |
| Side button B | GPIO15 and GND | Optional. Does nothing until you set it |
| Power | 5V and GND | At least 1 A, with the capacitor across them |
| Status LED | GPIO33 | On the board already: the red LED |

![Trigger wiring: one side of the button to IO13, the other to the GND two pins above it, beside 5V, both on the same row](../firmware/boresight-cam/docs/trigger.svg)

The trigger's two legs go to IO13 and the GND two pins above it, either way
round.

Side buttons need firmware 0.2.0 or later; the server logs a gun's version when
it connects. If [the latest release](https://github.com/Akay7/Boresight/releases)
is older, [flash a build of your own](#other-ways-to-flash). Pins with nothing
wired to them never count as pressed.

Put buttons nowhere else. The firmware refuses at boot to use a pin other
than these three, because the rest are taken: GPIO0, 2, 12 and 15 set how the
chip starts, GPIO1 and 3 are the serial log, GPIO4 is the white flash LED,
GPIO16 is the memory, and the camera has the others. **GPIO12 held high at
power-on stops the board from starting.** GPIO15 held low only silences the
chip's own boot messages. To use GPIO14 or 15 for something else, set that
button's GPIO to -1 in `menuconfig`.

Inside a shell the board's own antenna loses range. Keep metal away from it,
or use the u.FL connector for an external one, chosen by moving a 0 Ω
resistor beside it.

## Setup mode

Setup mode is where the board gets its Wi-Fi, server, token and camera
settings, from a phone. It opens by itself when no Wi-Fi is stored. To open it
later, hold the trigger (or join IO13 to GND) for 5 seconds from power-on,
until the LED gives two flashes every 2 seconds, and let go.

Join `Boresight-XXXX`, which has no password. The page opens by itself, as at
a hotel's Wi-Fi; if not, open <http://4.3.2.1/>.

| Setting | Notes |
| --- | --- |
| Network, password | Pick one in range or type its name. 2.4 GHz only |
| Address, port | Leave the address empty to find the server by itself |
| Token | Letters, digits and `- . _ ~` |
| Resolution, JPEG quality, frame-rate cap, exposure, gain | See [Camera settings](#camera-settings) |

- **Save and restart** stores everything, if every field is valid. The
  password and token are never shown; leave their fields empty to keep them.
- **Reset to build defaults** erases every setting, the Wi-Fi included, so
  the board starts in setup mode again.
- **Firmware** takes [an update](#update-over-wi-fi).

The network closes when you save, or after 10 minutes. A board that was set up
before then goes back to work; a new one shows the error flashes until you
reset it.

If setup mode does not open, erase the settings through the adapter, wired as
for flashing. The firmware stays:

    uvx esptool -p /dev/ttyUSB0 --chip esp32 erase-region 0x9000 0x6000

**Who could listen.** The network is open and the page is plain HTTP, so for
those minutes anyone in radio range could read what you type, or send settings
of their own. That is why a board that is set up needs the trigger held, and
why the network closes itself.

## Finding the server

With the address left empty, the board looks for
[the server's announcement](pc-setup.md#how-a-gun-finds-the-server) before
each connection and takes the first it finds. Its serial log says which:

    link: no server address: looking for _boresight._tcp
    link: found "Boresight on gaming-pc" at 192.168.1.20:7331 (tls 0)

With two servers on one network, set the address; a set address always wins.

## Flashing wiring

Four wires carry power and serial, with TX and RX crossed over. A jumper from
IO0 to the GND beside it makes the board start ready for flashing.

![Flashing wiring: the adapter's 5V and GND to the board's 5V and GND on the 5V side, its TX to U0R and RX to U0T on the 3V3 side, and IO0 jumpered to the GND beside it](../firmware/boresight-cam/docs/flashing.svg)

Fit the jumper, press RST, flash, take the jumper off, and press RST again.

- **VCC is an output.** Never feed power into it.
- Leave the adapter's BOOT and EN unconnected. The jumper does their job.
- If the board does not answer, move the GND wire to another GND pin.
- On an adapter made for the ESP-01, with a socket for that module, the
  labels are usually the module's own pins: TX then goes where the board's
  U0T is, and RX where its U0R is, not crossed. If flashing cannot connect
  with the jumper on and RST pressed, swap those two wires.
- If the adapter has no 5V pin, wire its 3.3 V to the board's **3V3** pin
  instead, and check every wire before you plug it in. That is enough to
  flash but not to run: once the radio is busy the board resets. Run it from
  5 V.

## Other ways to flash

All of them keep the settings stored on the board, unless you choose to erase
them.

**The flashing page** offers the latest release. No Wi-Fi, server or token is
built into it. Safari, phone browsers and VS Code's own browser cannot use the
adapter; the page then offers the files to download. Each release has the same
files on GitHub.

**A build of your own, from the browser.** Build it, serve the site from your
checkout, and open `http://127.0.0.1:8000/Boresight/flash/`:

    firmware/boresight-cam/tools/idf.sh device build
    uv run --group docs mkdocs serve

**From the command line.** The build needs Docker, or Podman with
`CONTAINER=podman` set, and `uvx` fetches the flasher. Its warnings about deprecated options are harmless. An
adapter that shows up as `/dev/ttyACM0` needs that port instead:

    cd firmware/boresight-cam
    tools/idf.sh device build
    cd build
    uvx esptool -p /dev/ttyUSB0 --chip esp32 write-flash @flash_args

**With ESP-IDF installed**, see
[the firmware's README](../firmware/boresight-cam/README.md).

## Update over Wi-Fi

In setup mode, choose the new `boresight-cam.bin` under **Firmware** and tap
**Upload and restart**. It is in each release, and in
`firmware/boresight-cam/build/` after a build of your own. Settings are kept.

The board writes it beside the running firmware, checks it, and restarts into
it. It refuses anything that is not a complete Boresight firmware for a board,
and says why. If the new one resets before it reaches the server or setup
mode, the board goes back to the old one by itself, and the log says so:

    ota: update to 0.2.0 in ota_1 did not start: rolled back to 0.1.0 in ota_0

A board flashed before November 2026 may lack the room for two firmwares. It
then needs one more flash through the adapter, without erasing.

## Camera settings

The default is 1024×768. A marker has to be about 25 pixels wide to be found
reliably, and an 80 mm one at about 3 m is just that. Measured on rendered
pictures, as this camera sees them:

| Resolution | Marker width | Frames aimed by guesswork | Largest aim error |
| --- | --- | --- | --- |
| 800×600 | 18 px | 12 of 20 | 276 mm |
| 1024×768, the default | 25 px | 0 | 2.9 mm |
| 1280×720 | 31 px | 0 | 2.2 mm |
| 1600×1200 | 39 px | 0 | 1.8 mm |

More pixels cost frame rate: above 800×600 the camera switches to a slower
mode, which roughly halves it. On a real board 1024×768 gives about 12.5
frames a second. Choose 800×600 only with larger markers (110 to 120 mm at
3 m) or from closer. 1280×720 cuts off the top and bottom of the view. The
pictures had no motion blur, which favours the faster mode.

## Encryption

The board needs no TLS, unlike a phone. Without it, anything on your Wi-Fi can
read the token as it passes, and the token is what protects your mouse.

To use `--tls`, turn on **Connect over TLS** in `menuconfig`, and copy the
server's certificate in before you build and flash:

    cp .boresight/server.crt firmware/boresight-cam/main/server_cert.pem

The board then trusts that certificate and no other. The server prints its
fingerprint as `sha256`, and the board logs the same one at boot, so a
certificate that has changed shows as two that differ. It changes when the
PC's address does; a fixed address from your router avoids that. A board
without TLS never connects to a server with it, nor the other way round, and
its log says so.

One `--tls` server serves phones and boards together.

## Without a board

The firmware also builds and runs in an emulator, with only Docker or Podman
installed: see [Development](development.md#the-firmware-without-a-board).
