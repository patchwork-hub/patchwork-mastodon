"""Re-run environment-dependent examples in a supported test configuration."""

import csv, json, os, subprocess, sys, time
from pathlib import Path

root = Path("qa/.local").resolve()
previous = Path(sys.argv[1]).resolve()
assert previous.is_relative_to(root)
out = root / time.strftime("gem-pending-%Y%m%d-%H%M%S")
out.mkdir(mode=0o700)
print(out, flush=True)


def key(e):
    return e["file_path"].split("/spec/")[-1], e["line_number"], e["full_description"]


def load(folder, name):
    return json.loads((folder / (name + ".json")).read_text())["examples"]


data = {n: load(previous, n) for n in ("gem", "gem-host", "gem-pg")}
rows = []
for target in ("gem-host", "gem"):
    wanted = {
        key(e)
        for n, examples in data.items()
        if n != target
        for e in examples
        if e["status"] == "pending"
    }
    selected = [
        e["id"] for e in data[target] if key(e) in wanted and e["status"] == "passed"
    ]
    if not selected:
        raise SystemExit("No matching examples")
    with (out / (target + ".log")).open("w") as log:
        subprocess.run(
            ["qa/scripts/qa", target, *selected],
            env=dict(os.environ, QA_RESULTS=str(out)),
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
        )
    actual = {key(e): e["status"] for e in load(out, target)}
    for n, examples in data.items():
        for e in examples:
            if e["status"] == "pending" and key(e) in actual:
                rows.append((n, *key(e), e["pending_message"], target, actual[key(e)]))
with (out / "matched.tsv").open("w") as stream:
    writer = csv.writer(stream, delimiter="\t")
    writer.writerow(
        ["original", "file", "line", "example", "reason", "rerun", "status"]
    )
    writer.writerows(rows)
total = sum(e["status"] == "pending" for v in data.values() for e in v)
print(len(rows), total)
sys.exit(len(rows) != total or any(row[-1] != "passed" for row in rows))
