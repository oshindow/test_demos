#!/usr/bin/env python3
"""Aggregate listening-test results: MOS / SMOS-speaker / SMOS-accent per system,
broken down by the 3 settings and averaged (unweighted mean of the 3 settings)."""
import argparse, sqlite3
from pathlib import Path
from collections import defaultdict

SETTINGS = [
    ("seen-inherent",   "seen_in_accent__"),
    ("unseen-inherent",  "unseen_in_accent__"),
    ("unseen-cross",     "unseen_cross_accent__"),
]

def setting_of(sample_id):
    for name, pref in SETTINGS:
        if sample_id.startswith(pref):
            return name
    return "other"

def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None

def fmt(v):
    return f"{v:.3f}" if v is not None else "  -  "

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--db", type=Path, default=Path(__file__).resolve().parent / "listening_test.sqlite3")
    a = p.parse_args()
    db = sqlite3.connect(a.db); db.row_factory = sqlite3.Row
    rows = db.execute("SELECT * FROM ratings").fetchall(); db.close()

    listeners = sorted({r["listener"] for r in rows})
    print(f"DB: {a.db}")
    print(f"listeners: {len(listeners)}  rows: {len(rows)}\n")

    # bucket[(metric, system, setting)] -> list of scores
    bucket = defaultdict(list)
    systems = set()
    for r in rows:
        s = setting_of(r["sample_id"]); sys = r["system"]; systems.add(sys)
        if r["phase"] == "mos" and r["mos"] is not None:
            bucket[("MOS", sys, s)].append(r["mos"])
        if r["phase"] == "similarity":
            if r["speaker"] is not None: bucket[("SMOS-spk", sys, s)].append(r["speaker"])
            if r["accent"]  is not None: bucket[("SMOS-acc", sys, s)].append(r["accent"])

    order = ["GT", "diffusion_TTS", "accentbox", "dart", "ours"]
    systems = [s for s in order if s in systems] + sorted(systems - set(order))
    set_names = [n for n, _ in SETTINGS]

    for metric in ["MOS", "SMOS-spk", "SMOS-acc"]:
        print(f"=== {metric} ===")
        print(f"{'system':<16}" + "".join(f"{n:>16}" for n in set_names) + f"{'avg(3 settings)':>18}{'n':>7}")
        for sys in systems:
            if metric != "MOS" and sys == "GT":
                continue
            per = [mean(bucket[(metric, sys, n)]) for n in set_names]
            avg = mean([v for v in per if v is not None])
            n = sum(len(bucket[(metric, sys, n)]) for n in set_names)
            print(f"{sys:<16}" + "".join(f"{fmt(v):>16}" for v in per) + f"{fmt(avg):>18}{n:>7}")
        print()

if __name__ == "__main__":
    main()
