#!/usr/bin/env python3
# 📡 free trading signals — daily picks: https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""
verify_ssq.py — 双色球对奖 + 实证复盘（与大乐透 verify_dlt.py 对称）
- 按福彩 6 奖级规则判定
- 记录命中明细到 recommendations.jsonl
- 策略 vs 随机期望对比 + 二项检验 + Wilson CI
用法：
  python3 verify_ssq.py            # 对最新一期开奖
  python3 verify_ssq.py --backtest # 全量回测所有已开奖的推荐
"""
import json
import math
import os
import sys

DATA_DIR = os.path.expanduser("~/.ssq_fusion")
HISTORY_FILE = os.path.join(DATA_DIR, "history.json")
RECOMMEND_FILE = os.path.join(DATA_DIR, "recommendations.jsonl")

RED_PICK, RED_MAX = 6, 33
THEO_RED = RED_PICK / RED_MAX       # 0.18182
THEO_BLUE = 1 / 16                 # 0.0625
Z_95 = 1.959964


def prize_tier(rh, bh):
    """按福彩双色球 6 奖级判定，返回 (奖级, 固定奖金)"""
    if rh == 6 and bh == 1:
        return "一等奖", None
    if rh == 6 and bh == 0:
        return "二等奖", None
    if rh == 5 and bh == 1:
        return "三等奖", 3000
    if (rh == 5 and bh == 0) or (rh == 4 and bh == 1):
        return "四等奖", 200
    if (rh == 4 and bh == 0) or (rh == 3 and bh == 1):
        return "五等奖", 10
    if bh == 1:  # 2+1 / 1+1 / 0+1，只要中蓝球
        return "六等奖", 5
    return "未中奖", 0


def wilson_ci(k, n):
    if n == 0:
        return 0.0, 1.0
    p = k / n
    denom = 1.0 + Z_95 * Z_95 / n
    center = (p + Z_95 * Z_95 / (2.0 * n)) / denom
    half = Z_95 * math.sqrt(p * (1 - p) / n + Z_95 * Z_95 / (4.0 * n * n)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def binom_p_two_sided(k, n, p0):
    if n == 0:
        return 1.0
    if n <= 1000:
        log_p0 = math.log(p0)
        log_q0 = math.log(1 - p0)
        log_coef = [0.0] * (n + 1)
        for i in range(1, n + 1):
            log_coef[i] = log_coef[i - 1] + math.log((n - i + 1) / i)
        log_pmf = [log_coef[i] + i * log_p0 + (n - i) * log_q0 for i in range(n + 1)]
        m = max(log_pmf)
        pmf = [math.exp(x - m) for x in log_pmf]
        norm = sum(pmf)
        pmf = [x / norm for x in pmf]
        obs = pmf[k]
        return float(sum(x for x in pmf if x <= obs + 1e-12))
    mu = n * p0
    sigma = math.sqrt(n * p0 * (1 - p0))
    z = (k - mu) / sigma
    return float(2.0 * (0.5 * math.erfc(abs(z) / math.sqrt(2.0))))


def check_records():
    if not os.path.exists(RECOMMEND_FILE):
        print("❌ 无推荐存档", file=sys.stderr)
        return []
    if not os.path.exists(HISTORY_FILE):
        print("❌ 无开奖数据，先运行 fetch_ssq.py", file=sys.stderr)
        return []

    with open(HISTORY_FILE, encoding="utf-8") as f:
        history = json.load(f)
    draw_map = {d["period"]: d for d in history}

    recs = []
    with open(RECOMMEND_FILE, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                recs.append(json.loads(line))

    updated = 0
    for rec in recs:
        if rec.get("scored"):
            continue
        issue = str(rec.get("issue", ""))
        draw = draw_map.get(issue)
        if not draw:
            continue
        rh = len(set(rec["red"]) & set(draw["red"]))
        bh = 1 if rec["blue"] == draw["blue"] else 0
        tier, prize = prize_tier(rh, bh)
        rec.update({
            "draw_code": issue,
            "red_hit": rh, "blue_hit": bh,
            "prize_tier": tier, "prize": prize, "scored": 1,
        })
        updated += 1

    with open(RECOMMEND_FILE, "w", encoding="utf-8") as f:
        for rec in recs:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"✅ 对奖完成：更新 {updated} 注")
    return recs


def backtest_report(recs):
    scored = [r for r in recs if r.get("scored")]
    if not scored:
        print("尚无已对奖的推荐，先运行对奖。")
        return

    by_strategy = {}
    for r in scored:
        by_strategy.setdefault(r.get("strategy", "未知"), []).append(r)

    print("\n" + "=" * 60)
    print("📈 双色球实证复盘报告")
    print("=" * 60)
    for name, rs in sorted(by_strategy.items()):
        n = len(rs)
        rh_sum = sum(r["red_hit"] for r in rs)
        bh_sum = sum(r["blue_hit"] for r in rs)
        hits = sum(1 for r in rs if r["prize_tier"] != "未中奖")
        slots = n * RED_PICK
        r_obs = rh_sum / slots
        p_val = binom_p_two_sided(rh_sum, slots, THEO_RED)
        lo, hi = wilson_ci(rh_sum, slots)
        verdict = "⚠️ 样本不足(<30期)" if n < 30 else (
            "✅ 显著偏离随机" if p_val < 0.05 and r_obs > THEO_RED else "与随机基线不可区分")
        print(f"\n▪ {name}（{n} 期）")
        print(f"  红球命中率 {r_obs*100:.2f}% vs 随机期望 {THEO_RED*100:.2f}% "
              f"(Wilson95%CI [{lo*100:.2f}%,{hi*100:.2f}%], p={p_val:.3g})")
        print(f"  蓝球命中率 {bh_sum/n*100:.2f}% vs 随机期望 {THEO_BLUE*100:.2f}%")
        print(f"  中奖注数 {hits}/{n}（中奖率 {hits/n*100:.1f}%）")
        print(f"  判决: {verdict}")

    n = len(scored)
    exp_red = n * RED_PICK * THEO_RED
    act_red = sum(r["red_hit"] for r in scored)
    print(f"\n{'='*60}")
    print(f"全体 {n} 期汇总：红球实际命中 {act_red} vs 随机期望 {exp_red:.1f}")
    if act_red < exp_red * 0.9:
        print("⚠️ 警告：红球命中低于随机期望 90%，策略整体是负 alpha")
    print("=" * 60)


def main():
    if "--backtest" in sys.argv:
        recs = check_records()
        backtest_report(recs)
    else:
        recs = check_records()
        scored = [r for r in recs if r.get("scored")]
        print("\n最近对奖明细：")
        for r in scored[-10:]:
            rr = " ".join(f"{x:02d}" for x in r["red"])
            print(f"  第{r['issue']}期 [{r['strategy']}] {rr}+{r['blue']:02d} → "
                  f"红{r['red_hit']}/6 蓝{r['blue_hit']}/1 {r['prize_tier']}")
        backtest_report(recs)


if __name__ == "__main__":
    main()
