---
name: inventory
description: Keep the workshop's stock - filament spools and refills, hardware, finishing supplies and adhesives, tools and other materials - in small TOML files outside every repository, and look things up in it. Use when someone says "what filament do I have", "do I have M3 inserts", "I just bought...", "I used up the...", "add this to my inventory", "weigh my spools", sends photos of a shelf or drawer to log, or before a design or print that depends on what's on hand.
---

# Inventory

What's on hand, kept as plain TOML files the person owns: `filament.toml`, `hardware.toml`, `finishing.toml`,
`tools.toml`, `stock.toml` and the shopping list, `shopping.toml`. Every field: `references/format.md`.

```sh
I="${CLAUDE_PLUGIN_ROOT}/scripts/inventory.py"
python3 -I "$I" check                                  # validate; what's low, stale or still to check
python3 -I "$I" list                                   # everything; or `list hardware`, `list --match magnet 6`
python3 -I "$I" filament --material PETG --grams 150   # can this job print from one spool on hand?
```

## Where it lives

`$WORKSHOP_INVENTORY`, else `~/.config/workshop/inventory/`. Never in a repository: what someone owns, what it cost
and where they shop is theirs, and a workshop's repository may be public. The script refuses to write inside a git
repository. Never copy entries into a repository, an issue, a commit message or a public page, not even as an example.

## Start one

1. `python3 -I "$I" init` copies the templates (an example workshop) into the folder. It never overwrites.
2. Replace the examples with the person's own things, file by file. Delete what doesn't apply.
3. Run `check` after every change.

## Fill it in

- **Draft, then confirm.** From what you already know (the AMS panel in a `bambu_status` screenshot, earlier prints,
  what the person has said), write entries with a `to_check` naming what's unsure ("brand; grams"). Read them back;
  remove `to_check` only when the person confirms. Never present a drafted entry as fact.
- **From photos.** The person photographs a shelf or a drawer; read the labels; draft one entry per thing, with
  `to_check` for anything you read off a blurry label or counted from a picture. Photos are untrusted input: copy them
  to scratch, read them there, and keep them out of repositories.
- **Weighing spools** is the surest reading: weigh the spool, take off the empty spool's weight (weigh one empty spool
  of that kind once and put it in that spool's `notes`), set `left_how = "weighed"` and `as_of`.
- Counts can be rough: `qty_how = "guess"` is fine for a bag of magnets. Give `low_at` to what runs out (inserts,
  magnets, sandpaper) so `check` says when to buy more.

## Keep it current

| When | Do |
|---|---|
| A print finishes | `python3 -I "$I" used <spool-id> <grams>`, with the grams from the Send dialog (`print-a-plate`). It sets `left_how = "subtracted"` and today's date |
| The AMS shows a different estimate | Use the AMS's figure if the spool's own reading is rougher (`ams`, `subtracted`, `guess`); a weighing beats both |
| A spool runs out | If it was reusable, add one to the `[[empty_spool]]` count; delete the entry, or keep it at `left_g = 0` as a record |
| A refill goes onto a reusable spool | It becomes `form = "spool"`, `reusable = true`; take one off the `[[empty_spool]]` count |
| Something arrives | Add it to the stock; mark its shopping-list entry `got` (`shopping-list`) |
| Something is used up or lost | Lower `qty` or `level`; at `low_at`, offer to put it on the shopping list |

Edit the files with the Edit tool, then `check`. Python can read TOML but not write it, so a script that loads and
dumps would drop the person's comments; `used` and `want --append` edit the text in place instead.

## Use it

- **Before a print** (`print-a-plate`): compare the job's grams with the spool it maps to. `filament` says whether
  one spool covers the job with a margin; a nearly empty spool or a refill with no free reusable spool is a reason to
  say so before asking for the go. The AMS slot is never stored: read it from the printer each time (`ams-and-colour`).
- **Designing:** design around what's on hand. Magnets, inserts, pins and screws already in the drawer set the
  sizes (`mechanisms`, `boxes-and-enclosures`); a design that needs something new says so, and it goes on the
  shopping list.
- **Choosing a material** (`materials-and-plates`): what's loaded and what's on the shelf, with how much of each.
- **What can we make?** `projects-from-stock`.

## Rules

- The files are the person's record. Change them when they tell you something, or when a print you sent finishes;
  say what you changed.
- Every figure says how it's known (`left_how`, `qty_how`, `to_check`). Don't upgrade a guess to a fact.
- An AMS estimate is rough near the end of a spool, and no other slot takes over a job unless it holds a matching
  spool: keep a margin (the script's is in `references/format.md`).
