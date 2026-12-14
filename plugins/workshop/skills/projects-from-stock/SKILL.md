---
name: projects-from-stock
description: Find projects to make from what's already on hand, check a project's needs (filament grams, hardware, tools, supplies) against the inventory, and say what's blocking each project and what to buy to unblock it. Use when someone asks "what can I make with what I have", "what should I print next", "can I make this", "do I have everything for...", "what's blocking...", "use up this spool", or starts a project that needs parts.
---

# Projects from stock

Match projects to the inventory (`inventory`), both ways: from a project to what it needs, and from what's on hand to
projects that use it.

```sh
I="${CLAUDE_PLUGIN_ROOT}/scripts/inventory.py"
python3 -I "$I" needs path/to/project/needs.toml       # each need: have or MISSING, and what's there instead
python3 -I "$I" filament --material PLA --grams 140    # one job against every spool of that material
```

## A project's needs

Each project folder gets a `needs.toml` beside its README (`maker-project`): the filament with the whole job's grams
from the slice, and every bought part, supply and tool it can't be made without. The template is
`skills/inventory/templates/needs.toml`.

1. Write the needs from the design: grams from `slice.sh` or the Send dialog; hardware by `kind` and `size` as the
   design names it (`magnet`, `6 x 2 mm`, 8); tools by id when it's one particular tool.
2. `needs` reports each one. A size near but not equal to what's on hand (M3 x 6 needed, M3 x 8 in the drawer) is
   reported missing with what's there instead: ask the person whether it will do, or change the design to use it.
3. What's still missing goes on the shopping list with `for` naming the project (`shopping-list`).
4. Re-run `needs` before starting: stock changes between design and print.

## What can we make?

When the person wants ideas, or to use something up:

1. `python3 -I "$I" check` and `list`: what's on hand, what's low, which spools are nearly empty.
2. Gather candidates: the person's projects waiting on something (their `needs.toml` files, the shopping list's
   `for`), the workshop's own models (their README print tables give grams), and ideas that fit the stock.
3. For each candidate, say what's on hand and what isn't, with grams. Group them:
   - **Ready now:** everything on hand, and a spool covers the grams with its margin.
   - **One thing away:** a single cheap item or one spool short; name it and its price if known.
   - **Blocked:** what blocks it, and whether it's worth buying for.
4. Ask which to do. Nothing gets printed or bought without the person's say.

## Using up a nearly empty spool

A spool with too little left for the next real job (a refill waiting for its reusable spool, say) can go on small
jobs: coupons, test pieces, clips, spares the workshop always needs.

- Keep each job well inside what's left, by the margin in `skills/inventory/references/format.md`: an AMS
  estimate of 100 g covers a job of up to 80 g.
- Or wind the rest off by hand onto any spare spool, which frees the reusable spool at once. 1.75 mm filament
  weighs roughly 3 g a metre (PLA and PETG both run 1.2 to 1.3 g/cm³), so 100 g is about 33 m.

## Rules

- The verdicts come from the files; say how each figure is known (weighed, an AMS estimate, a guess).
- Don't propose a project that needs a material the person has ruled out for that use.
- Ideas from the web: only when the person asks, and their licences matter (`remix-a-model`).
