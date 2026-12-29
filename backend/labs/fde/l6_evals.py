"""L6: ujian. Angka dulu, pendapat belakangan."""
from .data import flags, kunci


def nilai_ujian(tebak: dict[str, bool], benar: dict[str, bool]) -> dict:
    tp = sum(tebak[i] and benar[i] for i in benar); fp = sum(tebak[i] and not benar[i] for i in benar)
    fn = sum(not tebak[i] and benar[i] for i in benar); tn = len(benar) - tp - fp - fn
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "akurasi": round((tp + tn) / len(benar), 2),
            "precision": round(tp / (tp + fp), 2) if tp + fp else None,
            "recall": round(tp / (tp + fn), 2) if tp + fn else None}


BENAR = {i: bool(c) for i, c in kunci().items()}
FABRIKASI = {"gps_identical", "duplicate_openend", "cadence_impossible"}
PALSU = {i: bool(c & FABRIKASI) for i, c in kunci().items()}      # definisi fraud dari engine.py, tanpa audio

if __name__ == "__main__":
    f = flags()
    print("bermasalah:", sum(BENAR.values()), "| fabrikasi:", sum(PALSU.values()), "dari", len(BENAR))
    print("robot malas ", nilai_ujian({i: False for i in PALSU}, PALSU))
    print("cuma speeder", nilai_ujian({i: any(x["check"] == "speeder" for x in f[i]) for i in f}, PALSU))
    print("9 detektor  ", nilai_ujian({i: any(x["check"] in FABRIKASI for x in f[i]) for i in f}, PALSU))
