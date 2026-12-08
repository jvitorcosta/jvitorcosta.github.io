# Blog organised by project

## Intent

Every project gets one introduction post, which is also its home page. Later posts about it are
updates. The blog should read well and be easy to scan on a phone.

## Goals and non-goals

- The three case pages become intro posts with the same text, in English and Portuguese.
- Watch faces and Open Radars get a new intro, written from their READMEs, for review.
- The volleyball post becomes the first update of Watch faces.
- Old `projects/*.html` addresses keep working.
- Not in scope: search, tag pages, comments, pages for the other repos in Projects.

## Approaches

- **Projects first, then a timeline (chosen).** The index shows one card per project, then every
  post by date under year headings. Projects stay findable as posts pile up.
- A timeline with project labels only. Simpler, but a project sinks as newer posts arrive.
- One section per project. Long and repetitive while each project has one or two posts.

## Decisions

- `data/blog_projects.toml` lists the projects, in card order.
- A post header names its `project` and its `kind` (`intro` or `update`); `kind` replaces `lane`.
  A project's intro is the post whose slug is the project id.
- `<slug>.pt.md` next to a post holds the Portuguese title, summary, labels and body. Without it
  the post stays English on both.
- Every post page has a tree of all projects and their posts beside the text, all open (João picked it over a list at the end of each post and over three columns); a phone folds it behind a "Projects" button.
- The case study texts move from curriculum-vitae to `blog/posts/`; curriculum-vitae only writes
  the redirects from the old addresses.
- An intro keeps the day its case page first went live as its date.
- One h1 per page, left-aligned text, the pixel font only on titles and section headings.
