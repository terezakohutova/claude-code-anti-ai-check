---
name: anti-ai-design
description: Visual rules so a website, social post, ad, slide deck or printed page does not look AI-made - the common tells, what to use in place of each, and a 13-point check. Use when designing or reviewing anything visual, or when someone says "this looks like AI". For text use the anti-ai agent and anti_ai_check.py.
---

# Visuals a designer would sign

## 0. What comes first

1. The brief, the brand manual and the brand's live website beat the lists in sections 1 to 4, but not rule 5 and not points 9, 11 and 13 of the check. A deliberate style is not a mistake: a 90s-style site may have pixel fonts and loud colours.
2. The list describes defaults nobody chose. An element may stay when you can say in one sentence why it is there.
3. One tell proves nothing. Look for clusters.
4. The fix for one cliche must not be another cliche. Swapping a purple gradient for cream and terracotta is the same problem one year later.
5. Never invent photos, numbers, reviews, logos or brand elements. Mark what is missing with a labelled frame and put it under "To verify".

## 1. Before you start

- Collect real material: photos, objects, documents, packaging, the live site, earlier print.
- Pick one main direction and keep its signature. Take one or two details from other references at most; the average of all of them is a safe, empty middle.
- Name 4 to 6 colours with a role each, and 3 or 4 type levels. Choose light or dark by where and when people will look at it.

## 2. Tells and replacements

**Colour and surface**

| Tell | Use this |
|---|---|
| purple-blue or indigo gradient, gradient text in the headline | solid brand colours; emphasis by size or weight |
| cream background, terracotta accent and a calm serif | a palette taken from the product and its materials; cream only when the brand owns it |
| soft shadow, glow or glass on everything | a shadow only where it explains a layer; a border or a shadow, not both |
| gold 3D lettering, sparkles, plastic shine, neon | flat, matt output |
| decorative stripes, grids and grain in the background | a surface from the brand's own world, or plain space |

**Layout**

| Tell | Use this |
|---|---|
| a card around everything, a card inside a card | sections, columns, rules, images; cards for clickable or truly grouped content |
| three equal cards in a row, all centred, all the same height | uneven columns (7+5, 8+4), different proportions, one deliberate break of the grid |
| a bento grid out of habit | only when the content differs in weight; otherwise rows, a table or open text |
| hero made of badge, headline, two buttons, three cards | open with the most specific thing you have (the product in use, the place, a document) and one main button |
| big number, small label, a row of statistics | a number only with a source, and where it helps a decision |
| the same corner radius and spacing everywhere | vary them by element and weight; more room above a heading than below it |
| one recipe resized for every format | a separate composition for each format |

**Type and marks**

| Tell | Use this |
|---|---|
| the default sans serif in a single weight | a typeface that fits the project; when the brand fixes it, work with size, weight and rhythm |
| everything about the same size, no focal point | one dominant element and a big jump in size |
| spaced capitals above every heading, monospace "for a tech feel" | leave them out; monospace for code and measurements |
| 01 / 02 / 03, an arrow on every link | numbers only for a real sequence |
| a coloured bar on the left edge of a box | remove it unless it means a state or a priority |
| emoji as icons, mixed icon sets | one set with one stroke width, or no icons |
| Title Case, paragraphs in capitals | sentence case |

**Image, content, motion**

| Tell | Use this |
|---|---|
| a stock or AI photo that would fit any company, blobs, generic 3D | a real photo from the place, the product or an archive |
| warped letters inside an image | generate the image without text and set the text in a layout tool |
| a scene drawn in SVG or CSS, a photo roughly cut into a circle | a photo, a real illustration or a clean cut-out, otherwise nothing |
| an element used outside its role (a product badge as a section label) | every element only in its own role |
| "take it to the next level", round invented numbers | a concrete verb and a sourced fact |
| fade-in and parallax on every section | one considered moment, otherwise motion only as a response; respect reduced motion |

## 3. The 13-point check

Answer PASS, FAIL, UNKNOWN or N/A to each, on the rendered result. From source code alone you can prove a FAIL, hardly ever a PASS. What you have not seen is UNKNOWN.

1. Is the brand recognisable with the logo covered? Would the design fail if another company used it unchanged?
2. Is there one dominant element and a clear reading order at first glance?
3. Is there a real photo, object or document, or an image in the brand's proven style?
4. Does every colour keep its role, and is the accent really a small area?
5. Do corners, shadows and spacing differ by hierarchy?
6. Is there some asymmetry, and no row of three identical cards?
7. Can you name what each decoration means?
8. Was the text in images set in a layout tool?
9. Does every statistic, superlative, comparison, award and testimonial have a source?
10. Does each format have its own composition?
11. Is contrast at least 4.5:1 for body text and 3:1 for large text, with nothing overflowing, on mobile too?
12. Would a designer put their name on it? What would they change first?
13. Is AI-made content labelled where the rules require it?

## 4. By medium

- **Web:** cards only for clickable items, one icon set, lines of 65 to 75 characters, finished states (hover, focus, error, empty).
- **Social:** one focal point, 2 or 3 colours, a real shot before a perfect scene, free margins for the interface in 9:16, one system but different compositions across a carousel.
- **Print:** show archive photos as objects (edge, paper, caption, source) and do not "enhance" them with AI. Check colours and resolution for print.
- **Ads:** the image carries the product or the situation, the text goes into the ad fields. Variants differ by angle, not by shade.
- **Slides and brand manuals:** show the rules on real things, not on drawn samples. Notes in one list, not in coloured boxes.

## 5. Reporting

`place | tell | why it hurts | concrete replacement | BLOCKER or NIT`, 10 findings at most for the visuals, worst first. Then the 13 points and "To verify". When the piece is good, say so and do not invent findings.

Sources and licences: see NOTICE in the repository. Parts of these rules are adapted from [impeccable](https://github.com/pbakaus/impeccable) by Paul Bakaus, Apache License 2.0; changed, shortened and reworded here.
