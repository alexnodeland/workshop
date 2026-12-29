# Golf tees

A set of golf tees in three lengths, each with a mark sunk into its head, and a case that holds three of each, built
and checked by `build.py`: `make golf` from the repository's root (FreeCAD), then `make -C models/golf slice` for the
Bambu Studio projects. The mark is a parameter: `marks/flag.json` (a flag on its pin) by default, any JSON file of
strokes, or a set of marks such as `marks/good-luck.json`: good wishes in Chinese characters on the tees, and
馬到成功 on the case's lid.

| File | What it is |
|------|------------|
| `out/tee-54.stl`, `tee-70.stl`, `tee-83.stl` (and `.step`) | The tees, lying on their backs as they print (a set's: `tee-54-<mark>`, one per mark) |
| `out/case-base.stl`, `case-lid.stl` (and `.step`) | The case: the base as it sits, the lid on its top as it prints |
| `out/coupon-head-8.stl`, `-8.5`, `-9` | The 70 mm tee's head with the mark at three sizes, to see which reads best (a set's: each of its marks, `coupon-head-<mark>`) |
| `out/coupon-case-base.stl`, `coupon-case-lid.stl` | A short case with both hinges and the whole click, no pockets: two pin fits to try |
| `out/golf-coupons.3mf`, `golf-set.3mf`, `golf-tees.3mf`, `golf-case.3mf` | The plates, sliced for the X2D in ABS (`slice.sh`) |
| `out/ref/case-open.stl`, `case-shut.stl`, `case-tees.stl` | The case assembled, and its nine tees where they lie in the base (the website's stand-ins); not print files |

## A mark of your own

A mark is a list of strokes in a unit box, u to the right and v up, each a polyline of `[u, v]` points:

```json
{"id": "flag", "strokes": [[[0.32, 0.08], [0.32, 0.94]], [[0.32, 0.94], [0.84, 0.79], [0.32, 0.64]]]}
```

`MARK=<file> make golf` builds with it, into `out/<its id>/`, so its files never mix with the ones the website offers;
`MARK=<file> make -C models/golf slice` slices those. Keep a private mark outside the repository. The build checks the
mark on every head: inside the flat face by 0.8 mm, and at least 0.45 mm of plastic between strokes that don't touch.
A dense mark (a character of ten strokes or more) needs about 8 mm: at 7 mm its land check fails. Strokes that meet
must cross or end on one another: two that stop just short leave a sliver of plastic, and the land check fails.

A mark file can also be made of other marks, by path from its own folder:

- `{"id": "...", "row": ["a.json", "b.json"], "gap": 0.15}`: marks side by side, read left to right. A wide mark on
  the lid is made smaller to stay `LID_EDGE` (6 mm) inside the lid's top.
- `{"file": "a.json", "turn": 180, "id": "..."}`: a mark turned upside down.
- A set, `{"id": "...", "tees": [...], "case": ...}`: each length's tees take the set's marks in turn, one STL per
  mark, and the case's lid has its own. The case holds three of each length, so a set of three marks puts each mark
  once on every length. The plates deal the marks evenly: the set's twelve tees are four of each.

### The good-luck set

`marks/good-luck.json`: good wishes in traditional Chinese characters, drawn here as strokes in stroke order.

| Where | Mark | Meaning |
|-------|------|---------|
| Tees | 吉 (`ji.json`) | Good luck |
| Tees | 福 (`fu.json`), turned | Blessing. It reads upside down when the tee stands in the ground: 倒福, "fortune has arrived", as 福 is hung upside down at New Year |
| Tees | 順 (`shun.json`) | Smooth going |
| Lid | 馬到成功 (`ma-dao-cheng-gong.json`: `ma`, `dao`, `cheng`, `gong`) | "Success the moment the horse arrives": the stock wish for success, 16.9 mm high |

In Chinese custom gold and red are lucky colours, black and white belong to mourning, and four of anything is
avoided. `COLOUR` picks the slot. The published plates are sliced for Bambu ABS Tangerine Yellow, and the website
shows the set in it: `COLOUR='#FFC72C' MARK=marks/good-luck.json make -C models/golf slice`.

## The tee

It prints lying down. Printed standing, a tee has its layers across the shank and snaps where they meet; lying down
they run along it. So the tee has a flat back on the bed, chamfered 0.4 mm at its edges so there is no elephant's foot
to trim, and a rounded front that rises from the shank through a smooth neck to a flat-faced head, where the mark sits.

The ball sits in a shallow dish in the head's end. The dish is part of a 16 mm sphere, smaller than the ball's 21.3 mm,
so the ball rests on the dish's rim, not its floor: the rim is a 6.5 mm circle cut off by the head's 8 mm thickness.
The build lowers the smallest ball the rules allow onto the head along the tee's axis and finds where it stops: its
contacts must surround the axis by at least 3.5 mm (they do by 4.0), and none may be on the dish's floor.

**Depth notches.** A small notch crosses the shank's front, the mark's side, every 10 mm of tee showing above the
ground, measured from the head's end, from 30 mm: push a tee in to the same notch and it stands at the same height
every time. The shank starts 22 mm down, under the head and the neck, and each notch stays 1 mm clear of the neck and
of the point, which leaves two on the 54 mm tee (30 and 40 mm showing), three on the 70 and four on the 83. Each is a
90° V 0.4 mm deep and 0.8 mm wide, cut from above, so it fades out over the front's rounded edges: a dash about 4 mm
long that never reaches the sides or the back. Only the front: a groove all round reads as a line to snap the tee at,
and a notch sits at the ground line, which is where a struck tee bends. Each leaves 94 % of the shank's section.
`NOTCH_D` is a parameter; `NOTCH_STEP=0` builds without them. A printed notched tee, bent by hand beside one
without notches, held (2026-12-28).

### Numbers, and where each came from

| Parameter | Value | Source |
|-----------|-------|--------|
| `LENGTHS` | 54, 70, 83 | The usual tees: 2⅛ in for irons, 2¾ in for a driver, 3¼ in for an oversized driver |
| `MAX_LEN` | 101.6 | The Rules of Golf: a tee is at most 4 in long |
| `BALL_D` | 42.67 | The smallest ball the rules allow, which sits lowest in the seat |
| `HEAD_W`, `HEAD_T` | 14, 8 | Chosen: the seat, wide enough to hold the ball all round and to carry the mark |
| `HEAD_L`, `NECK_L` | 12, 10 | Chosen: the flat-faced head and the neck it flares from |
| `SHANK_W`, `SHANK_T` | 5.6, 5.0 | A wooden tee is about 5 mm round; a little wider across the face, which is flat |
| `TIP_L`, `TIP` | 12, 1.2 | The point: blunt enough to print, sharp enough to push into turf |
| `SEAT_R`, `DISH_R` | 6.5, 16 | The rim the ball rests on, and the dish's sphere: smaller than the ball's |
| `MARK_SIZE` | 8 | Chosen from the coupon's 8, 8.5 and 9 mm |
| `STROKE_W`, `MARK_DEPTH` | 0.5, 0.6 | A groove wider than a line (0.42) so the slicer keeps it open; three 0.2 mm layers deep |
| `NOTCH_STEP`, `NOTCH_FIRST` | 10, 30 | Chosen (2026-12-28): a notch every 10 mm of tee showing, from the first that's under the neck |
| `NOTCH_D` | 0.4 | Chosen: small, on the front only, as a notch sits where a struck tee bends; a 90° V 0.8 mm wide |
| `NOTCH_MARGIN` | 1.0 | Each V clear of the point and the neck, on the straight shank, where the front is flat and level |
| `MIN_NOTCH_SECTION` | 90 % | The least of the shank's section a notch may leave; they leave 94 % |

### Checks (`build.py` runs them on every build)

- One valid solid, within the rules' 4 in, the right length, width and thickness.
- Its whole back on the bed in one piece, and no face off the bed facing down flatter than 45°.
- The ball rests on the seat's rim all round the axis, and touches nothing else.
- The mark inside the flat face, every land between strokes at least 0.45 mm, grooves wider than a line and
  shallower than the head.
- The notches, measured on the solid's sections: a notch every `NOTCH_STEP` from `NOTCH_FIRST`, each on the straight
  shank, 1 mm clear of the point and the neck; at each, the section 0.4 mm lower in front and still as wide, its back
  on the bed, and the whole shank just either side; at least 90 % of the section left. `NOTCH_FIRST=20` puts one in
  the neck and `NOTCH_D=1` leaves 83 %: both fail.
- Each STL one watertight body.

## The case

Three of each length in fitted pockets, heads at alternate ends so the rows nest, 88.6 × 106.8 × 12.1 mm outside.
The pockets' walls stop 4 mm under the heads' faces, so a head stands proud to pinch.

**The hinges.** The lid turns on two hinges along the back, each on a 5 × 30 mm steel dowel pin pushed in from the
case's end. A printed hinge pin splits along its layers; a steel one doesn't. The pin's outer thirds press into the
base (5.2 mm holes) and its middle third turns in the lid's knuckle (5.4 mm). Both sizes come from the PCIe box's
test print, which measured them on the same plain round holes lying down: 5.1 was too tight to press in. The lid
opens to 163°, where it rests against the back of the barrel.

**The click.** A ridge on the inside of the lid's front lip clicks into a groove in a sprung bar in the base's
front. The bar bends, not the lip. The lip stands up from the lid as it prints, so it would bend across its layers,
which is where printed parts break. The bar stands up from the plate too, but it is held only at its ends, by a slot
behind it through the floor and a recess in front of it, so it bends sideways, within its layers. The recess is also
where a nail lifts the lip.

As a beam held at both ends: about 21 N/mm, 6.4 N to push it the 0.3 mm the ridge needs, about 12 N to open over
the ridge's 45° ramp, and 0.31 % strain. Those are model estimates, not measurements: the coupon settles them
(`SNAP`, `BAR_T` and `BAR_L` are parameters).

**The lid** prints on its top, on the textured plate, with the mark sunk 0.6 mm into it; the mark's grooves bridge
their 1.4 mm width. Its knuckles stand on flats cut 4.2 mm from the pin's axis, which leaves no face under them
flatter than 45° and 1.5 mm of plastic between the flat and the hole.

| Parameter | Value | Source |
|-----------|-------|--------|
| `CLEAR` | 0.4 | Round each tee in its pocket, a side: it drops in and lifts out |
| `RIB`, `RIB_H` | 0.84, 4.0 | Two lines between pockets, under the shank's 5 mm |
| `PIN_PRESS`, `PIN_FREE` | 5.2, 5.4 | Measured on the PCIe box's test print (PLA); the case coupon tries ABS |
| `KNUCKLE_R`, `AXIS_DROP` | 6.0, 4.2 | The barrel, and where its flat is cut: at most 0.707 r for no overhang, and room over the holes |
| `MIN_PIN_WALL` | 1.2 | Three lines round every pin hole |
| `BAR_L`, `BAR_T` | 50, 1.6 | The sprung bar: a firm click at well under 1 % strain |
| `SNAP` | 0.3 | How far the lip's ridge pushes the bar in |
| `E_ABS`, `MU` | 2000 MPa, 0.3 | Round numbers for the estimates, not measurements |

### Checks

- Base and lid each one valid solid; shut, they touch nowhere.
- Opening, the lip's ridge must push the bar in, and nothing else is in the way; then the lid opens past 110° without
  touching.
- The bar's estimated strain at most 1 %, and its click between 5 and 20 N.
- Each pin passes base, knuckle and base, flush with the case's end; every pin hole closed, with at least 1.2 mm of
  plastic round it, measured on the solids' sections.
- Every tee seats in its pocket, the shut lid clears the heads, a head stands proud to pinch, and at least 0.84 mm
  of wall between pockets.
- Base and lid as they print: no face off the bed facing down flatter than 45°, except the pin holes' tops (a 5 mm
  round hole bridges itself) and the lid mark's roofs.
- The lid's mark: at least 0.45 mm between strokes that don't touch, and at least 6 mm inside the lid's top.

## The case coupon

A short case, 60.8 mm long, with both hinges and the whole bar, and no pockets. Its two hinges try two fits:
the left (one dimple in the floor) presses into 5.2 mm and turns in 5.4; the right (two dimples) 5.3 and 5.5. ABS
shrinks more than PLA, so its holes may print smaller still. Its pin holes run the barrel's length, so a pin pushed
in at one end drives the other out, and the two pins come back out for the case. Use the fits that press in firmly
and turn freely: `PIN_PRESS` and `PIN_FREE`.

## Print

ABS: it is tough and gives a little where PLA would snap. It prints from the main nozzle, which reaches the whole
plate; `NOZZLE=aux` slices it for the auxiliary nozzle instead, which can't reach within 20.5 mm of the plate's left
edge. 0.16 mm layers for the tees' rounded fronts; the tees and coupons nearly solid (4 walls, 40 % infill), since
they take a club's hit; a 5 mm brim on every part, since ABS lifts at its corners. The Textured PEI plate.
`MATERIAL=PETG` slices it in PETG.

`slice.sh` lays the parts out itself (`plate.py`): in the middle of the plate, in rows as nearly square as they go,
each part 12 mm from the next so it keeps its own brim, at least 7 mm from the plate's edges and clear of the
auxiliary nozzle's 20.5 mm. Our first coupon plate was packed 6 mm apart into the plate's front left corner with 3 mm
brims, and lifted there (2026-12-23): the case's first layers held, the heads and tees came loose. Its ABS hadn't been
dried, and the plate hadn't been washed since its last prints, so either may have played a part as well: dry the ABS
and wash the plate with dish soap before printing these.

`FINE=1` slices for sharper marks: Bambu's 0.12 mm High Quality process (`LAYER=0.08` finer still), whose outer walls
run at 60 mm/s instead of 200 and accelerate at 2,000 mm/s² instead of 5,000; the top surface at 100 mm/s; and
Arachne walls. A mark's grooves are 0.5 mm wide, and at 8 mm the lands between some of 福's and 順's strokes are
0.54 mm, hardly more than a line. The classic wall generator fills such lands with zigzag gap fill, about 77 mm of it
in the top 0.6 mm of one 福 head; Arachne draws them as walls of varying width, leaving 2 mm of gap fill. Finer layers
smooth the tees' rounded fronts but don't sharpen the marks, whose detail across the face a 0.4 mm line limits. The
good-luck set's 福 and 順 came out muddled at 0.16 mm (2026-12-25), and clearer but still a little soft with `FINE=1`
(2026-12-26), and sharp from a 0.2 mm nozzle (`HOTEND=0.2`, below; 2026-12-28). The 0.4 mm nozzle's nine tees (`PLATE=tees EACH=3`)
take 1.26 h and 21.3 g at 0.16 mm, 2.21 h and 20.9 g with `FINE=1`. Without `FINE` the layers stay 0.16 mm: the X2D's
0.4 mm nozzle has no finer Standard process.

`HOTEND=0.2` slices for a 0.2 mm nozzle where the ABS feeds. Its lines are 0.22 mm wide instead of 0.42, so a mark's
0.5 mm grooves and the 0.54 mm lands in 福 and 順 are two lines and more, not one. It uses Bambu's 0.10 mm Standard
process for that nozzle (`FINE=1`: its 0.08 mm High Quality), with `FINE`'s Arachne walls and 100 mm/s top surface,
and eight walls instead of four, so they stay as thick as the 0.4 nozzle's (1.76 mm against 1.68): the tees take a
club's hit. ABS isn't abrasive, so a plain 0.2 mm hotend does; Bambu's profile for it prints ABS at 270 °C and at most
2 mm³/s. Three tees, one of each length and, in the good-luck set, one of each mark (`HOTEND=0.2 PLATE=tees EACH=1`),
take 1.64 h and 6.5 g (Bambu Studio: 1h38m); nine take 4.34 h and 19.5 g. Printed 2026-12-28, three tees in Tangerine
Yellow: the marks came out clearly sharper than from the 0.4 mm nozzle. Every slice also pins the plate's own filament map to the nozzle
it was sliced for: the CLI leaves the plate on "Auto For Flush", from which Bambu Studio could move the filament to
the other nozzle when it slices again.

| Plate (`PLATE=`) | What's on it | Time | Grams |
|------------------|--------------|------|-------|
| `coupons` (the default) | The three head coupons, the case coupon, one tee of each length | 1.51 h | 27.4 |
| `set` | The case and four of each tee, which fills the plate: the nine it holds and three spares (`EACH=3`: 3.14 h, 75.8 g) | 3.47 h | 82.9 |
| `tees` | Seven of each tee | 2.53 h | 49.8 |
| `case` | The case alone (3 walls, 15 % infill) | 2.02 h | 50.8 |

The good-luck set's plates: coupons 1.52 h, 27.4 g (a head coupon and a tee for each mark); set 3.56 h, 82.8 g
(`EACH=3`: 3.23 h, 75.7 g); tees 2.59 h, 49.7 g; case 2.09 h, 50.9 g.

The tees weigh 2.5, 2.9 and 3.3 g. Print the coupons first: the mark's size, the pins' fits, the click, and a tee of
each length to try on the range.
