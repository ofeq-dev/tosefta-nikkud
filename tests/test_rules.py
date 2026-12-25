import json
import os
import shutil
import tempfile
import threading
import types
import unittest
import urllib.error
import urllib.request

from tosefta_nikkud.hebrew import clusters, nfc
from tosefta_nikkud.tables import shared_pointing, update_corrections
from tosefta_nikkud.transfer import adapt, split_join, transfer
from tosefta_nikkud import pipeline, report, review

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

    def test_doubled_yod_keeps_marks_on_the_first(self):
        for base, pointed, want in (
            ("חייבין", "חַיָּבִין", "חַיָּיבִין"),
            ("לקיימן", "לְקַיְּמָן", "לְקַיְּימָן"),
            ("והשנייה", "וְהַשְּׁנִיָּה", "וְהַשְּׁנִיָּיה"),
            ("לעניין", "לְעִנְיַן", "לְעִנְיַין"),
            ("שמיי", "שַׁמַּי", "שַׁמַּיי"),
        ):
            self.assertEqual(T(base, pointed), (nfc(want), "spelling"))

    def test_unknown_pattern_fails(self):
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


class Doubt(unittest.TestCase):
    """Which words are flagged, suggested, listed or skipped, and how flags are grouped."""

    BASE = "פרק א\n\n(א)\nבית דין אמרו שלום. והבית נפל אתמול בלילה. שמע קול שופר גדול. סליק פירקא וסליקא מסכת ראש השנה\n"
    POINTED = (
        "פרק א\n\n(א)\nבֵּית דִּין אָמְרוּ שָׁלוֹם. וְהַבַּיִת נָפַל. שָׁמַע קוֹל שׁוֹפָר גָּדוֹל.\n"
        "(ב)\nבַּיִת אֶתְמוֹל\n"
    )

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.dir = os.path.join(self.tmp, "texts", "test")
        os.makedirs(self.dir)
        shutil.copytree(os.path.join(ROOT, "data"), os.path.join(self.tmp, "data"))
        for name, text in (("vienna-lieberman.txt", self.BASE), ("menukad.txt", self.POINTED)):
            with open(os.path.join(self.dir, name), "w", encoding="utf-8") as f:
                f.write(text)
        self.result = pipeline.run(self.dir)
        self.by_text = {o.word.text: o for o in self.result.outcomes}

    def test_homograph_with_matching_neighbours_is_listed_not_flagged(self):
        o = self.by_text["בית"]
        self.assertEqual((o.pointed, o.flags, o.settled), (nfc("בֵּית"), [], True))

    def test_missing_word_is_suggested_from_elsewhere(self):
        o = self.by_text["אתמול"]
        self.assertEqual((o.pointed, o.flags), (nfc("אֶתְמוֹל"), ["suggested"]))
        self.assertEqual(self.by_text["בלילה"].flags, ["no-counterpart"])

    def test_one_difference_is_one_item(self):
        texts = [[self.result.outcomes[k].word.text for k in it] for it in self.result.items]
        self.assertEqual(texts, [["נפל", "אתמול", "בלילה", "שמע"]])

    def test_colophon_is_skipped(self):
        for w in ("סליק", "מסכת", "השנה"):
            self.assertEqual((self.by_text[w].status, self.by_text[w].flags), ("colophon", []))

    def test_acronym_expansion_is_not_a_difference(self):
        base = "פרק א\n\n(א)\nכיצד לחדשים אע\"פ שאין אומרים כן\n"
        pointed = "פרק א\n\n(א)\nכֵּיצַד לֶחֳדָשִׁים אַף עַל פִּי שֶׁאֵין אוֹמְרִים כֵּן\n"
        for name, text in (("vienna-lieberman.txt", base), ("menukad.txt", pointed)):
            with open(os.path.join(self.dir, name), "w", encoding="utf-8") as f:
                f.write(text)
        self.assertEqual(pipeline.run(self.dir).items, [])

    def test_page_data(self):
        d = report.data(self.result)
        place, = d["places"]
        self.assertEqual(place["group"], "missing")
        self.assertEqual([d["words"][k].get("ask", False) for k in place["words"]], [False, False, True, False])
        reading = d["settled"][0]
        self.assertEqual((reading["id"], reading["subs"][0]["items"]), ("reading", [0]))
        self.assertEqual(sorted(d["words"][0]["options"]), sorted([nfc("בֵּית"), nfc("בַּיִת")]))
        # Both texts are there in full, and each word points to its counterpart.
        lines = d["rows"][0]["lines"]
        self.assertEqual("".join("".join(u[:3]) for base, _ in lines for u in base).strip(), self.BASE.split("(א)")[1].strip())
        words = [u[1] for _, pointed in lines for u in pointed]
        self.assertEqual(words[d["words"][2]["src"]], nfc("אָמְרוּ"))
        page = report.build(self.result)
        self.assertNotIn("{{", page)
        self.assertNotIn("url(fonts/", page)


class Answers(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.path = os.path.join(self.tmp, "corrections.tsv")

    def read(self):
        with open(self.path, encoding="utf-8") as f:
            return f.read()

    def test_update_keeps_other_lines(self):
        with open(self.path, "w", encoding="utf-8") as f:
            f.write("location\tword\tpointed\n# mine\nא/א/1\tבית\tbare\nא/א/2\tאת\tbare\n")
        update_corrections(self.path, {"א/א/1": ("בית", nfc("בֵּית")), "א/א/2": None})
        self.assertEqual(self.read(), nfc("location\tword\tpointed\n# mine\nא/א/1\tבית\tבֵּית\n"))

    def test_update_refuses_changed_letters(self):
        for bad in (nfc("בֵּיתו"), "bare\nx"):
            with self.assertRaises(ValueError):
                update_corrections(self.path, {"א/א/1": ("בית", bad)})
        self.assertFalse(os.path.exists(self.path))

    def test_server(self):
        server = review.make_server(self.tmp, lambda token: (None, "page " + token))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}"

        def ask(path, body=None, **headers):
            try:
                with urllib.request.urlopen(urllib.request.Request(url + path, body, headers)) as r:
                    return r.status, r.read().decode()
            except urllib.error.HTTPError as e:
                with e:
                    return e.code, ""

        body = json.dumps({"א/א/1": ["בית", nfc("בֵּית")]}).encode()
        self.assertEqual(ask("/"), (200, "page " + server.token))
        self.assertEqual(ask("/", Host="evil.example")[0], 403)
        self.assertEqual(ask("/answers", body)[0], 403)  # no token
        self.assertFalse(os.path.exists(self.path))
        self.assertEqual(ask("/answers", body, **{"X-Token": server.token})[0], 200)
        self.assertIn(nfc("א/א/1\tבית\tבֵּית"), self.read())
        self.assertEqual(ask("/answers", b'{"x": ["a", "b"]}', **{"X-Token": server.token})[0], 400)


class Adapt(unittest.TestCase):
    def test_marks_go_on_shared_letters(self):
        self.assertEqual(adapt("נהוראי", clusters(nfc("נְהוֹרַי"))), nfc("נְהוֹרַאי"))
        self.assertEqual(adapt("אזניך", clusters(nfc("אָזְנֶךָ"))), nfc("אָזְנֶיךָ"))
        self.assertIsNone(adapt("אילו", clusters(nfc("זוֹ"))))


class Differences(unittest.TestCase):
    def test_letter_difference(self):
        def diff(ours, theirs):
            word = types.SimpleNamespace(text=ours)
            return report.letter_difference(types.SimpleNamespace(word=word, cp_clusters=clusters(nfc(theirs))))

        self.assertEqual(diff("ליקצר", "לְקַצֵּר"), "+י")
        self.assertEqual(diff("קרחא", "קָרְחָה"), "ה→א")
        self.assertEqual(diff("אילו", "זוֹ"), "")


class RoshHaShanah(unittest.TestCase):
    def test_every_word_is_on_the_page_once(self):
        d = report.data(pipeline.run(os.path.join(ROOT, "texts", "rosh-hashanah")))
        # Lines hold every word once, in order, and matching words share a line.
        base_line, pointed_line, long = [], [], 0
        for n, (base, pointed) in enumerate(line for r in d["rows"] for line in r["lines"]):
            base_line += [n] * len(base)
            pointed_line += [n] * len(pointed)
            long += len(base) > 12
        self.assertEqual(len(base_line), len(d["words"]))
        for k, w in enumerate(d["words"]):
            if "src" in w:
                self.assertEqual(base_line[k], pointed_line[w["src"]], w["loc"])
        self.assertLess(long, 5)
        listed = sorted(k for g in d["settled"] for s in g["subs"] for k in s["items"])
        self.assertEqual(len(listed), len(set(listed)))
        self.assertFalse(set(listed) & {k for p in d["places"] for k in p["words"]})
        grouped = sorted(i for g in d["open"] for s in g["subs"] for i in s["items"])
        self.assertEqual(grouped, list(range(len(d["places"]))))

    def test_full_run(self):
        r = pipeline.run(os.path.join(ROOT, "texts", "rosh-hashanah"))
        with open(os.path.join(ROOT, "texts", "rosh-hashanah", "vienna-lieberman.txt"), encoding="utf-8") as f:
            self.assertEqual(pipeline.unpoint(r.output), f.read())
        self.assertGreater(sum(1 for o in r.outcomes if o.pointed) / len(r.outcomes), 0.85)

    def test_yerushalayim(self):
        r = pipeline.run(os.path.join(ROOT, "texts", "rosh-hashanah"))
        o = next(o for o in r.outcomes if o.word.text == "בירושלם")
        self.assertEqual((o.pointed, o.flags), (nfc("בִּירוּשָׁלִַם"), []))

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
