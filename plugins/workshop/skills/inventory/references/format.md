# The inventory's format

Plain TOML files in one folder, outside every repository: `$WORKSHOP_INVENTORY`, else
`${XDG_CONFIG_HOME:-~/.config}/workshop/inventory/`. `inventory.py init` copies the templates there; `inventory.py
check` validates them. Unknown tables and fields are problems, so a typo (`left_gram`) is caught rather than ignored.

| File | Tables | What goes in it |
|---|---|---|
| `filament.toml` | `[[spool]]`, `[[empty_spool]]` | Every spool and refill; empty spools waiting for a refill |
| `hardware.toml` | `[[item]]` | Fasteners, heat-set inserts, magnets, dowels and pins, bearings, springs |
| `finishing.toml` | `[[item]]` | Sandpaper, primer, paint, glue, epoxy, tape, filler |
| `tools.toml` | `[[item]]` | Hand and measuring tools, the printer's spares (nozzles, plates), electronics tools |
| `stock.toml` | `[[item]]` | Wood, sheet, rod, foam, fabric |
| `shopping.toml` | `[budget]`, `[[want]]` | The shopping list |
| any other `*.toml` | `[[item]]` | A category of your own (`electronics.toml`) |

A project's own `needs.toml` lives in the project's folder, not here.

Every entry has an `id`, in kebab-case and unique across all the files. Dates are TOML dates, without quotes
(`2026-12-13`). Common optional fields: `where` (where it's kept), `as_of` (when it was last checked), `price` (what
one cost, in the budget's currency), `bought`, `source` (where it came from), `to_check` (what still needs the
person's word: an entry drafted from memory or a photo carries one until they confirm it), `notes`.

## `[[spool]]`

| Field | Required | Values |
|---|---|---|
| `material` | yes | The slicer's filament type: `PLA`, `PETG`, `TPU`, `ABS`, `ASA`, `PLA-CF`. A "matte" or "silk" PLA is still `PLA`; the line goes in `product` |
| `colour` | yes | Words: `black`, `clear`, `marble` |
| `form` | yes | `spool` (on a spool of its own), `refill` (no spool: it must go onto an empty reusable spool first; once it's on one, it is a `spool` with `reusable = true`), `cardboard` |
| `left_g` | | Grams of filament left, not counting the spool. Leave it out when nobody knows yet: `check` notes it, and the filament verdict for that spool is "unknown", never "enough" |
| `left_how` | with `left_g` | `weighed` (on a scale, the empty spool's weight taken off), `label` (sealed, so the label's net weight), `ams` (the AMS's estimate, rough near the end), `subtracted` (worked out by taking prints' grams off), `guess` |
| `as_of` | with `left_g` | When `left_g` was last known |
| `product` | | Brand and line, as on the label: `Bambu PETG HF` |
| `hex` | | The colour to set in a project so Bambu Studio maps it to this spool (`ams-and-colour`) |
| `reusable` | | `true` when its spool takes a refill once it's empty |
| `net_g` | | Filament when new (1000 for most 1 kg spools) |
| `diameter` | | 1.75 unless it says otherwise |
| `dried`, `opened` | | Dates |

**Not kept: the AMS slot.** Which slot a spool is in changes with every print, so it is read from the printer
(`bambu_status`) each time and never stored. `where = "AMS"` says only that it's loaded somewhere.

## `[[empty_spool]]`

`kind` (`bambu-reusable`, `cardboard`, ...) and `qty`. A `kind` with "reusable" in it counts as a spool a refill
can go onto.

## `[[item]]`

| Field | Required | Values |
|---|---|---|
| `kind` | yes | One word a design or a need can name: `magnet`, `insert`, `screw`, `dowel`, `glue`, `sandpaper`, `calipers`, `nozzle`, `sheet` |
| `name` | yes | What it is, in words |
| `qty` or `level` | one | `qty`: a number, in `unit` (default `pcs`; also `m`, `g`, `ml`, `sheets`). `level`: `full`, `most`, `half`, `low` or `empty`, for things used up by the bottle, or `some` for things on hand but not yet counted |
| `size` | | The size a design names, written as it would be: `6 x 2 mm`, `M3 x 8`, `220 grit`, `300 x 200 x 3 mm`. Needs match sizes ignoring spaces, `mm` and `×` |
| `qty_how` | | `counted`, `label` or `guess` |
| `low_at` | | At or below this `qty` the item shows as low |

## `shopping.toml`

`[budget]`: `currency` and an optional `monthly` (roughly what a month's workshop shopping should stay under). It is
a guide for choosing what's first, not accounting.

`[[want]]`:

| Field | Required | Values |
|---|---|---|
| `name`, `why` | yes | What, and what it's for in a few words |
| `priority` | yes | `now` (something is blocked on it), `soon`, `someday` |
| `status` | yes | `want`, `ordered`, `got`, `dropped`. When it arrives: `got`, and add it to the stock |
| `added` | yes | Date |
| `for` | | The projects it unblocks: `["window-vent"]` |
| `qty`, `unit` | | Default 1 |
| `price`, `price_how` | | Each; `estimate`, `quoted` (from a shop page the person gave) or `paid` |
| `shop` | | Where it's bought |
| `fills` | | The stock entry it tops up, by id |

## `needs.toml` (a project's)

`project = "name"`, then one `[[need]]` each:

- **Filament:** `filament` (the type) and `grams` (the whole job, from the slice), optional `colour`. It must print
  from one spool: plan as if no other slot takes over when it runs out (the AMS's backup needs a matching spool in
  another slot, and running out pauses the print).
- **An item by id:** `item = "calipers"`.
- **Anything of a kind:** `kind`, optional `size`, `qty` (default 1). A counted need against an item kept as a
  `level` (`some`, say) is reported CHECK: the person counts.
- `why`, optional, for the README.

## The filament verdict

`inventory.py filament --material M --grams G` asks of each spool of that material: is there the job's grams plus a
margin, all on one spool? The margin is the larger of 10 g and 10 % for a weighed or label reading, and the larger of
20 g and 25 % for an AMS estimate, a subtracted figure or a guess. A refill also needs a free reusable spool; when
there's none, the verdict names the reusable spools that free up once used up or wound off. Exit 0 when some spool
will do, 2 when none will. A spool whose grams aren't known is "unknown" until someone weighs it or reads the AMS.
