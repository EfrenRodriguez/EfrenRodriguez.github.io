#!/usr/bin/env python3
"""
Patent checker for EfrenRodriguez.github.io

Scrapes Google Patents for new patents, updates patents.md,
opens a GitHub PR, and sends a macOS notification + email.

Setup:
    pip install playwright
    playwright install chromium
    gh auth login  (if not already authenticated)

Then run:
    python3 scripts/check_patents.py
"""

import re
import subprocess
import sys
from pathlib import Path
from datetime import datetime

PATENTS_URL = "https://patents.google.com/?q=(haier)&inventor=Efren+Rodriguez&num=25"
PATENTS_FILE = Path(__file__).parent.parent / "patents.md"
REPO_DIR = Path(__file__).parent.parent
NOTIFY_EMAIL = "efren.rodriguezmunoz@gmail.com"
BASE_BRANCH = "master"

# Patent numbers to never add — abandoned applications or application-stage
# duplicates whose granted version is already listed on the site.
# Add entries here whenever a "granted" patent supersedes a listed application.
SKIP_NUMBERS = {
    "US20220120006A1",  # Abandoned — oversuds condition
    "US20230392315A1",  # Application superseded by granted US12258696B2
    "US20230399791A1",  # Application superseded by granted US11891750B2
}


# ---------------------------------------------------------------------------
# Scraping
# ---------------------------------------------------------------------------

def scrape_google_patents():
    """Return list of dicts: {num, title, status, year}."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Error: playwright not installed.\nRun: pip install playwright && playwright install chromium")
        sys.exit(1)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(PATENTS_URL, wait_until="domcontentloaded")
        page.wait_for_timeout(4000)
        content = page.inner_text("body")
        browser.close()

    return _parse_patent_text(content)


def _parse_patent_text(text):
    """Parse the plain-text dump from Google Patents search results."""
    patents = []
    lines = [l.strip() for l in text.split("\n") if l.strip()]

    us_num_re = re.compile(r"^US\s+(US\d+[A-Z]\d+)\s+")

    for i, line in enumerate(lines):
        m = us_num_re.match(line)
        if not m:
            continue

        patent_num = m.group(1)
        title = lines[i - 1] if i > 0 else ""
        date_line = lines[i + 1] if i + 1 < len(lines) else ""

        granted = re.search(r"Granted (\d{4})", date_line)
        published = re.search(r"Published (\d{4})", date_line)

        if granted:
            status, year = "granted", granted.group(1)
        elif published:
            status, year = "published", published.group(1)
        else:
            status, year = "published", str(datetime.now().year)

        patents.append({"num": patent_num, "title": title, "status": status, "year": year})

    return patents


# ---------------------------------------------------------------------------
# patents.md helpers
# ---------------------------------------------------------------------------

def _normalize_title(title):
    """Lowercase and strip punctuation for fuzzy title comparison."""
    return re.sub(r"[^a-z0-9 ]", "", title.lower()).strip()


def get_site_patents():
    """Return (set of patent numbers, set of normalized titles) from patents.md."""
    content = PATENTS_FILE.read_text()
    nums = set(re.findall(r"/patent/([^/]+)/en", content))
    raw_titles = re.findall(r'<span class="patent-title">([^<]+)</span>', content)
    titles = {_normalize_title(t) for t in raw_titles}
    return nums, titles


def insert_patent_card(content, section_header, patent):
    """Insert a new patent card into the grid div under section_header."""
    card = (
        f'  <a class="patent-card" href="https://patents.google.com/patent/{patent["num"]}/en'
        f'?oq={patent["num"]}" target="_blank" rel="noopener">\n'
        f'    <span class="patent-num">{patent["num"]}</span>\n'
        f'    <span class="patent-title">{patent["title"]}</span>\n'
        f'    <span class="patent-year">{patent["year"]}</span>\n'
        f'  </a>\n'
    )

    section_pos = content.find(section_header)
    if section_pos == -1:
        print(f"Warning: section '{section_header}' not found in patents.md")
        return content

    grid_pos = content.find('<div class="patent-grid">', section_pos)
    if grid_pos == -1:
        return content

    close_pos = content.find("</div>", grid_pos)
    if close_pos == -1:
        return content

    return content[:close_pos] + card + content[close_pos:]


def update_stat_card(content, label, delta=1):
    """Increment the numeric value of a stat card by delta."""
    pattern = (
        rf'(<span class="stat-number">)(\d+)'
        rf'(</span>\s*<span class="stat-label">{re.escape(label)}</span>)'
    )

    def replacer(m):
        return f"{m.group(1)}{int(m.group(2)) + delta}{m.group(3)}"

    return re.sub(pattern, replacer, content, flags=re.DOTALL)


# ---------------------------------------------------------------------------
# Git / GitHub
# ---------------------------------------------------------------------------

def git(*args):
    result = subprocess.run(["git", *args], cwd=REPO_DIR, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"git {' '.join(args)} failed:\n{result.stderr}")
        sys.exit(1)
    return result.stdout.strip()


def create_pr(branch, new_patents):
    rows = "\n".join(
        f"| {p['num']} | {p['title']} | {p['year']} | {p['status'].capitalize()} |"
        for p in new_patents
    )
    body = (
        "## New patents detected on Google Patents\n\n"
        "| Patent | Title | Year | Status |\n"
        "|--------|-------|------|--------|\n"
        f"{rows}\n\n"
        "**Review checklist:**\n"
        "- [ ] Patent cards render correctly on `/patents/`\n"
        "- [ ] Links resolve to correct Google Patents entries\n"
        "- [ ] Stat card counts look accurate\n\n"
        "🤖 Generated with [Claude Code](https://claude.com/claude-code)"
    )
    result = subprocess.run(
        ["gh", "pr", "create",
         "--title", f"Add {len(new_patents)} new patent(s) from Google Patents",
         "--body", body,
         "--base", BASE_BRANCH],
        cwd=REPO_DIR, capture_output=True, text=True,
    )
    if result.returncode != 0:
        print(f"PR creation failed:\n{result.stderr}")
        return None
    return result.stdout.strip()


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------

def notify_macos(title, message):
    script = f'display notification "{message}" with title "{title}" sound name "Glass"'
    subprocess.run(["osascript", "-e", script], check=False)


def send_email(subject, body):
    subj = subject.replace('"', '\\"')
    body_esc = body.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    script = f"""
tell application "Mail"
    set newMsg to make new outgoing message with properties {{subject:"{subj}", content:"{body_esc}", visible:false}}
    tell newMsg
        make new to recipient at end of to recipients with properties {{address:"{NOTIFY_EMAIL}"}}
    end tell
    send newMsg
end tell
"""
    result = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    if result.returncode != 0:
        print(f"Email via Mail.app failed: {result.stderr}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print("Fetching patents from Google Patents...")
    google_patents = scrape_google_patents()

    if not google_patents:
        print("No patents returned — possible scrape failure. Aborting.")
        sys.exit(1)

    print(f"Google Patents returned {len(google_patents)} entries.")

    site_nums, site_titles = get_site_patents()
    new_patents = [
        p for p in google_patents
        if p["num"] not in site_nums                          # number not on site
        and p["num"] not in SKIP_NUMBERS                     # not explicitly excluded
        and _normalize_title(p["title"]) not in site_titles  # title not already there (catches application→granted transitions)
    ]

    if not new_patents:
        print("No new patents. Site is up to date.")
        sys.exit(0)

    print(f"New patent(s) found: {[p['num'] for p in new_patents]}")

    # Prepare branch
    git("checkout", BASE_BRANCH)
    git("pull", "origin", BASE_BRANCH)
    branch = f"feature/patents-auto-{datetime.now().strftime('%Y%m%d')}"
    git("checkout", "-b", branch)

    # Update patents.md
    content = PATENTS_FILE.read_text()
    for patent in new_patents:
        if patent["status"] == "granted":
            content = insert_patent_card(content, "## Granted Patents", patent)
            content = update_stat_card(content, "Granted Patents")
        else:
            content = insert_patent_card(content, "## Published Patent Applications", patent)
            content = update_stat_card(content, "Under Evaluation")
    PATENTS_FILE.write_text(content)

    # Commit + push
    git("add", "patents.md")
    nums = ", ".join(p["num"] for p in new_patents)
    git(
        "commit", "-m",
        f"Add new patent(s): {nums}\n\n"
        "Auto-detected via scripts/check_patents.py\n\n"
        "Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>",
    )
    git("push", "-u", "origin", branch)

    # Open PR
    pr_url = create_pr(branch, new_patents)
    if not pr_url:
        sys.exit(1)

    print(f"PR opened: {pr_url}")

    # Notify
    nums_short = ", ".join(p["num"] for p in new_patents)
    notify_macos("New Patent Found", f"{nums_short} — PR ready to review and merge")

    email_body = "New patent(s) found on Google Patents:\n\n"
    for p in new_patents:
        email_body += f"• {p['num']}: {p['title']} ({p['year']}, {p['status']})\n"
    email_body += f"\nPR: {pr_url}\n\nReview and merge when ready."
    send_email(f"New Patent{'s' if len(new_patents) > 1 else ''} Detected – PR Ready", email_body)

    print("Done. Notifications sent.")


if __name__ == "__main__":
    main()
