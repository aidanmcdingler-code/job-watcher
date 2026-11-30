"""Open (or update) the GitHub Issue for the day and close the previous day's issue.

Every new and removed posting is listed with its link. If the list is longer than
one issue body allows, the rest is posted as comments on the same issue.
Uses the gh command-line tool, which GitHub Actions provides, with GH_TOKEN set.
"""

import json
import os
import subprocess
import tempfile

LABEL = "daily-report"
CHUNK_CHARS = 60000  # GitHub allows 65,536 characters per issue body or comment


def _gh(*args):
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def report_lines(date, rows):
    new = [r for r in rows if r["first_seen"] == date and not r["first_run"]]
    removed = [r for r in rows if r["removed_date"] == date]

    def lines(items):
        if not items:
            return ["_None._"]
        ordered = sorted(items, key=lambda r: (not r["in_role"], r["employer"], r["title"]))
        return [f"- [{r['employer']}: {r['title']}]({r['url']})" + (" (in role)" if r["in_role"] else "")
                for r in ordered]

    return ([f"Job Watcher report for {date} (UTC).", "",
             f"## New postings ({len(new)})", *lines(new), "",
             f"## Removed postings ({len(removed)})", *lines(removed)])


def chunk(lines, limit=CHUNK_CHARS):
    """Split lines into texts no longer than limit characters, never splitting a line."""
    chunks, cur, size = [], [], 0
    for line in lines:
        if cur and size + len(line) + 1 > limit:
            chunks.append("\n".join(cur))
            cur, size = [], 0
        cur.append(line)
        size += len(line) + 1
    if cur:
        chunks.append("\n".join(cur))
    return chunks


def _write_temp(text):
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write(text)
        return f.name


def update_daily_issue(date, rows):
    repo = os.environ["GITHUB_REPOSITORY"]
    subprocess.run(["gh", "label", "create", LABEL, "--repo", repo, "--color", "0E8A16",
                    "--description", "Daily Job Watcher report", "--force"], check=False)
    parts = chunk(report_lines(date, rows))
    if len(parts) > 1:
        parts[0] += f"\n\n_Continued in {len(parts) - 1} comment(s) below._"

    issues = json.loads(_gh("issue", "list", "--repo", repo, "--label", LABEL, "--state", "all",
                            "--limit", "200", "--json", "number,title,state"))
    today = [i for i in issues if i["title"] == date]
    if today:
        number = str(today[0]["number"])
        _gh("issue", "edit", number, "--repo", repo, "--body-file", _write_temp(parts[0]))
        if today[0]["state"] != "OPEN":
            _gh("issue", "reopen", number, "--repo", repo)
        # A rerun replaces the day's report, so remove the old continuation comments.
        comments = json.loads(_gh("api", f"repos/{repo}/issues/{number}/comments", "--paginate"))
        for c in comments:
            if c.get("body", "").startswith("Continued report for "):
                _gh("api", "-X", "DELETE", f"repos/{repo}/issues/comments/{c['id']}")
    else:
        url = _gh("issue", "create", "--repo", repo, "--title", date, "--label", LABEL,
                  "--body-file", _write_temp(parts[0])).strip()
        number = url.rstrip("/").split("/")[-1]

    for k, text in enumerate(parts[1:], start=2):
        _gh("issue", "comment", number, "--repo", repo,
            "--body-file", _write_temp(f"Continued report for {date} (part {k} of {len(parts)}).\n\n{text}"))

    for i in issues:
        if i["state"] == "OPEN" and i["title"] != date:
            _gh("issue", "close", str(i["number"]), "--repo", repo,
                "--comment", f"Closed by the {date} run.")
    print(f"issue #{number} updated for {date} ({len(parts)} part(s))")
