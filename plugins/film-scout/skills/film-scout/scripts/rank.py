"""Film Scout 2.0 decision engine and backward-compatible 1.0 replay. Python 3.10+."""
import argparse
import json
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit, parse_qs


def string(x):
    return isinstance(x, str) and bool(x.strip())


def unit(x):
    if type(x) is not int or not 0 <= x <= 5:
        raise ValueError("分项只接受 0 到 5 的整数")
    return x


def age(value, today):
    try:
        return (today - date.fromisoformat(value)).days
    except (ValueError, TypeError):
        return -1


def video_key(url):
    if not string(url):
        return ""
    u = urlsplit(url)
    host = (u.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    path = u.path.strip("/")
    if u.scheme not in ("http", "https") or not host or not path:
        return ""
    if host in ("youtube.com", "youtu.be"):
        if host == "youtu.be" or path.startswith(("shorts/", "embed/", "live/")):
            ident = path.split("/")[-1]
        else:
            ident = parse_qs(u.query).get("v", [""])[0]
        return "yt:" + ident if ident else ""
    if host == "tiktok.com":
        return "tt:" + path.split("/video/")[-1] if "/video/" in path else ""
    return host + "/" + path


def sample(a, today, window, platform):
    queries, checked = a.get("queries", []), a.get("checked", [])
    complete = (a.get("complete") is True and isinstance(queries, list)
                and len(queries) == 2 and all(map(string, queries))
                and queries[0].strip().casefold() != queries[1].strip().casefold()
                and checked == [10, 10] and "matches" in a)
    complete = complete and a.get("platform") == platform and a.get("date") == today.isoformat()
    matches = {}
    for item in a.get("matches", []):
        key = video_key(item.get("url"))
        days = age(item.get("published"), today)
        if (not key or days < 0 or type(item.get("same")) is not bool
                or (platform.casefold() == "tiktok" and not key.startswith("tt:"))):
            complete = False
            continue
        if days >= window:
            continue
        matches[key] = matches.get(key, False) or item["same"]
    n, k = len(matches), sum(matches.values())
    if n > 20:
        raise ValueError("同片去重数超过两次各 10 个结果的范围")
    gap = max(0, 5 - n // 3 - k) if complete else None
    return n, k, gap


def replay_v1(doc):
    today = date.fromisoformat(doc["date"])
    window = doc.get("window_days", 90)
    demand_window = doc.get("demand_days", 30)
    if any(type(x) is not int or x < 1 for x in (window, demand_window)):
        raise ValueError("观察天数必须是正整数")
    platform, market = doc.get("platform", "TikTok"), doc.get("market", "US")
    if not string(platform) or not string(market):
        raise ValueError("平台或地区为空")
    out = dict(date=doc["date"], platform=platform)
    out.update(market=market, window_days=window, demand_days=demand_window,
               ranked=[], research=[], excluded=[])
    seen = set(doc.get("history", []))
    for f in doc["films"]:
        uid = f["id"]
        if not string(uid) or not string(f["title"]):
            raise ValueError("影片需要稳定 ID 和片名")
        row = dict(id=uid, title=f["title"], film=f["film"], format=f["format"], angle=f["angle"])
        if not all(string(row[k]) for k in ("film", "format", "angle")):
            raise ValueError("请注明片源 ID、形式和切口")
        reason = f.get("hold") or ("往期或本期重复" if uid in seen else "")
        if not string(f.get("source")):
            reason = reason or "缺少身份或剧情来源"
        if reason:
            out["excluded"].append(dict(row, reason=reason))
            continue
        seen.add(uid)
        creative = f["creative"]
        if not isinstance(creative, list) or len(creative) != 6:
            raise ValueError(f"{uid} 的 creative 需提供六个分项")
        parts = [unit(x) * w for x, w in zip(creative, (3, 2, 3, 2, 2, 2))]
        d = f.get("demand") or {}
        demand = None
        if (d.get("market") == market and d.get("platform") == platform
                and string(d.get("source")) and string(d.get("proof"))
                and 0 <= age(d.get("date"), today) < demand_window and d.get("score") is not None):
            # Require distinct, documented day-one hits for grades above 3.
            examples = d.get("day1", [])
            hits, misses = set(), set()
            for e in examples:
                h, v = e.get("hours"), e.get("views")
                if (not string(e.get("film")) or not string(e.get("source"))
                        or type(h) not in (int, float) or not 0 < h <= 24
                        or type(v) is not int or v < 0):
                    continue
                if v >= 100000:
                    hits.add(e["film"])
                elif h == 24:
                    misses.add(e["film"])
            cap = 5 if len(hits) >= 2 and misses else (4 if hits else 3)
            demand = 3 * min(unit(d["score"]), cap)
            row.update(verified_hit_films=len(hits), observed_miss_films=len(misses))
        n, k, gap = sample(f.get("audit") or {}, today, window, platform)
        space = 3 * gap if gap is not None else None
        row.update(creative_points=parts, content=sum(parts), demand=demand, space=space,
                   observed_n=n, observed_k=k, total=None)
        missing = []
        if f.get("viewed") is not True:
            missing.append("实看原片或试剪")
        if demand is None:
            missing.append("目标市场近期需求")
        if gap is None:
            missing.append("完整同题抽样")
        needs_work = min(creative[0], creative[2], creative[3], creative[5]) < 2 or k >= 3
        if missing:
            action = "改切口再核" if needs_work else "待验证"
            out["research"].append(dict(row, missing=missing, action=action))
        else:
            row["total"] = row["content"] + demand + space
            if needs_work or row["total"] < 60:
                row["action"] = "改切口"
            elif row["total"] >= 80 and demand >= 12 and space >= 6:
                row["action"] = "优先试剪"
            else:
                row["action"] = "小样验证"
            out["ranked"].append(row)
    order = {"优先试剪": 0, "小样验证": 1, "改切口": 2}
    out["ranked"].sort(key=lambda r: (order[r["action"]], -r["total"], -r["space"], r["id"]))
    out["research"].sort(key=lambda r: (r["action"] != "待验证", -r["content"], r["id"]))
    picks = {}
    for item in out["ranked"]:
        if item["action"] != "改切口":
            picks.setdefault(item["film"], item["id"])
    out["shortlist"] = list(picks.values())
    return out


def rank(doc):
    version = doc.get("version")
    if version == 2:
        from opportunities import evaluate
        return evaluate(doc)
    if version not in (None, 1) or any("scene" in f or "routes" in f for f in doc["films"]):
        raise ValueError("新版输入请在顶层写入 version 为数字 2")
    result = replay_v1(doc)
    result["version"] = 1
    result["notice"] = "历史回放，使用旧规则。新派片请按 references/scoring.md 填 version 2。"
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="复算选片优先级，向标准输出写 JSON")
    p.add_argument("input", type=Path)
    try:
        result = rank(json.loads(p.parse_args().input.read_text(encoding="utf-8-sig")))
    except (OSError, KeyError, ValueError, TypeError, AttributeError) as exc:
        p.error(str(exc))
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
