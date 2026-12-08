#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fetch_ssq.py — 双色球历史数据抓取（福彩官方 API）
数据源：中国福彩网 cwl.gov.cn（官方）
- 需先 GET 首页拿 session cookie，再请求 API（否则返回空）
- 期号 7 位 YYYYNNN；红球 6 个(1-33) 蓝球 1 个(1-16)
- 强制校验，任一失败即终止，不使用模拟数据
"""
import json
import os
import subprocess
import sys
import time

DATA_DIR = os.path.expanduser("~/.ssq_fusion")
HISTORY_FILE = os.path.join(DATA_DIR, "history.json")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

INDEX_URL = "https://www.cwl.gov.cn/ygkj/wqkjgg/ssq/"
API_URL = ("https://www.cwl.gov.cn/cwl_admin/front/cwlkj/search/kjxx/findDrawNotice"
           "?name=ssq&issueCount=100&pageNo=1&pageSize=100&systemType=PC")


def _curl_get(url, headers=None, cookie_file=None, timeout=20):
    """curl 子进程 GET（福彩 API 有 302 重定向 + cookie 依赖，urllib 易卡死）"""
    cmd = ["curl", "-s", "--max-time", str(timeout), "--connect-timeout", "10"]
    if cookie_file:
        cmd += ["-b", cookie_file]
    for k, v in (headers or {}).items():
        cmd += ["-H", f"{k}: {v}"]
    cmd.append(url)
    r = subprocess.run(cmd, capture_output=True, timeout=timeout + 10)
    return r.stdout.decode("utf-8", errors="replace")


def fetch_ssq():
    cookie = "/tmp/ssq_cookies.txt"
    # Step 1: 拿 session cookie
    _curl_get(INDEX_URL, {"User-Agent": UA, "Referer": "https://www.cwl.gov.cn/"}, None, 20)
    # 用 -c 重新拿 cookie
    subprocess.run(["curl", "-s", "-c", cookie, "-o", "/dev/null", INDEX_URL,
                    "-H", f"User-Agent: {UA}", "--max-time", "20"], capture_output=True)
    time.sleep(0.5)
    # Step 2: 请求 API
    raw = _curl_get(API_URL, {
        "User-Agent": UA,
        "Accept": "application/json",
        "Referer": INDEX_URL,
    }, cookie, 25)
    data = json.loads(raw)
    items = data.get("result") or []
    draws = []
    for it in items:
        reds = [int(x) for x in (it.get("red") or "").split(",") if x.strip()]
        blue = int(it.get("blue") or 0)
        if len(reds) == 6 and 1 <= blue <= 16:
            draws.append({
                "period": str(it.get("code", "")).strip(),
                "date": str(it.get("date", "")).split("(")[0],
                "red": sorted(reds),
                "blue": blue,
            })
    return draws


def validate(draws):
    """强制校验：红6个(1-33无重复) + 蓝1个(1-16)"""
    ok = []
    for d in draws:
        try:
            p = str(d["period"]).strip()
            red = d["red"]
            blue = d["blue"]
            if not p or len(p) != 7:
                raise ValueError(f"期号非法: {p!r}")
            if len(red) != 6 or any(not (1 <= x <= 33) for x in red):
                raise ValueError(f"红球非法: {red}")
            if len(set(red)) != 6:
                raise ValueError(f"红球重复: {red}")
            if not (1 <= blue <= 16):
                raise ValueError(f"蓝球非法: {blue}")
            ok.append(d)
        except (ValueError, TypeError) as e:
            print(f"⚠️ 校验失败丢弃: {e}", file=sys.stderr)
    return ok


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    existing = []
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, encoding="utf-8") as f:
            existing = json.load(f)
    latest = max((d["period"] for d in existing), default="0")
    print(f"本地已有 {len(existing)} 期，最新期号 {latest}")

    try:
        draws = validate(fetch_ssq())
        print(f"✅ 福彩官方API 获取 {len(draws)} 条")
    except Exception as e:
        print(f"❌ 数据获取失败: {e}", file=sys.stderr)
        sys.exit(1)

    if not draws:
        print("❌ 无有效数据，报错终止，不使用模拟数据。", file=sys.stderr)
        sys.exit(1)

    merged = {d["period"]: d for d in existing}
    for d in draws:
        merged[d["period"]] = d
    merged_list = [merged[k] for k in sorted(merged, reverse=True)]

    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(merged_list, f, ensure_ascii=False, indent=1)

    new_count = sum(1 for d in merged_list if d["period"] > latest)
    print(f"✅ 合并完成：共 {len(merged_list)} 期（新增 {new_count} 期）")
    print("最新 3 期：")
    for d in merged_list[:3]:
        red = " ".join(f"{x:02d}" for x in d["red"])
        print(f"  第 {d['period']} 期 ({d['date']}): {red} + {d['blue']:02d}")


if __name__ == "__main__":
    main()
