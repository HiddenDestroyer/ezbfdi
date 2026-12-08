#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
recommend_ssq.py — 双色球多策略融合推荐（融合自 MilkyDragon / Lucasyao1985 / LeeX852 / ma-pony）
- 红球 1-33 选 6（不重复）；蓝球 1-16 选 1
- 理论频率：红 6/33≈18.2%，蓝 1/16=6.25%
- 6 策略：稳健热号 / 进取遗漏狙击 / 均衡 / 冷热z-score加权 / 区间覆盖 / 随机基准
- 结构评分（0-10）+ 贪心最大覆盖 + 预算管理 + 三铁律
用法：python3 recommend_ssq.py [--window 100] [--budget 20]
"""
import json
import math
import os
import random
import statistics
import sys

DATA_DIR = os.path.expanduser("~/.ssq_fusion")
HISTORY_FILE = os.path.join(DATA_DIR, "history.json")
RECOMMEND_FILE = os.path.join(DATA_DIR, "recommendations.jsonl")

RED_MIN, RED_MAX, RED_PICK = 1, 33, 6
BLUE_MIN, BLUE_MAX = 1, 16
PRIMES = {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31}


def load_history():
    if not os.path.exists(HISTORY_FILE):
        print("❌ 无本地数据，先运行 fetch_ssq.py", file=sys.stderr)
        sys.exit(1)
    with open(HISTORY_FILE, encoding="utf-8") as f:
        return json.load(f)


def next_issue(latest):
    """福彩 7 位期号 YYYYNNN 递增，全年约 156 期跨年进位"""
    yy, nnn = int(latest[:4]), int(latest[4:])
    nnn += 1
    if nnn > 156:
        yy += 1
        nnn = 1
    return f"{yy}{nnn:03d}"


def compute_stats(data):
    """全维度统计（红球/蓝球分离）"""
    n = len(data)
    red_freq = {i: 0 for i in range(RED_MIN, RED_MAX + 1)}
    blue_freq = {i: 0 for i in range(BLUE_MIN, BLUE_MAX + 1)}
    red_miss = {i: 0 for i in range(RED_MIN, RED_MAX + 1)}
    blue_miss = {i: 0 for i in range(BLUE_MIN, BLUE_MAX + 1)}
    sums, spans, odd_cnt, size_cnt = [], [], {}, {}

    for d in data:
        r = d["red"]
        for x in r:
            red_freq[x] += 1
        blue_freq[d["blue"]] += 1
        for i in range(RED_MIN, RED_MAX + 1):
            if i not in r:
                red_miss[i] += 1
        for i in range(BLUE_MIN, BLUE_MAX + 1):
            if i != d["blue"]:
                blue_miss[i] += 1
        s = sum(r)
        sums.append(s)
        spans.append(max(r) - min(r))
        odd = sum(1 for x in r if x % 2 == 1)
        big = sum(1 for x in r if x >= 17)
        odd_cnt[f"{odd}奇{RED_PICK - odd}偶"] = odd_cnt.get(f"{odd}奇{RED_PICK - odd}偶", 0) + 1
        size_cnt[f"{big}大{RED_PICK - big}小"] = size_cnt.get(f"{big}大{RED_PICK - big}小", 0) + 1

    # z-score
    red_exp = n * RED_PICK / (RED_MAX - RED_MIN + 1)
    red_std = math.sqrt(red_exp * (1 - RED_PICK / (RED_MAX - RED_MIN + 1))) or 1
    blue_exp = n / (BLUE_MAX - BLUE_MIN + 1)
    blue_std = math.sqrt(blue_exp * (1 - 1 / (BLUE_MAX - BLUE_MIN + 1))) or 1
    red_z = {i: (red_freq[i] - red_exp) / red_std for i in red_freq}
    blue_z = {i: (blue_freq[i] - blue_exp) / blue_std for i in blue_freq}

    # 冷热（近20期）
    hw = min(20, n)
    rc, bc = {i: 0 for i in range(1, 34)}, {i: 0 for i in range(1, 17)}
    for d in data[:hw]:
        for x in d["red"]:
            rc[x] += 1
        bc[d["blue"]] += 1
    avg_r = hw * 6 / 33
    avg_b = hw / 16
    red_hot = sorted([i for i in rc if rc[i] > avg_r], key=lambda x: -rc[x])
    red_cold = sorted([i for i in rc if rc[i] < avg_r * 0.5], key=lambda x: rc[x])
    blue_hot = sorted([i for i in bc if bc[i] > avg_b], key=lambda x: -bc[x])
    blue_cold = sorted([i for i in bc if bc[i] < avg_b * 0.5], key=lambda x: bc[x])

    ssorted = sorted(sums)
    p20 = ssorted[max(0, int(n * 0.20))]
    p80 = ssorted[min(n - 1, int(n * 0.80))]

    return {
        "window": n,
        "latest_period": data[0]["period"],
        "latest_red": data[0]["red"],
        "latest_blue": data[0]["blue"],
        "red_hot": red_hot[:12],
        "red_cold": red_cold[:12],
        "blue_hot": blue_hot[:6],
        "blue_cold": blue_cold[:6],
        "red_under": sorted([i for i in red_z if red_z[i] < -2], key=lambda x: red_z[x]),
        "blue_under": sorted([i for i in blue_z if blue_z[i] < -2], key=lambda x: blue_z[x]),
        "red_z": red_z, "blue_z": blue_z,
        "red_miss": red_miss, "blue_miss": blue_miss,
        "sum_mean": round(statistics.mean(sums), 1),
        "sum_std": round(statistics.stdev(sums), 1) if n > 1 else 0,
        "sum_p20": p20, "sum_p80": p80,
        "span_mean": round(statistics.mean(spans), 1),
        "top_odd": [k for k, _ in sorted(odd_cnt.items(), key=lambda x: -x[1])[:3]],
        "top_size": [k for k, _ in sorted(size_cnt.items(), key=lambda x: -x[1])[:3]],
    }


def structural_score(reds, st):
    """双色球结构评分 0-10（不暗示中奖概率）"""
    sc, det = 0, {}
    s = sum(reds)
    if st["sum_p20"] <= s <= st["sum_p80"]:
        sc += 3
        det["和值"] = f"{s}∈[{st['sum_p20']},{st['sum_p80']}]✓"
    elif abs(s - st["sum_mean"]) < st["sum_std"] * 1.5:
        sc += 1
        det["和值"] = f"{s}近均值"
    else:
        det["和值"] = f"{s}偏离"

    odd = sum(1 for r in reds if r % 2 == 1)
    os_ = f"{odd}奇{6 - odd}偶"
    if os_ in st["top_odd"][:2]:
        sc += 2
        det["奇偶"] = os_ + "✓"
    else:
        det["奇偶"] = os_

    big = sum(1 for r in reds if r >= 17)
    ss_ = f"{big}大{6 - big}小"
    if ss_ in st["top_size"][:2]:
        sc += 2
        det["大小"] = ss_ + "✓"
    else:
        det["大小"] = ss_

    z1 = sum(1 for r in reds if r <= 11)
    z2 = sum(1 for r in reds if 12 <= r <= 22)
    z3 = sum(1 for r in reds if 23 <= r <= 33)
    if z1 >= 1 and z2 >= 1 and z3 >= 1:
        sc += 2
        det["三区"] = f"{z1}-{z2}-{z3}全覆盖✓"
    elif z1 >= 1 and z3 >= 1:
        sc += 1
        det["三区"] = f"{z1}-{z2}-{z3}"
    else:
        det["三区"] = f"{z1}-{z2}-{z3}缺区"

    sp = max(reds) - min(reds)
    if abs(sp - st["span_mean"]) < 8:
        sc += 1
        det["跨度"] = f"{sp}近均值✓"
    else:
        det["跨度"] = str(sp)
    return sc, det


def _valid(reds, blue):
    return (len(set(reds)) == 6 and all(1 <= x <= 33 for x in reds)
            and 1 <= blue <= 16)


def strategy_stable(st):
    """注1 稳健·热号阵列：红球热号池 + 蓝球热号"""
    pool = st["red_hot"][:15] or list(range(1, 34))
    for _ in range(3000):
        reds = random.sample(pool, 6)
        sc, det = structural_score(sorted(reds), st)
        if sc >= 6:
            blue = random.choice(st["blue_hot"][:6] or list(range(1, 17)))
            if _valid(reds, blue):
                return sorted(reds), blue, sc, det
    reds = sorted(random.sample(range(1, 34), 6))
    return reds, random.randint(1, 16), *structural_score(reds, st)


def strategy_aggressive(st):
    """注2 进取·遗漏狙击：长期遗漏红球 + 冷蓝球回补"""
    red_miss_sorted = sorted(st["red_miss"].items(), key=lambda x: -x[1])
    blue_miss_sorted = sorted(st["blue_miss"].items(), key=lambda x: -x[1])
    for _ in range(3000):
        reds = [x for x, _ in red_miss_sorted[:4]] + random.sample(
            [x for x in range(1, 34) if x not in [y for y, _ in red_miss_sorted[:4]]], 2)
        if len(set(reds)) != 6:
            continue
        sc, det = structural_score(sorted(reds), st)
        if sc >= 4:
            blue = blue_miss_sorted[0][0]
            if _valid(reds, blue):
                return sorted(reds), blue, sc, det
    reds = sorted(random.sample(range(1, 34), 6))
    return reds, random.randint(1, 16), *structural_score(reds, st)


def strategy_balanced(st):
    """注3 均衡：高频2+低频2+随机2；蓝球热号"""
    for _ in range(3000):
        reds = random.sample(st["red_hot"][:10], 2) + random.sample(st["red_cold"][:10], 2)
        rest = [x for x in range(1, 34) if x not in reds]
        reds += random.sample(rest, 2)
        sc, det = structural_score(sorted(reds), st)
        if sc >= 5:
            blue = random.choice(st["blue_hot"][:6] or list(range(1, 17)))
            if _valid(reds, blue):
                return sorted(reds), blue, sc, det
    reds = sorted(random.sample(range(1, 34), 6))
    return reds, random.randint(1, 16), *structural_score(reds, st)


def strategy_zscore(st, avoid_last):
    """注4 冷热·z-score加权采样"""
    def red_w(i):
        w = 1.0
        maxr = max(st["red_miss"].values()) or 1
        w += (st["red_miss"].get(i, 0) / maxr) * 1.5
        if st["red_z"].get(i, 0) < -2:
            w += 2
        if i in st["red_hot"]:
            w += 1
        if i in avoid_last:
            w -= 0.5
        return max(0.1, w)

    def blue_w(i):
        w = 1.0
        maxb = max(st["blue_miss"].values()) or 1
        w += (st["blue_miss"].get(i, 0) / maxb) * 1.5
        if st["blue_z"].get(i, 0) < -2:
            w += 2
        return max(0.1, w)

    rw = [red_w(i) for i in range(1, 34)]
    bw = [blue_w(i) for i in range(1, 17)]
    for _ in range(6000):
        reds = random.choices(range(1, 34), weights=rw, k=6)
        if len(set(reds)) != 6:
            continue
        blue = random.choices(range(1, 17), weights=bw, k=1)[0]
        sc, det = structural_score(sorted(reds), st)
        if sc >= 5:
            return sorted(reds), blue, sc, det
    reds = sorted(random.sample(range(1, 34), 6))
    return reds, random.randint(1, 16), *structural_score(reds, st)


def strategy_interval(st):
    """注5 区间覆盖：6 段各取 1"""
    segs = [range(1, 7), range(7, 13), range(13, 19), range(19, 25), range(25, 31), range(31, 34)]
    for _ in range(1000):
        reds = [random.choice(list(s)) for s in segs]
        if len(set(reds)) == 6:
            sc, det = structural_score(sorted(reds), st)
            return sorted(reds), random.randint(1, 16), sc, det
    reds = sorted(random.sample(range(1, 34), 6))
    return reds, random.randint(1, 16), *structural_score(reds, st)


def strategy_random():
    """注6 随机基准（对照）"""
    return sorted(random.sample(range(1, 34), 6)), random.randint(1, 16), 0, {"和值": "对照组无评分"}


def main():
    window = 100
    budget = 20
    args = sys.argv[1:]
    if "--window" in args:
        window = int(args[args.index("--window") + 1])
    if "--budget" in args:
        budget = int(args[args.index("--budget") + 1])

    history = load_history()
    data = history[:window]
    st = compute_stats(data)
    target = next_issue(st["latest_period"])
    avoid_last = set(st["latest_red"])  # 铁律1：避开前1期红球

    gen = [
        ("稳健·热号阵列", strategy_stable(st)),
        ("进取·遗漏狙击", strategy_aggressive(st)),
        ("均衡", strategy_balanced(st)),
        ("冷热·z-score加权", strategy_zscore(st, avoid_last)),
        ("区间覆盖", strategy_interval(st)),
        ("随机基准", strategy_random()),
    ]

    max_notes = max(1, budget // 2)
    if max_notes > len(gen):
        for i in range(max_notes - len(gen)):
            reds, blue, sc, det = strategy_zscore(st, avoid_last)
            gen.append((f"加权变体{i+1}", (reds, blue, sc, det)))

    # 最大覆盖（红球重叠≤3），数量不足时放宽限制补足
    picks = []
    overlap_limit = 3
    while len(picks) < max_notes and overlap_limit <= 6:
        for name, (reds, blue, sc, det) in gen:
            if len(picks) >= max_notes:
                break
            rset = set(reds)
            if all(len(rset & set(p[0])) <= overlap_limit for p in picks):
                picks.append((reds, blue, sc, det, name))
        overlap_limit += 1
    picks = picks[:max_notes]

    print(f"🔴 双色球第 {target} 期 推荐（基于近 {window} 期，预算 {budget} 元={len(picks)} 注）")
    print("─" * 52)
    for reds, blue, sc, det, name in picks:
        rr = " ".join(f"{x:02d}" for x in reds)
        print(f"注[{name}] 结构分 {sc:.1f}")
        print(f"  红球 {rr}  蓝球 {blue:02d}")
        if det:
            print(f"  结构: {det}")
        print()
    print("⚠️ 彩票是独立随机事件，本推荐仅供娱乐参考，不构成购彩建议")
    print("   结构分仅评估组合形态是否贴近历史分布，不表示中奖概率")

    # 存档（防重复）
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
    if target not in existing_issues:
        with open(RECOMMEND_FILE, "a", encoding="utf-8") as f:
            for reds, blue, sc, det, name in picks:
                rec = {"issue": target, "strategy": name, "red": reds, "blue": blue,
                       "draw_code": None, "red_hit": None, "blue_hit": None,
                       "prize_tier": None, "prize": None, "scored": 0}
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(f"💾 已存档 {len(picks)} 注到 {RECOMMEND_FILE}")
    else:
        print(f"⚠️ 第 {target} 期已有存档，不重复写入")


if __name__ == "__main__":
    main()
