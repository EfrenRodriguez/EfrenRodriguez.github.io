# Add Patent Skill

Use this skill whenever the user asks to add, update, or check patents on the site.

## Automated path (preferred)

Run the checker script — it handles everything:

```bash
python3 scripts/check_patents.py
```

It will: scrape Google Patents, diff against `patents.md`, open a PR if new ones are found, and send a macOS notification + email with the PR link.

If Playwright isn't installed yet, run setup first:

```bash
bash scripts/setup_patent_check.sh
```

---

## Manual path

### 1. Check Google Patents

Navigate to:
`https://patents.google.com/?q=(haier)&inventor=Efren+Rodriguez&num=25`

Compare all listed patents against `patents.md`. Extract the patent number from every entry on the page.

### 2. Audit each new patent

For each patent number NOT already in `patents.md`, visit:
`https://patents.google.com/patent/<NUMBER>/en`

Confirm:
- **Title** (exact)
- **Status**: Pending, Granted, or Abandoned
- **Year**: use the grant year if granted, otherwise the publication year

**Never add abandoned patents** — they add no value to the portfolio.

### 3. Determine the right section

| Status | Section in patents.md |
|--------|----------------------|
| Granted (has a grant date) | `## Granted Patents` |
| Pending / Published application | `## Published Patent Applications` |

### 4. Add the patent card

Insert inside the correct `<div class="patent-grid">` block, before its closing `</div>`:

```html
  <a class="patent-card" href="https://patents.google.com/patent/USNUMBER/en?oq=USNUMBER" target="_blank" rel="noopener">
    <span class="patent-num">USNUMBER</span>
    <span class="patent-title">Exact title from Google Patents</span>
    <span class="patent-year">YYYY</span>
  </a>
```

### 5. Update the stat cards

| New patent status | Stat card to increment |
|-------------------|----------------------|
| Granted | `Granted Patents` |
| Pending / Published application | `Under Evaluation` |
| Do NOT touch | `Pending Publication` — managed manually |

The stat cards live in the `<div class="patent-stats">` block at the top of `patents.md`.

### 6. Create a PR

```bash
git checkout master && git pull origin master
git checkout -b feature/patents-add-<NUMBER>
# (make edits)
git add patents.md
git commit -m "Add patent <NUMBER>: <short title>"
git push -u origin HEAD
gh pr create --base master
```
