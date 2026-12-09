"""Blog posts: small markdown files in blog/posts/ turned into pages at blog/<slug>.html.

A post may belong to a project (data/blog_projects.toml). The project's "intro" is the post whose
file is named after it; the rest are "update" posts. <slug>.pt.md next to a post is its Portuguese
text, shown when the page is switched to Portuguese.

The converter handles only what a post needs and refuses everything else with the file and line,
so a mistake shows up in the build, not on the page. Nothing in a post is ever passed through as
HTML: all text is escaped, links and images must be http(s), mailto or site-relative.
"""

from __future__ import annotations

import json
import math
import re
import sys
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

from homepage import share
from homepage.content import Content, Project, load_projects
from homepage.markup import ARROW, Page, content_version, esc, font_preloads, safe_url, versioned

POSTS_DIR = "blog/posts"
SLUG = re.compile(r"[a-z0-9][a-z0-9-]*")
KINDS = ("intro", "update")
WORDS_PER_MINUTE = 200
REQUIRED = ("title", "date", "summary")
OPTIONAL = ("updated", "project", "kind", "tags", "cover", "cover_alt", "role", "code", "demo", "embed", "pdf")
TRANSLATED = ("title", "summary", "role", "cover_alt")  # what a .pt.md header may hold


class BlogError(ValueError):
    """A post that cannot be built; the message starts with the file and line."""


@dataclass(frozen=True)
class Translation:
    """The Portuguese text of a post; links, dates and pictures stay the English file's."""

    title: str
    summary: str
    role: str
    cover_alt: str
    body: str  # HTML


@dataclass(frozen=True)
class Post:
    slug: str
    title: str
    date: str  # ISO, YYYY-MM-DD
    updated: str  # ISO or ""
    project: str  # a project id, or ""
    kind: str  # "intro", "update", or "" without a project
    tags: tuple[str, ...]
    summary: str
    cover: str  # site-relative to blog/, or ""
    cover_alt: str
    body: str  # HTML
    words: int
    role: str = ""  # one line under the title, such as "Side project, 2026"
    code: str = ""  # the repository
    demo: str = ""  # a live version
    embed: str = ""  # an app the reader can run on the page
    pdf: str = ""  # a file to download
    pt: Translation | None = None
    share: str = ""  # its share image, relative to blog/, or ""

    @property
    def minutes(self) -> int:
        return max(1, math.ceil(self.words / WORDS_PER_MINUTE))


# ---------- the header ----------

def _front_matter(text: str, where: str, keys: tuple[str, ...] = REQUIRED + OPTIONAL
                  ) -> tuple[dict[str, str], str, int]:
    """The `key: value` header between two --- lines, the body, and the body's first line number."""
    lines = text.replace("\r\n", "\n").split("\n")
    if not lines or lines[0].strip() != "---":
        raise BlogError(f"{where}:1: a post starts with a --- header")
    try:
        end = lines.index("---", 1)
    except ValueError:
        raise BlogError(f"{where}:1: the --- header is never closed") from None
    fields: dict[str, str] = {}
    for n, line in enumerate(lines[1:end], start=2):
        if not line.strip():
            continue
        key, sep, value = line.partition(":")
        key = key.strip()
        if not sep or key not in keys:
            raise BlogError(f"{where}:{n}: unknown or malformed header line {line!r}")
        if key in fields:
            raise BlogError(f"{where}:{n}: {key} is set twice")
        fields[key] = value.strip()
    return fields, "\n".join(lines[end + 1:]), end + 2


def _iso(value: str, key: str, where: str) -> str:
    try:
        date.fromisoformat(value)
    except ValueError:
        raise BlogError(f"{where}: {key} must be YYYY-MM-DD, not {value!r}") from None
    return value


def _tags(value: str, where: str) -> tuple[str, ...]:
    inner = value.strip()
    if not (inner.startswith("[") and inner.endswith("]")):
        raise BlogError(f"{where}: tags look like [garmin, monkey-c]")
    tags = tuple(t.strip() for t in inner[1:-1].split(",") if t.strip())
    for tag in tags:
        if not SLUG.fullmatch(tag):
            raise BlogError(f"{where}: tag {tag!r} may only use a-z, 0-9 and -")
    return tags


# ---------- the body ----------

INLINE = re.compile(
    r"`(?P<code>[^`]+)`"
    r"|\*\*(?P<bold>[^*]+)\*\*"
    r"|\*(?P<em>[^*\s][^*]*)\*"
    r"|\[(?P<text>[^\]]+)\]\((?P<url>[^)\s]+)\)"
)
IMAGE = re.compile(r'!\[(?P<alt>[^\]]*)\]\((?P<src>[^)\s]+)(?: "(?P<caption>[^"]*)")?\)')
HEADING = re.compile(r"(#{1,6}) +(.*\S)")
BULLET = re.compile(r"- +(.*)")
NUMBER = re.compile(r"\d+\. +(.*)")
LANGUAGE = re.compile(r"[a-z0-9+#-]*")


def _inline(text: str, where: str) -> str:
    """Escaped text with `code`, **bold**, *italic* and [links](url); anything else stays plain."""
    out, pos = [], 0
    for m in INLINE.finditer(text):
        out.append(esc(text[pos:m.start()]))
        if m.group("code") is not None:
            out.append(f"<code>{esc(m.group('code'))}</code>")
        elif m.group("bold") is not None:
            out.append(f"<strong>{esc(m.group('bold'))}</strong>")
        elif m.group("em") is not None:
            out.append(f"<em>{esc(m.group('em'))}</em>")
        else:
            url = safe_url(m.group("url"))
            if not url:
                raise BlogError(f"{where}: link {m.group('url')!r} must be http(s), mailto or relative")
            out.append(f'<a href="{esc(url)}">{esc(m.group("text"))}</a>')
        pos = m.end()
    out.append(esc(text[pos:]))
    return "".join(out)


def _image(m: re.Match, where: str) -> str:
    src, alt = m.group("src"), m.group("alt").strip()
    if not safe_url(src) or src.startswith(("/", "\\")) or ".." in src.split("/"):
        raise BlogError(f"{where}: image {src!r} must be a relative path inside blog/")
    if not alt:
        raise BlogError(f"{where}: an image needs alt text")
    caption = m.group("caption")
    cap = f"<figcaption>{_inline(caption, where)}</figcaption>" if caption else ""
    return f'<figure><img src="{esc(src)}" alt="{esc(alt)}" loading="lazy">{cap}</figure>'


def _slug_id(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "section"


def _blocks(body: str, first_line: int, where: str) -> list[tuple[int, list[str]]]:
    """Blocks of consecutive non-blank lines, each with its first line number. A fenced code block
    is one block even when it holds blank lines."""
    blocks: list[tuple[int, list[str]]] = []
    current: list[str] = []
    start, fence = first_line, False
    for n, line in enumerate(body.split("\n"), start=first_line):
        if line.startswith("```"):
            if not fence and current:
                blocks.append((start, current))
                current = []
            if not current:
                start = n
            current.append(line)
            fence = not fence
            if not fence:
                blocks.append((start, current))
                current = []
            continue
        if fence:
            current.append(line)
        elif line.strip():
            if not current:
                start = n
            current.append(line)
        elif current:
            blocks.append((start, current))
            current = []
    if fence:
        raise BlogError(f"{where}:{start}: a code block is never closed")
    if current:
        blocks.append((start, current))
    return blocks


def _block(lines: list[str], n: int, where: str, ids: set[str]) -> str:
    here = f"{where}:{n}"
    first = lines[0]
    if first.startswith("```"):
        language = first[3:].strip()
        if not LANGUAGE.fullmatch(language):
            raise BlogError(f"{here}: unsupported code language {language!r}")
        code = esc("\n".join(lines[1:-1]))
        cls = f' class="language-{language}"' if language else ""
        return f"<pre><code{cls}>{code}</code></pre>"
    if first.startswith("<"):
        raise BlogError(f"{here}: raw HTML is not allowed in a post")
    heading = HEADING.fullmatch(first)
    if heading:
        level, text = len(heading.group(1)), heading.group(2)
        if level not in (2, 3) or len(lines) > 1:
            raise BlogError(f"{here}: use ## or ### on a line of its own (the title is the page's h1)")
        ident = base = _slug_id(text)
        k = 2
        while ident in ids:
            ident, k = f"{base}-{k}", k + 1
        ids.add(ident)
        return f'<h{level} id="{ident}">{_inline(text, here)}</h{level}>'
    if BULLET.fullmatch(first) or NUMBER.fullmatch(first):
        ordered = bool(NUMBER.fullmatch(first))
        items = []
        for i, line in enumerate(lines):
            m = (NUMBER if ordered else BULLET).fullmatch(line)
            if not m:
                raise BlogError(f"{where}:{n + i}: lists are flat, one item per line, all bullets or all numbers")
            items.append(f"<li>{_inline(m.group(1), here)}</li>")
        tag = "ol" if ordered else "ul"
        return f"<{tag}>{''.join(items)}</{tag}>"
    if first.startswith(">"):
        text = " ".join(line[1:].strip() for line in lines)
        return f"<blockquote><p>{_inline(text, here)}</p></blockquote>"
    if first.startswith(("|", "* ", "+ ", "---", "===")):
        raise BlogError(f"{here}: tables, * or + lists and rules are not supported")
    image = IMAGE.fullmatch(first.strip())
    if image and len(lines) == 1:
        return _image(image, here)
    return f"<p>{_inline(' '.join(line.strip() for line in lines), here)}</p>"


def _words(body: str) -> int:
    text = re.sub(r"```.*?```", " ", body, flags=re.S)
    return len(re.findall(r"[\w'-]+", text))


def _body(body: str, first_line: int, where: str, prefix: str = "") -> str:
    """The body as HTML; `prefix` keeps heading ids apart when a page holds two languages."""
    ids: set[str] = set()
    html = "\n".join(_block(lines, n, where, ids) for n, lines in _blocks(body, first_line, where))
    if not html:
        raise BlogError(f"{where}: the post has no text")
    return re.sub(r'<(h[23]) id="', rf'<\1 id="{prefix}', html) if prefix else html


def parse_translation(text: str, where: str, post: Post) -> Translation:
    fields, body, first_line = _front_matter(text, where, TRANSLATED)
    for key in ("title", "summary"):
        if not fields.get(key):
            raise BlogError(f"{where}: the header needs {key}")
    return Translation(fields["title"], fields["summary"], fields.get("role", post.role),
                       fields.get("cover_alt", post.cover_alt), _body(body, first_line, where, "pt-"))


def parse_post(text: str, slug: str, where: str = "") -> Post:
    """One post from its file text; raises BlogError with the file and line when it is not valid."""
    where = where or f"{POSTS_DIR}/{slug}.md"
    if not SLUG.fullmatch(slug):
        raise BlogError(f"{where}: the file name may only use a-z, 0-9 and -")
    fields, body, first_line = _front_matter(text, where)
    for key in REQUIRED:
        if not fields.get(key):
            raise BlogError(f"{where}: the header needs {key}")
    published = _iso(fields["date"], "date", where)
    updated = _iso(fields["updated"], "updated", where) if fields.get("updated") else ""
    project = fields.get("project", "")
    kind = fields.get("kind", "update" if project else "")
    if project and not SLUG.fullmatch(project):
        raise BlogError(f"{where}: project may only use a-z, 0-9 and -")
    if kind and (kind not in KINDS or not project):
        raise BlogError(f"{where}: kind is intro or update, and needs a project")
    if kind == "intro" and slug != project:
        raise BlogError(f"{where}: the intro of {project} is the file {project}.md")
    for key in ("code", "demo", "embed"):
        if fields.get(key) and not (safe_url(fields[key]) and fields[key].startswith("https://")):
            raise BlogError(f"{where}: {key} must be an https:// address")
    if fields.get("pdf") and not safe_url(fields["pdf"]):
        raise BlogError(f"{where}: pdf must be http(s) or relative")
    cover, cover_alt = fields.get("cover", ""), fields.get("cover_alt", "")
    if cover:
        if not cover_alt:
            raise BlogError(f"{where}: a cover needs cover_alt")
        if not safe_url(cover) or cover.startswith(("/", "\\")) or ".." in cover.split("/"):
            raise BlogError(f"{where}: cover must be a relative path inside blog/")
    return Post(slug, fields["title"], published, updated, project, kind,
                _tags(fields["tags"], where) if "tags" in fields else (),
                fields["summary"], cover, cover_alt, _body(body, first_line, where), _words(body),
                **{key: fields.get(key, "") for key in ("role", "code", "demo", "embed", "pdf")})


def _share_image(root: Path, post: Post) -> str:
    """The post's committed share image with its content hash; "" when there is none, or when it
    shows an older title or date (reported, so tools/share_images.py gets run again)."""
    path = root / share.SHARE_DIR / f"{post.slug}.png"
    if not path.is_file():
        return ""
    data = path.read_bytes()
    if share.stamped(data) != share.fingerprint(post):
        print(f"::warning::{share.SHARE_DIR}/{path.name}: out of date, run python -m tools.share_images",
              file=sys.stderr)
        return ""
    return f"share/{path.name}?v={content_version(data)}"


def load_posts(root: Path) -> list[Post]:
    """Every post under blog/posts/, newest first. A post that fails to build is reported and left out,
    like a source that fails: one bad file must not stop the whole site."""
    posts = []
    folder = Path(root) / POSTS_DIR
    projects = {project.id for project in load_projects(Path(root))}
    for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        if path.name.endswith(".pt.md"):
            continue
        try:
            post = parse_post(path.read_text(encoding="utf-8"), path.stem, f"{POSTS_DIR}/{path.name}")
            if post.project and post.project not in projects:
                raise BlogError(f"{POSTS_DIR}/{path.name}: unknown project {post.project!r}")
        except BlogError as exc:
            print(f"::warning::{exc}", file=sys.stderr)
            continue
        translated = path.with_name(f"{path.stem}.pt.md")
        if translated.is_file():
            try:  # a broken translation leaves the post in English, it does not remove it
                pt = parse_translation(translated.read_text(encoding="utf-8"), f"{POSTS_DIR}/{translated.name}", post)
                post = replace(post, pt=pt)
            except BlogError as exc:
                print(f"::warning::{exc}", file=sys.stderr)
        posts.append(replace(post, share=_share_image(Path(root), post)))
    return sorted(posts, key=lambda post: (post.date, post.slug), reverse=True)


# ---------- the pages ----------

FEED_TITLE = "Vitor Pinheiro: blog"
FEED_SUBTITLE = "Posts and short notes about what I build."
HOME_IMAGE_ALT = "Vitor Pinheiro's trainer card, in pixel style."


def _long_date(p: Page, iso: str) -> str:
    """"Nov 26, 2026" / "26 nov 2026" for an ISO date, in both languages."""
    d = date.fromisoformat(iso)
    text = {}
    for lang, s in p.c.strings.items():
        day = s["date"].format(month=s["months"].split()[d.month - 1], day=d.day)
        text[lang] = f"{day}, {d.year}" if lang == "en" else f"{day} {d.year}"
    return p.both(text)


@dataclass(frozen=True)
class Chrome:
    """What the blog pages borrow from render.py, so they share the site's top bar, footer,
    palettes and early script. Pages sit in blog/, so asset paths start with ../"""

    site: str
    top: str
    footer: str
    theme_color: str
    early_script: str


def _shell(c: Chrome, *, title: str, description: str, url: str, og_type: str, image: str,
           meta: str, main: str, skip_to: str, p: Page, layout: str = "") -> str:
    return f"""<!doctype html>
<html lang="en" class="pal-nu">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="{c.theme_color}">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{esc(title.removesuffix(" | Vitor Pinheiro"))}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{url}">
<meta property="og:type" content="{og_type}">
<meta property="og:image" content="{image}">{meta}
<meta name="twitter:card" content="summary_large_image">
<link rel="alternate" type="application/atom+xml" title="{FEED_TITLE}" href="{c.site}blog/feed.xml">
<link rel="icon" href="../favicon.ico" sizes="32x32">
<link rel="icon" href="../favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="../apple-touch-icon.png">
<script>{c.early_script}</script>
{font_preloads("../")}<link rel="stylesheet" href="../{versioned("assets/site.css")}">
<script src="../{versioned("assets/site.js")}" defer></script>
</head>
<body>
<a class="skip" href="#{skip_to}">{p.t("skip")}</a>
<main class="in{layout}">
{c.top}
{main}
</main>
{c.footer}
</body>
</html>
"""


def _text(post: Post, field: str) -> str:
    """A field of the post in both languages, or its English shown on the Portuguese page too."""
    english = getattr(post, field)
    if post.pt:
        return Page.both({"en": english, "pt": getattr(post.pt, field)})
    return f'<span lang="en-US">{esc(english)}</span>'


def _chip(inner: str) -> str:
    return f'<span class="chip">{inner}</span>'


def _meta_line(p: Page, post: Post, chips: str = "") -> str:
    published = f'<time datetime="{post.date}">{_long_date(p, post.date)}</time>'
    updated = (f' · <time datetime="{post.updated}">{p.t("blog_updated")} {_long_date(p, post.updated)}</time>'
               if post.updated and post.updated != post.date else "")
    return f'<p class="meta">{chips}{published}{updated} · {p.t("blog_min", n=post.minutes)}</p>'


def _json_ld(post: Post, site: str, image: str) -> str:
    """BlogPosting data for search engines. The dates are the ones shown on the page, and "<" is
    escaped so a title can never close the script tag."""
    data = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": post.title,
        "description": post.summary,
        "datePublished": post.date,
        "dateModified": post.updated or post.date,
        "inLanguage": "en",
        "image": image,
        "mainEntityOfPage": f"{site}blog/{post.slug}.html",
        "author": {"@type": "Person", "name": "Vitor Pinheiro", "url": site},
    }
    if post.tags:
        data["keywords"] = ", ".join(post.tags)
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def _in_languages(post: Post, make) -> str:
    """make(lang, text) once per language the post has; site.css shows the one the page is in."""
    if not post.pt:
        return make("en-US", post)
    return make("en", post) + make("pt", post.pt)


def _links(p: Page, post: Post) -> str:
    """What the reader can try or download, above the text."""
    buttons = "".join(f'<a class="btn" href="{esc(url)}">{p.t(key)}</a>'
                      for url, key in ((post.demo, "blog_demo"), (post.pdf, "blog_pdf")) if url)
    out = f'<p class="actions">{buttons}</p>' if buttons else ""
    if post.embed:  # site.js loads the app only when asked: it may take a while to wake up
        out += (f'<div class="embed" data-src="{esc(post.embed)}" data-title="{esc(post.title)}">'
                f'<button type="button" class="btn">{p.t("blog_run")}</button>'
                f'<small>{p.t("blog_run_help")}</small></div>')
    return out


def _tree(p: Page, current: Post, posts: list[Post]) -> str:
    """The sidebar of a post page: every post under its project, all open. The intro comes first,
    then the updates from oldest to newest. A phone folds it behind a button (site.js)."""
    known = {x.id for x in p.c.projects}
    groups = [(p.both(x.name), [q for q in posts if q.project == x.id]) for x in p.c.projects]
    groups.append((p.t("blog_other"), [q for q in posts if q.project not in known]))
    folders = ""
    for name, mine in groups:
        rows = ""
        for q in sorted(mine, key=lambda q: (q.kind != "intro", q.date, q.slug)):
            label = p.t("blog_kind_intro") if q.kind == "intro" else _text(q, "title")
            here = ' aria-current="page"' if q.slug == current.slug else ""
            rows += f'<li><a href="{q.slug}.html"{here}>{label}</a></li>'
        if rows:
            folders += f'<li><span class="folder">{name}</span><ul>{rows}</ul></li>'
    return (f'<nav class="box side" aria-label="Blog">'
            f'<button type="button" class="tree-toggle" aria-expanded="false" aria-controls="tree">'
            f'<span><span aria-hidden="true">☰ </span>{p.t("blog_projects")}</span></button>'
            f'<div class="tree" id="tree"><a class="all" href="./">{p.t("blog_all")}</a>'
            f'<ul>{folders}</ul></div></nav>')


def render_post(content: Content, post: Post, c: Chrome, posts: list[Post] | None = None) -> str:
    """The standalone page for one post."""
    p = Page(content)
    project = next((x for x in content.projects if x.id == post.project), None)
    crumb = f'<a href="../">{ARROW}{p.t("back_home")}</a> · <a href="./">{p.t("blog_all")}</a>'
    chips = ""
    if project:
        name = p.both(project.name)
        intro = post.kind != "intro" and any(x.slug == project.id for x in posts or [])
        crumb += f' · <a href="{project.id}.html">{name}</a>' if intro else f' · {name}'
        chips = _chip(p.t("blog_kind_" + post.kind)) + " "
    tags = "".join(f"<li>{esc(t)}</li>" for t in post.tags)
    tag_list = f'<ul class="tags" aria-label="Tags">{tags}</ul>' if tags else ""
    role = f'<p class="meta">{_text(post, "role")}</p>' if post.role else ""

    def figure(lang: str, text) -> str:
        image = f'<figure class="cover"><img src="{esc(post.cover)}" alt="{esc(text.cover_alt)}"></figure>'
        return f'<div lang="{lang}">{image}</div>' if post.pt else image

    cover = _in_languages(post, figure) if post.cover else ""
    body = _in_languages(post, lambda lang, text: f'<div class="prose" lang="{lang}">\n{text.body}\n</div>\n')
    code = f'<p class="code-link"><a href="{esc(post.code)}">{p.t("blog_code")}</a></p>' if post.code else ""
    # The post's own card, else the home image; both are 1200 x 630.
    if post.share:
        image = f"{c.site}blog/{post.share}"
        image_alt = f"{post.title}, {share.date_label(post.date)}. Vitor Pinheiro's blog."
    else:
        image = f"{c.site}{versioned('og-image.png')}"
        image_alt = HOME_IMAGE_ALT
    modified = f'\n<meta property="article:modified_time" content="{post.updated}">' if post.updated else ""
    main = f"""<article class="box post" id="post">
<p class="crumb">{crumb}</p>
<h1 class="post-title">{_text(post, "title")}</h1>
{_meta_line(p, post, chips)}
{role}
{tag_list}
{cover}
{_links(p, post)}
{body}{code}
</article>"""
    main = f'{_tree(p, post, posts or [post])}\n<div class="col">\n{main}\n</div>'
    return _shell(c, title=f"{post.title} | Vitor Pinheiro", description=post.summary,
                  url=f"{c.site}blog/{post.slug}.html", og_type="article", image=image,
                  meta=(f'\n<meta property="og:image:width" content="{share.SIZE[0]}">'
                        f'\n<meta property="og:image:height" content="{share.SIZE[1]}">'
                        f'\n<meta property="og:image:alt" content="{esc(image_alt)}">'
                        f'\n<meta property="article:published_time" content="{post.date}">{modified}'
                        f'\n<script type="application/ld+json">{_json_ld(post, c.site, image)}</script>'),
                  main=main, skip_to="post", p=p, layout=" with-tree")


def _entry(p: Page, post: Post, projects: dict[str, Project]) -> str:
    """One row of the timeline: project and kind, title, date and reading time."""
    chips = ""
    if post.project in projects:
        chips = (f'<span class="chips">{_chip(p.both(projects[post.project].name))} '
                 f'{_chip(p.t("blog_kind_" + post.kind))}</span>')
    return (f'<li><a class="row" href="{post.slug}.html"><div class="body">{chips}'
            f'<span class="t">{_text(post, "title")}</span>{_meta_line(p, post)}</div></a></li>')


def _card(p: Page, project: Project, posts: list[Post]) -> str:
    updates = sum(1 for x in posts if x.project == project.id and x.kind == "update")
    key = "blog_card_intro" if not updates else "blog_card_one" if updates == 1 else "blog_card_many"
    # Decorative: the card's text already names the project.
    picture = (f'<img src="../{esc(project.picture)}" alt="" loading="lazy">' if project.picture
               else f'<span class="emoji" aria-hidden="true">{esc(project.emoji)}</span>')
    return (f'<li><a href="{project.id}.html"><span class="pic">{picture}</span>'
            f'<div class="body"><h3>{p.both(project.name)}</h3><span>{p.both(project.blurb)}</span>'
            f'{_chip(p.t(key, n=updates))}</div></a></li>')


def render_index(content: Content, posts: list[Post], c: Chrome) -> str:
    """blog/index.html: a card per project that has its intro, then every post by year."""
    p = Page(content)
    projects = {x.id: x for x in content.projects}
    intros = {post.project for post in posts if post.kind == "intro"}
    cards = "".join(_card(p, x, posts) for x in content.projects if x.id in intros)
    years = "".join(
        f'<h3 class="year">{year}</h3><ul class="menu blog-list">'
        + "".join(_entry(p, post, projects) for post in posts if post.date[:4] == year) + "</ul>"
        for year in sorted({post.date[:4] for post in posts}, reverse=True))
    main = f"""<section class="box post" id="blog-index">
<p class="crumb"><a href="../">{ARROW}{p.t("back_home")}</a></p>
<h1 class="post-title">{p.t("blog_title")}</h1>
<p class="small">{p.t("blog_intro")} <a href="feed.xml">{p.t("blog_feed")}</a></p>
</section>"""
    if cards:
        main += (f'\n<section class="box post"><h2 class="gh">{p.t("blog_projects")}</h2>'
                 f'<ul class="projects">{cards}</ul></section>')
    main += f'\n<section class="box post"><h2 class="gh">{p.t("blog_latest_posts")}</h2>{years}</section>'
    return _shell(c, title="Blog | Vitor Pinheiro", description=FEED_SUBTITLE, url=f"{c.site}blog/",
                  og_type="website", image=f"{c.site}{versioned('og-image.png')}", meta="",
                  main=main, skip_to="blog-index", p=p)


def _stamp(iso: str) -> str:
    return f"{iso}T00:00:00Z"


def render_feed(posts: list[Post], site: str) -> str:
    """blog/feed.xml, Atom: the permalink is each entry's id, so it never changes. Entries carry
    the summary and a link, not the body, whose relative image paths would break in a reader."""
    def newest(post: Post) -> str:
        return post.updated or post.date

    entries = "".join(
        f"<entry><title>{esc(post.title)}</title>"
        f'<link rel="alternate" type="text/html" href="{site}blog/{post.slug}.html"/>'
        f"<id>{site}blog/{post.slug}.html</id>"
        f"<published>{_stamp(post.date)}</published><updated>{_stamp(newest(post))}</updated>"
        f"<summary>{esc(post.summary)}</summary>"
        + "".join(f'<category term="{esc(t)}"/>' for t in post.tags)
        + "</entry>\n"
        for post in posts)
    updated = _stamp(max((newest(post) for post in posts), default="1970-01-01"))
    return ('<?xml version="1.0" encoding="utf-8"?>\n'
            '<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="en">\n'
            f"<title>{esc(FEED_TITLE)}</title><subtitle>{esc(FEED_SUBTITLE)}</subtitle>\n"
            f'<link rel="self" type="application/atom+xml" href="{site}blog/feed.xml"/>\n'
            f'<link rel="alternate" type="text/html" href="{site}blog/"/>\n'
            f"<id>{site}blog/</id><updated>{updated}</updated>\n"
            "<author><name>Vitor Pinheiro</name></author>\n"
            f"{entries}</feed>\n")


def render_sitemap(posts: list[Post], site: str) -> str:
    """sitemap-blog.xml: the blog index and each post, with the day each last changed. It is written
    even with no posts (an empty list), so the Sitemap line in robots.txt never points at nothing."""
    def newest(post: Post) -> str:
        return post.updated or post.date

    urls = []
    if posts:
        urls.append((f"{site}blog/", max(newest(post) for post in posts)))
        urls += [(f"{site}blog/{post.slug}.html", newest(post)) for post in posts]
    rows = "".join(f"  <url><loc>{esc(url)}</loc><lastmod>{day}</lastmod></url>\n" for url, day in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + rows + "</urlset>\n")
