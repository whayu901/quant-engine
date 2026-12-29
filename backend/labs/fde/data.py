"""Data latihan: 52 wawancara SINTETIS + kunci jawaban. Jangan arahkan ke export Kadence asli."""
import csv
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from app.modules.fieldwork_qc import engine

FIX = Path(__file__).resolve().parents[2] / "tests" / "fixtures"
META = {"external_id", "interviewer_id", "respondent_ref", "started_at", "ended_at",
        "duration_sec", "gps_lat", "gps_lng", "audio_ref"}


def wawancara() -> list[SimpleNamespace]:
    out = []
    for r in csv.DictReader((FIX / "fieldwork_qc_sample.csv").open(encoding="utf-8")):
        out.append(SimpleNamespace(
            external_id=r["external_id"], interviewer_id=r["interviewer_id"],
            started_at=datetime.fromisoformat(r["started_at"]), ended_at=datetime.fromisoformat(r["ended_at"]),
            duration_sec=int(r["duration_sec"]), gps_lat=float(r["gps_lat"]), gps_lng=float(r["gps_lng"]),
            audio_ref=r["audio_ref"] or None, answers={k: v for k, v in r.items() if k not in META}))
    return out


def kunci() -> dict[str, set[str]]:
    rows = csv.DictReader((FIX / "fieldwork_qc_expected.csv").open(encoding="utf-8"))
    return {r["external_id"]: set() if r["expected_checks"] == "(clean)" else set(r["expected_checks"].split("|"))
            for r in rows}


def flags() -> dict[str, list[dict]]:
    """Hasil 9 detektor asli, per wawancara."""
    ivs = wawancara()
    out = {iv.external_id: [] for iv in ivs}
    for iv, f in engine.run_all_detectors(ivs, engine.resolve_rules({}, ivs)):
        out[iv.external_id].append(f)
    return out


if __name__ == "__main__":
    f, k = flags(), kunci()
    print(len(f), "wawancara,", sum(map(len, f.values())), "flag")
    print("cocok kunci:", all({x["check"] for x in f[i]} == k[i] for i in k))
    print("R1042:", sorted(x["check"] for x in f["R1042"]))
