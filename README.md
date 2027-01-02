# Boresight

A light gun for any screen. A camera on the gun sees small black and white
tags round your screen, and Boresight works out where you aim and moves the
mouse there. The trigger clicks. Any game or emulator that can be played with
a mouse can be played with it.

It works on a flat screen, needs no infrared bar, and the gun can be a phone
you already have.

## Choose your gun

| Gun | What you need | How far it is | Guide |
| --- | --- | --- | --- |
| **Phone** | A phone with a browser. Nothing is installed on it | Tags found with a real phone; little measured | [Aim with a phone](docs/phone.md) |
| **ESP32-CAM** | A small camera board, a USB-serial adapter, a button and a 5 V supply | In use on a real board | [Aim with an ESP32-CAM](docs/esp32-cam.md) |
| **Raspberry Pi Zero 2 W** | The Pi, a camera and a button. It plugs into any machine as a USB mouse, or aims at its own screen | Never run on a Pi yet | [The Raspberry Pi gun](deploy/pi/README.md) |

The phone and the ESP32-CAM send their picture to a server on your PC. The Pi
does all the work itself.

With only a phone, start with the phone. For a gun with a real trigger, take
the ESP32-CAM. [What works today](docs/status.md) says what has been tried, on
what and when.

**A shell to put it in.** You can print one:
[the small gun](hardware/case/small-gun.md), for an ESP32-CAM and small hands,
can be built but has not been printed yet. The larger modular gun
**must not be built yet**. See [the printed cases](hardware/case/README.md).

**Without a camera on the gun.** Two experiments use a laptop's webcam instead:
[your bare hand](experiments/hand/README.md), and
[any gun with coloured balls on it](experiments/balls/README.md).

## Try it with a phone

On a Linux PC, with [uv](https://docs.astral.sh/uv/) installed, and an Android
phone plugged in with USB debugging on. The server needs
[access to uinput](docs/pc-setup.md#access-to-uinput) first, once.

    git clone https://github.com/Akay7/Boresight
    cd Boresight
    uv sync --extra overlay
    adb reverse tcp:7331 tcp:7331
    uv run boresight

Open `http://localhost:7331` on the phone, tap **Start streaming**, then
**On-screen**. Eight tags appear round your screen. Point the phone at it: the
cursor follows, and **Trigger** clicks.

Wi-Fi, an iPhone, and what to do when it does not work are in
[the phone's guide](docs/phone.md).

## How it works

1. Tags with known numbers sit at known places round the screen, drawn on it
   or printed.
2. The camera on the gun sees some of them.
3. From their corners comes the exact place on the screen that the camera
   points at.
4. That is smoothed, and becomes the position of the mouse. The trigger holds
   the mouse button down.

Nothing is changed in the game, and your own mouse keeps working. More in
[How it works](docs/how-it-works.md).

## All the guides

**To use it**

- [Set up the PC](docs/pc-setup.md): installing, permissions, the server, the
  firewall.
- [Aim with a phone](docs/phone.md), [with an ESP32-CAM](docs/esp32-cam.md) or
  [with a Raspberry Pi](deploy/pi/README.md).
- [Markers](docs/markers.md): on the screen or printed, their size and place,
  and where each works.
- [Settings and calibration](docs/settings.md): zeroing, the lens, smoothing,
  side buttons, several monitors.
- [The printed cases](hardware/case/README.md): what to print, and how.

**To understand or change it**

- [What works today](docs/status.md), and what may come.
- [How it works](docs/how-it-works.md): the reasons and the measurements.
- [Protocol](docs/protocol.md): to write your own client or script.
- [Development](docs/development.md): tests, where things are in the code,
  releases.

The same pages, and a page that flashes an ESP32-CAM from the browser, are at
[akay7.github.io/Boresight](https://akay7.github.io/Boresight/).

## What is in this repository

| Folder | What it holds |
| --- | --- |
| `docs/` | The guides |
| `src/` | The Python package: the server, the on-screen tags, and the Pi gun |
| `firmware/` | What runs on the ESP32-CAM ([README](firmware/boresight-cam/README.md)) |
| `deploy/` | Installing the gun on a Raspberry Pi ([README](deploy/pi/README.md)) |
| `hardware/` | The printed cases, made by code ([README](hardware/case/README.md)) |
| `native/` | An optional part that draws the tags inside Vulkan games ([README](native/vulkan_overlay/README.md)) |
| `experiments/` | Aiming without a camera on the gun |
| `tests/` | The package's tests, and the pictures they use |
| `website/` | What turns the guides into the site, and the flashing page |
| `openspec/` | Plans: what each part has to do, and why it was done so |

Boresight keeps its own files (settings, certificate, calibrations) in
`.boresight/`, in the folder you start it from.

## License

[MIT](LICENSE).

"NES", "Zapper" and "Duck Hunt" are Nintendo trademarks. This project is not
affiliated with or endorsed by Nintendo.
