# Issue tracker: Local Markdown

Issues and Wayfinder maps for this repo live as markdown files in `.scratch/`.

## Conventions

- One effort or feature per directory: `.scratch/<effort-slug>/`
- Implementation or decision issues are one file per ticket at `.scratch/<effort-slug>/issues/<NN>-<slug>.md`, numbered from `01`
- State is recorded as a `Status:` line near the top of each issue file (`open`, `claimed`, `resolved`, `out-of-scope`)
- Comments append under `## Comments`; final answers live under `## Resolution`

## Wayfinding operations

Used by `wayfinder` alongside `openspec`:

- **Map**: `.scratch/<effort>/map.md` (`wayfinder:map`, holding Destination, Notes, Decisions so far, Not yet specified, Out of scope).
- **Child ticket**: `.scratch/<effort>/issues/NN-<slug>.md`, carrying `Type:` (`research`/`prototype`/`grilling`/`task`), `Label: wayfinder:<type>`, `Status:`, `Parent: ../map.md`, and `Blocked by:`.
- **Frontier**: open, unblocked, unclaimed child files ordered by number.
- **Claim**: set `Status: claimed` before starting work.
- **Resolve**: write `## Resolution`, set `Status: resolved`, and append a one-line context pointer `[<ticket title>](./issues/NN-slug.md): <gist>` under `## Decisions so far` in `map.md`.
