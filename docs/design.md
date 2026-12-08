# Design rules and decisions

Why the page looks and reads the way it does. When a change would break one of these, change the
rule here first, on purpose.

## Who it's for

Friends who arrive from Instagram, and recruiters who arrive from LinkedIn or my resume. Both
should get, in a few seconds: who I am, what I build, and that I'm a real person with a life.
So the page leads with me and my projects, and the live rows make it feel current.

## Look

- **A handheld game menu.** Boxes with thick borders, a pixel font for headings and labels
  (Press Start 2P), a readable font for everything else (Inter), pixel-art icons. The sections
  borrow game names in spirit (trainer card, favorites, a progress bar like an HP bar).
- **Fonts are self-hosted** in `assets/fonts/` (both under the SIL Open Font License), so a
  visit makes no request to Google. The pixel font has no Chinese glyphs, so Chinese text uses
  the system CJK font.
- **Two palettes:** Purpura (`nu`), the main theme and the default for everyone, whatever the
  system colour scheme; and Mandarin (`night` in the code): rice-paper boxes with bronze-gold
  borders, ink-brown text and cinnabar links on a lacquer-red page, to go with the Chinese name
  and subtitles. Mandarin replaced the purple-grey Night Menu and kept its code name, so saved
  choices and the other pages still work. A white palette existed and was removed: fewer palettes
  means fewer colours to keep accessible.
- **Section headings** are 16px pixel caps with a ▶ before them and a Chinese subtitle after,
  matching the Chinese name on the trainer card: FAVORITES 最爱, LATELY 最近, PROJECTS 项目,
  EXPERIENCE 经历. Chinese only, no Japanese.

## Layout

- **Phones (under 900px):** one column, in this order: trainer card, Favorites, latest post, Lately,
  Projects, Studying, Experience. My projects come right after who I am, on the first screen.
- **Wide screens (900px and up):** two columns, at most 1000px wide. Left: trainer card, Favorites,
  latest post, Experience. Right: Lately, Projects, Studying. Nothing is pinned while scrolling.
- The trainer card's contact icons sit centred under it.
- Every role in Experience starts closed. An open one is a wall of text on a phone and left the right
  column ending far above the left.
- The code writes sections in the wide-screen order, and CSS `order` rearranges it on
  phones. So on phones, screen readers and the keyboard follow the wide-screen order instead. That is
  accepted because the sections don't depend on each other.
- The two columns should end about level on a laptop; Projects shows 5 rows for that.
- The latest post's card is short: no label under the BLOG heading, and the summary stops at two lines.
- A Lately row says "Updated" only when its source has been quiet for 3 days or more.
- Favorites is a 2×2 grid of 4 tiles. A fifth project goes to Projects, not to a lonely tile.

## Blog

- The index shows the projects first, as cards, then every post by date under year headings.
- A project's intro is its home. Every post page has the project tree beside the text, all open
  (a phone folds it behind a "Projects" button): nested lists in a `nav`, not an ARIA tree.
- One h1 per page, left-aligned text in a narrow column; the pixel font only on titles and section
  headings.

## Print

Printing the homepage gives a one-page resume in black on white: the header card with the addresses
written out, Experience (every role, each with its first group of bullets) and Projects. Everything
else stays on the screen. After adding a role or bullets, print to PDF and check it is still one page.

## Studying now

A card for the current topic. Opening it shows a small tree drawn as inline SVG (the path, then
Topics and Labs, then one pixel square per topic, filled by its percent, the current one ringed
and marked NOW), and under it the full list of topics, subtopics and concepts. A square jumps to
its place in the list and opens it (a few lines in `site.js`); without JavaScript the list is
still there to open by hand. The tree is built from `data/study-progress.json` at build time, in
`render._study_map`, and takes its colours from the palette, so both themes work.

## Languages

English and Portuguese (Brazil), both in the page, switched without a reload (see
[architecture.md](architecture.md#both-languages-in-one-page)). Portuguese reads as written by a
Brazilian, not translated word for word. The motto stays in Spanish in both. The Chinese name and
subtitles are decoration with real meaning, not a third language.

## What the page shows, and what it never shows

- **Side projects in the tiles; the resume's words in Experience.** Each role shows title, company
  and dates, and opens (a native `details`, closed by default) to the bullets of the public resume,
  word for word from curriculum-vitae's `resume/resume.md`. Nothing is added or reworded on the
  page, no client names, and the bullets stay in English on the Portuguese page (`lang="en-US"`).
- **Never claim what the repo doesn't back up.** A tile or row says what the project really does
  today, not what it's meant to do one day.
- **Coursework sorts last** in Projects, so it never pushes my own projects under "+ n more".
- **No tracking, no cookies, no analytics.** `localStorage` keeps only the palette and language.
- **No picture from a third-party server.** Covers are downloaded at build time; the Spotify
  cover arrives inline from my own server. A visit loads files from this site, plus one call to
  my Spotify server.
- **No maps, no places, no health data.** The Strava row has no route, start or end point, heart
  rate or calories. Private activities are skipped. Car trips logged as rides are skipped.
- **Anime:** never Plan to Watch or On Hold, never my list notes.
- **Strava's wording:** the link always reads "View on Strava", in both languages. That's
  Strava's brand rule for apps using its data. It's bold, in Strava orange where the contrast
  allows, else in a darker orange with an underline.

## Card and row wording

For a Favorites blurb or a Projects line:

1. **Say what it is**, with a real term (an optimization solver, a cyberdeck, an open map), then
   **what it lets you do**, in short verbs.
2. **Plain words** a friend gets without being an engineer; no stack names.
3. **Cosmetic details stay out of front** (the Pokémon theme of the watch faces is not the
   point).
4. **Only true things:** the cyberdeck shows the music but doesn't control playback; Open
   Radars has the cameras I checked in person; a prototype is called one.
5. **Short:** a Projects line is cut at 60 characters, a blurb should fit two lines on a phone.
6. Write both languages; the Portuguese should sound natural, not translated.

## Accessibility

- Every palette passes WCAG AA: 4.5:1 for text (accent links included), 3:1 for button borders.
  `tests/test_assets.py` checks the actual CSS values.
- Pixel-font labels are at least 10px.
- Tap targets: palette dots are 26px circles in 44px targets; small text links are at least
  24px tall.
- Decorative glyphs (▶, stars, ♥, emoji) are `aria-hidden`, and the stars and heart have a
  screen-reader text ("3.5 stars, liked").
- Section headings are real `<h2>`s; the footer is outside `<main>`, as the page's
  `contentinfo` landmark.
- Movement (the music bars, the blinking cursor) stops under `prefers-reduced-motion`.

## Robustness

- **The page never goes blank.** Each source keeps its last good value; a broken data file skips
  its row instead of failing the build.
- **Loud only when it matters.** One bad run is a warning; a source quiet for a week fails the
  run and sends an email.
- **No dependencies at run time.** The standard library only, so nothing upstream can break the
  build.
- **Same input, same bytes.** Two builds from the same data give an identical page, which keeps
  the `state` branch quiet.
