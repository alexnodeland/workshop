---
name: shopping-list
description: Keep the workshop's shopping list - what to buy, why, for which project, how soon, and roughly what it costs against a light monthly budget - and decide together what comes first. Never buys anything. Use when someone says "add it to the shopping list", "what do I need to buy", "what should I get first", "what's blocking", "how much will this cost", "I ordered it", "it arrived", or when a design or print needs something not on hand.
---

# Shopping list

`shopping.toml` in the inventory folder (`inventory`): a `[budget]` and one `[[want]]` per thing to get. Every
field: the inventory format (`skills/inventory/references/format.md`).

```sh
I="${CLAUDE_PLUGIN_ROOT}/scripts/inventory.py"
python3 -I "$I" shopping          # by priority, with totals and this month's budget
python3 -I "$I" want --name "Reusable spool" --why "the grey PETG refill has nowhere to go" \
  --for shelf-bracket --priority now --price 6 --qty 2 --append
```

## Add to it

- **Why, always.** Every entry says what it's for in a few words, and `for` names the projects it unblocks. A list of
  names with no reasons can't be put in order.
- **Priority:** `now` when something is blocked on it (a print can't start, a design can't be finished); `soon` when
  it will be (a spool under its next job's grams, an item at `low_at`); `someday` for nice to have.
- **Price:** an estimate is fine, marked `price_how = "estimate"`. A price from a shop page the person sent is
  `quoted`; what they paid, `paid`. Never invent a precise price: leave it out, and `shopping` lists it as unpriced.
- Where things are bought (`shop`) is the person's choice. Don't look prices up on the web unless they ask.
- Before adding, check the stock (`python3 -I "$I" list --match ...`): it may already be in a drawer.
- `want` without `--append` only prints the entry, to read back first.

## Put it in order

Read the list back grouped by priority, with what each unblocks, and the `now` total against `monthly`. Then
suggest an order:

1. What blocks a print or a project the person is waiting on.
2. What's cheap and unblocks several projects.
3. Consumables at their low mark before they run out mid-project (filament under its next job's grams).
4. Tools that open up kinds of projects (calipers change how every fit gets measured).
5. The rest, by how much the person wants it.

Say when `now` goes over the month's budget, and what could move to `soon`. The budget is a guide for choosing, not
accounting: it isn't connected to any money app, and this skill never reads one.

## Keep it current

| When | Do |
|---|---|
| The person orders something | `status = "ordered"` |
| It arrives | `status = "got"`, `price_how = "paid"` if they say the price; add it to the stock (`inventory`), or top up the entry named in `fills` |
| They decide against it | `status = "dropped"` with a note why: it stops coming back |
| A project's needs change | Update `for`; drop entries no project needs any more, after asking |

Got and dropped entries stay as a record; `shopping --all` shows them.

## Rules

- **Never buy, order or put anything in a cart.** Buying is the person's. This skill writes a list.
- Don't send the list, or anything from the inventory, to a shop or any outside service.
- Edit `shopping.toml` with the Edit tool or `want --append`, then `python3 -I "$I" check`.
