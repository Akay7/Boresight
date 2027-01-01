# Reviewing a gun before anyone prints it

The checks (`uv run boresight-case check`) follow a gun's build steps on
its model. They cannot tell whether the steps make sense to the person who
follows them, or whether a part from a shop is what its listing says. This
list is for that. Use it before the first print of a new gun, and after a
change to its build order, its wiring or its instructions.

A reviewer reads and measures, and changes nothing. Each part below can go
to a different reviewer, who should not have written what they review.

## What the checks already cover

Do not repeat these by hand. If one looks wrong, say so: that is a finding
about the check.

| Check | It finds |
| --- | --- |
| `complete` | a part, lead or lead's end that no step uses, or two do, or a part left on the bench |
| `order` | glue before its parts are in or before the last test, a test left out or made too early, a wire soldered before it is laid in |
| `joints` | a wire on the wrong pin, on no pin, or two different ones on one pin; a switch turned round |
| `motion` | a part that hits another on its way in, or where it sits |
| `clips` | clips that catch on nothing |
| `held` | a part the finished gun does not hold |
| `openings` | a wired part pushed through a hole its other end cannot pass |
| `reach` | a joint, screw, pin or port that no tool or finger gets to |
| `room` | something in a space that must stay clear |
| `use` | too little room for the camera's view, a finger, a thumb, or a USB plug or cable |
| `pads` | a part whose pins miss the board it is soldered to |
| `lead length` | a lead too short at the moment it is connected, or for its way through the gun |
| `stow` | a lead with no room for its extra length |
| `laying` | a wire with no open way into its groove |
| `wires` | a groove, mouth or gap too narrow for its wires |
| `printing` | undersides over air, and walls, floors and roofs too thin to print |
| `over-voltage` | a pin or part given more than it takes, in use or in a bench test |
| `back-feed` | a supply that feeds another |
| `short` | a supply joined to ground |
| `overload` | a part or a supply that carries more than its rating |
| `unsupplied` | a part whose supply no wire brings, or whose supply is too low after its cable |
| `returns` | a board or a switch with no way back to ground |
| `fuse` | cells that reach a bare contact or a switch with no fuse |
| `polarity` | a battery contact or pad with no word on which pole it is |
| `ways` | a lead's table that disagrees with the netlist, or a lead only one of them has |
| `limits` | a limit with no source |

For the small gun, `check --small` also runs the checks of its own shape
(`small/checks.py`): what rattles, the trigger's and buttons' travel, the
view, the antenna, the wires in their grooves, and a hole or a thin place
in the outside (`shell`). Its plan gives `held`, `pads` and `stow` nothing
to look at, and `order` and `joints` get nothing from the modular gun's.

They trust what they are given: sizes in `vendor.py`, limits in `nets.py`,
the tools in `buildability/reach.py`, and the paths in
`buildability/plans/`.

## 1. Build it from the text alone

Use only `README.md`, the gun's own guide (`small-gun.md` or
`modular-gun.md`) and its `bom.md`. Go step by step, as someone
who has never seen the gun.

- [ ] At each step, do you have every part it names, and can you tell which
  part that is and which way round it goes?
- [ ] Is anything needed that no step mentions: a tool, a cut length,
  stripping a wire, a test before the gun is closed?
- [ ] Joints made on the open bench are not checked for reach. Can an iron
  get to each without touching the pin beside it?
- [ ] Does a step say to do something, and only later what to check before
  it?
- [ ] Could a step be read in two ways? What happens to someone who reads
  it the wrong way?
- [ ] Does the parts list hold everything the steps use, and nothing they
  do not? Look for the cells, the total length of wire, and sockets the
  gun does not use. No check reads these.
- [ ] Does glue, solder heat or a filament's softening point spoil
  something close by? Glue fumes can haze a lens.
- [ ] Can a mistake be undone? If not, does the text say so before the
  step?
- [ ] For each thing a user does later (cells, charging, cables, the SD
  card, flashing), is there a step list, and is it true?

## 2. Electronics

- [ ] Compare every pin in the wiring tables with the board's datasheet,
  not with this project's own tables.
- [ ] Is each limit in `nets.py` right for the part people will buy? The
  ones marked `listing` and `estimate` matter most.
- [ ] Is there a state the netlist leaves out: the switch moved while a
  cable is in, a drawer changed while the gun is on, a flat cell, a plug
  half in?
- [ ] Which pins does the chip read at power-on, and can a held button or a
  driver change them?
- [ ] What happens if a wire comes off and touches its neighbour?
- [ ] What does the firmware do when the power dips in the middle of a
  game? The netlist knows no timing.

## 3. Claims against the model

- [ ] Take each number and each "it can", "it holds" and "no tool" in the
  text, and measure it on the model or in the code.
- [ ] Try each setting the text names on the software that reads it.
- [ ] Are the listed sizes in `vendor.py` those of a part you can buy
  today? Compare two shops. The camera's body, a USB cable's jacket and a
  keycap's height differ most.
- [ ] Does the coupon print each fit the way the gun prints it, or lying
  another way?
- [ ] Look at each known fault in `buildability/known_faults.toml`: is it
  said plainly enough, and is it still the whole of it?

## 4. Can the checks fail?

- [ ] Change the model, the steps or the netlist in a way that must break
  the gun. Is it reported, and is the right part named?
- [ ] Does each planted fault in `buildability/faults.py` still look like a
  mistake someone could make?
- [ ] Is a tool or a path described more kindly than a real hand allows?
- [ ] Does a check take its limit from the same number it checks? Shrink
  that number, and see whether the check shrinks with it.
- [ ] Is a step's path the way a person would go, or one that happens to
  be clear?

## Reporting a finding

Give the gun, the step or line, what is wrong, how you confirmed it (a
measurement, a datasheet, a command and its output) and how sure you are.
Say what you looked at and found sound, too.

Then, for each finding someone else has confirmed:

1. If a check can catch it, plant it in `buildability/faults.py`, and make
   the check report it.
2. If it is not fixed at once, list it in
   `buildability/known_faults.toml`. The gun's parts list then says so.
3. If no check can catch it, add a line to this file, in the part where a
   reviewer would meet it.
