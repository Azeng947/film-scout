"""Evidence-based scheduling and prioritization for Film Scout 2.0. Offline only."""
from datetime import date, timedelta
from math import isfinite
from urllib.parse import urlsplit
import re

ROUTES = ("榜单趋势", "影星新闻", "高分冷门片", "新片档期", "同行爆款", "评论追问", "相似影片", "历史翻新")
WEIGHTS = {"需求": 20, "供需缺口": 20, "同类验证": 15, "升温": 10,
           "追问": 10, "场景": 10, "完整性": 10, "时机": 5}
ACTIONS = ("优先长版本", "优先剪辑", "换一幕", "提前储备", "先观察")
CHECKS = ("silent", "change", "payoff", "rights", "original")


def text(value):
    return isinstance(value, str) and bool(value.strip())


def positive(value):
    return type(value) in (int, float) and isfinite(value) and value > 0


def grade(value):
    if type(value) is not int or not 0 <= value <= 5:
        raise ValueError("评分必须是 0 至 5 的整数")
    return value


def fresh(obj, today, days=30):
    try:
        return 0 <= (today - date.fromisoformat(obj.get("date"))).days < days
    except (ValueError, TypeError):
        return False


def key(url):
    if not text(url):
        return None
    u = urlsplit(url)
    if u.scheme != "https" or u.hostname not in ("www.tiktok.com", "tiktok.com", "m.tiktok.com"):
        return None
    match = re.fullmatch(r"/@[^/]+/video/([0-9]+)/?", u.path)
    return match.group(1) if match else None


def competition(log, today, target_long):
    queries = log.get("queries", [])
    valid = (log.get("platform") == "TikTok" and log.get("complete") is True
             and fresh(log, today, 1) and log.get("checked") == [10, 10]
             and isinstance(queries, list) and len(queries) == 2 and all(map(text, queries))
             and len({q.strip().casefold() for q in queries}) == 2
             and isinstance(log.get("matches"), list))
    records, urls, duplicates = {}, {}, 0
    entries = log.get("matches") or []
    if len(entries) > 20:
        raise ValueError("抽样超过两组各十条")
    for item in entries:
        video = key(item.get("url"))
        seconds = item.get("seconds")
        try:
            age = (today - date.fromisoformat(item["published"])).days
        except (KeyError, ValueError, TypeError):
            age = -1
        if not video or age < 0 or not positive(seconds):
            valid = False
            continue
        if age >= 90:
            continue
        fields = ("scene", "same", "answers")
        if any(type(item.get(x)) is not bool for x in fields):
            valid = False
            continue
        scene, same, answers = (item[x] for x in fields)
        if same and not scene:
            valid = False
            continue
        # Transfer the same anonymous group key to mirrored uploads of one source edit.
        group = item.get("group")
        dedup = "group:" + group.strip() if text(group) else "video:" + video
        info = (scene, same, answers, seconds >= 60)
        source_key = (dedup, today - timedelta(days=age), scene, answers)
        if video in urls and urls[video] != source_key:
            valid = False
            continue
        urls[video] = source_key
        if dedup in records:
            duplicates += 1
            if records[dedup] != info:
                valid = False
            continue
        records[dedup] = info
    rows = list(records.values())
    short = {i for i, (scene, _, answer, long) in records.items() if scene and not answer and not long}
    stats = dict(complete=valid, film=len(rows), scene=sum(s for s, _, _, _ in rows),
                 same_edit=sum(k for _, k, _, _ in rows),
                 long_scene=sum(s and long for s, _, _, long in rows),
                 answered=sum(a for _, _, a, _ in rows),
                 substitutes=sum(a or (k and long == target_long) for _, k, a, long in rows),
                 short_unanswered=len(short), duplicates=duplicates)
    return stats, urls, short


def questions(log, today, urls, short, target_long):
    totals = dict(checked=0, followup=0, find_title=0, sources=0, short_sources=0)
    used = set()
    for row in log or []:
        origin = urls.get(key(row.get("url")))
        if not origin or not fresh(row, today, 30):
            continue
        clip, posted, scene, answered = origin
        if clip in used or not scene or answered or date.fromisoformat(row["date"]) < posted:
            continue
        if target_long and clip not in short:
            continue
        n, follow, lookup = (row.get(k, 0) for k in ("checked", "followup", "find_title"))
        if any(type(i) is not int or i < 0 for i in (n, follow, lookup)) or follow + lookup > n:
            raise ValueError("评论去重人数或分类合计有误")
        if not n:
            continue
        if follow and not text(row.get("question")):
            raise ValueError("有追问时请附具体问题，隐去用户名")
        used.add(clip)
        totals["checked"] += n
        totals["followup"] += follow
        totals["find_title"] += lookup
        totals["sources"] += int(follow > 0)
        totals["short_sources"] += int(follow > 0 and clip in short)
    n, follow = totals["checked"], totals["followup"]
    if not n:
        return None, totals
    score = sum(follow / n >= step for step in (0.01, 0.05, 0.10, 0.15, 0.25))
    if n < 20 or totals["sources"] < 2:
        score = min(2, score)
    return score, totals


def comparables(samples, today):
    known, ignored = {}, 0
    for x in samples or []:
        h, v = x.get("hours"), x.get("views")
        if not (fresh(x, today, 90) and text(x.get("source")) and text(x.get("film"))
                and text(x.get("account")) and x.get("market") == "US" and x.get("platform") == "TikTok"
                and x.get("organic") is True and positive(h) and h <= 24
                and type(v) is int and v >= 0 and (h == 24 or v >= 100000)):
            ignored += 1
            continue
        uid = key(x["source"]) or x["source"].strip()
        if uid in known:
            ignored += 1
            continue
        known[uid] = (x["film"].strip().casefold(), x["account"].strip().lstrip("@").casefold(), v >= 100000)
    hits = [x for x in known.values() if x[2]]
    films, accounts = len({x[0] for x in hits}), len({x[1] for x in hits})
    misses = len(known) - len(hits)
    score = None
    if known:
        score = min(5, 2 * int(bool(hits)) + int(films >= 2) + int(accounts >= 2)
                    + int(films >= 2 and accounts >= 2 and misses > 0))
        # A large set of misses should not score like a string of hits.
        if len(hits) * 4 < len(known):
            score = min(score, 2)
    return score, dict(hits=len(hits), misses=misses, hit_films=films,
                       hit_accounts=accounts, ignored=ignored)


def calendar(events, today):
    result = []
    for kind in ("theatrical", "streaming"):
        event = events.get(kind)
        if not event:
            continue
        if (not text(event.get("source")) or event.get("market") != "US" or
                not fresh({"date": event.get("checked")}, today, 1)):
            result.append(dict(kind=kind, stage="日期待复核"))
            continue
        try:
            release = date.fromisoformat(event.get("date"))
        except (TypeError, ValueError):
            result.append(dict(kind=kind, stage="日期待复核"))
            continue
        delta = (release - today).days
        stage = ("待排期" if delta > 14 else "登记档期" if delta > 7 else "准备关联片"
                 if delta > 0 else "复查需求与撞题" if delta >= -7 else "已过首周")
        result.append(dict(kind=kind, date=str(release), days=delta, stage=stage,
                           prepare=str(release - timedelta(days=7)), source=event["source"]))
    return result


def evidence(signal, today, days):
    if (text(signal.get("source")) and text(signal.get("proof")) and fresh(signal, today, days)
            and signal.get("score") is not None):
        return grade(signal["score"])
    return None


def assess(f, today):
    duration = f.get("seconds")
    if not positive(duration):
        raise ValueError(f["id"] + " 需填写拟剪时长 seconds")
    long = duration >= 60
    routes = f.get("routes")
    if not isinstance(routes, list) or not routes or any(x not in ROUTES for x in routes):
        raise ValueError("routes 需选择至少一种已定义的选题来源")
    d, trend, event = [f.get(x) or {} for x in ("demand", "trend", "timing")]
    demand = evidence(d, today, 30) if d.get("market") == "US" and d.get("platform") == "TikTok" else None
    growth = evidence(trend, today, 7) if trend.get("market") == "US" else None
    timing = evidence(event, today, 7)
    schedule = calendar(f.get("dates") or {}, today)
    news = f.get("news") or {}
    verified_news = (news.get("verified") is True and text(news.get("source"))
                     and text(news.get("work_question")) and fresh(news, today, 1))
    if "影星新闻" in routes and not verified_news:
        timing = None
    if "新片档期" in routes and not any("days" in e for e in schedule):
        timing = None
    audit, urls, short = competition(f.get("audit") or {}, today, long)
    q, comments = questions(f.get("comments"), today, urls, short, long)
    analog, peers = comparables(f.get("peers", []), today)
    # Only solutions to the same question and edits targeting the same viewing need compete.
    gap = max(0, 5 - 2 * audit["substitutes"]) if audit["complete"] else None
    checks = f.get("checks") or {}
    watched = f.get("viewed") is True
    scene = grade(f["conflict"]) if watched and f.get("conflict") is not None else None
    arc = grade(f["arc"]) if watched and f.get("arc") is not None else None
    grades = dict(zip(WEIGHTS, (demand, gap, analog, growth, q, scene, arc, timing)))
    points = {k: WEIGHTS[k] * v // 5 if v is not None else None for k, v in grades.items()}
    score = sum(v for v in points.values() if v is not None)
    coverage = sum(WEIGHTS[k] for k, v in points.items() if v is not None)
    missing = [k for k, v in grades.items() if v is None]
    blocked = [x for x in CHECKS if checks.get(x) is not True]
    failed = [x for x in blocked if checks.get(x) is False]
    if not watched:
        missing.append("原片实看")
    missing += blocked
    full = audit["complete"]
    ready = (watched and scene is not None and arc is not None and not blocked and full
             and demand is not None and demand >= 3 and scene >= 3 and arc >= 3)
    follow = (long and comments["short_sources"] >= 2 and q is not None and q >= 3
              and audit["long_scene"] <= 1 and audit["answered"] <= 1 and arc is not None and arc >= 4)
    reserve = any(1 <= e.get("days", 0) <= 14 for e in schedule)
    action = "先观察"
    if "影星新闻" in routes and not verified_news:
        reason = "新闻缺当天核实或没有引向作品的问题，去掉新闻后另评"
    elif checks.get("rights") is False:
        reason = "素材或音乐明确不可用，先换可用来源"
    elif f.get("future_source") is True:
        action = "提前储备" if reserve else "先观察"
        reason = "目标素材尚未可用，先查前作或原版，另建可剪方案"
    elif audit["substitutes"] >= 3 or f.get("old_saturated") is True:
        action, reason = "换一幕", "同一问题已有多个解答或旧爆款已覆盖，换场景再查"
    elif failed or (watched and ((scene is not None and scene < 2) or (arc is not None and arc < 2))):
        action, reason = "换一幕", "开剪检查或场景质量不达标，先换入点或场景"
    elif not ready:
        action = "提前储备" if reserve and not watched else "先观察"
        reason = "核查原片、发布条件、需求与供给，或补足场景依据"
    elif follow and score >= 65:
        action, reason = "优先长版本", "多条短版存在后续追问，完整答案少且本版能兑现"
    elif score >= 70 and gap >= 3 and (analog or 0) >= 3:
        action, reason = "优先剪辑", "多个可比来源支持首日潜力，直接替代版本少"
    elif reserve and "新片档期" in routes:
        action, reason = "提前储备", "保留关联片方案，临近上映或上线复查"
    else:
        reason = "当前证据不足以占用名额，核实同类首日数据或观众追问"
    return dict(action=action, reason=reason, score=score, coverage=coverage,
                total=score if coverage == 100 else None, points=points, missing=missing,
                audit=audit, comments=comments, peers=peers, calendar=schedule,
                routes=routes, seconds=duration, checks=checks, priority_test=action in ACTIONS[:2])


def evaluate(doc):
    today = date.fromisoformat(doc["date"])
    if doc.get("market", "US") != "US" or doc.get("platform", "TikTok") != "TikTok":
        raise ValueError("2.0 评分限定美区 TikTok，其他市场请按当地证据另评")
    capacity = doc.get("capacity", 5)
    if type(capacity) is not int or capacity < 0:
        raise ValueError("capacity 必须为非负整数")
    out = dict(version=2, date=str(today), capacity=capacity, ranked=[], research=[], excluded=[])
    seen = set(doc.get("history") or [])
    for f in doc["films"]:
        row = {k: f[k] for k in ("id", "film", "title", "scene", "format", "angle")}
        if not all(map(text, row.values())):
            raise ValueError("方案 ID、片源 ID、片名、场景、形式、切口均需填写")
        reason = f.get("hold") or ("本期或往期重复" if f["id"] in seen else "")
        if not text(f.get("source")):
            reason = reason or "缺少片源依据"
        if reason:
            out["excluded"].append(dict(row, reason=reason))
            continue
        seen.add(f["id"])
        try:
            row.update(assess(f, today))
        except (KeyError, ValueError, TypeError, AttributeError) as exc:
            out["excluded"].append(dict(row, reason="输入待纠正 " + str(exc)))
            continue
        out["ranked" if row["priority_test"] else "research"].append(row)
    out["ranked"].sort(key=lambda x: (-x["score"], -x["coverage"], -x["points"]["供需缺口"], x["id"]))
    out["research"].sort(key=lambda x: (ACTIONS.index(x["action"]), -x["score"], x["id"]))
    selected = {}
    for row in out["ranked"]:
        if len(selected) < capacity:
            selected.setdefault(row["film"], row["id"])
    out["shortlist"] = list(selected.values())
    out["vacant"] = max(0, capacity - len(selected))
    return out
