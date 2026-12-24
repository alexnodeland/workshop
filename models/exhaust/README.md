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
| `out/coupon-slot.stl` | The slot from its left end to the second rib, on its roof, from the hopper's back face to the mouth: four channels of both floors on their fins and haunches, the step, the chute, the feet and the grate. Print it before the vent, and stand it in the window |
| `out/window-vent.3mf`, `out/coupon-cuff.3mf`, `out/coupon-slot.3mf` | Each sliced for the X2D in PETG (`slice.sh`) |

### Version 4, and why

The first version printed lying on the slot's end, and two things went wrong. Its grate was five slats, each a fin
0.84 mm thick and 5 mm deep, tied to the rest only where a rib crossed it every 60 mm of print height: the nozzle
shook them, and they printed blobby and uneven. And a tube leaning 45° with its end on the bed starts as a ridge in
mid-air, so the cuff's rim needed tree supports. Since then it prints on its roof, and turned over, every face that
faces up in the window faces down as it prints.

The next versions had a floor under the slot, level, bridging 23.5 mm from rib to rib. We printed a coupon of it
twice in PETG, and both times the floor strung along every channel: its first layer is laid straight across nothing.
The checks let it through twice, because each allowed a bridge as long as the ribs are apart. This version keeps the
floor, in strips no wider than 5.9 mm, and the checks have no such allowance:

- **Prints on its roof.** The roof is one plane, 400 cm² on the bed: no brim, no supports. Every face off the bed is
  45° or steeper, but the floors' flats, each 5.9 mm wide.
- **A closed duct.** It carries a printer's fumes under a fan's pressure, so nothing of the passage is open to the
  room and no part of the window is one of its walls. The floor runs level over the stool strip, 0.5 mm clear of it,
  steps down at 45° off the strip's edge, and runs level again under the sash to the mouth. The build checks it shut
  two ways.
- **A floor in narrow strips.** 9 ribs, a fin between every two of them, and a 2.1 mm 45° haunch under
  the floor on every rib, fin and end wall leave each floor level for 5.9 mm between two haunches: the widest ceiling
  [our standards](../../STANDARDS.md#printing) print. Every bridge line lands on a haunch at both ends. The haunches
  follow the floor down the step, so the edge of each floor is carried too.
- **Feet.** Under the sash the ribs and end walls carry on below the floor as feet cut to the sill's slope, on the
  underside the floors coupon fitted in the window: the sill at 14°, the 45° step up onto the strip, the strip's
  level.
- **A chute.** Room-side of the floor the underside runs down at 45° to the hopper's back wall, across the whole
  width, in place of a level floor over the gap in front of the strip.
- **A sharp keel inside.** Where the hopper's two sloping walls meet (its point, the keel), the inside is two 45°
  faces that meet in a line, and at the front wall a cone at 45°. A round there is a ceiling: the slicer closed the
  8 mm round with wall loops laid along the keel over air, 54 to 105 mm at a stretch, and a level strip 4.4 mm wide
  the same way. So the keel's outside is rounded 1.2 mm, not 8: the most that leaves 0.7 mm of wall over the
  inside's edge.
- **A crosshatch grate.** Two families of bars leaning ±45°, 1.26 mm across each layer (three lines), 4.6 mm square
  openings standing on a corner. Each bar grows from the bar or wall below it, and the bars cross every 5.5 mm, so no
  part of the grate stands free.
- **One rounded outline.** The plan is one closed curve: 20 mm corners room-side, 6 mm at the mouth, and an S of two
  10 mm arcs where the slot's left end steps in behind the hopper (20 mm ran on over the strip and narrowed the
  passage there). The hopper's edges are rounded 16 mm.
- **A smooth root.** The hopper's outlet becomes the round tube over 20 mm, in a ruled loft that starts 16 mm inside
  the hopper's front edge. The outlet's end on the keel's side comes to a point (its flanks 55° off the slot's
  depth), so where the bore's top leaves the hopper's sloping face it climbs at 35° as it prints instead of starting
  as a 64 mm ridge in mid-air.
- **220 mm wide, and heavier.** The floors, fins and haunches take it from 151 to 188 cm³: 208 g of PETG, where the
  one with no floor was 167 g.

What we turned down, with the numbers:

- **No floor at all**, the slot standing open on the sill and the strip. It sliced with nothing over air but one
  band, at 151 cm³. But it left the 0.5 mm over the strip open to the room, 1.5 cm² of it, on the room's side of the
  sash, where a fan's pressure pushes fumes out; it asked thin feet to seal on rough painted wood; and it made the
  wood a wall of the duct.
- **A floor in a V or as vaults between the ribs.** Over the strip the passage is only 21.5 mm tall, and a floor at
  45° takes half of each channel's width off that. The best V floor left 36.3 cm² over the strip, with about 26
  ribs, and 39.6 cm² even with the slot 240 mm wide: under `AREA_MIN`.
- **A floor two layers thick.** It leaves 40.7 cm² over the strip, not 40.2. But the floor's first layer is
  bridges, so two layers put one solid layer between the fumes and the room. `FLOOR_T=0.48` builds it.
- **Printing it another way up.** On its end, as the first version printed, the cuff's rim starts in mid-air and
  needed tree supports, and the grate's bars and the ribs become fins and bridges. Any other way up needs a new
  hopper and tube, and nothing is wrong with those.

### How it sits in the window

The model's frame: x across the window (positive to the right, seen from the room), y outward (0 at the closed sash's
room-side face, negative into the room), z up from the sill under the sash.

- The **slot** (y 0 to 47) lies on the sill, which slopes down outward at 14° to the stool strip's top. Its floor is
  level, where the step off the strip meets the sill, and its ribs and end walls carry on below it as **feet** cut to
  the sill's slope, so it stands on the sill across its width. The pockets between the feet open outward only. The
  sash rests on its roof at `SLOT_H`, and foam weatherstrip on the roof seals against it. Off the measured slope it
  still seats: on a steeper sill the floor lands flat on the strip, and on a shallower one the feet's tips at the
  mouth land first and the roof tips up a little outward.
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
- Inside, **ribs** and **fins** under the roof carry the sash's weight and the floors; the ribs carry on 5 mm deep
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
| The hopper's mouth | 132.5 cm² |
| Into the hopper | 67.1 cm² |
| Over the stool strip | 40.2 cm² (the narrowest) |
| The throat, over the strip's edge | 40.2 cm² |
| The slot under the sash | 67.2 cm² |
| The grate | 46.5 cm² |

The stool strip takes 3/8 in out of the sash's 1¼ in opening, so the passage over it is the tight part: the floor's
skin, its haunches, the ribs and the fins all stand in it. `AREA_MIN` (40 cm²) keeps every section at least about
58 % of the bore, and a sweep of sections along the passage and the tube holds it everywhere between the named ones.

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
| `WALL`, `FUN_T`, `SKIN` | 0.84, 0.84, 0.72 | Two lines for walls that stand up as it prints and for the hopper's sloping walls; three 0.24 mm layers for the roof and the floors |
| `COLLAR_WALL` | 1.6 | Under a hose clamp |
| `RIB_T`, `N_RIBS` | 0.84, 9 | Ribs and fins two lines thick. 9 ribs, which carry on under the floor as feet and into the hopper, and 10 fins, one in every gap, with 10.1 mm between walls |
| `FLAT_MAX` | 8 | [Our standards](../../STANDARDS.md#printing): nothing flat wider than this prints over air. The build's and the slice's checks both hold to it, with no place let off |
| `FLOOR_FLAT` | 5.9 | The floors' flats: the widest ceiling the standards have printed. A 2.1 mm haunch on every wall brings each channel down to it |
| `FLOOR_T` | 0.72 | The floor over the strip: three layers, the first a bridge across each flat, so two solid layers stand between the fumes and the room. Two layers (0.48) would leave 40.7 cm² over the strip |
| `R_HOP`, `R_FL` | 16, 16 | The hopper's edges |
| `R_KEEL`, `KEEL_HIP` | 1.2, 14 | The keel, outside: the most that leaves 0.7 mm of wall over the inside's sharp edge. Inside it has no round: an 8 mm round outside (7.2 inside) was a ceiling 9.9 mm across, which the slicer closed with wall loops along the keel, 54 to 105 mm at a stretch over air, and a level strip 4.4 mm wide in its place got four loops of 49 to 58 mm. The keel ends 14 mm short of the front wall in a 45° cone, where the front edges' rounds would meet in a bowl flatter than 45° |
| `R_S` | 10 | The S where the plan steps in behind the hopper: at 20 it ran on over the strip and narrowed the slot there |
| `GAP_MAX` | 5.0 | A house mouse passes about 6 mm |
| `VOL_MAX` | 190 cm³ | Our filament budget. It was 153 (about 170 g) until the floor was closed on fins and haunches: 188.1 cm³, 207.8 g of PETG |

### Checks (`build.py` runs them on every build)

- One valid solid, 228 × 204 × 134 mm, every rounding applied; its passage one solid. At most `VOL_MAX`.
- A closed duct, checked two ways. The passage cut from the body leaves it only at the mouth and the cuff's end. And
  the finished solid, with the mouth and the cuff's end capped, shuts the passage in: cut from a box round it, the
  passage is a space of its own, the size of the air. A hole in a floor, or a wall that failed to join, would let it
  run into the outside: with a 2 mm hole through the floor, the step or the chute, it finds one space, not two.
- Stand-ins of the window, each with zero overlap: the sash closed onto the roof (and up to 3 mm short of the strip),
  the stool strip (solid below, with `OAK_GAP` to spare in front), the sill at 14°, the storm window's frame. Seated
  by the sash on a 12° and a 16° sill, it clears both and the strip's face, its roof tilts at most `TILT_MAX`, and no
  gap under the sash or over the strip passes `SEAT_GAP_MAX`. At least 40 mm from the mouth to the storm frame.
- The bore's axis, measured from the built bore, passes through the slot's middle.
- The cuff's bore is clear, nothing stands proud of the collar behind the bead, the bead is 101 mm, and at least 26 mm
  of tube.
- The grate: every opening, shrunk by half of `GAP_MAX`, vanishes, so none holds a 5 mm circle.
- The floors: every rib and fin is solid from the roof to both floors, and the haunches leave them level for at
  most `FLOOR_FLAT`.
- Air: the narrowest free area at least `AREA_MIN`, and the grate not the bottleneck.
- Printing on its roof: no face off the bed slopes past 45° from vertical but the bead's taper (34° from level, a
  2 mm ledge) and level ceilings, and no place is let off. Every level ceiling is measured: the layer under it is cut
  from the solid, and the span over air found along x, the way `slice.sh` lays every bridge. It must be under one of
  the two floors and at most `FLOOR_FLAT` across (6.1 mm over the layer under it, where the haunches are a layer
  narrower); anywhere else, none. Each facet the mesh flags is judged again by the solid's own surface there. No
  layer starts in mid-air; no downward ridge hangs but a measured ceiling's own edge; the outlet's lip climbs at 33°
  or more. It fits the X2D and stands on its roof.
- Each STL is one watertight body, and the slot coupon one solid.

`slice.sh` then reads the slicer's own G-code back, for the vent and for each coupon (`slice_check.py`). Consecutive
moves are joined into paths, and no path, bridge or wall, may run more than 8 mm with nothing on the layer below
within 0.4 mm of it, whichever way it runs and wherever it is. It reads straight moves only, so it fails if any
plastic is laid in an arc, and it trusts nothing until the first layer lands on the part's own footprint. For the
vent, with supports on in critical regions only, the slicer's supports may touch nothing but the floors' flats and
the bead's taper (they touch nothing at all).

The same check fails on what came before. On the vent with its level floor: 2337 bridges of 23 mm, and wall loops of
54 to 105 mm along the keel. On the floors coupon that strung: 383 bridges of 23 mm. On this vent with a level strip
inside the keel: four wall loops of 49 to 58 mm. `tests/test_slice_check.py` holds it to that on made-up G-code: a
23.5 mm bridge from rib to rib fails, whatever the slicer calls it and however it cuts it into moves.

On this vent plastic is laid over air on two layers only, the first layer of each floor. Over the strip: 2899 bridge
lines across the 20 flats, most read as 5.8 mm and none over 6.3, and the 200 wall loops that cross the flats at the
floor's two edges, 6.0 mm at most. Under the sash: 1744 bridge lines, most read as 6.3 mm and none over it, and 199
wall loops, 6.2 mm at most; the short ones, 1 to 4 mm, are between the grate's bars. The flats are 5.9 mm in the
model. The readings fit where each floor falls among the layers: a layer is cut from the model at its middle, which
for the layer under the floor is 0.07 mm below it over the strip and 0.19 mm below it under the sash, and there the
haunches stand 6.0 and 6.3 mm apart. They are allowed because
5.9 mm is the widest ceiling the standards print, each line lands on a haunch at both ends, and the slot coupon tries
four channels of both floors first. Nowhere else is any path over air for even 1 mm: not on the step, the chute, the
bead's taper (a 2 mm ledge at 34°), the hopper's point or the outlet's lip.

`SILL_DEPTH=85` and `SLOT_H=26` each make a check fail: the turning room and the air.

### Print

PETG, on its roof, 0.24 mm layers, five walls (every wall prints as solid perimeters), no brim, no supports.
`slice.sh` sets `bridge_angle` to lay every bridge along x, across the floors' flats from haunch to haunch. Print the
slot coupon first: it has four channels of both floors, the step, the chute, the feet and the grate, and it stands in
the window. The vent: 7.6 h, 207.8 g. The slot coupon: 1.2 h, 27.3 g. The cuff coupon: 0.45 h, 16.9 g.
