# Exhaust parts

Parts that take a printer's exhaust somewhere else, built and checked by `build.py`: `make exhaust` from the
repository's root (FreeCAD), then `make -C models/exhaust slice` for the Bambu Studio projects. Its page on the
website: [workshop.alexnodeland.com/parts/window-vent](https://workshop.alexnodeland.com/parts/window-vent/).

## Window vent

A slim vent that takes 100 mm (4-inch) flexible duct out through a double-hung window. The lower sash closes down
onto a 240 mm slot that lies on the sill. Room-side of the sash the slot crosses the stool strip, then turns down in
front of the strip's edge into a cuff leaning 45° to the left, so the duct runs down along the wall. A grate across
the mouth keeps animals out. It comes out of the window between prints.

| File | What it is |
|------|------------|
| `out/window-vent.stl` / `.step` | The vent, lying on the slot's left end as it prints |
| `out/coupon-cuff.stl` | The cuff's last 20 mm, standing upright: the bead and the clamp's band, to try a duct on. Optional: the cuff's collar and bead are the sizes a printed collar already holding this duct has |
| `out/window-vent.3mf`, `out/coupon-cuff.3mf` | Each sliced for the X2D in PETG (`slice.sh`) |

### How it sits in the window

The model's frame: x across the window (positive to the right, seen from the room), y outward (0 at the closed sash's
room-side face, negative into the room), z up from the sill under the sash.

- The **slot** (y 0 to 47) lies on the sill. The sash rests on its top at `SLOT_H`. Foam weatherstrip on the top
  seals against the sash, and foam under it takes up the sill's slope.
- The **heel** (y < 0) clears a raised stool strip at the sash's room-side face by 0.5 mm, so the slot sits flat
  where the sash presses on it. The underside steps down off the strip at 45° outward of its edge, and the roof stays
  low 4 mm room-side of it, in case the sash closes a little short of the strip.
- Over the strip the roof rises at 45° to `ROOF_TOP`, and in front of the strip's edge the **drop** turns the air
  down. Below the strip's top nothing comes nearer its front edge than `OAK_GAP`; the wall under the strip was not
  measured, so the build treats the strip as solid all the way down.
- The **cuff** leans 45° to the left and takes the duct over the outside: a 97 mm collar, a 101 mm bead at its end, and
  a square back for a hose clamp to sit behind. Its axis, carried up, passes through the middle of the slot the sash
  holds, so the duct's pull neither levers the vent off the sill nor twists it in the window. Its end is 104 mm below
  the sill.
- The vent reaches 157 mm into the room from the sash's face.
- The **mouth** stops `REACH` past the sash's outside face, leaving 58 mm before the storm window's frame for the air
  to turn up and out through the storm window's screen. Raise the storm window's lower glass while it vents.
- **Ribs** inside the slot carry the sash's weight and keep the roof from sagging. The **grate** at the mouth is 5
  slats 0.84 mm thick with 4.3 mm gaps, braced by the ribs, which stops a mouse.
- **Seal the meeting rail.** With the lower sash raised 1¼ in, the two sashes no longer meet, and exhaust in the
  space behind the lower sash can find its way back into the room over the lower sash's top rail. Press a foam strip
  into the gap between the sashes there, as window air-conditioner kits do.

### Airflow

The build measures the free area along the passage, each across its own leg, ribs and slats taken out:

| Where | Free area |
|-------|-----------|
| The cuff's bore | 70.0 cm² |
| The drop's outlet into the cuff | 81.5 cm² |
| Down the drop | 69.3 cm² |
| Into the drop | 47.3 cm² |
| Over the stool strip | 65.4 cm² |
| The throat, over the stool strip's edge | 45.7 cm² (the narrowest, 4 mm long) |
| The slot under the sash | 67.8 cm² |
| The grate | 58.2 cm² |

The stool strip takes 3/8 in out of the sash's 1¼ in opening right where the sash meets it, so the throat is the
narrowest point. `AREA_MIN` (40 cm²) keeps it at least about two thirds of the bore.

### Numbers, and where each came from

| Parameter | Value | Source |
|-----------|-------|--------|
| `SASH_T` | 35.0 | Measured: the sash's thickness |
| `STOOL_STEP` | 9.5 | Measured: the stool strip stands 3/8 in above the sill under the sash |
| `OAK_D` | 51 | Measured with a ruler: the sash's face to the stool strip's front edge (2 in) |
| `SILL_DEPTH` | 105 | Scaled from a ruler photo: the sash's room-side face to the storm window's frame |
| `SLOT_H` | 31.75 | Chosen: 1¼ in, how far the sash stays open |
| `SLOT_W` | 240 | Chosen: the narrowest whose throat keeps `AREA_MIN` with margin; also the print's height |
| `REACH` | 12 | Chosen: the mouth past the sash's outside face; leaves 58 mm before the storm frame |
| `ROOF_TOP` | 40 | Chosen: room over the strip for the air to turn down; lower, the turn into the drop narrows past the throat |
| `OAK_GAP` | 5 | Chosen: clearance in front of the stool strip's edge |
| `DUCT_ID` | 100 | The duct's nominal bore (100 mm / 4 in) |
| `COLLAR_OD`, `BEAD_OD` | 97, 101 | 3 mm under the bore so the duct slides on and a clamp closes it; 1 mm over so the duct stretches over the bead and holds |
| `WALL`, `COLLAR_WALL` | 0.84, 2.0 | 2 lines, the lightest wall that prints; the collar takes a hose clamp (at 1.6 the slicer wants support at the bore's top) |
| `RIBS`, `RIB_T` | 3, 1.2 | Under the sash's weight; each also braces the slats |
| `GAP_MAX` | 5.0 | A house mouse passes about 6 mm |

### Checks (`build.py` runs them on every build)

- One valid solid, 240 × 204 × 144 mm; its passage one solid, open from the cuff to the mouth.
- Stand-ins of the window, each with zero overlap: the sash closed onto the slot (and up to 3 mm short of the
  strip), the stool strip (solid below, with `OAK_GAP` to spare in front), the sill, the storm window's frame. At
  least 40 mm from the mouth to the storm frame.
- The bore's axis, measured from the built bore, passes through the slot's middle.
- The cuff's bore is clear, nothing stands proud of the collar behind the bead, the bead is 101 mm, and at least 26 mm
  of tube.
- The grate: every opening, shrunk by half of `GAP_MAX`, vanishes, so none holds a 5 mm circle.
- Air: the narrowest free area at least `AREA_MIN`, and the grate not the bottleneck.
- Printing on the slot's left end: no face off the bed slopes past 45° from vertical; no layer starts in mid-air (no
  mesh point off the bed without a lower neighbour); no downward ridge hangs (a convex edge flatter than 45° whose
  faces turn through straight down), except the two the slicer handles: the cuff's outer rim where it meets the bed
  (supported) and the bore's top at its end (a short bridge). It fits the X2D.
- Each STL is one watertight body.

`SILL_DEPTH=85` and `SLOT_H=26` each make a check fail: the turning room and the air.

### Print

PETG, lying on the slot's left end, 0.24 mm layers, five walls (every wall prints as solid perimeters), a 5 mm brim.
Every slope is 45° or steeper, and the ribs grow from the walls at 45°. One place can't hold itself: the cuff leans
45° with its end's rim on the bed, and that rim rises from the bed too flat (only a tube standing upright prints its
end clean). So the slicer adds tree supports from the bed under it, 0.8 g that snaps off; deburr the bead's front
edge if it catches the duct. `slice.sh` also slices with supports allowed anywhere, which must add nothing, so nothing
else needs support. The vent: 4.9 h, 160 g, including the support. The coupon: 0.45 h, 16.5 g.
