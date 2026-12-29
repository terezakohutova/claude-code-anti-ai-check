import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import anti_ai_check as c  # noqa: E402

EM, EN, MINUS, ZWSP, SHY, NBSP = "\u2014", "\u2013", "\u2212", "\u200b", "\u00ad", "\u00a0"


def run(text, lang="en", **kw):
    found = c.check(text, lang, **kw)
    return c.verdict(found)[0], found


def cli(*args, data=None):
    r = subprocess.run([sys.executable, "-I", "-W", "error", str(ROOT / "anti_ai_check.py"), *args], input=data, capture_output=True)
    return r.returncode, r.stdout.decode("utf-8"), r.stderr.decode("utf-8", "replace")


class Base(unittest.TestCase):
    def fails(self, text, check=None, lang="en", **kw):
        word, found = run(text, lang, **kw)
        self.assertEqual(word, "FAIL", f"{text!r} {found}")
        if check:
            self.assertIn(check, {f.check for f in found if f.level == "FAIL"})
        return found

    def passes(self, text, lang="en", **kw):
        word, found = run(text, lang, **kw)
        self.assertEqual(word, "PASS", f"{text!r} {found}")
        return found


class Dashes(Base):
    def test_sentence_dashes_fail(self):
        for t in (f"Fast{EM}and cheap", f"Fast {EM} and cheap", f"Fast {EN} and cheap", f"Fast{EN} and cheap",
                  f"Fast {MINUS} and cheap", "Fast -- and cheap", "Fast--and cheap", "Fast --- and cheap",
                  "Fast \u2e3a and cheap", f"Fast\n{EN} and cheap"):
            with self.subTest(t):
                self.fails(t, "dash")

    def test_ranges_flags_urls_and_rules_pass(self):
        for t in (f"Open 9{EN}17 daily", "Run it with --lang en", "See https://a.example/x--y for more",
                  "First part\n\n---\n\nSecond part", "| a | b |\n| --- | --- |\n| c | d |", "- one\n- two",
                  "a well-known shop", f"It was {MINUS}5 outside"):
            with self.subTest(t):
                self.passes(t)

    def test_html_entities(self):
        for e in ("&mdash;", "&#8212;", "&#x2014;", EM):
            with self.subTest(e):
                self.fails(f"<p>Fast{e}cheap</p>", "dash", is_html=True)

    def test_modes(self):
        self.passes(f"Fast {EM} and cheap", dashes="warn")
        self.assertIn("NOTE", {f.level for f in self.passes(f"Fast {EM} and cheap", dashes="off")})

    def test_spaced_hyphen_warns(self):
        self.assertIn("dash", {f.check for f in self.passes("Fast - and cheap") if f.level == "WARN"})


class Phrases(Base):
    def test_english(self):
        for t in ("It's not just a bike. It's a lifestyle.", "This isn't about bikes, it's about freedom.",
                  "Let's dive in.", "In today's fast-paced digital world we ride.", "The result? Pure joy.",
                  "We ride. Honestly? We love it.", "I hope this helps!", "As an AI language model, I cannot.",
                  "Here's a polished version of the text", "It's not just a 2.5 kg bike. It's a lifestyle.",
                  "See https://a.example/?utm_source=chatgpt.com"):
            with self.subTest(t):
                self.fails(t)

    def test_czech(self):
        for t in ("V dnešní uspěchané době jezdí každý.", "Nejde jen o kolo, ale o svobodu.", "Výsledek? Radost.",
                  "Není to jen kolo, je to svoboda.", "Pojďme se ponořit do detailů.", "Bez výmluv. Bez odkladu."):
            with self.subTest(t):
                self.fails(t, lang="cs")

    def test_hiding_a_phrase_does_not_work(self):
        for t in (f"I hope{NBSP}this helps!", f"I ho{ZWSP}pe this helps!", f"I ho{SHY}pe this helps!",
                  "I hope\nthis helps!", "I **hope** this _helps_!", "I HOPE THIS HELPS", "> I hope\n> this helps",
                  "Here\u2019s the thing", "I hope   this\thelps", "I [hope](https://a.example) this helps",
                  "\uff29 hope this helps"):
            with self.subTest(t):
                self.fails(t)
        for t in ("<p>I <b>hope</b> this helps</p>", "<p>I hope&nbsp;this&#32;helps</p>",
                  "<p>I hope<!-- x --> this helps</p>", '<img alt="I hope this helps">',
                  '<meta name="description" content="I hope this helps">'):
            with self.subTest(t):
                self.fails(t, is_html=True)

    def test_look_alike_letters(self):
        self.fails("I h\u043epe this helps", "mixed alphabets")
        self.passes("A gap of 5 \u00b5m and the letter \u03a9")

    def test_no_match_across_paragraphs(self):
        self.passes("I hope\n\nthis helps")

    def test_plain_text_passes(self):
        for t in ("The result was better than last year.", "She honestly liked it.", "It is not open on Sunday.",
                  "The key fits this lock.", "Is it open? Yes, until six."):
            with self.subTest(t):
                self.assertFalse([f for f in self.passes(t) if f.level == "WARN"])

    def test_cluster(self):
        warn = {f.check for f in self.passes("A crucial, robust and vibrant shop.") if f.level == "WARN"}
        self.assertIn("word cluster", warn)
        self.assertFalse(self.passes("A crucial and robust shop."))

    def test_allow_is_visible_and_exact(self):
        t = "He ended with: I hope this helps"
        found = self.passes(t, allow=("I hope this helps",))
        self.assertIn("ALLOWED", {f.level for f in found})
        self.fails(t, allow=("hope",))

    def test_every_pattern_compiles_and_names_are_text(self):
        for lang in c.LANGS:
            data = json.loads((c.PHRASE_DIR / f"{lang}.json").read_text(encoding="utf-8"))
            self.assertEqual({len(x) for x in data["fail"] + data["warn"]}, {2})
            c.load_phrases(lang)


class Placeholders(Base):
    def test_found(self):
        for t in ("Hi [First name],", "Price {{price}}", "Hi {name}", "Hi %FIRST_NAME%", "TODO: link", "Lorem ipsum",
                  "Hi <your name>", "[insert link](https://a.example)", "Welcome to Your Company Name", "INSERT LOGO HERE", "Hi \uff3bname\uff3d"):
            with self.subTest(t):
                self.fails(t, "placeholder")
        self.fails("<p>Hi <your name></p>", "placeholder", is_html=True)
        self.fails("Cena: doplnit", "placeholder", lang="cs")

    def test_markdown_and_editorial_brackets_pass(self):
        for t in ("See [the map](https://a.example).", "See [the map][1].\n\n[1]: https://a.example", "A note[^1].",
                  "- [ ] wheels\n- [x] chain", "He said [sic] and [...] left.", "Source [12]."):
            with self.subTest(t):
                self.passes(t)


class Limits(Base):
    def test_rsa(self):
        self.passes("H1: " + "a" * 30 + "\nD1: " + "b" * 90 + "\nP1: " + "c" * 15, channel="google-rsa")
        for t in ("H1: " + "a" * 31, "D2: " + "a" * 91, "P1: " + "a" * 16, "Headline 1: " + "a" * 31):
            with self.subTest(t):
                self.fails(t, "length", channel="google-rsa")

    def test_unlabelled_rsa_is_unknown(self):
        self.assertEqual(run("Just a line", channel="google-rsa")[0], "UNKNOWN")
        self.fails("a" * 31, "length", channel="google-rsa", field="headline")

    def test_ebay_first_line_is_title(self):
        self.fails("a" * 81 + "\nDescription", "length", channel="ebay")
        self.passes("a" * 80 + "\n" + "This is the bike and it has a new chain. " * 8, channel="ebay")

    def test_instagram_and_own_limit(self):
        self.fails("a" * 2201, "length", channel="instagram")
        self.fails("abcd", "length", limit=3)
        self.passes("abc\n", limit=3)

    def test_length_is_the_text_as_written(self):
        self.fails("H1: " + "a" * 30 + ZWSP, "length", channel="google-rsa")
        self.passes("H1: " + "a" * 29 + "\u2122", channel="google-rsa")
        page = "<title>Bikes in Brno</title><ul>\n   <li>Bikes</li>\n   <li>AT&T</li>\n</ul>"
        self.passes(page, limit=10, is_html=True)
        self.fails(page, "length", limit=9, is_html=True)


class Unknown(Base):
    def test_nothing_to_read(self):
        for t, h in (("", False), (" \n", False), ("...", False), ("<script>let a=1</script><img src=a.png>", True)):
            with self.subTest(t):
                self.assertEqual(run(t, is_html=h)[0], "UNKNOWN")

    def test_wrong_language(self):
        cs = "Dílnu jsme přestěhovali do zadní části dvora, takže se teď chodí z ulice vedle pekárny. " * 4
        self.assertEqual(run(cs)[0], "UNKNOWN")
        self.passes(cs, lang="cs")

    def test_fail_wins_but_unknown_is_listed(self):
        word, found = run("TODO", channel="google-rsa")
        self.assertEqual(word, "FAIL")
        self.assertIn("UNKNOWN", {f.level for f in found})


class CommandLine(Base):
    def test_examples(self):
        ex = str(ROOT / "examples") + "/"
        self.assertEqual(cli("--lang", "en", ex + "clean.txt")[0], 0)
        for name in ("phrases.txt", "placeholder.txt", "landing-page.html"):
            self.assertEqual(cli("--lang", "en", ex + name)[0], 1, name)
        self.assertEqual(cli("--lang", "en", "--channel", "google-rsa", ex + "ads.txt")[0], 1)
        self.assertEqual(cli("--lang", "cs", ex + "ukazka-cs.txt")[0], 1)

    def test_stdin_bom_crlf_and_line_numbers(self):
        code, out, _ = cli("--lang", "en", "-", data=b"\xef\xbb\xbfFine.\r\n\r\nTODO\r\n")
        self.assertEqual(code, 1)
        self.assertIn("line 3", out)

    def test_damaged_text_and_missing_lists(self):
        for data in ("Here\u00e2\u20ac\u2122s it".encode(), b"Here?s the thing ? it works", b"a ??? b Here???s", b"Bikes ? cheap ones ? for you",
                     "Stoj\u0102\u00ad to m\u0102\u02c7lo".encode()):
            self.assertEqual(cli("--lang", "en", "-", data=data)[0], 3, data)
        self.assertEqual(cli("--lang", "en", "-", data=b"Is it open? Yes. See https://a.example/?a=1?b")[0], 0)
        with tempfile.TemporaryDirectory() as d:
            copy = Path(d, "anti_ai_check.py")
            copy.write_bytes((ROOT / "anti_ai_check.py").read_bytes())
            r = subprocess.run([sys.executable, "-I", str(copy), "--lang", "en", "-"], input=b"a", capture_output=True)
            self.assertEqual(r.returncode, 2)
            self.assertNotIn(b"Traceback", r.stderr)

    def test_piped_html_is_read_as_html(self):
        self.assertEqual(cli("--lang", "en", "-", data=b"<p>Here&#39;s the thing</p>")[0], 1)

    def test_long_output_is_capped(self):
        code, out, _ = cli("--lang", "en", "-", data=b"TODO " * 500)
        self.assertEqual(code, 1)
        self.assertIn("and 480 more", out)

    def test_not_text_missing_and_mixed(self):
        with tempfile.TemporaryDirectory() as d:
            bad, ok = Path(d, "a.txt"), Path(d, "b.txt")
            bad.write_bytes("Pr\u016fvodce".encode("cp1250"))
            ok.write_text("All fine here.", encoding="utf-8")
            self.assertEqual(cli("--lang", "en", str(bad))[0], 3)
            self.assertEqual(cli("--lang", "en", str(Path(d, "none.txt")))[0], 3)
            self.assertEqual(cli("--lang", "en", str(ok), str(bad))[0], 3)
            ok.write_text("Hi [name]", encoding="utf-8")
            self.assertEqual(cli("--lang", "en", str(ok), str(bad))[0], 1)

    def test_usage_and_strict(self):
        self.assertEqual(cli("x.txt")[0], 2)
        self.assertEqual(cli("--lang", "en", "--field", "title", "-", data=b"a")[0], 2)
        self.assertEqual(cli("--lang", "en", "--limit", "0", "-", data=b"a")[0], 2)
        self.assertEqual(cli("--lang", "en", "-", data=b"The shop boasts a yard.")[0], 0)
        self.assertEqual(cli("--lang", "en", "--strict", "-", data=b"The shop boasts a yard.")[0], 1)


class BlindRound(Base):
    """Inputs an adversarial reader found in version 0."""

    def test_no_longer_slip_through(self):
        md = ["It's not just a tool.\n\nIt's a mindset.", "We sell bikes \u2013 30 of them.", "Price \u2013 $20 only.",
              'We ride -- "always" they say.', "We ride --- **always**", "Here&rsquo;s the thing.", "Slow &mdash; fast",
              "Let's <b>dive</b> in.", "Save [X]% on every order.", "Dear [First][Last], hello.",
              "Dear <recipient name>, hi", "Please insert text here.", "Company Name Here", "%first_name% hi",
              "Hi <%= name %>", "Hi {% name %}", "Hi __NAME__", "{{" + "a" * 81 + "}}", "Let's [dive][1] in.\n\n[1]: https://a.example",
              "Let's [dive](https://a.example/A_(b)) in.", "Let's dive\\\nin.", "\U0001f680 The result? Joy.",
              '"The result? Pure joy."', "| The result? | Joy |", "Hi Jane, great question! Yes."]
        for t in md:
            with self.subTest(t):
                self.fails(t)
        for t in ("<h1>It's not just a bike.</h1><p>It's a lifestyle.</p>", "<h1>It's not just a bike.<br>It's a life.</h1>",
                  "<p>Let's dive<br>in to it</p>", "<p>Here's the <img src=x> thing: ok</p>", "Here's the <x-em>thing</x-em>",
                  "<p>It's not just AT&T. It's a lifestyle.</p>", "<p>Dear <customer name>, hi</p>",
                  "<input value=\"Here's the thing\">"):
            with self.subTest(t):
                self.fails(t, is_html=True)
        for mode in ("warn", "off"):
            self.fails(f"It's not just a bike {EM} it's a lifestyle.", "contrast reframe", dashes=mode)

    def test_good_text_is_not_failed(self):
        en = ["She works as an AI researcher in Brno.", "Children in this age group need ten hours of sleep.",
              "The best coffee in this part of the world.", "Do not run the installer in this environment.",
              "Let's jump in the lake.", "The class isn't only about grammar, it is also fun.",
              "We print your company name on the mug.", "It is important to note the serial number.",
              "> [!NOTE]\n> Read this.", "To get a copy, run `git clone <url>` in an empty folder and read `arr[i]` or `block--modifier` in the source.",
              "Then run this:\n\n```\nnpm test -- unit\nf'{name}'\n```\n\nAnd that is all there is to it, we think.",
              "[docs]: mailto:a@b.example\n\nWrite to the [docs].", "Some text <!--more--> and more", "Write to <a@b.example>.",
              "Prague [1932], pages [1, 2].", "He said [the mayor] was late.", "A photo [illegible].", "Signature: ________",
              f"Open Monday {EN} Friday.", f"Curator, 1990 {EN} present", f"Arsenal {EN} Chelsea 2:1", f"a {MINUS} b = c",
              f"| Size | {EM} |", f"{EM} Jane Austen", "Bikes, wheels, tyres, pumps, bells, locks, lights, racks. " * 6]
        for t in en:
            with self.subTest(t):
                self.passes(t)
        self.passes("<input placeholder='Your company name'><p>Text</p>", is_html=True)
        self.passes("<template>{{name}}</template><p>Text &amp; more</p>", is_html=True)
        for t in ("Vodu je potřeba pravidelně doplnit.", "Není to daleko, je to kousek od nádraží.",
                  "Pracuje jako AI specialista v Brně.", "Závěrem bych chtěla poděkovat rodičům.",
                  "Bez lepku. Bez laktózy.", "Nejde jen o cenu.", "Cena 1 200,\u2013 Kč."):
            with self.subTest(t):
                self.passes(t, lang="cs")

    def test_other_languages_are_unknown(self):
        for lang, t in (("cs", "In today's world we ride. It is good for you."), ("en", "Wir haben die Werkstatt in den Hof verlegt."),
                        ("en", "We hebben de werkplaats naar het achterste deel van de tuin verplaatst."),
                        ("cs", "Dielňu sme presťahovali do dvora, takže sa teraz chodí z ulice vedľa pekárne."),
                        ("en", "\u041c\u044b \u043e\u0442\u043a\u0440\u044b\u0442\u044b")):
            with self.subTest(t):
                self.assertIn("language", {f.check for f in run(t, lang)[1] if f.level == "UNKNOWN"})

    def test_all_code_is_unknown(self):
        self.assertEqual(run("```\nThe shop [name] is open\n```")[0], "UNKNOWN")

    def test_allow_takes_the_whole_quotation(self):
        t = "He wrote \u201cIt\u2019s not just a bike. It\u2019s a lifestyle.\u201d"
        self.passes(t, allow=("It\u2019s not just a bike. It\u2019s a lifestyle.",))
        self.passes(t, allow=("It's not just a bike. It's",))
        self.assertIn("--allow", {f.check for f in run("Fine.", allow=("other",))[1]})

    def test_large_input_is_quick(self):
        import time
        for unit in ("_", "a", "a1", "TODO ", "[ab] ", "see https://a.example/x -- y ", "[a](b) ", " ", "`", "<", "- ", "&", "(", "{", "%a", f"a {EM} ", "<a-", "a-"):
            t = unit * (200_000 // len(unit))
            start = time.perf_counter()
            c.check(t, "en")
            self.assertLess(time.perf_counter() - start, 6, repr(unit))


class SecondBlindRound(Base):
    def test_ranges_and_pairs_only_warn(self):
        for t, lang in (("We are open 9 am \u2013 5 pm.", "en"), ("Bikes cost $10 \u2013 $20 with us.", "en"),
                        ("Weight: 5 kg \u2013 10 kg.", "en"), ("5 % \u2013 10 % off", "en"),
                        ("**Monday** \u2013 **Friday** we are open.", "en"), ("Otev\u0159eno pond\u011bl\u00ed \u2013 p\u00e1tek", "cs"),
                        ("May 3 \u2013 June 5, 2026.", "en"), ("Open 10 a.m. \u2013 2 p.m.", "en"), ("10 minutes \u2013 2 hours.", "en"),
                        ("Od 1. kv\u011btna \u2013 3. \u010dervna.", "cs"), ("v pond\u011bl\u00ed \u2013 v p\u00e1tek", "cs"),
                        ("> It survived.\n> \u2014 Peter, Bristol", "en"), ("It survived.\n\u2013 Peter, Bristol", "en"),
                        ("\u201cIt survived.\u201d \u2014 Peter, Bristol", "en"), ("\u2013 first item\n\u2013 second item", "en"),
                        ("duben \u2013 kv\u011bten", "cs"), ("9 h \u2013 17 h", "cs")):
            with self.subTest(t):
                self.assertIn("dash", {f.check for f in self.passes(t, lang=lang) if f.level == "WARN"})
        for t in ("We bought it in 2019 \u2013 I still love it.", "The best at Lake Como \u2013 The end.",
                  "We ride --\nalways and fast.", "A small shop\n\u2014 always open.",
                  "We sell bikes \u2013 30 of them.", "Open in May \u2013 we hope."):
            with self.subTest(t):
                self.fails(t, "dash")

    def test_short_texts_keep_their_language(self):
        for t, kw in (("Rental: $5 per day, $30 per week.", {}), ("Non-stick pan, non-toxic coating", {"channel": "ebay"}),
                      ("Apple iPad Pro 11 case, fits MacBook Pro 14", {"channel": "ebay"}),
                      ("H1: Las Vegas Hotels\nH2: Los Angeles Hotels", {"channel": "google-rsa"}),
                      ("Camper van hire. Book a van today.", {}), ("Old soldiers never die. Never say die.", {}),
                      ("Den d\u011bt\u00ed 2026. Vstup zdarma cel\u00fd den.", {"lang": "cs"}),
                      ("D\u00e1rek pro t\u00e1tu: The Beatles, Let It Be, LP", {"lang": "cs"})):
            with self.subTest(t):
                self.passes(t, **kw)

    def test_no_longer_slip_through(self):
        for t in ("In today's fast\u2011paced world, we ride.", "We meet at <address> on <time>.", "Go to <link>.",
                  "Rides [(source)](https://a.example/x?utm_source=chatgpt.com) here.", "Book at https://[your-website].com now",
                  "See www.acme.example\u2014it is great.", "Here`s a bike \u2014 it`s great.", "Hi *|FNAME|*, hello.",
                  "Hi \u00abFirst Name\u00bb, hello.", "Dear Name, hello.", "if a<b and we \u2014 here's the thing \u2014 c>d"):
            with self.subTest(t):
                self.fails(t)
        for t in ("<title>Bikes</title><script src='a.js'/><p>Here's the thing</p>",
                  "<svg><style/></svg><p>Here's the thing</p>", "<a href='https://a.example/?utm_source=chatgpt.com'>x</a>"):
            with self.subTest(t):
                self.fails(t, is_html=True)

    def test_good_text_is_not_failed(self):
        for t in ("How to Register Your Business Name in Ohio", "Insert the battery here and close the lid.",
                  "Shop the new bags [link in bio] and tell us.", "She moved [to the city] in 1990. He won [last year].",
                  "__Price__ is on the tag.", "In today's episode we visit a market in Lyon.",
                  "In today's workshop we explore the world of tea.", "It is sold as an AI assistant for dentists.",
                  "<details><summary>More</summary>Text</details>"):
            with self.subTest(t):
                self.passes(t)
        self.passes("XXX. ro\u010dn\u00edk festivalu", lang="cs")
        self.passes("<product-form><date-picker></date-picker><p>Buy a bike</p></product-form>", is_html=True)

    def test_allow_covers_only_its_own_place(self):
        t = f"He wrote: Ride {EM} always. We sell bikes {EM} cheap ones."
        found = self.fails(t, "dash", allow=(f"Ride {EM} always",))
        self.assertEqual([f.level for f in found if f.check == "dash"], ["ALLOWED", "FAIL"])
        self.fails("An up to date shop. Call by [date].", "placeholder", allow=("An up to date shop.",))
        self.passes("Save [X] now", allow=("[X]",))
        self.passes("He said \u201cHere\u2019s the thing\u201d", allow=('"Here\'s the thing"',))

    def test_plain_sentences_only_warn(self):
        self.passes("In this guide you'll learn how to clean a pan.")
        for t in ("V dne\u0161n\u00ed dob\u011b stoj\u00ed litr ml\u00e9ka 25 K\u010d.", "Dejte v\u011bd\u011bt, pokud chcete fakturu."):
            self.passes(t, lang="cs")

    def test_dash_as_an_empty_cell(self):
        self.passes("| Way | Price |\n|---|---|\n| Pickup | \u2013 |\n| Post | $5 |")
        self.passes("<table><tr><td>A</td><td>\u2013</td><td>5</td></tr></table>", is_html=True)

    def test_scientific_name_can_be_allowed(self):
        self.passes("Contains \u03b1Tocopherol.", allow=("\u03b1Tocopherol",))

    def test_piped_markdown_is_not_html(self):
        self.assertEqual(cli("--lang", "en", "-", data=b'<p align="center">Logo</p>\n\nLet\'s **dive** in.')[0], 1)


class Repository(unittest.TestCase):
    def test_own_docs_have_no_sentence_dashes(self):
        for p in [*ROOT.glob("*.md"), *ROOT.glob(".claude/**/*.md"), *ROOT.glob("examples/**/*.md")]:
            self.assertIsNone(re.search("[\u2012-\u2015]", p.read_text(encoding="utf-8")), p.name)

    def test_agent_loads_the_skill_that_exists(self):
        agent = (ROOT / ".claude/agents/anti-ai.md").read_text(encoding="utf-8")
        skill = (ROOT / ".claude/skills/anti-ai-design/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("- anti-ai-design", agent)
        self.assertIn("name: anti-ai-design", skill)
        points = skill.split("## 3.")[1].split("## 4.")[0]
        self.assertEqual(len(re.findall(r"(?m)^\d+\. ", points)), 13)


if __name__ == "__main__":
    unittest.main()
