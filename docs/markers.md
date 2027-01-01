# Markers

Boresight finds your screen by eight black and white square tags round its
edge. Each has its own number and a known place, so the camera needs to see
only some of them. They can be drawn on the screen or printed.

| | On the screen | Printed |
| --- | --- | --- |
| To set up | Nothing to print or measure | Print, cut, attach, and measure the places |
| Picture covered | About 6.5% | None |
| Light | They glow, so a dark room is fine | They need light, and matte paper |
| How close you can play | Closer: the tags are inside the picture | Not much closer than 1.8 m with the reference layout |
| Where it works | Linux, except GNOME on Wayland. Windows untried | Any screen |
| Exclusive fullscreen | Only [Vulkan games](#games-in-exclusive-fullscreen) | Yes |

Start with the screen. Printed ones are for when it cannot work, or when you
want the whole picture.

## Draw them on the screen

Install the extra once, then start the server in your desktop session:

    uv sync --extra overlay
    uv run boresight

Tap **On-screen** in the Markers row on the phone. The server draws the tags,
learns the screen's size, and aims by them from the next frame. **Printed**
stops it. You can switch while aiming.

For a gun with no screen, or to have them at every start, put this in
[the settings file](settings.md#the-settings-file):

```toml
[view]
marker_source = "screen"
```

Mouse and keyboard pass straight through the tags to what is below, and so do
the gun's own clicks.

### How much they cover

The tag's size follows from the [sizing](#size-and-distance) below, at 4.5% of
the screen's width:

| Display | Tag | Gap to the edge | Covers |
| --- | --- | --- | --- |
| 1280x720 | 58 px | 14 px | 6.4% |
| 1920x1080 | 86 px | 22 px | 6.5% |
| 2560x1440 | 115 px | 29 px | 6.5% |
| 3840x2160 | 173 px | 43 px | 6.5% |

If the game shows a 4:3 picture on a wide screen,
`--overlay-picture-aspect 4:3` puts the tags in the bars beside it, where they
cover nothing.

### Move them off a taskbar

The tags keep clear of panels and docks that the desktop reports. With several
monitors on Linux it can miss one. Then tap **+** in the phone's Markers row
until the tags are clear, or start with a margin:

    uv run boresight --overlay-extra-margin-px 50

### Run the overlay by itself

For a script, or a server without a display. The server has to be told the
size the overlay uses:

    uv run boresight-overlay                     # in one terminal
    uv run boresight --markers screen:1920x1080  # in another

`uv run boresight-overlay --report-only` prints that size and draws nothing.
`--tag-px` sets another tag size, for an unusual distance.

### Where it works

| System | On-screen markers |
| --- | --- |
| Linux, X11 | Yes |
| Linux, Wayland: KDE, sway, Hyprland | Yes |
| Linux, Wayland: GNOME | **No.** It lets no program draw above other windows |
| Windows | Untried |
| macOS | No |

Where it cannot work, the overlay refuses to start and says why.

### Games in exclusive fullscreen

Nothing can be drawn above a program in exclusive fullscreen, so run games
and emulators in a window or borderless.

If a game has no such mode but draws with Vulkan, a second way draws the tags
inside the game's own picture. That covers native Vulkan games, and Direct3D
9 to 12 games through DXVK or VKD3D-Proton. It is a small native component
that you build once:

    cmake -S native/vulkan_overlay -B native/vulkan_overlay/build
    cmake --build native/vulkan_overlay/build

Then, for that one game, in Steam's launch options:

    /path/to/Boresight/.venv/bin/python -m boresight.overlay.vulkan_backend --screen 1920x1080 -- %command%

Use the full path: Steam starts games from their own folder, where `uv run`
does not find the project. It affects only the game you start this way.
Details and how to check it are in
[its README](../native/vulkan_overlay/README.md).

## Print and place them

1. Open `http://localhost:7331/markers` on the PC, or tap **Printable marker
   sheet** on the phone.
2. Print at 100% scale, never "fit to page", on **matte** paper or card.
   Gloss reflects the screen and blots out part of a tag. Two tags fit on an
   A4 page; the default eight of 80 mm take five pages with the instructions.
3. Check one tag with a ruler.
4. Cut on the dashed line, not along the tag. The white border, one cell wide
   (13.3 mm at 80 mm), is what the camera finds the tag's edge by. Keep it
   white and uncovered.
5. Attach them round the screen in these places, flat and upright, with
   **▲ TOP** up:

           0 ──── 4 ──── 1
           │              │
           7    screen    5
           │              │
           3 ──── 6 ──── 2

6. Measure where each one is, and [write it down](#describe-your-layout).

Two mistakes give no error, only a wrong aim:

- **Swapping two tags.** The number says where a tag is.
- **Turning one on its side.** It is still recognised, but its corners are
  then taken for each other. With all eight in view the others hide most of
  the mistake (1.77 mm with every tag turned); with one or two in view the aim
  is off by nearly a tag's width.

The four in the middle of the edges matter as much as the corners: close up,
the camera does not see the corners.

## Size and distance

The camera needs about 20 pixels across a tag, at the least:

| Distance | Field of view | Resolution | Smallest tag |
| --- | --- | --- | --- |
| 3 m | 60° | 640x480 | about 110 mm |
| 3 m | 60° | 1280x720 | about 55 mm |
| 3 m | 30° | 1280x720 | about 28 mm |

A narrower lens helps more than more pixels, but loses tags close up.

Printed tags sit outside the picture, so **there is a nearest distance**. Too
close, the camera sees only the picture and no tag. With the reference layout
(a 1220 mm wide screen, 80 mm tags, a 45° lens) nothing is seen at 1.4 m, and
aiming works from 1.8 m. Tags on the screen do not have this limit, and a
second ring of smaller tags helps printed ones. The measurements are in
[How it works](how-it-works.md#distance).

`/markers?size_mm=110` prints another size, and
`/markers/layout.toml?size_mm=110` gives the matching layout.

## Describe your layout

The places are in a TOML file, in millimetres from the top left corner of the
picture, x to the right and y down. Each tag's `x` and `y` are its own top
left corner. A tag on the frame has a negative place, or one past the screen's
size:

```toml
screen_width_mm = 1220
screen_height_mm = 686

[[marker]]
id = 0
x = -120
y = -120
size_mm = 80

[[marker]]
id = 4
x = 570
y = -120
size_mm = 80
```

Give one entry to each tag. Sizes may differ. Then start the server with your
file:

    uv run boresight --markers file:my-tv.toml

The file that comes with Boresight, `src/boresight/config/markers.toml`, is
the reference layout that its measurements were made with. It is not your TV.
The printed sheet follows your file, so a layout of your own is labelled
right.
