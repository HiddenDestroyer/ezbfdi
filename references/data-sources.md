# 数据源与校验（融合自 saqinghui / Lucasyao1985 / openclaw / Konata9 / konglr）

## 数据源优先级（四层降级）

```
1. 体彩官方 API  ── webapi.sporttery.cn（gameNo=85）
   ↓ 失败
2. 中国体彩网    ── lottery.gov.cn/kj/kjlb.html?dlt（官方）
   ↓ 失败
3. 500 彩票网    ── www.500.com/dlt/（第三方）
   ↓ 失败
4. 新浪彩票      ── lottery.sina.com.cn/dlt/（第三方）
   ↓ 全部失败 → 报错终止，禁止模拟数据
```

## 体彩官方 API 细节（重点）

```
GET https://webapi.sporttery.cn/gateway/lottery/getHistoryPageListV1.qry
    ?gameNo=85        # 85 = 大乐透
    &provinceId=0
    &pageSize=100     # 最大 ~100
    &isVerify=1
    &pageNo=1         # 翻页拉更早数据
Headers:
    User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36
    Accept: application/json
    Referer: https://www.lottery.gov.cn/   # ⚠️ 必须，且不能是 zhcw.com
```

响应：`data.value.list[]`，字段：
- `lotteryDrawNum`：期号（如 "26047"）
- `lotteryDrawResult`：空格分隔号码（前5后2）
- `lotteryDrawTime`：开奖日期

### ⚠️ WAF 规避（saqinghui 实测教训）
- sporttery.cn 有激进 WAF：**urllib 会被拦，curl 带正确 headers 可过**
- 被拦时等 5-10 秒再重试
- Referer 必须是 lottery.gov.cn
- 用 `ssl._create_unverified_context()` 兜底

## 福彩系（双色球等，如扩展用）

```
Step 1: curl -c cookies 'https://www.cwl.gov.cn/ygkj/wqkjgg/fc3d/'  # 拿 session cookie
Step 2: curl -b cookies 'https://www.cwl.gov.cn/cwl_admin/front/cwlkj/search/kjxx/findDrawNotice?name=ssq&issueCount=100&pageNo=1&pageSize=100&systemType=PC'
```
- 必须 curl（urllib 会被 302 重定向循环卡死）
- 无 cookie 返回 `{"status":0,"message":null}` 空数据

## 数据校验（强制，Konata9 纪律）

每条记录必须通过：
1. **期号**：5 位或 7 位合法格式，且最新一期 > 本地缓存最大期号（增量）
2. **前区**：恰 5 个数字，每个 01-35，**无重复**
3. **后区**：恰 2 个数字，每个 01-12，**无重复**
4. **日期**：存在且合理（不晚于今天，不早于 2007 年大乐透上市）
5. **多源交叉**：两个来源冲突时以官方为准；无法判定 → 停止并报告

任一校验失败 → **直接终止**，不得降级、不得猜测、不得用模拟数据。

## 增量更新（konglr 策略）

- 每次抓官方 API 最近 100 条
- 取期号 ≥ 本地最新期的所有记录（用 ≥ 而非 >，以便覆盖官方延迟更新的中奖详情）
- 合并去重（按期号降序），仅保留最新版本
- 本地存储 `~/.dlt_fusion/history.json`：`[{period, date, front[5], back[2], source, fetched_at}]`

## 缓存与新鲜度（trangalinh）

- 每次使用数据前检查新鲜度：距开奖日 <1 天且非开奖日 → 提示"下次开奖 XX 时间"
- 开奖日当天 21:10 前查询 → 显示上一期数据 + 注明"本期尚未开奖"
- 缓存超过 7 天必须强制刷新

## 已知废弃源（不要用）

- 500.com 历史接口（已停更，Lucasyao1985 废弃）
- 任何需要付费 key 的聚合 API


---

📡 Signals: [free trading signals — daily picks](https://194-242-56-10.sslip.io/m/gh)
