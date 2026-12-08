#!/usr/bin/env python3
# 📡 Signals → https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""
verify_dlt.py — 对奖 + 实证复盘（融合自 daletou-predictor 统计检验 / MilkyDragon 闭环）
- 按七等奖规则判定（反例：1前+0后、0前+1后 不中奖）
- 记录命中明细到 recommendations.jsonl
- 策略 vs 随机期望对比 + 二项检验 + Wilson CI
用法：
  python3 verify_dlt.py            # 对最新一期开奖
  python3 verify_dlt.py --backtest # 全量回测所有已开奖的推荐
"""
import json
import math
import os
import sys

DATA_DIR = os.path.expanduser("~/.dlt_fusion")
HISTORY_FILE = os.path.join(DATA_DIR, "history.json")
RECOMMEND_FILE = os.path.join(DATA_DIR, "recommendations.jsonl")

FRONT_PICK, FRONT_MAX = 5, 35
BACK_PICK, BACK_MAX = 2, 12
THEO_FRONT = FRONT_PICK / FRONT_MAX   # 0.14286
THEO_BACK = BACK_PICK / BACK_MAX      # 0.16667
Z_95 = 1.959964


def prize_tier(fh, bh):
    """按 2026 新规七等奖制判定，返回 (奖级, 固定奖金)"""
    if fh == 5 and bh == 2:
        return "一等奖", None
    if fh == 5 and bh == 1:
        return "二等奖", None
    if (fh == 5 and bh == 0) or (fh == 4 and bh == 2):
        return "三等奖", 10000
    if fh == 4 and bh == 1:
        return "四等奖", 3000
    if (fh == 4 and bh == 0) or (fh == 3 and bh == 2):
        return "五等奖", 300
    if (fh == 3 and bh == 1) or (fh == 2 and bh == 2):
        return "六等奖", 200
    if (fh == 3 and bh == 0) or (fh == 2 and bh == 1) or (fh == 1 and bh == 2) or (fh == 0 and bh == 2):
        return "七等奖", 5
    return "未中奖", 0  # 含 1+0、0+1、2+0、1+1 等反例


def wilson_ci(k, n):
    """Wilson 95% CI"""
    if n == 0:
        return 0.0, 1.0
    p = k / n
    denom = 1.0 + Z_95 * Z_95 / n
    center = (p + Z_95 * Z_95 / (2.0 * n)) / denom
    half = Z_95 * math.sqrt(p * (1 - p) / n + Z_95 * Z_95 / (4.0 * n * n)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def binom_p_two_sided(k, n, p0):
    """双侧二项检验（log 空间精确计算，n≤1000）"""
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
    """读取未对奖的推荐并核对"""
    if not os.path.exists(RECOMMEND_FILE):
        print("❌ 无推荐存档", file=sys.stderr)
        return []
    if not os.path.exists(HISTORY_FILE):
        print("❌ 无开奖数据，先运行 fetch_dlt.py", file=sys.stderr)
        return []

    with open(HISTORY_FILE, encoding="utf-8") as f:
        history = json.load(f)
    draw_map = {}
    for d in history:
        p = str(d["period"])
        draw_map[p] = d
        if len(p) == 7:  # 2026047 -> 26047
            draw_map[p[2:]] = d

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
        draw = draw_map.get(issue) or draw_map.get(issue[2:] if len(issue) == 7 else "26" + issue)
        if not draw:
            continue  # 该期未开奖
        fh = len(set(rec["front"]) & set(draw["front"]))
        bh = len(set(rec["back"]) & set(draw["back"]))
        tier, prize = prize_tier(fh, bh)
        rec.update({
            "draw_code": str(draw["period"]),
            "front_hit": fh, "back_hit": bh,
            "prize_tier": tier, "prize": prize, "scored": 1,
        })
        updated += 1

    with open(RECOMMEND_FILE, "w", encoding="utf-8") as f:
        for rec in recs:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"✅ 对奖完成：更新 {updated} 注")
    return recs


def backtest_report(recs):
    """策略对比 + 随机基线 + 二项检验"""
    scored = [r for r in recs if r.get("scored")]
    if not scored:
        print("尚无已对奖的推荐，先运行对奖。")
        return

    by_strategy = {}
    for r in scored:
        name = r.get("strategy", "未知")
        by_strategy.setdefault(name, []).append(r)

    print("\n" + "=" * 60)
    print("📈 实证复盘报告")
    print("=" * 60)
    for name, rs in sorted(by_strategy.items()):
        n = len(rs)
        fh_sum = sum(r["front_hit"] for r in rs)
        bh_sum = sum(r["back_hit"] for r in rs)
        hits = sum(1 for r in rs if r["prize_tier"] != "未中奖")
        # 二项检验：号码命中事件（前区槽）
        slots = n * FRONT_PICK
        f_obs = fh_sum / slots
        p_val = binom_p_two_sided(fh_sum, slots, THEO_FRONT)
        lo, hi = wilson_ci(fh_sum, slots)
        verdict = "⚠️ 样本不足(<30期)" if n < 30 else (
            "✅ 显著偏离随机" if p_val < 0.05 and f_obs > THEO_FRONT else "与随机基线不可区分")
        print(f"\n▪ {name}（{n} 期）")
        print(f"  前区命中率 {f_obs*100:.2f}% vs 随机期望 {THEO_FRONT*100:.2f}% "
              f"(Wilson95%CI [{lo*100:.2f}%,{hi*100:.2f}%], p={p_val:.3g})")
        print(f"  后区命中率 {bh_sum/(n*BACK_PICK)*100:.2f}% vs 随机期望 {THEO_BACK*100:.2f}%")
        print(f"  中奖注数 {hits}/{n}（中奖率 {hits/n*100:.1f}%）")
        print(f"  判决: {verdict}")

    # 全体 vs 随机期望
    n = len(scored)
    exp_front = n * FRONT_PICK * THEO_FRONT
    act_front = sum(r["front_hit"] for r in scored)
    print(f"\n{'='*60}")
    print(f"全体 {n} 期汇总：前区实际命中 {act_front} vs 随机期望 {exp_front:.1f}")
    if act_front < exp_front * 0.9:
        print("⚠️ 警告：命中低于随机期望 90%，策略整体是负 alpha（MilkyDragon 复盘维度2）")
    print("=" * 60)


def main():
    if "--backtest" in sys.argv:
        recs = check_records()
        backtest_report(recs)
    else:
        recs = check_records()
        # 展示最近 10 条已对奖
        scored = [r for r in recs if r.get("scored")]
        print("\n最近对奖明细：")
        for r in scored[-10:]:
            fr = " ".join(f"{x:02d}" for x in r["front"])
            bk = " ".join(f"{x:02d}" for x in r["back"])
            print(f"  第{r['issue']}期 [{r['strategy']}] {fr}+{bk} → "
                  f"前{r['front_hit']}/5 后{r['back_hit']}/2 {r['prize_tier']}")
        backtest_report(recs)


if __name__ == "__main__":
    main()
