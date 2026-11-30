"""The daily run: fetch every source, save the raw files, build the history,
write the status file, and update the GitHub Issue for the day.

Run:  python -m job_watcher.run
"""

import gzip
import json
import os
import shutil
import traceback
from datetime import datetime, timezone

from . import build
from .issues import update_daily_issue
from .sources import active_sources, fetch, normalize


def fetch_all(date):
    """Call every source. One failure does not stop the others.

    A source that fails writes no raw file. Every result is recorded.
    """
    day_dir = os.path.join(build.RAW, date)
    # A second run on the same day replaces that day's raw files.
    if os.path.isdir(day_dir):
        shutil.rmtree(day_dir)
    os.makedirs(day_dir, exist_ok=True)
    results = []
    for source in active_sources():
        try:
            data = fetch(source)
            count = len(normalize(source, data))
            with gzip.open(os.path.join(day_dir, f"{source['name']}.json.gz"), "wt", encoding="utf-8") as f:
                json.dump(data, f)
            results.append({"name": source["name"], "ok": True, "count": count})
            print(f"ok   {source['name']}: {count}")
        except Exception as exc:  # noqa: BLE001 - any failure is recorded and skipped
            results.append({"name": source["name"], "ok": False, "count": 0, "error": str(exc)[:300]})
            print(f"FAIL {source['name']}: {exc}")
            traceback.print_exc()
    if not os.listdir(day_dir):
        os.rmdir(day_dir)
    return results


def main():
    now = datetime.now(timezone.utc)
    date = now.strftime("%Y-%m-%d")
    run_time = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    results = fetch_all(date)

    os.makedirs(build.RUNS, exist_ok=True)
    with open(os.path.join(build.RUNS, f"{date}.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"run_time": run_time, "date": date, "sources": results}, f, indent=2)
        f.write("\n")

    rows, status = build.main()
    print(f"run {date}: {sum(r['ok'] for r in results)}/{len(results)} sources ok")

    if os.environ.get("GITHUB_ACTIONS") == "true":
        try:
            update_daily_issue(date, rows)
        except Exception as exc:  # noqa: BLE001 - the issue step must not block the commit
            print(f"issue step failed: {exc}")
            traceback.print_exc()


if __name__ == "__main__":
    main()
