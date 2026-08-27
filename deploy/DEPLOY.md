# Deploy on PythonAnywhere (free tier)

Self-contained bundle: 10 samples (3 seen_in_accent / 3 unseen_in_accent / 4 unseen_cross_accent), two blind stages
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
python3 build_deploy.py --n 10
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
