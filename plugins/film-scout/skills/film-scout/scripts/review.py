"""Compare a TikTok post to a matched set of earlier posts. No network access."""
import argparse
import csv
import json
import math
import sys
from datetime import date
from pathlib import Path
from statistics import median


def number(row, key, optional=False):
    value = row.get(key, "")
    if optional and not value:
        return None
    n = float(value)
    if not math.isfinite(n) or n < 0:
        raise ValueError(f"{row['id']} 的 {key} 需要非负数字")
    return n


def metrics(row):
    views, length = number(row, "views"), number(row, "seconds")
    if length == 0:
        raise ValueError("视频时长必须大于 0")
    watch = number(row, "avg_watch_seconds", True)
    shares = number(row, "shares", True)
    finished = number(row, "completion_pct", True)
    if finished is not None and finished > 100:
        raise ValueError("completion_pct 应为 0 到 100")
    return dict(views=views,
                avg_watch_pct=100 * watch / length if watch is not None else None,
                completion_pct=finished,
                shares_per_1000=1000 * shares / views if shares is not None and views else None)


def compare(rows, target, market="US"):
    index = {r["id"]: r for r in rows}
    if len(index) != len(rows) or "" in index:
        raise ValueError("请确保每行 ID 非空且唯一")
    t = index[target]
    if t["status"] != "organic" or t["market"] != market:
        raise ValueError("仅比较同一统计口径的自然流量样本")
    if not t["format"] or not t["account"] or number(t, "hours") == 0:
        raise ValueError("请填写账号、形式和观察小时数")
    when = date.fromisoformat(t["date"])
    peers = []
    for r in rows:
        if any(r[k] != t[k] for k in ("account", "market", "format", "status")):
            continue
        days = (when - date.fromisoformat(r["date"])).days
        if not 1 <= days <= 90 or number(r, "hours") != number(t, "hours"):
            continue
        if abs(number(r, "seconds") - number(t, "seconds")) <= 0.2 * number(t, "seconds"):
            peers.append(r)
    peers = sorted(peers, key=lambda r: r["date"], reverse=True)[:20]
    out = dict(id=target, count=len(peers), peers=[p["id"] for p in peers], metrics={})
    data = [metrics(x) for x in peers]
    for key, value in metrics(t).items():
        vals = [d[key] for d in data if d[key] is not None]
        base = median(vals) if len(vals) >= 5 else None
        ratio = value / base if value is not None and base else None
        out["metrics"][key] = dict(current=value, n=len(vals), median=base,
                                   multiple=round(ratio, 3) if ratio is not None else None)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="对比同账号、同形式、近似时长的往期中位数")
    p.add_argument("csv", type=Path)
    p.add_argument("target")
    p.add_argument("--market", choices=["US", "account"], default="US")
    args = p.parse_args()
    try:
        with args.csv.open(encoding="utf-8-sig", newline="") as file:
            report = compare(list(csv.DictReader(file)), args.target, args.market)
    except (KeyError, TypeError, ValueError, OSError) as exc:
        p.error(str(exc))
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
