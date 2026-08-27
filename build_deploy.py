#!/usr/bin/env python3
"""Assemble a self-contained deploy bundle for the listening test.

Picks a balanced N-sample subset (evenly split across the 3 settings), copies only
the audio those samples need, patches mos_eval_app.py to use local relative paths,
and writes the PythonAnywhere deploy files.

Usage:  python3 build_deploy.py [--n 10] [--out deploy]
"""
import argparse, json, re, shutil
from collections import defaultdict
from pathlib import Path

SRC_ROOT = Path(__file__).resolve().parent                       # test_demos/
FULL = Path("/home/xintong/Speech-Backbones/Grad-TTS/retained_samples_40.json")
CATS = ["seen_in_accent", "unseen_in_accent", "unseen_cross_accent"]
SEED = 42


def balanced_quota(buckets, n):
    base, rem = divmod(n, len(CATS))
    q = {c: base for c in CATS}
    for c in sorted(CATS, key=lambda c: -len(buckets[c]))[:rem]:   # extra -> largest pools
        q[c] += 1
    return q


def main():
    import random
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--out", type=Path, default=SRC_ROOT / "deploy")
    ap.add_argument("--src", type=Path, default=FULL)
    a = ap.parse_args()

    items = json.loads(a.src.read_text())
    buckets = defaultdict(list)
    for x in items:
        buckets[x["category"]].append(x)

    quota = balanced_quota(buckets, a.n)
    rng = random.Random(SEED)
    picked = []
    for c in CATS:
        pool = sorted(buckets[c], key=lambda x: x["id"])
        if len(pool) < quota[c]:
            raise SystemExit(f"{c}: only {len(pool)} available, need {quota[c]}")
        picked += rng.sample(pool, quota[c])
    picked.sort(key=lambda x: x["id"])

    out = a.out
    if out.exists():
        shutil.rmtree(out)
    (out / "audio").mkdir(parents=True)

    # copy referenced audio, preserving relative layout
    n_files = 0
    for x in picked:
        rels = [x["speaker_reference"], x["accent_reference"], *x["systems"].values()]
        for rel in rels:
            src = SRC_ROOT / rel
            dst = out / rel
            if not src.is_file():
                raise SystemExit(f"missing audio: {src}")
            dst.parent.mkdir(parents=True, exist_ok=True)
            if not dst.exists():
                shutil.copy2(src, dst)
                n_files += 1

    data_name = f"retained_samples_{a.n}.json"
    (out / data_name).write_text(json.dumps(picked, ensure_ascii=False, indent=2))

    # patch mos_eval_app.py -> local relative paths
    app_src = (SRC_ROOT / "mos_eval_app.py").read_text()
    app_src = re.sub(r'^DATA = .*$', f'DATA = ROOT / "{data_name}"', app_src, count=1, flags=re.M)
    app_src = re.sub(r',total=\d+,current=null', f',total={a.n},current=null', app_src, count=1)
    (out / "mos_eval_app.py").write_text(app_src)

    (out / "requirements.txt").write_text("flask>=3.0\n")
    (out / ".gitignore").write_text("listening_test.sqlite3\nlistening_test.sqlite3-*\n__pycache__/\n*.pyc\n")
    (out / "run_local.sh").write_text(
        "#!/usr/bin/env bash\ncd \"$(dirname \"$0\")\"\nexec python3 mos_eval_app.py --host 0.0.0.0 --port 9877\n")
    (out / "run_local.sh").chmod(0o755)
    (out / "wsgi_example.py").write_text(WSGI_TEMPLATE)
    (out / "DEPLOY.md").write_text(DEPLOY_MD.format(n=a.n, data_name=data_name,
                                                    quota=" / ".join(f"{quota[c]} {c}" for c in CATS)))

    size_mb = sum(f.stat().st_size for f in (out / "audio").rglob("*") if f.is_file()) / 1e6
    print(f"bundle -> {out}")
    print(f"  samples : {len(picked)}  ({', '.join(f'{quota[c]} {c}' for c in CATS)})")
    print(f"  audio   : {n_files} files, {size_mb:.1f} MB")
    print(f"  next    : see {out/'DEPLOY.md'}")


WSGI_TEMPLATE = '''# Paste this into the PythonAnywhere WSGI file
# (Web tab -> "WSGI configuration file" link). Replace YOURUSER and the folder name.
import sys

project = "/home/YOURUSER/joycent-listening-test"
if project not in sys.path:
    sys.path.insert(0, project)

from mos_eval_app import create_app
application = create_app()
'''

DEPLOY_MD = '''# Deploy on PythonAnywhere (free tier)

Self-contained bundle: {n} samples ({quota}), two blind stages
(MOS 1-5, then speaker/accent similarity 1-4). Results at `/summary.csv` and `/export.csv`.

## 0. One-time: push this folder to a Git repo

```bash
cd deploy
git init && git add -A && git commit -m "listening test bundle"
git branch -M main
git remote add origin https://github.com/YOURNAME/joycent-listening-test.git
git push -u origin main
```

## 1. PythonAnywhere setup (~5 min, all in the browser)

1. Sign up at pythonanywhere.com (free "Beginner" account).
2. **Consoles** tab -> start a **Bash** console:
   ```bash
   git clone https://github.com/YOURNAME/joycent-listening-test.git
   pip install --user "flask>=3.0"
   ```
3. **Web** tab -> **Add a new web app** -> **Manual configuration** -> **Python 3.10**.
4. On the Web tab, set:
   - **Source code**:        `/home/YOURUSER/joycent-listening-test`
   - **Working directory**:  `/home/YOURUSER/joycent-listening-test`
5. Click the **WSGI configuration file** link, delete everything, paste the contents of
   `wsgi_example.py` from this bundle, and fix `YOURUSER` / the folder name.
6. Click the big green **Reload** button.
7. Open `https://YOURUSER.pythonanywhere.com` -> the test loads.

## 2. Collect results

- Share `https://YOURUSER.pythonanywhere.com` with listeners. Each browser gets an
  anonymous ID and resumes where it left off. Items may be left blank / skipped.
- Aggregated scores:  `https://YOURUSER.pythonanywhere.com/summary.csv`
  (MOS for GT + 3 baselines + ours; SMOS-speaker and SMOS-accent for 3 baselines + ours;
  per-setting columns + `avg_settings` = unweighted mean of the 3 settings)
- Raw rows:           `https://YOURUSER.pythonanywhere.com/export.csv`
- The SQLite file `listening_test.sqlite3` also sits in the project dir (Files tab).

## 3. Redeploy after a change

```bash
# locally
python3 build_deploy.py --n {n}
cd deploy && git add -A && git commit -m update && git push
# on PythonAnywhere Bash console
cd joycent-listening-test && git pull
# then click Reload on the Web tab
```

## Notes (free tier)

- CPU quota is 100s/day; audio is proxied through Python for blindness. Small 16 kHz
  clips are cheap, but spread many listeners across days if you hit the limit.
- Free web apps must be renewed with one click every 3 months.
- To wipe results and start clean: delete `listening_test.sqlite3*` in the Bash console,
  then Reload.

## Run locally instead

```bash
./run_local.sh        # http://localhost:9877
```
'''

if __name__ == "__main__":
    main()
