#!/usr/bin/env python3
"""Build the static Joycent listening site from local licensed audio."""
import hashlib, json, shutil, sys
from pathlib import Path

JOY = Path("/home/xintong/Joycent-code")
sys.path.insert(0, str(JOY))
from evaluation.run_multi_accent_eval import load_manifest, resolve_systems

OUT = Path(__file__).resolve().parent
SYSTEMS = (("diffusion_TTS", "Deja Diffusion TTS"), ("accentbox", "AccentBox"),
           ("dart", "DART"), ("ours", "Joycent (Ours)"))

def copy_audio(source, relative):
    target = OUT / relative; target.parent.mkdir(parents=True, exist_ok=True)
    if not target.is_file() or target.stat().st_size != Path(source).stat().st_size:
        shutil.copy2(source, target)
    return relative.as_posix()

rows = load_manifest(JOY / "resources/multi_accent/inference/medium_grl/infer_list.jsonl")
labels = json.loads((JOY / "demo/multi_system_demo/gender_labels.json").read_text())
specs = json.loads((JOY / "evaluation/fast_eval_systems.json").read_text())
audio = resolve_systems(rows, {k: specs[k] for k, _ in SYSTEMS}, False)
asr = {x["id"]: x for x in map(json.loads, (JOY / "evaluation/results/multi_accent_v2/intermediate/asr/ours.jsonl").open())}
items = []
for row in rows:
    speaker = labels[row["speaker_reference"]]; accent = labels[row["accent_reference"]]
    if speaker["gender"] != "unknown" and accent["gender"] != "unknown" and speaker["gender"] != accent["gender"]:
        continue
    uid = hashlib.sha1(row["id"].encode()).hexdigest()[:16]
    def ref(kind):
        source = row[f"{kind}_reference"]
        key = hashlib.sha1(source.encode()).hexdigest()[:20]
        return copy_audio(source, Path("audio/refs") / f"{key}.wav")
    systems = {key: copy_audio(audio[key][row["id"]], Path("audio/systems") / key / f"{uid}.wav") for key, _ in SYSTEMS}
    items.append({
        "id": row["id"], "category": row["category"], "target_accent": row["target_accent"],
        "source_accent": row.get("source_accent", ""), "speaker_id": row.get("speaker_id", ""),
        "text": asr[row["id"]]["reference_text"], "phones": row.get("phones", ""),
        "speaker_reference_source": row["speaker_reference"], "accent_reference_source": row["accent_reference"],
        "speaker_gender": speaker, "accent_gender": accent,
        "speaker_reference": ref("speaker"), "accent_reference": ref("accent"), "systems": systems,
    })
(OUT / "data.json").write_text(json.dumps({"systems": SYSTEMS, "items": items}, ensure_ascii=False), encoding="utf-8")
print(f"built {len(items)} samples")
