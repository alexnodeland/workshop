# Exhaust parts

Parts that take a printer's exhaust somewhere else, built and checked by `build.py`: `make exhaust` from the
repository's root (FreeCAD), then `make -C models/exhaust slice` for the Bambu Studio projects. Its page on the
website: [workshop.alexnodeland.com/parts/window-vent](https://workshop.alexnodeland.com/parts/window-vent/).

## Window vent

A slim vent that takes 100 mm (4-inch) flexible duct out through a double-hung window. The lower sash closes down
onto a 220 mm slot that lies on the sill. Room-side of the sash the passage crosses the stool strip, then a hopper in
front of the strip's edge turns the air down into a short tube leaning 45° to the left, which ends in the cuff the
duct slides over, so the duct runs down along the wall. A crosshatch grate across the mouth keeps animals out. It
comes out of the window between prints.

| File | What it is |
|------|------------|
| `out/window-vent.stl` | The vent on its roof, as it prints |
| `out/window-vent.step`, `out/window-vent-installed.step` | The same, as it prints and as it sits in the window |
| `out/coupon-cuff.stl` | The cuff's last 20 mm, standing upright: the bead and the clamp's band, to try a duct on. Optional: the cuff's collar and bead are the sizes a printed collar already holding this duct has |
| `out/coupon-floors.stl` | The slot from its left end to the second rib, on its roof: the level floor's bridges, the end wall's chamfer, the feet and the grate, to try in the window and print before the vent |
| `out/window-vent.3mf`, `out/coupon-cuff.3mf`, `out/coupon-floors.3mf` | Each sliced for the X2D in PETG (`slice.sh`) |

### Version 3, and why

The first version printed lying on the slot's end, and two things went wrong. Its grate was five slats, each a fin
0.84 mm thick and 5 mm deep, tied to the rest only where a rib crossed it every 60 mm of print height: the nozzle
shook them, and they printed blobby and uneven. And a tube leaning 45° with its end on the bed starts as a ridge in
mid-air, so the cuff's rim needed tree supports. This version:

- **Prints on its roof.** The roof is one plane, 400 cm² on the bed: no brim, no supports. Turned over, every face
  that faces up in the window faces down as it prints, so the design keeps each one at 45° or steeper, and the few
  that can't be (the floors) are bridges from rib to rib.
- **A crosshatch grate.** Two families of bars leaning ±45°, 1.26 mm across each layer (three lines), 4.6 mm square
  openings standing on a corner. Each bar grows from the bar or wall below it, and the bars cross every 5.5 mm, so no
  part of the grate stands free.
- **One rounded outline.** The plan is one closed curve: 20 mm corners room-side, 6 mm at the mouth, and an S of two
  20 mm arcs where the slot's left end steps in behind the hopper. The hopper's edges are rounded 16 mm, its point
  (the keel) 8 mm.
- **A smooth root.** The hopper's outlet becomes the round tube over 20 mm, in a ruled loft that starts 16 mm inside
  the hopper's front edge. The outlet's end on the keel's side comes to a point (its flanks 55° off the slot's
  depth), so where the bore's top leaves the hopper's sloping face it climbs at 35° as it prints instead of starting
  as a 64 mm ridge in mid-air.
- **220 mm wide** instead of 240, with eight ribs, so no floor bridges more than 23.5 mm.
- **A level floor on feet, for a 14° sill.** The floors coupon, tried in the window, showed the sill slopes 14° to
  the stool strip, not the 3° we had from photos, and the slot rocked: the sash pressed it down and the part over
  the strip lifted. The floor is now level and the ribs and end walls carry on under it as feet cut to the sill, so
  the floor prints as a level bridge whatever the sill's slope.
- **A chamfer under the floor at the end walls.** The coupon's strands were the floor's first-layer wall loops
  hanging over the end channels, not its bridges. A 45° chamfer there carries them a layer at a time, and the slice
  check now fails anything but a bridge over air.

### How it sits in the window

The model's frame: x across the window (positive to the right, seen from the room), y outward (0 at the closed sash's
room-side face, negative into the room), z up from the sill under the sash.

- The **slot** (y 0 to 47) lies on the sill, which slopes down outward at 14° to the stool strip's top. Its floor is
  level, where the step off the strip meets the sill, and its ribs and end walls carry on below it as **feet** cut to
  the sill's slope, so it stands on the sill across its width while the floor prints as a level bridge. The pockets
  between the feet open outward only. The sash rests on its roof at `SLOT_H`, and foam weatherstrip on the roof
  seals against it. Off the measured slope it still seats: on a steeper sill the heel lands flat on the strip, and
  on a shallower one the feet's tips at the mouth land first and the roof tips up a little outward.
- Room-side of the sash the floor clears a raised **stool strip** by 0.5 mm, so the slot sits flat where the sash
  presses on it, and steps down off the strip at 45° outward of its edge. The roof stays one plane all the way.
- The **hopper** hangs in front of the strip's edge. Below the strip's top nothing comes nearer its front edge than
  `OAK_GAP`; the wall under the strip was not measured, so the build treats the strip as solid all the way down. The
  hopper's two sloping faces are 45°: its left face is the outlet's plane, square to the tube; its right face reaches
  the slot's right end, so every channel between the ribs empties into it.
- The **cuff** leans 45° to the left and takes the duct over the outside: a 97 mm collar, a 101 mm bead at its end
  whose back tapers into the collar, and 17 mm of straight collar behind the taper for a hose clamp. Its axis, carried
  up, passes through the middle of the slot the sash holds, so the duct's pull neither levers the vent off the sill
  nor twists it in the window. Its end is 102 mm below the sill.
- The vent reaches 157 mm into the room from the sash's face.
- The **mouth** stops `REACH` past the sash's outside face, leaving 58 mm before the storm window's frame for the air
  to turn up and out through the storm window's screen. Raise the storm window's lower glass while it vents.
- Inside, **ribs** under the roof carry the sash's weight and keep the floors' bridges short; they carry on 5 mm deep
  under the hopper's roof. Shallow **stiffeners** (6 mm) run down the hopper's front and back faces at each rib and
  across its sloping faces at mid-depth, so its big flat panels don't drum, without walling off the air.
- **Seal the meeting rail.** With the lower sash raised 1¼ in, the two sashes no longer meet, and exhaust in the
  space behind the lower sash can find its way back into the room over the lower sash's top rail. Press a foam strip
  into the gap between the sashes there, as window air-conditioner kits do.

### Airflow

The build measures the free area along the passage, each across its own leg, ribs and bars taken out:

| Where | Free area |
|-------|-----------|
| The cuff's bore | 69.1 cm² |
| The outlet, in the hopper's wall | 47.2 cm² |
| The outlet | 47.7 cm² |
| The hopper's mouth | 130.9 cm² |
| Into the hopper | 40.3 cm² (the narrowest) |
| Over the stool strip | 43.0 cm² |
| The throat, over the strip's edge | 43.0 cm² |
| The slot under the sash | 66.1 cm² |
| The grate | 47.9 cm² |

The stool strip takes 3/8 in out of the sash's 1¼ in opening, so the passage over it is the tight part. `AREA_MIN`
(40 cm²) keeps every section at least about 58 % of the bore, and a sweep of sections along the passage and the tube
holds it everywhere between the named ones.

### Numbers, and where each came from

| Parameter | Value | Source |
|-----------|-------|--------|
| `SASH_T` | 35.0 | Measured: the sash's thickness |
| `STOOL_STEP` | 9.5 | Measured: the stool strip stands 3/8 in above the sill under the sash |
| `OAK_D` | 51 | Measured with a ruler: the sash's face to the stool strip's front edge (2 in) |
| `SILL_DEPTH` | 105 | Scaled from a ruler photo: the sash's room-side face to the storm window's frame |
| `SILL_SLOPE` | 14 | Measured: the floors coupon, seated on its 3° floor on the sill, read 10° on its roof with a phone's level, so the sill is 13° from level, and the stool strip falls 1° toward the room. The vent sits on both: 14° between them. The 3° the first versions took from photos let the slot rock on the sill, and the part over the strip lifted when the sash closed |
| `SILL_BAND`, `TILT_MAX`, `SEAT_GAP_MAX` | 12 to 16°, 2°, 1.5 mm | The build seats it on a sill 2° either side of the measurement: the sash comes down level and presses it onto the sill and the strip until it can go no lower, worked out from the vent's own underside. At 12° its roof tips up 1.3° outward and leaves 0.8 mm under the sash at the room side; at 16° the heel lands flat on the strip and the step's foot on the sill, level. It fails past a 2° tilt or a 1.5 mm gap under the sash or over the strip |
| `SLOT_H` | 31.75 | Chosen: 1¼ in, how far the sash stays open |
| `SLOT_W` | 220 | Chosen: the narrowest whose passage over the strip keeps `AREA_MIN` with margin |
| `REACH` | 12 | Chosen: the mouth past the sash's outside face; leaves 58 mm before the storm frame |
| `OAK_GAP` | 5 | Chosen: clearance in front of the stool strip's edge |
| `DUCT_ID` | 100 | The duct's nominal bore (100 mm / 4 in) |
| `COLLAR_OD`, `BEAD_OD` | 97, 101 | 3 mm under the bore so the duct slides on and a clamp closes it; 1 mm over so the duct stretches over the bead and holds |
| `WALL`, `FUN_T`, `SKIN` | 0.84, 0.84, 0.72 | Two lines for walls that stand up as it prints and for the hopper's sloping walls; three 0.24 mm layers for the roof and floors |
| `COLLAR_WALL` | 1.6 | Under a hose clamp |
| `RIB_T`, `BRIDGE_MAX` | 0.84, 25 | Ribs as many as keep each floor's bridge under 25 mm: eight, 23.5 mm apart |
| `END_CHAMFER` | 2.5 | Where a floor meets an end wall inside, along the straight walls: a 45° chamfer under the floor's first layer, which lays three of its wall loops inboard of the wall (1.3 mm) |
| `R_HOP`, `R_KEEL`, `R_FL` | 16, 8, 16 | The hopper's edges. The keel can't be rounder: inside, as it prints, its round (8 less the wall) is a ceiling, and the part of it flatter than 45° is 1.4 times that radius across, 9.9 mm, which bridges |
| `GAP_MAX` | 5.0 | A house mouse passes about 6 mm |
| `VOL_MAX` | 153 cm³ | About 170 g of PETG |

### Checks (`build.py` runs them on every build)

- One valid solid, 228 × 204 × 134 mm, every rounding applied; its passage one solid, sealed, open only at the mouth
  and the cuff's end; the transition's inside within its outside. At most `VOL_MAX`.
- Stand-ins of the window, each with zero overlap: the sash closed onto the roof (and up to 3 mm short of the strip),
  the stool strip (solid below, with `OAK_GAP` to spare in front), the sill at 14°, the storm window's frame. Seated
  by the sash on a 12° and a 16° sill, it clears both and the strip's face, its roof tilts at most `TILT_MAX`, and no
  gap under the sash or over the strip passes `SEAT_GAP_MAX`. At least 40 mm from the mouth to the storm frame.
- The bore's axis, measured from the built bore, passes through the slot's middle.
- The cuff's bore is clear, nothing stands proud of the collar behind the bead, the bead is 101 mm, and at least 26 mm
  of tube.
- The grate: every opening, shrunk by half of `GAP_MAX`, vanishes, so none holds a 5 mm circle.
- Air: the narrowest free area at least `AREA_MIN`, and the grate not the bottleneck.
- Printing on its roof: no face off the bed slopes past 45° from vertical but the floors' bridges, the keel's arch
  and the bead's taper (each facet the mesh flags is judged again by the solid's own surface there); no layer starts
  in mid-air; no downward ridge hangs; the outlet's lip climbs at 33° or more. It fits the X2D and stands on its roof.
- Each STL is one watertight body.

`slice.sh` then reads the slicer's own G-code back (`slice_check.py`): every bridge runs across the ribs; nothing
but a bridge lies over air (nothing on the layer below within 0.4 mm) except along x for the rib-to-rib span, for
12 mm any way, or in the keel's arch or the bead's taper; and with supports on in critical regions only, the
slicer's supports touch nothing but the keel's arch and the bead's taper. The over-air check fails on the vent as it
was before `END_CHAMFER`: the floor's wall loops hung 68 to 70 mm along each end wall.

`SILL_DEPTH=85` and `SLOT_H=26` each make a check fail: the turning room and the air.

### Print

PETG, on its roof, 0.24 mm layers, five walls (every wall prints as solid perimeters), no brim, no supports.
`slice.sh` sets `bridge_angle` to lay every bridge along x, across the ribs: left to choose, Bambu Studio bridged
the floor's two end channels along their 68 mm length. Inside the hopper's point, the keel's arch closes as a short
bridge, out of sight. The vent: 6.2 h, 169.0 g. The cuff coupon: 0.45 h, 16.9 g. The floors coupon: 1.1 h, 20.7 g.
