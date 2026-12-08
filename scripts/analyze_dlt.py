#!/usr/bin/env python3
# free signals: https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""
analyze_dlt.py — 全维度统计分析（融合 15 个维度，前后区分离）
来源融合：Lucasyao1985(z-score/多窗口/遗漏) / MilkyDragon(6维度) / konglr(特征工程)
          / ma-pony(概率论) / LeeX852(5分析) / mylottery(属性维度)
用法：python3 analyze_dlt.py [--window 100]
输出：JSON 到 stdout（或 --save 到文件）
"""
import json
import math
import os
import statistics
import sys

DATA_DIR = os.path.expanduser("~/.dlt_fusion")
HISTORY_FILE = os.path.join(DATA_DIR, "history.json")

FRONT_MIN, FRONT_MAX, FRONT_PICK = 1, 35, 5
BACK_MIN, BACK_MAX, BACK_PICK = 1, 12, 2
PRIMES = {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31}


def load_history():
    if not os.path.exists(HISTORY_FILE):
        print("❌ 无本地数据，先运行 fetch_dlt.py", file=sys.stderr)
        sys.exit(1)
    with open(HISTORY_FILE, encoding="utf-8") as f:
        return json.load(f)


def zscore_stats(data):
    """z-score 异常检测（Lucasyao1985）"""
    n = len(data)
    front_freq = {i: 0 for i in range(FRONT_MIN, FRONT_MAX + 1)}
    back_freq = {i: 0 for i in range(BACK_MIN, BACK_MAX + 1)}
    for d in data:
        for x in d["front"]:
            front_freq[x] += 1
        for x in d["back"]:
            back_freq[x] += 1

    front_exp = n * FRONT_PICK / (FRONT_MAX - FRONT_MIN + 1)
    front_std = math.sqrt(front_exp * (1 - FRONT_PICK / (FRONT_MAX - FRONT_MIN + 1)))
    back_exp = n * BACK_PICK / (BACK_MAX - BACK_MIN + 1)
    back_std = math.sqrt(back_exp * (1 - BACK_PICK / (BACK_MAX - BACK_MIN + 1)))

    front_z = {i: (front_freq[i] - front_exp) / (front_std or 1) for i in front_freq}
    back_z = {i: (back_freq[i] - back_exp) / (back_std or 1) for i in back_freq}
    return front_z, back_z, front_exp, back_exp


def miss_stats(data, full=None):
    """当前遗漏 + 全历史最大遗漏（Lucasyao1985）"""
    front_miss = {i: 0 for i in range(FRONT_MIN, FRONT_MAX + 1)}
    back_miss = {i: 0 for i in range(BACK_MIN, BACK_MAX + 1)}
    for d in data:
        for i in range(FRONT_MIN, FRONT_MAX + 1):
            if i not in d["front"]:
                front_miss[i] += 1
        for i in range(BACK_MIN, BACK_MAX + 1):
            if i not in d["back"]:
                back_miss[i] += 1

    src = full if full else data
    front_max_miss = {i: 0 for i in range(FRONT_MIN, FRONT_MAX + 1)}
    back_max_miss = {i: 0 for i in range(BACK_MIN, BACK_MAX + 1)}
    front_last = {i: None for i in range(FRONT_MIN, FRONT_MAX + 1)}
    back_last = {i: None for i in range(BACK_MIN, BACK_MAX + 1)}
    for idx, d in enumerate(reversed(src)):
        for i in range(FRONT_MIN, FRONT_MAX + 1):
            if i in d["front"]:
                if front_last[i] is not None:
                    front_max_miss[i] = max(front_max_miss[i], idx - front_last[i] - 1)
                front_last[i] = idx
        for i in range(BACK_MIN, BACK_MAX + 1):
            if i in d["back"]:
                if back_last[i] is not None:
                    back_max_miss[i] = max(back_max_miss[i], idx - back_last[i] - 1)
                back_last[i] = idx
    return front_miss, back_miss, front_max_miss, back_max_miss


def hot_cold(data, window=20):
    """冷热号（近 window 期，>均值热，<0.5均值冷）"""
    hw = min(window, len(data))
    fc, bc = {i: 0 for i in range(FRONT_MIN, FRONT_MAX + 1)}, {i: 0 for i in range(BACK_MIN, BACK_MAX + 1)}
    for d in data[:hw]:
        for x in d["front"]:
            fc[x] += 1
        for x in d["back"]:
            bc[x] += 1
    avg_f = hw * FRONT_PICK / (FRONT_MAX - FRONT_MIN + 1)
    avg_b = hw * BACK_PICK / (BACK_MAX - BACK_MIN + 1)
    front_hot = sorted([i for i in fc if fc[i] > avg_f], key=lambda x: -fc[x])
    front_cold = sorted([i for i in fc if fc[i] < avg_f * 0.5], key=lambda x: fc[x])
    back_hot = sorted([i for i in bc if bc[i] > avg_b], key=lambda x: -bc[x])
    back_cold = sorted([i for i in bc if bc[i] < avg_b * 0.5], key=lambda x: bc[x])
    return front_hot, front_cold, back_hot, back_cold


def structure(data):
    """结构指标：和值/跨度/奇偶/大小/012路/AC值/连号/质合（konglr + ma-pony + mylottery）"""
    sums, spans, odd_cnt, size_cnt, ac_vals, conn_cnt, prime_cnt = [], [], {}, {}, [], [], []
    zone_cnt = {"01-07": 0, "08-14": 0, "15-21": 0, "22-28": 0, "29-35": 0}
    tail_freq = {t: 0 for t in range(10)}
    for d in data:
        fb = sorted(d["front"])
        s = sum(fb)
        sums.append(s)
        spans.append(fb[-1] - fb[0])
        odd = sum(1 for x in fb if x % 2 == 1)
        big = sum(1 for x in fb if x >= 18)
        odd_cnt[f"{odd}奇{FRONT_PICK - odd}偶"] = odd_cnt.get(f"{odd}奇{FRONT_PICK - odd}偶", 0) + 1
        size_cnt[f"{big}大{FRONT_PICK - big}小"] = size_cnt.get(f"{big}大{FRONT_PICK - big}小", 0) + 1
        # AC 值
        diffs = set()
        for a in range(len(fb)):
            for b in range(a + 1, len(fb)):
                diffs.add(fb[b] - fb[a])
        ac_vals.append(len(diffs) - (FRONT_PICK - 1))
        # 连号
        conn = sum(1 for i in range(len(fb) - 1) if fb[i + 1] - fb[i] == 1)
        conn_cnt.append(conn)
        # 质数
        prime_cnt.append(sum(1 for x in fb if x in PRIMES))
        # 区间
        for x in fb:
            if x <= 7:
                zone_cnt["01-07"] += 1
            elif x <= 14:
                zone_cnt["08-14"] += 1
            elif x <= 21:
                zone_cnt["15-21"] += 1
            elif x <= 28:
                zone_cnt["22-28"] += 1
            else:
                zone_cnt["29-35"] += 1
            tail_freq[x % 10] += 1

    ssorted = sorted(sums)
    n = len(sums)
    return {
        "sum_mean": round(statistics.mean(sums), 1),
        "sum_std": round(statistics.stdev(sums), 1) if n > 1 else 0,
        "sum_p20": ssorted[max(0, int(n * 0.20))],
        "sum_p80": ssorted[min(n - 1, int(n * 0.80))],
        "span_mean": round(statistics.mean(spans), 1),
        "top_odd": [k for k, _ in sorted(odd_cnt.items(), key=lambda x: -x[1])[:3]],
        "top_size": [k for k, _ in sorted(size_cnt.items(), key=lambda x: -x[1])[:3]],
        "ac_mean": round(statistics.mean(ac_vals), 1),
        "conn_rate": round(sum(1 for c in conn_cnt if c >= 1) / n, 3),
        "prime_mean": round(statistics.mean(prime_cnt), 2),
        "zone": {k: round(v / (n * 5), 3) for k, v in zone_cnt.items()},
        "tail": {str(k): v for k, v in sorted(tail_freq.items(), key=lambda x: -x[1])},
    }


def multi_window_consensus(history):
    """多窗口共识（Lucasyao1985）：10/20/30/50 期窗口的冷号/热号交集"""
    cons_cold, cons_hot = {}, {}
    for w in (10, 20, 30, 50):
        fh, fc, bh, bc = hot_cold(history, w)
        for x in fc[:8]:
            cons_cold[x] = cons_cold.get(x, 0) + 1
        for x in fh[:8]:
            cons_hot[x] = cons_hot.get(x, 0) + 1
    # 至少 3 个窗口一致才算共识
    return {
        "consensus_cold": sorted([x for x, c in cons_cold.items() if c >= 3], key=lambda x: -cons_cold[x]),
        "consensus_hot": sorted([x for x, c in cons_hot.items() if c >= 3], key=lambda x: -cons_hot[x]),
    }


def analyze(data, window=100):
    wdata = data[:window]
    fz, bz, fexp, bexp = zscore_stats(wdata)
    fm, bm, fmm, bmm = miss_stats(wdata, data)
    fh, fc, bh, bc = hot_cold(wdata, 20)
    st = structure(wdata)
    consensus = multi_window_consensus(data)

    # 欠出号（z < -2，遗漏压力最大）
    front_under = sorted([i for i in fz if fz[i] < -2], key=lambda x: fz[x])
    back_under = sorted([i for i in bz if bz[i] < -2], key=lambda x: bz[x])

    return {
        "window": len(wdata),
        "latest_period": wdata[0]["period"],
        "latest_front": wdata[0]["front"],
        "latest_back": wdata[0]["back"],
        "front_hot": fh[:8],
        "front_cold": fc[:8],
        "back_hot": bh[:5],
        "back_cold": bc[:5],
        "front_under": front_under,
        "back_under": back_under,
        "front_z": {str(k): round(v, 2) for k, v in fz.items()},
        "back_z": {str(k): round(v, 2) for k, v in bz.items()},
        "front_miss_top5": sorted(fm.items(), key=lambda x: -x[1])[:5],
        "back_miss_top3": sorted(bm.items(), key=lambda x: -x[1])[:3],
        "front_max_miss_top5": sorted(fmm.items(), key=lambda x: -x[1])[:5],
        "structure": st,
        "consensus": consensus,
        "theory": {
            "front": round(FRONT_PICK / (FRONT_MAX - FRONT_MIN + 1), 4),
            "back": round(BACK_PICK / (BACK_MAX - BACK_MIN + 1), 4),
        },
    }


def main():
    window = 100
    if "--window" in sys.argv:
        window = int(sys.argv[sys.argv.index("--window") + 1])
    data = load_history()
    result = analyze(data, window)
    out = json.dumps(result, ensure_ascii=False, indent=1)

    if "--save" in sys.argv:
        path = os.path.join(DATA_DIR, "latest_stats.json")
        with open(path, "w", encoding="utf-8") as f:
            f.write(out)
        print(f"✅ 已保存统计结果到 {path}")

    # 人读版摘要
    print(f"📊 大乐透分析（近 {result['window']} 期，最新第 {result['latest_period']} 期）")
    print(f"   最新开奖: {' '.join(f'{x:02d}' for x in result['latest_front'])} + "
          f"{' '.join(f'{x:02d}' for x in result['latest_back'])}")
    print(f"\n🔥 热号 前区: {result['front_hot']}  后区: {result['back_hot']}")
    print(f"🧊 冷号 前区: {result['front_cold']}  后区: {result['back_cold']}")
    print(f"⬇️  欠出号(z<-2) 前区: {result['front_under']}  后区: {result['back_under']}")
    print(f"⏳ 长期遗漏 前区: {result['front_miss_top5']}  后区: {result['back_miss_top3']}")
    st = result["structure"]
    print(f"\n📐 结构: 和值均值{st['sum_mean']} (60%区间[{st['sum_p20']},{st['sum_p80']}]) "
          f"跨度均值{st['span_mean']} AC值{st['ac_mean']} 质数均值{st['prime_mean']}")
    print(f"   常见奇偶: {st['top_odd']}  常见大小: {st['top_size']}")
    print(f"   连号率: {st['conn_rate']}  区间热度: {st['zone']}")
    print(f"🤝 多窗口共识: 冷{result['consensus']['consensus_cold']} 热{result['consensus']['consensus_hot']}")


if __name__ == "__main__":
    main()
