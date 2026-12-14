"""inventory.py: the templates are valid, the checks catch typos, the filament and needs verdicts, the shopping list,
and the two writes (appending a want, taking grams off a spool) keep the files valid and refuse git repositories.
Every inventory here is made up, in a temporary folder."""

import contextlib
import datetime as dt
import importlib.util
import io
import shutil
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "plugins" / "workshop" / "scripts" / "inventory.py"
TEMPLATES = ROOT / "plugins" / "workshop" / "skills" / "inventory" / "templates"


def load():
    spec = importlib.util.spec_from_file_location("inventory", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


inv_mod = load()


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = inv_mod.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.dir = self.tmp / "inventory"
        self.dir.mkdir()
        self.addCleanup(shutil.rmtree, self.tmp)

    def write(self, name, text):
        (self.dir / name).write_text(textwrap.dedent(text))

    def problems(self):
        return inv_mod.load(self.dir)[1]


# A long PETG job, a nearly empty spool, and a refill with nowhere to go.
NEARLY_EMPTY = """\
    [[spool]]
    id = "petg-grey"
    material = "PETG"
    colour = "grey"
    form = "spool"
    reusable = true
    left_g = 90
    left_how = "ams"   # the AMS's estimate
    as_of = 2026-12-13

    [[spool]]
    id = "petg-white"
    material = "PETG"
    colour = "white"
    form = "refill"
    net_g = 1000
    left_g = 1000
    left_how = "label"
    as_of = 2026-12-13

    [[empty_spool]]
    id = "reusable-spools"
    kind = "bambu-reusable"
    qty = 0
"""


class Templates(Base):
    def test_init_copies_the_templates_and_they_check_clean(self):
        target = self.tmp / "fresh"
        code, out, _ = run("--dir", str(target), "init")
        self.assertEqual(code, 0)
        names = sorted(p.name for p in target.glob("*.toml"))
        self.assertEqual(names, ["filament.toml", "finishing.toml", "hardware.toml", "shopping.toml", "stock.toml",
                                 "tools.toml"])
        code, out, _ = run("--dir", str(target), "check")
        self.assertEqual(code, 0, out)
        self.assertTrue(out.rstrip().endswith("ok"))

    def test_init_never_overwrites(self):
        self.write("filament.toml", "# mine\n")
        run("--dir", str(self.dir), "init")
        self.assertEqual((self.dir / "filament.toml").read_text(), "# mine\n")

    def test_init_refuses_a_git_repository(self):
        (self.tmp / ".git").mkdir()
        code, _, err = run("--dir", str(self.tmp / "inv"), "init")
        self.assertEqual(code, 1)
        self.assertIn("inside the git repository", err)
        self.assertFalse((self.tmp / "inv").exists())

    def test_the_project_needs_template_reads(self):
        code, out, _ = run("--dir", str(TEMPLATES), "needs", str(TEMPLATES / "needs.toml"))
        self.assertEqual(code, 2)  # the example is meant to miss its M4 inserts
        self.assertIn("MISSING  4 x insert M4 x 5", out)


class Checks(Base):
    def test_typos_and_bad_values_are_problems(self):
        self.write("filament.toml", """\
            [[spool]]
            id = "pla-red"
            material = "PLA"
            colour = "red"
            form = "refil"
            reusable = true
            left_gram = 3
            left_g = 1200
            net_g = 1000
            left_how = "eyeballed"
            as_of = "yesterday"
        """)
        self.write("hardware.toml", """\
            [[item]]
            id = "pla-red"
            kind = "screw"
            name = "Screws"
            qty = 5
            level = "half"

            [[item]]
            id = "Bad_Id"
            name = "No kind"
        """)
        text = "\n".join(self.problems())
        for expected in ("unknown field 'left_gram'", "form 'refil'", "left_g 1200 is more than net_g 1000",
                         "left_how 'eyeballed'", "as_of should be a date", "id 'pla-red' is also in",
                         "give qty or level, not both", "id 'Bad_Id' is not kebab-case", "no kind",
                         "no qty (a number) or level"):
            self.assertIn(expected, text)

    def test_a_refill_is_never_reusable_and_a_table_must_be_a_list(self):
        self.write("filament.toml", """\
            [[spool]]
            id = "x"
            material = "PLA"
            colour = "red"
            form = "refill"
            reusable = true
            left_g = 1
            left_how = "guess"
            as_of = 2026-12-13
        """)
        self.write("tools.toml", "[item]\nid = 'y'\n")
        text = "\n".join(self.problems())
        self.assertIn("a refill has no spool of its own", text)
        self.assertIn("[item] should be [[item]]", text)

    def test_low_stale_and_to_check_are_notes_not_problems(self):
        old = (dt.date.today() - dt.timedelta(days=45)).isoformat()
        self.write("filament.toml", f"""\
            [[spool]]
            id = "pla-red"
            material = "PLA"
            colour = "red"
            form = "spool"
            left_g = 200
            left_how = "ams"
            as_of = {old}
            to_check = "the brand"
        """)
        self.write("hardware.toml", """\
            [[item]]
            id = "magnets"
            kind = "magnet"
            name = "Magnets"
            qty = 3
            low_at = 4
        """)
        _, problems, warnings = inv_mod.load(self.dir)
        self.assertEqual(problems, [])
        text = "\n".join(warnings)
        self.assertIn("200 g is the AMS's estimate", text)
        self.assertIn("to check: the brand", text)
        self.assertIn("low (3 pcs)", text)

    def test_commands_refuse_an_inventory_with_problems(self):
        self.write("hardware.toml", "[[item]]\nid = 'x'\n")
        code, _, err = run("--dir", str(self.dir), "list")
        self.assertEqual(code, 1)
        self.assertIn("run `check`", err)

    def test_no_folder(self):
        code, _, err = run("--dir", str(self.tmp / "nowhere"), "check")
        self.assertEqual(code, 1)
        self.assertIn("run `init`", err)


class Filament(Base):
    def test_a_refill_with_no_free_spool_blocks_the_job_and_names_the_spool_that_frees_up(self):
        self.write("filament.toml", NEARLY_EMPTY)
        r = inv_mod.filament(inv_mod.loaded(self.dir), "PETG", 230)
        self.assertFalse(r["ok"])
        verdicts = {s["id"]: s for s in r["spools"]}
        self.assertEqual(verdicts["petg-grey"]["verdict"], "not enough")
        self.assertEqual(verdicts["petg-white"]["verdict"], "needs a spool")
        self.assertIn("frees up when petg-grey (90 g left) is used up or wound off", verdicts["petg-white"]["detail"])
        code, out, _ = run("--dir", str(self.dir), "filament", "--material", "petg", "--grams", "230")
        self.assertEqual(code, 2)
        self.assertIn("blocked", out)

    def test_a_free_reusable_spool_lets_the_refill_print(self):
        self.write("filament.toml", NEARLY_EMPTY.replace("qty = 0", "qty = 1"))
        r = inv_mod.filament(inv_mod.loaded(self.dir), "PETG", 230, colour="white")
        self.assertTrue(r["ok"])
        self.assertEqual([s["id"] for s in r["spools"]], ["petg-white"])
        self.assertIn("wind it onto", r["spools"][0]["detail"])

    def test_a_refill_through_its_life(self):
        path = self.dir / "filament.toml"
        self.write("filament.toml", NEARLY_EMPTY)
        verdict = lambda: inv_mod.filament(inv_mod.loaded(self.dir), "PETG", 230, colour="white")  # noqa: E731
        self.assertEqual(verdict()["spools"][0]["verdict"], "needs a spool")
        # the grey spool runs out: its reusable spool is free, and it no longer counts as one that frees up
        path.write_text(path.read_text().replace("left_g = 90", "left_g = 0").replace("qty = 0", "qty = 1"))
        self.assertEqual(verdict()["spools"][0]["verdict"], "enough")
        self.assertNotIn("frees up", verdict()["spools"][0]["detail"])
        # the refill goes onto it: a reusable spool now, and no empty spool left
        text = path.read_text().replace('form = "refill"', 'form = "spool"\n    reusable = true').replace("qty = 1", "qty = 0")
        path.write_text(text)
        self.assertEqual(self.problems(), [])
        r = verdict()
        self.assertTrue(r["ok"], r)
        self.assertNotIn("wind it onto", r["spools"][0]["detail"])
        # it prints, and later runs out too
        inv_mod.used(self.dir, "petg-white", 230, dt.date.today())
        self.assertEqual(inv_mod.loaded(self.dir)["spool"][1]["left_g"], 770)

    def test_margins_are_wider_for_rough_readings(self):
        self.write("filament.toml", NEARLY_EMPTY)
        inv = inv_mod.loaded(self.dir)
        self.assertTrue(inv_mod.filament(inv, "PETG", 70)["spools"][0]["verdict"] == "enough")  # 70 + 20 <= 90
        self.assertEqual(inv_mod.filament(inv, "PETG", 75)["spools"][0]["verdict"], "short")  # 75 + 20 > 90
        self.assertEqual(inv_mod.margin(200, "weighed"), 20)
        self.assertEqual(inv_mod.margin(200, "ams"), 50)

    def test_unknown_grams_are_a_note_and_never_enough(self):
        self.write("filament.toml", NEARLY_EMPTY + """
    [[spool]]
    id = "petg-blue"
    material = "PETG"
    colour = "blue"
    form = "spool"
    to_check = "grams"
""")
        _, problems, warnings = inv_mod.load(self.dir)
        self.assertEqual(problems, [])
        self.assertTrue(any("petg-blue" in w and "grams left not known" in w for w in warnings))
        r = inv_mod.filament(inv_mod.loaded(self.dir), "PETG", 10, colour="blue")
        self.assertEqual((r["ok"], r["spools"][0]["verdict"]), (False, "unknown"))
        with self.assertRaises(inv_mod.Problem):
            inv_mod.used(self.dir, "petg-blue", 5, dt.date.today())
        code, out, _ = run("--dir", str(self.dir), "list", "--match", "blue")
        self.assertIn("grams unknown", out)

    def test_grams_bring_their_how_and_date(self):
        self.write("filament.toml", NEARLY_EMPTY.replace('    left_how = "label"\n', ""))
        self.assertIn("no left_how (it goes with left_g)", "\n".join(self.problems()))

    def test_nothing_of_that_material(self):
        self.write("filament.toml", NEARLY_EMPTY)
        r = inv_mod.filament(inv_mod.loaded(self.dir), "TPU", 10)
        self.assertEqual((r["ok"], r["verdict"]), (False, "no TPU on hand"))


class Needs(Base):
    def test_sizes_match_however_they_are_written(self):
        self.write("filament.toml", NEARLY_EMPTY)
        self.write("hardware.toml", """\
            [[item]]
            id = "magnets-6x2"
            kind = "magnet"
            name = "Magnets"
            size = "6 x 2 mm"
            qty = 10

            [[item]]
            id = "dowels-5"
            kind = "dowel"
            name = "Dowels"
            size = "5 x 30 mm"
            qty = 2
        """)
        self.write("finishing.toml", """\
            [[item]]
            id = "ca"
            kind = "glue"
            name = "CA glue"
            level = "low"

            [[item]]
            id = "screws-m2"
            kind = "screw"
            name = "Thread-forming screws"
            size = "M2 x 8"
            level = "some"
        """)
        project = self.tmp / "needs.toml"
        project.write_text(textwrap.dedent("""\
            project = "box"
            [[need]]
            kind = "Magnet"
            size = "6x2mm"
            qty = 8
            [[need]]
            kind = "dowel"
            size = "5×30"
            qty = 4
            [[need]]
            item = "ca"
            [[need]]
            kind = "insert"
            size = "M3"
            [[need]]
            filament = "PETG"
            grams = 50
            [[need]]
            kind = "screw"
            size = "M2x8"
            qty = 9
        """))
        r = inv_mod.needs(inv_mod.loaded(self.dir), project)
        met = [(n["need"], n["met"]) for n in r["needs"]]
        self.assertEqual(met, [("8 x Magnet 6x2mm", True), ("4 x dowel 5×30", False), ("1 x ca", True),
                               ("1 x insert M3", False), ("50 g of PETG", True), ("9 x screw M2x8", None)])
        self.assertIn("none on hand", r["needs"][3]["detail"])
        self.assertFalse(r["ok"])

    def test_unknown_need_fields_are_refused(self):
        self.write("filament.toml", NEARLY_EMPTY)
        project = self.tmp / "needs.toml"
        project.write_text('[[need]]\nkind = "screw"\nquantity = 4\n')
        with self.assertRaises(inv_mod.Problem):
            inv_mod.needs(inv_mod.loaded(self.dir), project)


class Shopping(Base):
    def test_totals_by_priority_against_the_budget_and_append(self):
        self.write("shopping.toml", """\
            [budget]
            currency = "USD"
            monthly = 10

            [[want]]
            id = "old"
            name = "Done already"
            why = "x"
            priority = "now"
            price = 100
            status = "got"
            added = 2026-12-01
        """)
        code, out, _ = run("--dir", str(self.dir), "want", "--name", "Reusable spool", "--why", "the grey refill",
                           "--priority", "now", "--price", "6", "--qty", "2", "--for", "shelf-bracket", "--append")
        self.assertEqual(code, 0, out)
        code, out, _ = run("--dir", str(self.dir), "want", "--name", "Reusable spool", "--why", "again", "--append")
        self.assertEqual(code, 1)  # the id is taken
        r = inv_mod.shopping(inv_mod.loaded(self.dir))
        self.assertEqual([w["id"] for w in r["wants"]], ["reusable-spool"])  # got items drop off
        self.assertEqual(r["totals"], {"now": 12})
        code, out, _ = run("--dir", str(self.dir), "shopping")
        self.assertIn("now: 12 of a 10 USD month, 2 USD over", out)
        self.assertEqual(self.problems(), [])

    def test_want_refuses_a_git_repository(self):
        (self.tmp / ".git").mkdir()
        code, _, err = run("--dir", str(self.dir), "want", "--name", "x", "--why", "y", "--append")
        self.assertEqual(code, 1)
        self.assertIn("inside the git repository", err)


class Used(Base):
    def test_takes_grams_off_one_spool_and_keeps_the_rest_of_the_file(self):
        self.write("filament.toml", NEARLY_EMPTY)
        before = (self.dir / "filament.toml").read_text()
        code, out, _ = run("--dir", str(self.dir), "used", "petg-white", "230")
        self.assertEqual(code, 0, out)
        after = (self.dir / "filament.toml").read_text()
        spools = {s["id"]: s for s in inv_mod.loaded(self.dir)["spool"]}
        self.assertEqual((spools["petg-white"]["left_g"], spools["petg-white"]["left_how"]), (770, "subtracted"))
        self.assertEqual(spools["petg-white"]["as_of"], dt.date.today())
        self.assertEqual(spools["petg-grey"]["left_g"], 90)
        self.assertIn('left_how = "ams"   # the AMS\'s estimate', after)  # the other spool's comment stays
        self.assertEqual(len(before.splitlines()), len(after.splitlines()))

    def test_never_below_zero(self):
        self.write("filament.toml", NEARLY_EMPTY)
        self.assertEqual(inv_mod.used(self.dir, "petg-grey", 500, dt.date(2026, 12, 14)), (90, 0))
        spool = inv_mod.loaded(self.dir)["spool"][0]
        self.assertEqual((spool["left_g"], spool["as_of"]), (0, dt.date(2026, 12, 14)))

    def test_unknown_spool_and_git_repository(self):
        self.write("filament.toml", NEARLY_EMPTY)
        with self.assertRaises(inv_mod.Problem):
            inv_mod.used(self.dir, "nope", 1, dt.date.today())
        (self.tmp / ".git").mkdir()
        with self.assertRaises(inv_mod.Problem):
            inv_mod.used(self.dir, "petg-white", 1, dt.date.today())


class Arguments(unittest.TestCase):
    def test_refusals(self):
        for argv in (["filament", "--material", "PLA", "--grams", "0"], ["want", "--name", "x"],
                     ["want", "--name", "x", "--why", "y", "--qty", "0"], ["used", "x", "-5"]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                inv_mod.parse(argv)


if __name__ == "__main__":
    unittest.main()
