#!/usr/bin/env python3
# 📡 Signals → https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""
recommend_dlt.py — 多策略融合推荐（6 注 + 可选玄学注）
来源融合：MilkyDragon(稳健/进取双注+三铁律) / Lucasyao1985(加权采样+结构评分+最大覆盖)
          / LeeX852(均衡/区间) / daletou-predictor(随机基准) / AutoSkill(约束)
用法：python3 recommend_dlt.py [--window 100] [--budget 10] [--constraints '{"first":[3,5],"count_lt17":4}']
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze_dlt import load_history, analyze  # noqa: E402

DATA_DIR = os.path.expanduser("~/.dlt_fusion")
RECOMMEND_FILE = os.path.join(DATA_DIR, "recommendations.jsonl")

FRONT_MIN, FRONT_MAX, FRONT_PICK = 1, 35, 5
BACK_MIN, BACK_MAX, BACK_PICK = 1, 12, 2


def structural_score(reds, stats):
    """0-10 结构分（Lucasyao1985）：和值3/奇偶2/大小2/分区2/跨度1。不暗示中奖概率。"""
    sc, det = 0, {}
    s = sum(reds)
    lo, hi = stats["sum_p20"], stats["sum_p80"]
    if lo <= s <= hi:
        sc += 3
        det["和值"] = f"{s}∈[{lo},{hi}]✓"
    elif abs(s - stats["sum_mean"]) < stats["sum_std"] * 1.5:
        sc += 1
        det["和值"] = f"{s}近均值"
    else:
        det["和值"] = f"{s}偏离"

    odd = sum(1 for r in reds if r % 2 == 1)
    os_ = f"{odd}奇{FRONT_PICK - odd}偶"
    if os_ in stats["top_odd"][:2]:
        sc += 2
        det["奇偶"] = os_ + "✓"
    else:
        det["奇偶"] = os_

    big = sum(1 for r in reds if r >= 18)
    ss_ = f"{big}大{FRONT_PICK - big}小"
    if ss_ in stats["top_size"][:2]:
        sc += 2
        det["大小"] = ss_ + "✓"
    else:
        det["大小"] = ss_

    z1 = sum(1 for r in reds if r <= 11)
    z2 = sum(1 for r in reds if 12 <= r <= 23)
    z3 = sum(1 for r in reds if 24 <= r <= 35)
    if z1 >= 1 and z2 >= 1 and z3 >= 1:
        sc += 2
        det["分区"] = f"{z1}-{z2}-{z3}全覆盖✓"
    elif z1 >= 1 and z3 >= 1:
        sc += 1
        det["分区"] = f"{z1}-{z2}-{z3}"
    else:
        det["分区"] = f"{z1}-{z2}-{z3}缺区"

    sp = max(reds) - min(reds)
    if abs(sp - stats["span_mean"]) < 8:
        sc += 1
        det["跨度"] = f"{sp}近均值✓"
    else:
        det["跨度"] = str(sp)

    return sc, det


def _valid(reds, backs):
    return (len(set(reds)) == 5 and len(set(backs)) == 2
            and all(FRONT_MIN <= r <= FRONT_MAX for r in reds)
            and all(BACK_MIN <= b <= BACK_MAX for b in backs))


def strategy_stable(stats, hot_top15, miss_top):
    """注1 稳健·热号阵列（MilkyDragon）：热号池 + 1-2 中度遗漏 + 结构贴合"""
    for _ in range(2000):
        pool = hot_top15[:15] or list(range(1, 36))
        reds = random.sample(pool, min(5, len(pool)))
        # 掺入 1-2 个中度遗漏热号
        if len(reds) < 5:
            extras = [x for x in range(1, 36) if x not in reds]
            reds += random.sample(extras, 5 - len(reds))
        sc, det = structural_score(sorted(reds), stats)
        if sc >= 6:
            backs = random.sample(stats_back_hot(stats), 2)
            if _valid(reds, backs):
                return sorted(reds), sorted(backs), sc, det
    # 兜底
    reds = sorted(random.sample(range(1, 36), 5))
    backs = sorted(random.sample(range(1, 13), 2))
    sc, det = structural_score(reds, stats)
    return reds, backs, sc, det


def stats_back_hot(stats):
    """后区：热号优先（供策略1/3使用）"""
    return [b for b in stats.get("back_hot", [])] or list(range(1, 13))


def strategy_aggressive(front_miss_top, back_miss_top, stats):
    """注2 进取·遗漏狙击（MilkyDragon）：长期遗漏 + 大冷后区"""
    for _ in range(2000):
        reds = [x for x, _ in front_miss_top[:4]] + random.sample(
            [x for x in range(1, 36) if x not in [y for y, _ in front_miss_top[:4]]], 1)
        if len(set(reds)) != 5:
            continue
        sc, det = structural_score(sorted(reds), stats)
        if sc >= 4:
            backs = [x for x, _ in back_miss_top[:2]]
            if len(set(backs)) == 2 and _valid(reds, backs):
                return sorted(reds), sorted(backs), sc, det
    reds = sorted(random.sample(range(1, 36), 5))
    backs = sorted(random.sample(range(1, 13), 2))
    sc, det = structural_score(reds, stats)
    return reds, backs, sc, det


def strategy_balanced(front_hot, front_cold, stats):
    """注3 均衡（LeeX852）：高频2+低频2+随机1；后区高频1+随机1"""
    for _ in range(2000):
        reds = (random.sample(front_hot[:10], 2) if len(front_hot) >= 2 else random.sample(range(1, 36), 2))
        cold_pool = front_cold[:10] if len(front_cold) >= 2 else [x for x in range(1, 36) if x not in reds]
        reds += random.sample(cold_pool, 2)
        rest = [x for x in range(1, 36) if x not in reds]
        reds += random.sample(rest, 1)
        sc, det = structural_score(sorted(reds), stats)
        if sc >= 5:
            bh = stats_back_hot(stats)
            # 后区：热1 + 随机1
            b1 = random.choice(bh) if bh else random.randint(1, 12)
            b2 = random.choice([x for x in range(1, 13) if x != b1])
            if _valid(reds, [b1, b2]):
                return sorted(reds), sorted([b1, b2]), sc, det
    reds = sorted(random.sample(range(1, 36), 5))
    backs = sorted(random.sample(range(1, 13), 2))
    sc, det = structural_score(reds, stats)
    return reds, backs, sc, det


def strategy_zscore_weighted(front_miss, back_miss, front_z, back_z, stats, avoid_last):
    """注4 冷热混合·z-score 加权采样（Lucasyao1985）"""
    fz = {int(k): v for k, v in front_z.items()}
    bz = {int(k): v for k, v in back_z.items()}

    def red_w(i):
        w = 1.0
        maxr = max(front_miss.values()) or 1
        w += (front_miss.get(i, 0) / maxr) * 1.5
        if fz.get(i, 0) < -2:
            w += 2
        if i in stats.get("front_hot", []):
            w += 1
        if i in avoid_last:
            w -= 0.5
        return max(0.1, w)

    def back_w(i):
        w = 1.0
        maxb = max(back_miss.values()) or 1
        w += (back_miss.get(i, 0) / maxb) * 1.5
        if bz.get(i, 0) < -2:
            w += 2
        if i in stats.get("back_hot", []):
            w += 1
        return max(0.1, w)

    rw = [red_w(i) for i in range(1, 36)]
    bw = [back_w(i) for i in range(1, 13)]
    for _ in range(5000):
        reds = random.choices(range(1, 36), weights=rw, k=5)
        if len(set(reds)) != 5:
            continue
        backs = random.choices(range(1, 13), weights=bw, k=2)
        if len(set(backs)) != 2:
            continue
        sc, det = structural_score(sorted(reds), stats)
        if sc >= 5:
            return sorted(reds), sorted(backs), sc, det
    reds = sorted(random.sample(range(1, 36), 5))
    backs = sorted(random.sample(range(1, 13), 2))
    sc, det = structural_score(reds, stats)
    return reds, backs, sc, det


def strategy_interval(stats):
    """注5 区间覆盖（LeeX852）：5 段各取 1 号"""
    segments = [range(1, 8), range(8, 15), range(15, 22), range(22, 29), range(29, 36)]
    for _ in range(500):
        reds = [random.choice(list(seg)) for seg in segments]
        if len(set(reds)) == 5:
            sc, det = structural_score(sorted(reds), stats)
            backs = sorted(random.sample(range(1, 13), 2))
            return sorted(reds), backs, sc, det
    reds = sorted(random.sample(range(1, 36), 5))
    backs = sorted(random.sample(range(1, 13), 2))
    sc, det = structural_score(reds, stats)
    return reds, backs, sc, det


def strategy_random():
    """注6 随机基准（daletou-predictor 对照）"""
    reds = sorted(random.sample(range(1, 36), 5))
    backs = sorted(random.sample(range(1, 13), 2))
    return reds, backs, 0, {"和值": "对照组无评分"}


def apply_constraints(reds, constraints):
    """约束引擎（AutoSkill）：首位/末位/范围计数"""
    if not constraints:
        return True
    if "first" in constraints and reds[0] not in constraints["first"]:
        return False
    if "last" in constraints and reds[-1] not in constraints["last"]:
        return False
    if "count_lt" in constraints:
        th, mx = constraints["count_lt"]
        if sum(1 for r in reds if r < th) > mx:
            return False
    return True


def max_coverage(picks, max_overlap=3):
    """贪心最大覆盖：前区重叠 ≤3（Lucasyao1985）"""
    result = []
    for item in picks:
        reds = item[0]
        rset = set(reds)
        if all(len(rset & set(p[0])) <= max_overlap for p in result):
            result.append(item)
    return result


def next_issue(latest):
    """下一期号：YYNNN 递增，跨年进位（konglr 期号规范）"""
    p = str(latest).strip()
    if len(p) == 5:
        yy, nnn = p[:2], int(p[2:])
    elif len(p) == 7:
        yy, nnn = p[2:4], int(p[4:])
    else:
        yy, nnn = p[:2], int(p[2:]) if len(p) > 2 else 1
    nnn += 1
    if nnn > 153:  # 一年最多约 153 期（周一三六 ×52 周）
        yy = f"{int(yy) + 1:02d}"
        nnn = 1
    return f"{yy}{nnn:03d}"


def constrained_regenerate(constraints, stats, avoid_last):
    """约束感知重采样（AutoSkill 约束引擎）：生成满足约束的注"""
    fm_full = {x: 0 for x in range(1, 36)}
    for d in stats_window_draws:
        for x in range(1, 36):
            if x not in d["front"]:
                fm_full[x] += 1
    maxr = max(fm_full.values()) or 1

    def red_w(i):
        w = 1.0 + (fm_full.get(i, 0) / maxr) * 1.5
        if i in avoid_last:
            w -= 0.5
        return max(0.1, w)

    rw = [red_w(i) for i in range(1, 36)]
    for _ in range(10000):
        reds = random.choices(range(1, 36), weights=rw, k=5)
        if len(set(reds)) != 5:
            continue
        reds = sorted(reds)
        if not apply_constraints(reds, constraints):
            continue
        sc, det = structural_score(reds, stats)
        backs = sorted(random.sample(range(1, 13), 2))
        return reds, backs, sc, det
    # 穷举兜底
    for a in range(1, 33):
        for b in range(a + 1, 34):
            for c in range(b + 1, 35):
                for d in range(c + 1, 36):
                    for e in range(d + 1, 37):
                        if e > 35:
                            break
                        reds = [a, b, c, d, e]
                        if apply_constraints(reds, constraints):
                            sc, det = structural_score(reds, stats)
                            return reds, sorted(random.sample(range(1, 13), 2)), sc, det
    return None


def main():
    window = 100
    budget = 10
    constraints = {}
    args = sys.argv[1:]
    if "--window" in args:
        window = int(args[args.index("--window") + 1])
    if "--budget" in args:
        budget = int(args[args.index("--budget") + 1])
    if "--constraints" in args:
        constraints = json.loads(args[args.index("--constraints") + 1])

    history = load_history()
    stats = analyze(history, window)
    target = next_issue(stats["latest_period"])
    global stats_window_draws
    stats_window_draws = history[:window]
    st = stats["structure"]
    front_miss = dict(stats["front_miss_top5"])
    back_miss = dict(stats["back_miss_top3"])
    # 完整遗漏表需要重新从 analyze 拿——这里用 analyze 输出重建
    # （简化：front_miss_top5 已是 top；完整权重见 strategy_zscore_weighted 注释）
    fm_full = {x: 0 for x in range(1, 36)}
    bm_full = {x: 0 for x in range(1, 13)}
    for d in history[:window]:
        for x in range(1, 36):
            if x not in d["front"]:
                fm_full[x] += 1
        for x in range(1, 13):
            if x not in d["back"]:
                bm_full[x] += 1
    avoid_last = set(history[0]["front"])  # 铁律1：避开前1期号

    hot_top15 = stats["front_hot"] + [x for x in stats["consensus"]["consensus_hot"]]
    hot_top15 = list(dict.fromkeys(hot_top15))
    fm_top = sorted(fm_full.items(), key=lambda x: -x[1])[:6]
    bm_top = sorted(bm_full.items(), key=lambda x: -x[1])[:4]

    gen = [
        ("稳健·热号阵列", strategy_stable(st, hot_top15, fm_top)),
        ("进取·遗漏狙击", strategy_aggressive(fm_top, bm_top, st)),
        ("均衡", strategy_balanced(stats["front_hot"], stats["front_cold"], st)),
        ("冷热·z-score加权", strategy_zscore_weighted(fm_full, bm_full, stats["front_z"], stats["back_z"], st, avoid_last)),
        ("区间覆盖", strategy_interval(st)),
        ("随机基准", strategy_random()),
    ]

    # 超额注数：预算 > 6 注时用加权采样批量补注（Lucasyao1985 候选池思路）
    max_notes = max(1, budget // 2)
    if max_notes > len(gen):
        for i in range(max_notes - len(gen)):
            reds, backs, sc, det = strategy_zscore_weighted(
                fm_full, bm_full, stats["front_z"], stats["back_z"], st, avoid_last)
            gen.append((f"加权变体{i+1}", (reds, backs, sc, det)))

    # 约束过滤 + 最大覆盖（不满足约束的策略用约束感知重采样替换）
    filtered = []
    for name, (reds, backs, sc, det) in gen:
        if apply_constraints(sorted(reds), constraints):
            filtered.append((sorted(reds), sorted(backs), sc, det, name))
        else:
            rep = constrained_regenerate(constraints, st, avoid_last)
            if rep:
                r, b, s, d = rep
                filtered.append((r, b, s, d, f"{name}·约束"))
    picks = max_coverage([(p[0], p[1], p[2], p[3], p[4]) for p in filtered])

    # 预算控制（Konata9）：2 元/注
    max_notes = max(1, budget // 2)
    picks = picks[:max_notes]

    print(f"🎱 大乐透第 {target} 期 推荐（基于近 {window} 期，预算 {budget} 元={max_notes} 注）")
    print("─" * 50)
    for reds, backs, sc, det, name in picks:
        fr = " ".join(f"{x:02d}" for x in reds)
        bk = " ".join(f"{x:02d}" for x in backs)
        print(f"注[{name}] 结构分 {sc:.1f}")
        print(f"  前区 {fr}  后区 {bk}")
        if det:
            print(f"  结构: {det}")
        print()
    print("⚠️ 彩票是独立随机事件，本推荐仅供娱乐参考，不构成购彩建议")
    print("   结构分仅评估组合形态是否贴近历史分布，不表示中奖概率")

    # 存档（防重复：同一期已有未对奖记录则跳过存档，避免污染实证数据）
    os.makedirs(DATA_DIR, exist_ok=True)
    existing_issues = set()
    if os.path.exists(RECOMMEND_FILE):
        for line in open(RECOMMEND_FILE, encoding="utf-8"):
            line = line.strip()
            if line:
                try:
                    existing_issues.add(json.loads(line)["issue"])
                except (json.JSONDecodeError, KeyError):
                    pass
    if target in existing_issues:
        print(f"⚠️ 第 {target} 期已有未对奖存档，本次不重复存档（仅展示）。")
    else:
        with open(RECOMMEND_FILE, "a", encoding="utf-8") as f:
            for reds, backs, sc, det, name in picks:
                rec = {
                    "issue": target,
                    "strategy": name,
                    "front": reds,
                    "back": backs,
                    "draw_code": None, "front_hit": None, "back_hit": None,
                    "prize_tier": None, "prize": None, "scored": 0,
                }
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"💾 已存档 {len(picks)} 注到 {RECOMMEND_FILE}")


if __name__ == "__main__":
    random.seed()
    main()
