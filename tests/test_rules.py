import os
import shutil
import tempfile
import unittest

from tosefta_nikkud.hebrew import clusters, nfc
from tosefta_nikkud.tables import shared_pointing
from tosefta_nikkud.transfer import split_join, transfer
from tosefta_nikkud import pipeline

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def T(base, pointed, eq=frozenset()):
    r = transfer(base, clusters(nfc(pointed)), eq)
    return r and (r[0], r[1])


class FullSpelling(unittest.TestCase):
    def test_exact(self):
        self.assertEqual(T("ניסן", "נִיסָן"), (nfc("נִיסָן"), "exact"))

    def test_base_extra_vav_after_qubuts_becomes_shuruq(self):
        self.assertEqual(T("כולן", "כֻּלָּן"), (nfc("כּוּלָּן"), "spelling"))

    def test_base_extra_vav_after_holam(self):
        self.assertEqual(T("לבוא", "לָבֹא"), (nfc("לָבוֹא"), "spelling"))

    def test_base_extra_yod_after_tsere_and_hiriq_stays_bare(self):
        self.assertEqual(T("אילו", "אֵלּוּ")[0], nfc("אֵילּוּ"))
        self.assertEqual(T("ליקט", "לִקֵּט")[0], nfc("לִיקֵּט"))

    def test_pointed_extra_vav_moves_back(self):
        self.assertEqual(T("חדש", "חוֹדֶשׁ")[0], nfc("חֹדֶשׁ"))

    def test_unknown_pattern_fails(self):
        self.assertIsNone(T("חייבין", "חַיָּבִין"))
        self.assertIsNone(T("כול", "כָּל"))

    def test_equivalence(self):
        eq = frozenset({("עקיבא", "עקיבה")})
        self.assertEqual(T("עקיבא", "עֲקִיבָה", eq), (nfc("עֲקִיבָא"), "equivalence"))
        self.assertIsNone(T("עקיבא", "עֲקִיבָה"))


class Abbreviations(unittest.TestCase):
    def test_only_shared_vowels(self):
        self.assertEqual(shared_pointing("אמ'", ["אָמַר", "אָמְרוּ"]), nfc("אָמ'"))
        self.assertEqual(shared_pointing("או'", ["אוֹמֵר", "אוֹמְרִים"]), nfc("אוֹ'"))
        self.assertEqual(shared_pointing("שנ'", ["שֶׁנֶּאֱמַר"]), nfc("שֶׁנֶּ'"))


class Join(unittest.TestCase):
    def split(self, pointed, n=2):
        shel, rest, article = split_join(clusters(nfc(pointed)), n)
        return "".join(c.text() for c in shel), "".join(c.text() for c in rest), article

    def test_no_article(self):
        self.assertEqual(self.split("שֶׁלְּמֹשֶׁה"), (nfc("שֶׁל"), nfc("מֹשֶׁה"), False))

    def test_article_keeps_dagesh_lene_drops_doubling(self):
        self.assertEqual(self.split("שֶׁלַּתּוֹרָה"), (nfc("שֶׁל"), nfc("תּוֹרָה"), True))
        self.assertEqual(self.split("שֶׁלַּזְּכָרִים"), (nfc("שֶׁל"), nfc("זְכָרִים"), True))

    def test_hiriq_gives_back_sheva(self):
        self.assertEqual(self.split("שֶׁלִּירֻבַּעַל")[1], nfc("יְרֻבַּעַל"))

    def test_prefixed(self):
        self.assertEqual(self.split("בְּשֶׁלַּשַּׁבָּת", 3)[:2], (nfc("בְּשֶׁל"), nfc("שַׁבָּת")))


BASE = """כותרת

פרק א

(א)
ר' שמעון אומ' כולן <tn><b>חייבין </b>| <big>ד</big> חיבין <big>א</big> פטורין.</tn>חייבין, (בימינו) של תורה, שנ' תקעו בחדש שופר וגו', <tn><b>אמ' </b>| <big>ל</big> אמר.</tn>אמ' להם.
"""
POINTED = """\ufeff
פרק א

(א)
רַבִּי שִׁמְעוֹן אוֹמֵר: כֻּלָּן פְּטוּרִין, שֶׁלַּתּוֹרָה. שֶׁנֶּאֱמַר: (תהלים פ"א:ד') "תִּקְעוּ בַחֹדֶשׁ שׁוֹפָר בַּכֵּסֶה לְיוֹם חַגֵּנוּ". אָמַר לָהֶם.
"""


class Pipeline(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.dir = os.path.join(self.tmp, "texts", "test")
        os.makedirs(self.dir)
        shutil.copytree(os.path.join(ROOT, "data"), os.path.join(self.tmp, "data"))
        for name, text in (("vienna-lieberman.txt", BASE), ("menukad.txt", POINTED)):
            with open(os.path.join(self.dir, name), "w", encoding="utf-8") as f:
                f.write(text)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def out(self, word_id):
        return next(o for o in self.result.outcomes if o.word.id == word_id)

    def run_it(self):
        self.result = pipeline.run(self.dir)
        return self.result

    def test_output_strips_back_to_base(self):
        r = self.run_it()
        self.assertEqual(pipeline.unpoint(r.output), BASE)

    def test_rules_in_context(self):
        r = self.run_it()
        self.assertIsNone(self.out("א/א/1").pointed)  # ר' stays bare
        self.assertEqual(self.out("א/א/3").pointed, nfc("אוֹמ'"))
        self.assertEqual(self.out("א/א/4").pointed, nfc("כּוּלָּן"))
        o = self.out("א/א/5")  # the Pointed text follows variant א
        self.assertIsNone(o.pointed)
        self.assertIn("different-word", o.flags)
        self.assertEqual(self.out("א/א/6").status, "deleted")
        self.assertEqual(self.out("א/א/8").pointed, nfc("תּוֹרָה"))
        self.assertIn("article", self.out("א/א/8").flags)
        self.assertIn(nfc("שׁוֹפָר <vc>בַּכֵּסֶה לְיוֹם חַגֵּנוּ</vc> וגו'"), r.output)

    def test_notes(self):
        r = self.run_it()
        # the variant the Pointed text reads is pointed from it; the lemma copies the running word
        self.assertIn(nfc("<big>א</big> פְּטוּרִין"), r.output)
        self.assertIn(nfc("<b>אָמ' </b>"), r.output)

    def test_corrections(self):
        with open(os.path.join(self.dir, "corrections.tsv"), "w", encoding="utf-8") as f:
            f.write("location\tword\tpointed\n")
            f.write(f"א/א/5\tחייבין\t{nfc('חַיָּיבִין')}\n")
            f.write("א/א/1\tרבי\tbare\n")
        r = self.run_it()
        self.assertEqual(self.out("א/א/5").pointed, nfc("חַיָּיבִין"))
        self.assertEqual(self.out("א/א/5").open_flags, [])
        self.assertTrue(any("stale" in p for p in r.correction_problems))


class RoshHaShanah(unittest.TestCase):
    def test_full_run(self):
        r = pipeline.run(os.path.join(ROOT, "texts", "rosh-hashanah"))
        with open(os.path.join(ROOT, "texts", "rosh-hashanah", "vienna-lieberman.txt"), encoding="utf-8") as f:
            self.assertEqual(pipeline.unpoint(r.output), f.read())
        self.assertGreater(sum(1 for o in r.outcomes if o.pointed) / len(r.outcomes), 0.85)

    def test_golden(self):
        """After review, the corrected output is stored in tests/golden/<masekhet>.txt."""
        path = os.path.join(ROOT, "tests", "golden", "rosh-hashanah.txt")
        if not os.path.exists(path):
            self.skipTest("no reviewed output stored yet")
        r = pipeline.run(os.path.join(ROOT, "texts", "rosh-hashanah"))
        with open(path, encoding="utf-8") as f:
            self.assertEqual(r.output, f.read())


if __name__ == "__main__":
    unittest.main()
