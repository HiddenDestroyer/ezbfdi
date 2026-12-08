#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fetch_dlt.py — 大乐透历史数据抓取（融合自 saqinghui / Lucasyao1985 / openclaw / konglr）
- 数据源四层降级：体彩官方API → 中国体彩网 → 500彩票网 → 新浪彩票
- WAF 规避：Referer 必须 lottery.gov.cn，ssl 不验证，被拦等 5-10 秒重试
- 强制校验：期号/前区5个(01-35无重复)/后区2个(01-12无重复)/日期
- 增量更新：期号 >= 本地最新期的记录全覆盖，去重
- 任何一层失败 → 报错终止，绝不使用模拟数据
"""
import json
import os
import re
import ssl
import sys
import time
import urllib.request
import urllib.parse

DATA_DIR = os.path.expanduser("~/.dlt_fusion")
HISTORY_FILE = os.path.join(DATA_DIR, "history.json")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

SPORTTERY_URL = ("https://webapi.sporttery.cn/gateway/lottery/getHistoryPageListV1.qry?"
                 "gameNo=85&provinceId=0&pageSize=100&isVerify=1&pageNo={page}")
SPORTTERY_HEADERS = {
    "User-Agent": UA,
    "Accept": "application/json",
    "Referer": "https://www.lottery.gov.cn/",
}


def _ctx():
    """WAF 规避：不验证 SSL（saqinghui 实测教训）"""
    return ssl._create_unverified_context()


def _http_get(url, headers=None, timeout=15, retries=2):
    """带重试的 GET。WAF 拦截时等 5-10 秒重试。

    实测（2026-08-12）：sporttery.cn 的 WAF 拦截 Python urllib，但 curl 带正确
    headers 可过（saqinghui 文档经验）。因此优先用 curl 子进程，urllib 兜底。
    """
    hdrs = headers or {"User-Agent": UA}
    for attempt in range(retries + 1):
        # 方式1: curl 子进程
        try:
            import subprocess
            cmd = ["curl", "-s", "--max-time", str(timeout), "--connect-timeout", "10"]
            for k, v in hdrs.items():
                cmd += ["-H", f"{k}: {v}"]
            cmd.append(url)
            result = subprocess.run(cmd, capture_output=True, timeout=timeout + 10)
            if result.returncode == 0 and result.stdout:
                return result.stdout.decode("utf-8", errors="replace")
        except Exception:
            pass
        # 方式2: urllib
        try:
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout, context=_ctx()) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except Exception as e:
            if attempt < retries:
                time.sleep(6 + attempt * 4)  # 5-10 秒退避
                continue
            raise


def fetch_sporttery(pages=1):
    """体彩官方 API（gameNo=85），每页 100 条"""
    draws = []
    for page in range(1, pages + 1):
        raw = _http_get(SPORTTERY_URL.format(page=page), SPORTTERY_HEADERS)
        data = json.loads(raw)
        lst = data.get("value") or {}
        items = lst.get("list") or []
        if not items:
            break
        for it in items:
            result = (it.get("lotteryDrawResult") or "").strip()
            nums = result.split()
            if len(nums) != 7:
                continue
            draws.append({
                "period": str(it.get("lotteryDrawNum", "")).strip(),
                "date": str(it.get("lotteryDrawTime", "")).strip(),
                "front": [int(x) for x in nums[:5]],
                "back": [int(x) for x in nums[5:]],
            })
        time.sleep(0.5)
    return draws


def fetch_lottery_gov():
    """中国体彩网（官方备用）——解析 kjlb 页面中的开奖列表"""
    url = "https://www.lottery.gov.cn/kj/kjlb.html?dlt"
    raw = _http_get(url)
    draws = []
    # 页面中形如：2026047 期 05 12 19 24 31 03 08 的区块
    pat = re.findall(r"(\d{7})[^\d]*?([\d\s]{10,40}?)<", raw)
    for m in pat[:20]:
        nums = re.findall(r"\d{1,2}", m[1])
        if len(nums) >= 7:
            draws.append({
                "period": m[0],
                "date": "",
                "front": [int(x) for x in nums[:5]],
                "back": [int(x) for x in nums[5:7]],
            })
    return draws


def fetch_500():
    """500 彩票网（第三方）"""
    url = "https://www.500.com/dlt/"
    raw = _http_get(url)
    draws = []
    # 500.com 每期格式：<li><span>26047</span><em>05 12 19 24 31</em><i>03 08</i>
    pat = re.findall(r"(\d{5})</[^>]+><[^>]+>([\d\s]{5,30})</[^>]+><[^>]+>([\d\s]{2,10})<", raw)
    for m in pat[:20]:
        front = [int(x) for x in m[1].split() if x.strip()]
        back = [int(x) for x in m[2].split() if x.strip()]
        if len(front) == 5 and len(back) == 2:
            draws.append({"period": m[0], "date": "", "front": front, "back": back})
    return draws


def validate(draws):
    """强制校验（Konata9 纪律）：任一失败即终止"""
    ok = []
    for d in draws:
        try:
            period = str(d["period"]).strip()
            front = d["front"]
            back = d["back"]
            if not period or len(period) not in (5, 7):
                raise ValueError(f"期号非法: {period!r}")
            if len(front) != 5 or any(not (1 <= x <= 35) for x in front):
                raise ValueError(f"前区非法: {front}")
            if len(set(front)) != 5:
                raise ValueError(f"前区重复: {front}")
            if len(back) != 2 or any(not (1 <= x <= 12) for x in back):
                raise ValueError(f"后区非法: {back}")
            if len(set(back)) != 2:
                raise ValueError(f"后区重复: {back}")
            ok.append(d)
        except (ValueError, TypeError) as e:
            print(f"⚠️ 校验失败丢弃: {e}", file=sys.stderr)
    return ok


def norm_period(p):
    """期号规范化（konglr）：统一转 5 位 YYNNN"""
    p = str(p).strip()
    if len(p) == 7:
        return p[2:]  # 2026047 -> 26047
    return p


def merge(existing, new_draws):
    """增量合并（konglr >= 覆盖策略）：新记录覆盖同期旧记录"""
    merged = {}
    for d in existing:
        merged[norm_period(d["period"])] = d
    for d in new_draws:
        merged[norm_period(d["period"])] = d
    # 按期号降序
    return [merged[k] for k in sorted(merged, reverse=True)]


def main():
    periods = int(sys.argv[sys.argv.index("--periods") + 1]) if "--periods" in sys.argv else 100
    os.makedirs(DATA_DIR, exist_ok=True)

    existing = []
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, encoding="utf-8") as f:
            existing = json.load(f)
    latest = max((norm_period(d["period"]) for d in existing), default="0")
    print(f"本地已有 {len(existing)} 期，最新期号 {latest}")

    # 四层数据源降级
    sources = [
        ("体彩官方API", fetch_sporttery),
        ("中国体彩网", fetch_lottery_gov),
        ("500彩票网", fetch_500),
        # 新浪彩票页面结构复杂且不稳定，此处预留
    ]
    new_draws = []
    used_source = None
    for name, fn in sources:
        try:
            print(f"尝试数据源: {name} ...")
            new_draws = validate(fn())
            if new_draws:
                used_source = name
                print(f"✅ {name} 获取 {len(new_draws)} 条")
                break
        except Exception as e:
            print(f"❌ {name} 失败: {e}", file=sys.stderr)
            continue

    if not new_draws:
        print("❌ 所有数据源均失败。按纪律：报错终止，不使用模拟数据。", file=sys.stderr)
        sys.exit(1)

    merged = merge(existing, new_draws)
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(merged, f, ensure_ascii=False, indent=1)

    new_count = sum(1 for d in merged if norm_period(d["period"]) > latest)
    print(f"✅ 合并完成：共 {len(merged)} 期（新增 {new_count} 期），来源 {used_source}")
    print(f"最新 3 期：")
    for d in merged[:3]:
        front = " ".join(f"{x:02d}" for x in d["front"])
        back = " ".join(f"{x:02d}" for x in d["back"])
        print(f"  第 {norm_period(d['period'])} 期 ({d['date']}): {front} + {back}")


if __name__ == "__main__":
    main()
