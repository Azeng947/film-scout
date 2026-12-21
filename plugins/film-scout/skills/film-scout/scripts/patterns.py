"""Historical first tests by account, format and scenario, using a strict as-of cutoff."""
import argparse
from pathlib import Path
from collections import defaultdict
from datetime import date
import json
import sys
from hit_rate import read_csv
from review import number


def history(picks, results, cutoff):
    by_key = {p["pick_id"]: p for p in picks if p["pick_id"]}
    if len(by_key) != sum(bool(p["pick_id"]) for p in picks):
        raise ValueError("派片 ID 必须唯一")
    samples = defaultdict(list)
    for r in results:
        if r["market"] != "account" or r["first"] != "1" or r["pick_id"] not in by_key:
            continue
        pub = date.fromisoformat(r["date"])
        # Date-only logs need a full intervening day so every post has reached 24h.
        if not 2 <= (cutoff - pub).days <= 90 or not 0 < number(r, "hours") <= 24:
            continue
        p = by_key[r["pick_id"]]
        if not p.get("pattern", "").strip() or date.fromisoformat(p["decision_date"]) > pub:
            continue
        samples[r["pick_id"]].append(r)
    groups = defaultdict(dict)
    for key, rows in samples.items():
        p = by_key[key]
        if len({r["id"] for r in rows}) > 1:
            raise ValueError("一个派片编号只能有一个首测视频")
        t = max(rows, key=lambda r: number(r, "hours"))
        group = (t["account"], t["format"], p["pattern"].strip())
        score = any(number(r, "views") >= 100000 for r in rows)
        if any(r["status"] != "organic" for r in rows) or (not score and number(t, "hours") < 24):
            continue
        old = groups[group].get(p["film"])
        if not old or (t["date"], key) < old[:2]:
            groups[group][p["film"]] = (t["date"], key, score)
    report = []
    for group, films in sorted(groups.items()):
        hits = sum(x[2] for x in films.values())
        report.append(dict(account=group[0], format=group[1], pattern=group[2],
                           hits=hits, n=len(films), rate_pct=round(100*hits/len(films), 2),
                           low_sample=len(films)<5, picks=[x[1] for x in films.values()]))
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="按决策日统计过去已发布样本中的场景命中情况")
    p.add_argument("picks", type=Path)
    p.add_argument("results", type=Path)
    p.add_argument("cutoff", type=date.fromisoformat)
    args = p.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        print(json.dumps(history(read_csv(args.picks), read_csv(args.results), args.cutoff),
                         ensure_ascii=False, indent=2))
    except (KeyError, OSError, TypeError, ValueError) as exc:
        p.error(str(exc))
