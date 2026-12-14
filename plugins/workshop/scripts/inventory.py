"""The workshop's stock: filament, hardware, finishing supplies, tools and other materials on hand, and the shopping
list, kept as small TOML files outside every repository. Stdlib only (Python 3.11+).

    I="${CLAUDE_PLUGIN_ROOT}/scripts/inventory.py"
    python3 -I "$I" init                                   # copy the templates into an empty inventory folder
    python3 -I "$I" check                                  # validate every file; list what's low, stale or to check
    python3 -I "$I" list hardware --match magnet           # look things up (a file's name, words to match)
    python3 -I "$I" filament --material PETG --grams 150   # can a job of this many grams print from what's on hand?
    python3 -I "$I" needs path/to/needs.toml               # a project's needs against the stock
    python3 -I "$I" shopping                               # the shopping list by priority, with totals and the budget
    python3 -I "$I" want --name "Reusable spool" --why "..." --priority now --price 6 --append
    python3 -I "$I" used petg-grey 150                     # take a finished print's grams off a spool

The folder is $WORKSHOP_INVENTORY, else ${XDG_CONFIG_HOME:-~/.config}/workshop/inventory, else --dir. The files are
the person's own record: this script reads them, appends a new shopping-list entry (`want --append`) and changes a
spool's grams (`used`), editing the text in place so comments stay; it refuses to write inside a git repository,
because a workshop's repository may be public. The format is in skills/inventory/references/format.md.
"""

import argparse
import datetime as dt
import json
import os
import re
import shutil
import sys
from pathlib import Path

try:
    import tomllib
except ImportError:  # Python 3.10 and older
    sys.exit("inventory.py needs Python 3.11 or newer (for tomllib)")

TEMPLATES = Path(__file__).resolve().parent.parent / "skills" / "inventory" / "templates"
ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
HOW = {"weighed", "label", "ams", "subtracted", "guess"}  # how a spool's grams are known, surest first
SURE = {"weighed", "label"}
HOW_WORDS = {"weighed": "weighed", "label": "the label's", "ams": "the AMS's estimate",
             "subtracted": "worked out from prints", "guess": "a guess"}
FORMS = {"spool", "refill", "cardboard"}  # refill: no spool of its own, it needs an empty reusable one
LEVELS = {"full", "most", "half", "low", "empty", "some"}  # some: on hand, amount not yet counted
PRIORITIES = ("now", "soon", "someday")
STATUSES = {"want", "ordered", "got", "dropped"}
STALE_DAYS = 30  # grams known only roughly (ams, subtracted, guess) are worth checking again after this

COMMON = {"id", "where", "as_of", "price", "bought", "source", "to_check", "notes"}
SPOOL = COMMON | {"material", "product", "colour", "hex", "form", "reusable", "net_g", "left_g", "left_how",
                  "dried", "opened", "diameter"}
EMPTY_SPOOL = {"id", "kind", "qty", "where", "to_check", "notes"}
ITEM = COMMON | {"kind", "name", "size", "qty", "unit", "qty_how", "level", "low_at"}
WANT = {"id", "name", "why", "for", "priority", "qty", "unit", "price", "price_how", "shop", "status", "added",
        "fills", "notes"}
BUDGET = {"currency", "monthly", "notes"}
NEED = {"filament", "grams", "colour", "item", "kind", "size", "qty", "why"}

# Which tables each file holds. Any other *.toml in the folder holds [[item]] tables.
FILES = {"filament.toml": {"spool": SPOOL, "empty_spool": EMPTY_SPOOL}, "shopping.toml": {"want": WANT}}


class Problem(Exception):
    pass


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def inventory_dir(arg=None):
    if arg:
        return Path(arg).expanduser()
    if os.environ.get("WORKSHOP_INVENTORY"):
        return Path(os.environ["WORKSHOP_INVENTORY"]).expanduser()
    base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / "workshop" / "inventory"


def git_root(path):
    p = Path(path).resolve()
    for d in (p, *p.parents):
        if (d / ".git").exists():
            return d
    return None


def refuse_repo(path):
    root = git_root(path)
    if root:
        raise Problem(f"{path} is inside the git repository {root}; inventory files stay out of repositories")


def norm(text):
    """A size or name as words to compare: lower case, x for ×, no spaces or 'mm'."""
    return re.sub(r"\s+|mm", "", str(text).lower().replace("×", "x"))


# ---- reading and checking ----------------------------------------------------------------------------------------


def load(folder):
    """Every file's tables, and the problems and warnings found in them."""
    folder = Path(folder)
    if not folder.is_dir():
        raise Problem(f"no inventory folder at {folder}: run `init`, or set WORKSHOP_INVENTORY")
    inv = {"spool": [], "empty_spool": [], "item": [], "want": [], "budget": {}, "files": []}
    problems, warnings, ids = [], [], {}
    today = dt.date.today()
    for path in sorted(folder.glob("*.toml")):
        if path.name == "needs.toml":  # a project's file, not stock
            continue
        inv["files"].append(path.name)
        try:
            data = tomllib.loads(path.read_text())
        except tomllib.TOMLDecodeError as e:
            problems.append(f"{path.name}: not valid TOML: {e}")
            continue
        tables = FILES.get(path.name, {"item": ITEM})
        allowed_top = set(tables) | ({"budget"} if path.name == "shopping.toml" else set())
        for key in data:
            if key not in allowed_top:
                problems.append(f"{path.name}: unknown table [{key}] (this file holds {', '.join(sorted(allowed_top))})")
        if path.name == "shopping.toml":
            budget = data.get("budget", {})
            for key in set(budget) - BUDGET:
                problems.append(f"shopping.toml [budget]: unknown field {key!r}")
            inv["budget"] = budget
        for kind, fields in tables.items():
            entries = data.get(kind, [])
            if not isinstance(entries, list):
                problems.append(f"{path.name}: [{kind}] should be [[{kind}]], a list of tables")
                continue
            for n, entry in enumerate(entries, 1):
                where = f"{path.name} [[{kind}]] #{n}" + (f" ({entry['id']})" if "id" in entry else "")
                entry = dict(entry, _file=path.name, _kind=kind)
                for key in set(entry) - fields - {"_file", "_kind"}:
                    problems.append(f"{where}: unknown field {key!r}")
                problems.extend(f"{where}: {p}" for p in check_entry(kind, entry, today, warnings, where))
                if "id" in entry:
                    if entry["id"] in ids:
                        problems.append(f"{where}: id {entry['id']!r} is also in {ids[entry['id']]}")
                    ids[entry["id"]] = path.name
                if entry.get("to_check"):
                    warnings.append(f"{where}: to check: {entry['to_check']}")
                inv[kind].append(entry)
    return inv, problems, warnings


def check_entry(kind, e, today, warnings, where):
    out = []
    if "id" not in e:
        out.append("no id")
    elif not ID.match(str(e["id"])):
        out.append(f"id {e['id']!r} is not kebab-case")
    for key in ("as_of", "bought", "dried", "opened", "added"):
        if key in e and not isinstance(e[key], dt.date):
            out.append(f"{key} should be a date (2026-12-13, no quotes)")
    if "price" in e and (not num(e["price"]) or e["price"] < 0):
        out.append("price should be a number, 0 or more")
    if kind == "spool":
        for key in ("material", "colour", "form"):
            if key not in e:
                out.append(f"no {key}")
        if "left_g" in e:
            out.extend(f"no {key} (it goes with left_g)" for key in ("left_how", "as_of") if key not in e)
        else:
            warnings.append(f"{where}: grams left not known: weigh it, or read the AMS")
        if e.get("form") not in FORMS | {None}:
            out.append(f"form {e['form']!r} is not one of {sorted(FORMS)}")
        if e.get("left_how") not in HOW | {None}:
            out.append(f"left_how {e['left_how']!r} is not one of {sorted(HOW)}")
        left = e.get("left_g")
        if left is not None and (not num(left) or left < 0):
            out.append("left_g should be grams, 0 or more")
        elif left is not None and num(e.get("net_g")) and left > e["net_g"]:
            out.append(f"left_g {left} is more than net_g {e['net_g']}")
        if e.get("form") == "refill" and e.get("reusable"):
            out.append("a refill has no spool of its own, so it can't be reusable")
        if "hex" in e and not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(e["hex"])):
            out.append("hex should look like #1A2B3C")
        if (e.get("left_how") in HOW - SURE and isinstance(e.get("as_of"), dt.date)
                and (today - e["as_of"]).days > STALE_DAYS and (left or 0) > 0):
            warnings.append(f"{where}: {left:g} g is {HOW_WORDS[e['left_how']]}, as of {e['as_of']}: weigh it")
    elif kind == "empty_spool":
        if "kind" not in e:
            out.append("no kind (bambu-reusable, cardboard, ...)")
        if not isinstance(e.get("qty"), int) or e["qty"] < 0:
            out.append("qty should be a whole number, 0 or more")
    elif kind == "item":
        for key in ("kind", "name"):
            if key not in e:
                out.append(f"no {key}")
        if "qty" in e and "level" in e:
            out.append("give qty or level, not both")
        if "qty" not in e and "level" not in e:
            out.append("no qty (a number) or level (full, most, half, low, empty, some)")
        if "qty" in e and (not num(e["qty"]) or e["qty"] < 0):
            out.append("qty should be a number, 0 or more")
        if "level" in e and e["level"] not in LEVELS:
            out.append(f"level {e['level']!r} is not one of {sorted(LEVELS)}")
        if is_low(e):
            warnings.append(f"{where}: low ({amount(e)})")
    elif kind == "want":
        for key in ("name", "why", "priority", "status", "added"):
            if key not in e:
                out.append(f"no {key}")
        if e.get("priority") not in set(PRIORITIES) | {None}:
            out.append(f"priority {e['priority']!r} is not one of {list(PRIORITIES)}")
        if e.get("status") not in STATUSES | {None}:
            out.append(f"status {e['status']!r} is not one of {sorted(STATUSES)}")
        if "for" in e and not (isinstance(e["for"], list) and all(isinstance(x, str) for x in e["for"])):
            out.append('for should be a list of project names: ["window-vent"]')
    return out


def is_low(e):
    if e.get("level") in ("low", "empty"):
        return True
    return num(e.get("low_at")) and num(e.get("qty")) and e["qty"] <= e["low_at"]


def amount(e):
    if "level" in e:
        return e["level"]
    unit = e.get("unit", "pcs")
    return f"{e.get('qty')} {unit}"


def loaded(folder):
    inv, problems, _ = load(folder)
    if problems:
        raise Problem("the inventory has problems; run `check`:\n  " + "\n  ".join(problems))
    return inv


# ---- filament ------------------------------------------------------------------------------------------------------


def margin(grams, how):
    """Grams to keep in hand beyond the job: more when the reading is rough. No backup spool takes over mid-print."""
    if how in SURE:
        return max(10.0, 0.10 * grams)
    return max(20.0, 0.25 * grams)


def free_spools(inv):
    return sum(e.get("qty", 0) for e in inv["empty_spool"] if "reusable" in str(e.get("kind", "")))


def filament(inv, material, grams, colour=None):
    """Each matching spool's verdict for one job printed whole from one spool, and the overall verdict."""
    rows, ok = [], []
    spare = free_spools(inv)
    freeing = [s for s in inv["spool"] if s.get("reusable") and s.get("form") != "refill" and s.get("left_g", 0) > 0]
    for s in inv["spool"]:
        if str(s.get("material", "")).lower() != material.lower():
            continue
        if colour and colour.lower() not in str(s.get("colour", "")).lower():
            continue
        row = {"id": s["id"], "colour": s.get("colour"), "product": s.get("product", ""), "form": s.get("form")}
        if "left_g" not in s:
            rows.append(dict(row, verdict="unknown", detail="grams left not known: weigh it, or read the AMS"))
            continue
        left, how = float(s["left_g"]), s["left_how"]
        need = grams + margin(grams, how)
        row.update(left_g=left, left_how=how, as_of=str(s.get("as_of")), need_g=round(need, 1))
        if left < need:
            row["verdict"] = "short" if left >= grams else "not enough"
            row["detail"] = (f"{left:g} g ({how}); the job needs {grams:g} g plus {need - grams:.0f} g in hand")
        elif s.get("form") == "refill" and spare < 1:
            row["verdict"] = "needs a spool"
            others = [f"{f['id']} ({f['left_g']:g} g left)" for f in freeing if f["id"] != s["id"]]
            row["detail"] = ("a refill, and no empty reusable spool is free"
                             + (f"; one frees up when {' or '.join(others)} is used up or wound off" if others else ""))
        else:
            row["verdict"] = "enough"
            row["detail"] = f"{left:g} g ({how}), {left - grams:.0f} g left after the job"
            if s.get("form") == "refill":
                row["detail"] += f"; wind it onto one of the {spare} free reusable spools first"
            ok.append(s["id"])
        rows.append(row)
    if ok:
        verdict = f"can print from {', '.join(ok)}"
    elif not rows:
        verdict = f"no {material}{' in ' + colour if colour else ''} on hand"
    else:
        verdict = "blocked: " + "; ".join(f"{r['id']} {r['verdict']}" for r in rows)
    return {"material": material, "colour": colour, "grams": grams, "spools": rows, "ok": bool(ok),
            "verdict": verdict}


# ---- a project's needs ---------------------------------------------------------------------------------------------


def needs(inv, path):
    data = tomllib.loads(Path(path).read_text())
    out = []
    for n, need in enumerate(data.get("need", []), 1):
        bad = set(need) - NEED
        if bad:
            raise Problem(f"{path} [[need]] #{n}: unknown field(s) {sorted(bad)}")
        if "filament" in need:
            if "grams" not in need:
                raise Problem(f"{path} [[need]] #{n}: a filament need gives grams")
            f = filament(inv, need["filament"], float(need["grams"]), need.get("colour"))
            out.append({"need": f"{need['grams']:g} g of {need['filament']}"
                        + (f" ({need['colour']})" if need.get("colour") else ""),
                        "met": f["ok"], "detail": f["verdict"]})
            continue
        want_qty = need.get("qty", 1)
        if "item" in need:
            match = [e for e in inv["item"] if e["id"] == need["item"]]
            label = need["item"]
        elif "kind" in need:
            match = [e for e in inv["item"] if norm(e.get("kind", "")) == norm(need["kind"])
                     and ("size" not in need or norm(e.get("size", "")) == norm(need["size"]))]
            label = need["kind"] + (f" {need['size']}" if "size" in need else "")
        else:
            raise Problem(f"{path} [[need]] #{n}: name a filament, an item (its id) or a kind")
        have = sum(e["qty"] for e in match if num(e.get("qty")))
        by_level = [e for e in match if "level" in e and e["level"] != "empty"]
        if have >= want_qty or (by_level and "qty" not in need):
            met = True
        elif by_level:
            met = None  # some on hand, not counted: the person checks
        else:
            met = False
        if match:
            detail = ", ".join(f"{e['id']}: {amount(e)}" + (f" at {e['where']}" if e.get("where") else "")
                               for e in match)
        else:
            same_kind = [e for e in inv["item"] if "kind" in need and norm(e.get("kind", "")) == norm(need["kind"])]
            detail = "none on hand" + (
                "; of that kind: " + ", ".join(f"{e['id']} ({e.get('size', '?')}, {amount(e)})" for e in same_kind)
                if same_kind else "")
        out.append({"need": f"{want_qty:g} x {label}" if num(want_qty) else label,
                    "met": met, "detail": detail})
    return {"project": data.get("project", Path(path).parent.name), "needs": out,
            "ok": all(x["met"] is True for x in out)}


# ---- the shopping list ---------------------------------------------------------------------------------------------


def shopping(inv, everything=False):
    rows = [w for w in inv["want"] if everything or w.get("status") in ("want", "ordered")]
    rows.sort(key=lambda w: (PRIORITIES.index(w.get("priority", "someday")), str(w.get("added", ""))))
    totals = {}
    for w in rows:
        if w.get("status") in ("want", "ordered") and num(w.get("price")):
            totals[w["priority"]] = totals.get(w["priority"], 0) + w["price"] * w.get("qty", 1)
    unpriced = [w["id"] for w in rows if w.get("status") in ("want", "ordered") and "price" not in w]
    budget = inv.get("budget", {})
    return {"wants": rows, "totals": {k: round(v, 2) for k, v in totals.items()}, "unpriced": unpriced,
            "currency": budget.get("currency", ""), "monthly": budget.get("monthly")}


def want_toml(a, today):
    wid = a.id or re.sub(r"[^a-z0-9]+", "-", a.name.lower()).strip("-")
    lines = ["", "[[want]]", f'id = "{wid}"', f"name = {json.dumps(a.name)}", f"why = {json.dumps(a.why)}"]
    if a.for_:
        lines.append("for = [" + ", ".join(json.dumps(x) for x in a.for_) + "]")
    lines += [f'priority = "{a.priority}"', f"qty = {a.qty:g}"]
    if a.price is not None:
        lines += [f"price = {a.price:g}", f'price_how = "{a.price_how}"']
    if a.shop:
        lines.append(f"shop = {json.dumps(a.shop)}")
    lines += ['status = "want"', f"added = {today.isoformat()}"]
    return wid, "\n".join(lines) + "\n"


# ---- changing a spool's grams in place -----------------------------------------------------------------------------


def used(folder, spool_id, grams, today):
    path = Path(folder) / "filament.toml"
    refuse_repo(path)
    text = path.read_text()
    blocks = list(re.finditer(r"(?ms)^\[\[spool\]\]\n.*?(?=^\[\[|\Z)", text))
    block = next((b for b in blocks if re.search(rf'(?m)^id\s*=\s*"{re.escape(spool_id)}"\s*(#.*)?$', b.group())),
                 None)
    if not block:
        raise Problem(f"no [[spool]] with id {spool_id!r} in {path}")
    entry = tomllib.loads(block.group())["spool"][0]
    if "left_g" not in entry:
        raise Problem(f"{spool_id} has no left_g to take grams off: weigh it, or read the AMS, first")
    left = max(0.0, float(entry["left_g"]) - grams)
    new = block.group()
    for key, value in (("left_g", f"{left:g}"), ("left_how", '"subtracted"'), ("as_of", today.isoformat())):
        pattern = rf"(?m)^{key}[ \t]*=.*$"  # the whole line: a comment on the old value would mislead
        if re.search(pattern, new):
            new = re.sub(pattern, lambda m, k=key, v=value: f"{k} = {v}", new, count=1)
        else:
            new = re.sub(r"(?m)^(id[ \t]*=.*)$", lambda m, k=key, v=value: f"{m.group(1)}\n{k} = {v}", new, count=1)
    result = text[: block.start()] + new + text[block.end():]
    check = next(s for s in tomllib.loads(result)["spool"] if s["id"] == spool_id)
    if (check["left_g"], check["left_how"], check["as_of"]) != (float(f"{left:g}"), "subtracted", today):
        raise Problem(f"editing {path} went wrong; it is unchanged")
    path.write_text(result)
    return entry["left_g"], left


# ---- printing ------------------------------------------------------------------------------------------------------


def print_check(inv, problems, warnings):
    print(f"{len(inv['spool'])} spools, {free_spools(inv)} empty reusable spools, {len(inv['item'])} items, "
          f"{sum(1 for w in inv['want'] if w.get('status') in ('want', 'ordered'))} on the shopping list "
          f"({', '.join(inv['files']) or 'no files'})")
    for p in problems:
        print(f"PROBLEM {p}")
    for w in warnings:
        print(f"note    {w}")
    if not problems:
        print("ok")


def print_list(inv, category, words):
    words = [w.lower() for w in words or []]
    for e in inv["spool"] + inv["empty_spool"] + inv["item"]:
        if category and Path(e["_file"]).stem != category and e["_kind"] != category:
            continue
        text = " ".join(str(v) for k, v in e.items() if not k.startswith("_")).lower()
        if any(w not in text for w in words):
            continue
        if e["_kind"] == "spool":
            line = (f"{e['material']} {e['colour']}" + (f" ({e['product']})" if e.get("product") else "")
                    + f", {e['form']}: "
                    + (f"{e['left_g']:g} g ({e['left_how']}, {e.get('as_of')})" if "left_g" in e else "grams unknown"))
        elif e["_kind"] == "empty_spool":
            line = f"empty spools, {e['kind']}: {e['qty']}"
        else:
            line = f"{e['name']}" + (f" {e['size']}" if e.get("size") else "") + f": {amount(e)}"
        extra = [f"at {e['where']}" if e.get("where") else "", "LOW" if e["_kind"] == "item" and is_low(e) else "",
                 f"to check: {e['to_check']}" if e.get("to_check") else ""]
        print(f"{e['id']:<24} {line}" + "".join(f"  [{x}]" for x in extra if x))


def print_filament(r):
    print(f"{r['grams']:g} g of {r['material']}" + (f" ({r['colour']})" if r["colour"] else "") + ":")
    for s in r["spools"]:
        print(f"  {s['id']:<22} {s['verdict']:<14} {s['colour']}: {s['detail']}")
    print(r["verdict"])


def print_shopping(r):
    cur = f" {r['currency']}" if r["currency"] else ""
    for p in PRIORITIES:
        rows = [w for w in r["wants"] if w.get("priority") == p]
        if not rows:
            continue
        print(f"{p}:" + (f" {r['totals'][p]:g}{cur}" if p in r["totals"] else ""))
        for w in rows:
            price = f"{w['price'] * w.get('qty', 1):g}{cur}" if "price" in w else "no price"
            print(f"  {w['id']:<24} {w['name']} x{w.get('qty', 1):g}, {price}, {w['status']}: {w['why']}"
                  + (f" (for {', '.join(w['for'])})" if w.get("for") else ""))
    if r["monthly"] is not None and "now" in r["totals"]:
        over = r["totals"]["now"] - r["monthly"]
        print(f"now: {r['totals']['now']:g} of a {r['monthly']:g}{cur} month"
              + (f", {over:g}{cur} over" if over > 0 else ""))
    if r["unpriced"]:
        print(f"no price yet: {', '.join(r['unpriced'])}")


def parse(argv=None):
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0], formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--dir", help="the inventory folder (else $WORKSHOP_INVENTORY, else ~/.config/workshop/inventory)")
    ap.add_argument("--json", action="store_true", help="print JSON instead of text")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init", help="copy the templates into a new, empty inventory folder")
    sub.add_parser("check", help="validate every file; list what's low, stale or to check")
    p = sub.add_parser("list", help="list what's on hand")
    p.add_argument("category", nargs="?", help="a file's name (filament, hardware, ...) or spool, item, empty_spool")
    p.add_argument("--match", nargs="+", help="words that must all appear")
    p = sub.add_parser("filament", help="can a job print, whole, from one spool on hand?")
    p.add_argument("--material", required=True, help="the slicer's type: PLA, PETG, TPU, ...")
    p.add_argument("--grams", type=float, required=True, help="the job's grams, from the slice or the Send dialog")
    p.add_argument("--colour", help="words in the spool's colour")
    p = sub.add_parser("needs", help="a project's needs.toml against the stock")
    p.add_argument("file")
    p = sub.add_parser("shopping", help="the shopping list by priority, with totals and the budget")
    p.add_argument("--all", action="store_true", help="include what's got and dropped")
    p = sub.add_parser("want", help="a new shopping-list entry, printed as TOML (or appended with --append)")
    p.add_argument("--name", required=True)
    p.add_argument("--why", required=True, help="what it's for, in a few words")
    p.add_argument("--priority", choices=PRIORITIES, default="soon")
    p.add_argument("--for", dest="for_", nargs="+", default=[], help="projects it unblocks")
    p.add_argument("--qty", type=float, default=1)
    p.add_argument("--price", type=float, help="each, in the budget's currency")
    p.add_argument("--price-how", choices=("estimate", "quoted", "paid"), default="estimate")
    p.add_argument("--shop", help="where it's bought")
    p.add_argument("--id")
    p.add_argument("--append", action="store_true", help="append it to shopping.toml")
    p = sub.add_parser("used", help="take a finished print's grams off a spool")
    p.add_argument("spool")
    p.add_argument("grams", type=float)
    a = ap.parse_args(argv)
    if getattr(a, "grams", 1) <= 0:
        ap.error("grams must be more than 0")
    if a.cmd == "want" and (a.qty <= 0 or (a.price is not None and a.price < 0)):
        ap.error("qty must be more than 0 and price 0 or more")
    return a


def main(argv=None):
    a = parse(argv)
    folder = inventory_dir(a.dir)
    today = dt.date.today()
    try:
        if a.cmd == "init":
            refuse_repo(folder)
            folder.mkdir(parents=True, exist_ok=True)
            made = []
            for t in sorted(TEMPLATES.glob("*.toml")):
                if t.name != "needs.toml" and not (folder / t.name).exists():
                    shutil.copyfile(t, folder / t.name)
                    made.append(t.name)
            print(f"{folder}: " + (f"copied {', '.join(made)}" if made else "every file is already there"))
            return 0
        if a.cmd == "check":
            inv, problems, warnings = load(folder)
            if a.json:
                print(json.dumps({"problems": problems, "warnings": warnings, "files": inv["files"]}, indent=1))
            else:
                print_check(inv, problems, warnings)
            return 1 if problems else 0
        if a.cmd == "want":
            wid, snippet = want_toml(a, today)
            if a.append:
                path = folder / "shopping.toml"
                refuse_repo(path)
                inv = loaded(folder)
                if wid in {e["id"] for k in ("spool", "empty_spool", "item", "want") for e in inv[k]}:
                    raise Problem(f"id {wid!r} is taken; pass --id")
                text = path.read_text() if path.exists() else ""
                candidate = text.rstrip("\n") + "\n" + snippet
                tomllib.loads(candidate)  # a mistake here leaves the file as it was
                path.write_text(candidate)
                problems = load(folder)[1]
                if problems:
                    path.write_text(text)
                    raise Problem("the new entry didn't check, so shopping.toml is unchanged:\n  " + "\n  ".join(problems))
                print(f"added {wid} to {path}")
            else:
                print(snippet.strip("\n"))
            return 0
        if a.cmd == "used":
            loaded(folder)
            before, after = used(folder, a.spool, a.grams, today)
            print(f"{a.spool}: {before:g} g -> {after:g} g (subtracted, {today})")
            return 0
        inv = loaded(folder)
        if a.cmd == "list":
            print_list(inv, a.category, a.match)
            return 0
        if a.cmd == "filament":
            r = filament(inv, a.material, a.grams, a.colour)
            if a.json:
                print(json.dumps(r, indent=1))
            else:
                print_filament(r)
            return 0 if r["ok"] else 2
        if a.cmd == "needs":
            r = needs(inv, a.file)
            if a.json:
                print(json.dumps(r, indent=1))
            else:
                for n in r["needs"]:
                    word = {True: "have", False: "MISSING", None: "CHECK"}[n["met"]]
                    print(f"{word:<8} {n['need']}: {n['detail']}")
                print(f"{r['project']}: " + ("everything on hand" if r["ok"] else "not everything on hand"))
            return 0 if r["ok"] else 2
        if a.cmd == "shopping":
            r = shopping(inv, a.all)
            if a.json:
                print(json.dumps(r, indent=1, default=str))
            else:
                print_shopping(r)
            return 0
    except Problem as e:
        print(e, file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
