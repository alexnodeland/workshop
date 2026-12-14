# Design: the inventory and the shopping list

Decided 2026-12-13. Claude should know what a workshop has on hand: filament with how much is left on each spool,
hardware, finishing supplies, tools and other materials. Then it can say whether a print or a project can go ahead,
design around the parts already in the drawer, and keep a shopping list in an order that makes sense. This page is
the plan. The format itself is in the `inventory` skill's
[`references/format.md`](../../plugins/workshop/skills/inventory/references/format.md).

## What started it

A long PETG print couldn't start. The PETG in the AMS was nearly empty by its own estimate, and the other PETG was a
refill with no empty reusable spool to go on. Nothing written down said so, so it took a conversation to find out.
The test for this design: a fresh session, reading only the files, reaches the same answer and names what would
unblock it. `tests/test_inventory.py` holds that case.

## Decisions

- **The data is the person's and stays out of repositories.** It lives in `~/.config/workshop/inventory/` (or
  `$WORKSHOP_INVENTORY`), in the planned [machine layer](portal-and-standards.md). This repository carries the
  format, its checker, an example workshop (made up) and the skills. The script refuses to write inside a git
  repository.
- **Plain TOML, a file per kind of thing.** `filament.toml`, `hardware.toml`, `finishing.toml`, `tools.toml`,
  `stock.toml`, `shopping.toml`. TOML matches the planned `config.toml` and profiles, reads well, takes comments, and
  Python reads it with the standard library. Strict fields: a typo is a problem, not a silently ignored key.
- **Edits in place.** Python's `tomllib` reads but can't write, and a load-then-dump would drop the person's
  comments. Claude edits the files directly and runs `check`; the script's two writes (`want --append`, `used`)
  change the text in place and re-read it.
- **What a spool is, not where it is.** The inventory records material, colour, form (spool, refill, cardboard),
  grams left, how they're known (`weighed`, `label`, `ams`, `subtracted`, `guess`) and as of when. The AMS slot
  changes every print and is read from the printer each time. Empty reusable spools are stock too: a refill needs one.
- **Every figure says how it's known.** Grams carry `left_how`, counts `qty_how`, and an entry drafted from memory or a
  photo carries `to_check` until the person confirms it.
- **One job, one spool, with a margin.** The verdict plans as if no other slot takes over, with a wider margin for
  rough readings. Bambu Studio's Print History has no grams, so a print's grams come from its Send dialog and are
  taken off with `used` when it finishes.
- **A light budget.** Each want has a priority (`now`, `soon`, `someday`), an optional price and what it unblocks. An
  optional monthly figure guides the order. It isn't accounting and connects to no money app. Nothing is ever bought.
- **Projects declare their needs** in a `needs.toml` beside their README: filament and grams, hardware by kind and
  size, tools by id. `inventory.py needs` checks them against the stock.

## Skills

- `inventory`: start, fill in (draft then confirm, photos, weighing), keep current, look things up.
- `shopping-list`: add with a reason, put in order, budget, ordered and got.
- `projects-from-stock`: a project's needs, what can be made from what's on hand, using up a nearly empty spool.
- Hooks in the others: `print-a-plate` checks the spool at read-back and takes the grams off after; `ams-and-colour`
  says the inventory knows what a spool is and only the printer knows where; `maker-project` adds `needs.toml`;
  `mechanisms` sizes hardware to the drawer; `materials-and-plates` looks at the shelf; `doctor` runs `check`.

## Later

- Read the AMS's slot readings into a comparison with the inventory, once the tools read slot colours.
- The portal's machine-layer page, when step 4 of the [portal plan](portal-and-standards.md) lands.
