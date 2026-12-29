"""Combine explicit local evidence without overwriting the core run."""

import csv, json, os, sys, subprocess as sp, time
from pathlib import Path

os.umask(0o077)
root = Path("qa/.local").resolve()
if len(sys.argv) != 6:
    sys.exit(
        "Supply core run, OpenSearch live, federation, OpenSearch search and Elasticsearch 8 search directories"
    )
sources = [Path(p).resolve() for p in sys.argv[1:]]
if any(not p.is_relative_to(root) or not p.is_dir() for p in sources):
    sys.exit("Expected directories in qa/.local")
core, live, fed, opensearch, elastic = sources
gem = Path(sp.check_output(["qa/scripts/run", "gemdir"], text=True).strip())
sha = sp.check_output(["git", "rev-parse", "HEAD"], cwd=gem, text=True).strip()
checks = {}


def load(p):
    return json.loads(p.read_text())


if load(live / "backend.json")["version"].get("distribution") != "opensearch":
    sys.exit("Expected OpenSearch for API rehearsal")
for suite, path in [
    ("staging_rehearsal", live / "smoke.json"),
    ("live_api", live / "api.json"),
    ("federation", fed / "federation.json"),
]:
    report = load(path)
    if report["verdict"] != "passed" or any(
        c["status"] != "passed" for c in report["checks"]
    ):
        sys.exit(f"Check {path.name} before combining evidence")
    if suite != "federation" and report["revision"]["gem_source"]["revision"] != sha:
        sys.exit("Rehearsal gem mismatch")
    for item in report["checks"]:
        checks[suite, item["id"]] = item["status"]
for directory, service in [(opensearch, "opensearch"), (elastic, "elasticsearch")]:
    file = directory / "search.json"
    backend = load(file)["service"]
    if not backend["version"].startswith("2." if service == "opensearch" else "8.19.2"):
        sys.exit("Unexpected search version for the 4.7.7.1 matrix")
    if backend["distribution"] != service:
        sys.exit("Wrong search backend")
    sp.run(
        [
            "ruby",
            "-rjson",
            "-r" + str(gem / "script/upgrade/search_check.rb"),
            "-e",
            "exit SearchCheck.records(JSON.parse(File.read(ARGV.first))).empty?",
            file,
        ],
        check=True,
    )
checks["search_index", "search"] = "passed"
out = root / time.strftime("combined-%Y%m%d-%H%M%S")
out.mkdir()
print(out)
(out / "sources.txt").write_text(sha + "\n" + "\n".join(p.name for p in sources) + "\n")
with (core / "cases.tsv").open() as f:
    rows = list(csv.DictReader(f, delimiter="\t"))
extra = []
for row in rows:
    lookup = row["suite"], row["test"]
    if lookup in checks:
        row["result"] = checks[lookup]
        extra.append(row)
for name, items in [("cases", rows), ("extended", extra)]:
    with (out / (name + ".tsv")).open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t")
        writer.writeheader()
        writer.writerows(items)
sp.run(
    ["python3", "qa/scripts/dashboard.py"],
    env=dict(os.environ, QA_RESULTS=str(out)),
    check=True,
)
print(len(extra), "extended cases,", len(rows), "total")
sys.exit(any(r["result"] != "passed" for r in rows))
