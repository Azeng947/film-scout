"""Evaluate a precommitted selection batch against a team's own comparator."""
import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path
from review import compare, number


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as fp:
        return list(csv.DictReader(fp))


def summarize(batch, picks, results, hours=24, multiple=3, threshold=100000, market="account"):
    if hours <= 0 or not 0 < multiple < float("inf") or threshold <= 0:
        raise ValueError("统计时点和爆款门槛必须为正")
    selected = [p for p in picks if p["batch"] == batch and p["group"] in ("scout", "control")]
    if not selected:
        raise ValueError("未找到指定批次的主选或对照")
    films, keys = set(), set()
    for p in selected:
        if not p["film"] or not p["pick_id"] or p["film"] in films or p["pick_id"] in keys:
            raise ValueError("每批每片只预登记一个首测，片源和派片 ID 不能重复或为空")
        films.add(p["film"])
        keys.add(p["pick_id"])
    if any(sum(p["pick_id"] == key for p in picks) != 1 for key in keys):
        raise ValueError("派片 pick_id 需要跨批唯一")
    available = [r for r in results if r["market"] == market]
    by_post = {}
    for r in available:
        if not r["id"] or not number(r, "hours") or not number(r, "views").is_integer():
            raise ValueError("视频 ID 不能留空，小时为正，播放量需为整数")
        identity = tuple(r[x] for x in ("account", "date", "pick_id", "first", "format"))
        if by_post.setdefault(r["id"], identity) != identity:
            raise ValueError("同一视频不同快照归属不一致")
    snapshots = [r for r in available if number(r, "hours") <= hours]
    rows = [r for r in snapshots if number(r, "hours") == hours]
    if len({(r["id"], number(r, "hours")) for r in snapshots}) != len(snapshots):
        raise ValueError("同一视频的同一时点重复记录")
    for key in keys:
        first_ids = {r["id"] for r in available if r["pick_id"] == key and r["first"] == "1"}
        if len(first_ids) > 1:
            raise ValueError(f"{key} 有多个首测视频")
    if len({r["id"] for r in rows}) != len(rows) or any(not r["id"] for r in rows):
        raise ValueError("结果 ID 为空或重复")
    report = dict(batch=batch, hours=hours, multiple=multiple, threshold=threshold, market=market)
    report["primary_metric"] = "absolute"
    def observed(r):
        if not r["id"]:
            raise ValueError("视频 ID 为空")
        return r["status"] == "organic" and (number(r, "hours") == hours or number(r, "views") >= threshold)

    def group_rates(details, field):
        groups = {}
        for record in details:
            label = record[field] or "未记录"
            part = groups.setdefault(label, dict(assigned=0, eligible=0, hits=0))
            part["assigned"] += 1
            if "absolute" in record:
                part["eligible"] += 1
                part["hits"] += int(record["absolute"])
        for part in groups.values():
            n = part["eligible"]
            part.update(missing=part["assigned"] - n, low_sample=n < 5,
                        rate_pct=round(100 * part["hits"] / n, 2) if n else None)
        return groups

    for group in ("scout", "control"):
        assigned = [p for p in selected if p["group"] == group]
        details = []
        for p in assigned:
            item = dict(pick_id=p["pick_id"], film=p["film"], route=p.get("route", ""),
                        decision=p.get("decision", ""), version=p.get("version", ""))
            details.append(item)
            tests = [r for r in snapshots if r["pick_id"] == p["pick_id"] and r["first"] == "1"]
            tests.sort(key=lambda r: number(r, "hours"), reverse=True)
            late = [r for r in available if r["pick_id"] == p["pick_id"] and r["first"] == "1"
                    and number(r, "hours") > hours]
            if not tests:
                item["pending"] = "已过窗口，缺首日证据" if late else "无首测记录"
                continue
            t = tests[0]
            item["length"] = "长版" if number(t, "seconds") >= 60 else "短版"
            if any(r["status"] != "organic" for r in tests):
                item["pending"] = "非自然流量或状态异常"
                continue
            early = [r for r in tests if number(r, "views") >= threshold]
            if date.fromisoformat(p["decision_date"]) > date.fromisoformat(t["date"]):
                raise ValueError("登记日晚于发布日期，不能用于前瞻验证")
            if early:
                item["first_confirmed_hour"] = min(number(r, "hours") for r in early)
            if number(t, "hours") < hours:
                if early:
                    item.update(absolute=True, views=number(t, "views"))
                else:
                    item["pending"] = "已过窗口，缺首日证据" if late else "只有窗口内的早期快照"
                continue
            if not early and any(number(r, "views") >= threshold for r in late):
                item["late_hit"] = True
            if t["format"] != p["format"] or t["account"] != p["account"]:
                item["deviation"] = "实际账号或形式与派片不同"
            peers = [r for r in rows if r["pick_id"] not in keys] + [t]
            stats = compare(peers, t["id"], market)["metrics"]["views"]
            item.update(views=stats["current"], median=stats["median"], n=stats["n"],
                        absolute=bool(early))
            if stats["median"]:
                item["relative"] = stats["current"] >= multiple * stats["median"]
        counts = {}
        for kind in ("relative", "absolute"):
            flags = [r[kind] for r in details if kind in r]
            counts[kind] = dict(hits=sum(flags), eligible=len(flags), missing=len(details)-len(flags),
                                rate_pct=round(100 * sum(flags)/len(flags), 2) if flags else None)
        group_keys = {p["pick_id"] for p in assigned}
        all_rows = [r for r in snapshots if r["pick_id"] in group_keys]
        invalid = {r["id"] for r in all_rows if r["status"] != "organic"}
        eligible = {r["id"] for r in all_rows if r["id"] not in invalid and observed(r)}
        hits = {r["id"] for r in all_rows if r["id"] in eligible and number(r, "views") >= threshold}
        all_posts = dict(hits=len(hits), eligible=len(eligible),
                         rate_pct=round(100 * len(hits)/len(eligible), 2) if eligible else None)
        covered = counts["absolute"]["eligible"]
        coverage = round(100 * covered / len(details), 2) if details else None
        report[group] = dict(assigned=len(details), coverage_pct=coverage,
                             details=details, all_posts=all_posts, by_route=group_rates(details, "route"),
                             by_decision=group_rates(details, "decision"),
                             by_version=group_rates(details, "version"),
                             by_length=group_rates([i for i in details if "length" in i], "length"), **counts)
    report["difference_pp"] = {}
    for kind in ("relative", "absolute", "all_posts"):
        a, b = [report[group][kind] for group in ("scout", "control")]
        report["difference_pp"][kind] = (round(100 * (a["hits"]/a["eligible"] - b["hits"]/b["eligible"]), 2)
                                          if a["eligible"] and b["eligible"] else None)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="比较每批主选与团队原方法的首测命中率")
    p.add_argument("picks", type=Path)
    p.add_argument("results", type=Path)
    p.add_argument("batch")
    p.add_argument("--hours", type=int, default=24)
    p.add_argument("--multiple", type=float, default=3)
    p.add_argument("--threshold", type=int, default=100000)
    p.add_argument("--market", choices=["US", "account"], default="account")
    args = p.parse_args()
    try:
        report = summarize(args.batch, read_csv(args.picks), read_csv(args.results), args.hours,
                           args.multiple, args.threshold, args.market)
    except (KeyError, TypeError, ValueError, OSError) as exc:
        p.error(str(exc))
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
