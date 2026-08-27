#!/usr/bin/env bash
cd "$(dirname "$0")"
exec python3 mos_eval_app.py --host 0.0.0.0 --port 9877
