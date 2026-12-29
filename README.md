# Claude Code anti-AI check

[![tests](https://github.com/terezakohutova/claude-code-anti-ai-check/actions/workflows/tests.yml/badge.svg)](https://github.com/terezakohutova/claude-code-anti-ai-check/actions/workflows/tests.yml)

"This sounds like AI" is usually a feeling. This repository turns it into a check you can run on a finished text or visual before it goes out, with one of three answers: **PUBLISH**, **REVISE** or **HOLD**.

| Part | What it does |
|---|---|
| [anti_ai_check.py](anti_ai_check.py) | Counts what can be counted: sentence dashes, stock phrases, chatbot leftovers, forgotten placeholders, character limits. One Python file plus phrase lists, no dependencies, no network. |
| [anti-ai-design](.claude/skills/anti-ai-design/SKILL.md) (skill) | Visual tells with a replacement for each, and a 13-point check for web, social, ads, slides and print. |
| [anti-ai](.claude/agents/anti-ai.md) (agent) | Runs the script, reads the text, goes through the 13 points on the rendered result and returns the verdict with concrete fixes. |

Two rules keep it from becoming a taste police. A deliberate style is not a mistake, so the brand's own rules come before the lists. And the fix for one cliche must not be another cliche.

It does not detect who wrote a text. People use these phrases too, and a text can pass every check and still be generated. The aim is a better text, not fooling a detector.

## Try it

Python 3.10 or newer.

```
python anti_ai_check.py --lang en examples/phrases.txt
```

```
FAIL  examples/phrases.txt  lang=en channel=generic
  line 1   [FAIL] contrast reframe: "isn't just a vehicle. It's" in: ...t-paced world, a bike isn't just a vehicle. It's a lifestyle. Here's t...
  line 1   [FAIL] run-up: "In today's fast-paced world" in: In today's fast-paced world, a bike isn't just a...
  line 3   [FAIL] run-up: "Here's the thing" in: ...le. It's a lifestyle. Here's the thing: our workshop boasts...
  line 3   [FAIL] question with its own answer: "The result?" in: ...tment to every rider. The result? Pure freedom. Whether...
  line 7   [FAIL] chatbot leftover: "I hope this helps" in: ...r service is crucial. I hope this helps!
  text     [WARN] word cluster: 5 stock words together: crucial, robust, seamless, elevate, innovative
  line 3   [WARN] inflated verb: "boasts" in: ...e thing: our workshop boasts a robust, seamless an...
  line 5   [WARN] sales filler: "elevate your" in: ...seasoned pro, we will elevate your ride to the next leve...
  line 5   [WARN] sales filler: "to the next level" in: ...ill elevate your ride to the next level. Experts agree that r...
  line 5   [WARN] sales filler: "Whether you're a beginner or a" in: ...result? Pure freedom. Whether you're a beginner or a seasoned pro, we will...
  line 5   [WARN] vague authority: "Experts agree" in: ...de to the next level. Experts agree that regular service...
```

All the examples are made up. The others: [clean.txt](examples/clean.txt) passes, [placeholder.txt](examples/placeholder.txt) has three forgotten fields, [ads.txt](examples/ads.txt) has a headline over the Google Ads limit (`--channel google-rsa`), [ukazka-cs.txt](examples/ukazka-cs.txt) is Czech (`--lang cs`).

## Install in a project

1. Copy `anti_ai_check.py` and the `phrases` folder to the root of your project (or elsewhere, then change the path in the agent).
2. Copy `.claude/agents/anti-ai.md` and the `.claude/skills/anti-ai-design` folder into your `.claude`.
3. Restart Claude Code and ask: "Use the anti-ai agent on landing.html, English, for our website."

The script also works alone, for example in CI or before an upload. It reads standard input as `-`, but in Windows PowerShell pass the file name instead: a pipe there can damage dashes and apostrophes. The script recognises the usual damage and answers UNKNOWN, but not every case.

## The script

| Option | Meaning |
|---|---|
| `--lang en` or `--lang cs` | required; picks the phrase list |
| `--channel google-rsa`, `ebay`, `instagram` | checks the platform's documented character limits. Label ad lines `H1:`, `D1:`, `P1:` or use `--field headline`. On eBay the first unlabelled line is the title; the description is not measured. |
| `--limit 300` | your own limit for the whole text (in HTML the visible text without the page title) |
| `--dashes fail`, `warn`, `off` | sentence dashes fail by default; that is a house style, good writers use them too. Common ranges and pairs with a spaced en dash (days, dates, amounts, two names), list bullets and attributions only warn. |
| `--allow "phrase"` | accepts what the script found inside this phrase or quotation, in every place where the same words stand; it stays in the output as ALLOWED. Lengths, chatbot traces in links and the word cluster cannot be allowed. |
| `--strict` | warnings fail too |
| `--html` | read as HTML; automatic for `.html`, `.htm`, `.xhtml` and anything that starts like an HTML page |

| Exit code | Meaning |
|---|---|
| 0 | PASS |
| 1 | FAIL, at least one hard finding (with `--strict` also a warning) |
| 2 | wrong options, or the phrase lists are missing |
| 3 | UNKNOWN: an empty or visibly damaged text, a file that is not UTF-8, an unlabelled Google ad line, a text that is mostly code or looks like another language. Not a pass. |

Clear cases fail. Weaker ones only warn, and common words such as "robust" or "crucial" are reported only when three or more meet in one text, because one of them proves nothing.

## Languages

English is the main list. Czech stays in as a second one (`--lang cs`), because there is little of this kind for Czech; its phrase findings have Czech names. For another language add `phrases/<code>.json`, its function words to `phrases/languages.json` (German, Polish, Slovak, Dutch, French, Spanish and Italian are there) and the code to `LANGS`. Spelling, grammar and Czech or German quotation marks are a different job, see [copy-langcheck](https://github.com/terezakohutova/copy-langcheck).

## A real run of the agent

[examples/output/agent-landing-page.md](examples/output/agent-landing-page.md) is the unedited answer of a fresh agent that got only the agent file, the skill, the script and [landing-page.html](examples/landing-page.html), a page made up to be full of tells. A few sentences of the verdict rules were made more precise after that run.

## Limits

- The phrase lists are short and literal. Reworded cliches pass the script; catching those is the agent's job, and the agent can miss them too.
- The language check compares function words, so a short text in the wrong language, or in a close one such as Slovak checked as Czech, can still pass.
- Dashes and placeholders inside code are not checked; a note says so, and a text that is mostly code is UNKNOWN.
- It is a check for honest use, not a lock. Someone who wants a cliche to pass will get it through.
- Text inside images is not read, and neither is text that JavaScript or CSS adds to a page. The script notes how many images and videos it saw.
- Quoted cliches fail like any others. Use `--allow` with the whole quotation.
- Real names that look like a gap, such as a company called TBD, fail as placeholders. Use `--allow` for them too.
- The agent's verdict is a judgement by a language model. Two runs can order the findings differently.

## Tests

```
python -m unittest discover -s tests
```

CI runs them on Linux and Windows with Python 3.10 and 3.13. The scenarios for the agent itself are in [docs/agent-tests.md](docs/agent-tests.md).

## License and sources

MIT, see [LICENSE](LICENSE). Parts of the visual rules are adapted from [impeccable](https://github.com/pbakaus/impeccable) by Paul Bakaus under the Apache License 2.0. The phrase lists build on several MIT projects, among them [blader/humanizer](https://github.com/blader/humanizer), [stop-slop](https://github.com/hardikpandya/stop-slop) and [anti-ai-slop-cz](https://github.com/nowork-ai/anti-ai-slop-cz). Everything is listed in [NOTICE](NOTICE).

---

## Česky

„Zní to jako AI“ bývá dojem. Tady je z něj kontrola, kterou pustíte na hotový text nebo vizuál, než jde ven. Výsledek je PUBLISH (pustit), REVISE (upravit) nebo HOLD (zadržet, něco nešlo posoudit).

- **Skript** `anti_ai_check.py` počítá, co jde spočítat: pomlčky, otřepané fráze, zbytky po chatbotovi, zapomenuté placeholdery a limity znaků. Česká sada frází se zapíná přes `--lang cs`.
- **Skill** `anti-ai-design` má vizuální znaky s náhradou a kontrolu o 13 bodech.
- **Agent** `anti-ai` obojí pustí na hotovou věc a vrátí verdikt s konkrétními opravami.

Záměrný styl není chyba a oprava jednoho klišé nesmí být jiné klišé. Kontrola nepozná, kdo text napsal, a ani o to nejde.

V češtině je pomlčka s mezerami správně. Když ji používáte, pusťte skript s `--dashes warn`.

---

<sub>Part of <a href="https://github.com/terezakohutova">Tereza Kohutová's collection</a> of tested tools for marketing work with Claude Code.</sub>
