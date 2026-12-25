# Proposal

## Why

The modular case is sized for an adult hand and has about 20 printed parts,
a hub board, a battery drawer and 7 bolts. A child needs a gun that fits a
small hand and is nothing more than the camera board, a trigger and a cable:
few parts, nothing to come loose, and quick to print.

## What Changes

- A new, separate **small gun** for a child's hand, alongside the modular
  case and sharing nothing with its bones, ports or covers:
  - **ESP32-CAM** in the nose, standing upright with the camera at the top
    and the antenna at the bottom (as in the modular nose);
  - a **Cherry MX switch with a standard 1u keycap** as the trigger, pressed
    straight back by the finger;
  - **two spare buttons** on the left side for a right-handed thumb: two
    more Cherry MX switches with 1u keycaps, sunk in wells so only the top
    of each keycap stands out, wired to IO14 and IO15 for actions to come;
  - **power only through a USB cable** that leaves the bottom of the grip;
    no battery, regulator, hub, power switch or plugs. A capacitor behind
    the board carries it through the radio's bursts of current.
- **Two halves, glued.** The body is split down the middle. Each half
  prints lying on its flat outer side with the seam face up, so the
  pockets and grooves open upward and nothing needs support. The halves are
  glued along the seam; the grip can also be wrapped in tape. There are no
  screws, nuts or printed clips. Once glued the gun is sealed and is not
  meant to be opened.
- **Wires run inside.** Grooves in the seam face close into tubes when the
  halves meet. Wires solder straight to the board's header pins and the
  switches, with no plugs. The cable bends through the grip, the trigger
  guard and the chin, which together with the glue keeps it from pulling
  out.
- **Build and checks**: `boresight-case build-small` writes the two halves
  (STL and 3MF, in print orientation), a parts list with the wiring table,
  and an exploded view. `build --all` and CI publish it too. Checks:
  - bed fit and no support;
  - no interference;
  - the camera's view;
  - metal kept away from the antenna;
  - every wire inside its tube;
  - hand-size limits.
- **Firmware is not changed.** The trigger on IO13 works as today, and so
  does holding it at boot to open setup. The two spare buttons are wired
  but do nothing until a later firmware and server change gives them
  actions; today's firmware also refuses IO15 as a button pin.
- **The steel-fasteners-only rule doesn't apply to this gun.** It applies
  to the modular case and stays there. The small gun is held by glue
  because that is what the user asked for.

## Capabilities

### New Capabilities
- `case-small-gun`: the small, sealed ESP32-CAM gun for a child's hand. It
  covers:
  - its parts, sizes and wiring;
  - how it prints and is glued;
  - its checks;
  - how it is built and published.

### Modified Capabilities
(none)

The modular case's specs (`case-fabrication`, `case-modules`, `case-skins`)
are unchanged. The small gun's requirements restate the print rules it
shares with the case, such as the bed size and the 45° and 10 mm bridge
limit, so this change doesn't touch requirements that the in-progress
`rework-case-bones-and-modules` change is also editing.

## Impact

- **New code:** a `boresight_case.small` package for the body halves,
  layout, assembly, checks, parts list and drawing.
- **Shared code it reuses:**
  - `geom`, `mesh`, `checks`, `model` and `vendor`;
  - the fit settings in `Printer`;
  - `export.write_mesh`.
- **Vendor additions:** a 1u MX keycap and a USB power cable. Wire, glue
  and tape are consumables.
- **CLI:** a new `build-small` command, and `build --all` also writes
  `small-esp32-cam/`.
- **Elsewhere:** CI's case job publishes the small gun too. The case README
  gains a section on the small gun.
- **Not changed:** firmware, server and the modular case's parts.
