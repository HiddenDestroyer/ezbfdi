# 融合报告：28+ 个彩票开源项目的知识整合

> 本文档记录 dlt-fusion 的知识来源与融合逻辑。每个贡献者都标注了具体贡献点，保证可追溯。

**调研日期**：2026-08-12 ｜ **调研范围**：GitHub 搜索"大乐透 预测"58 个仓库 + "lottery skill" 专项搜索

## 一、实证与纪律层（科学底线）

| 来源 | Star | 贡献 |
|------|------|------|
| **616390260/daletou-predictor** | 8 | 🔬 **最重要的来源**。9 模型（随机/频率/马尔可夫/LSTM/遗传/Transformer/XGBoost/贝叶斯/集成）对 **2865 期 walk-forward 回测 + 二项检验 + Wilson CI**，实证 7/9 模型与随机基线不可区分（冷热号 p=0.822、马尔可夫 p=0.542、LSTM p=0.298 证伪）。genetic/transformer 的"显著"是 1-2 个百分点的多重比较假阳性。→ 本项目的科学底线：**不声称能预测中奖** |
| **Konata9/chinese-lottery-predict-skills** | 28 | skill 结构规范（何时用/何时不用）、真实数据强制（禁模拟数据兜底）、校验失败即终止、预算管理（2元/注换算注数）、强制风险提示 |
| **trangalinh/china-lottery-insight-skill** | 3 | 新鲜度检查（开奖日/非开奖日区分）、fail-closed（无法解析即停止）、报告必需区块规范 |

## 二、数据层

| 来源 | 贡献 |
|------|------|
| **Lucasyao1985/lottery-skills** | 体彩官方 API（`webapi.sporttery.cn` gameNo=85，GET 无 Cookie），废弃 500.com |
| **saqinghui/lottery-data-analysis(-skill)** | ⚠️ **WAF 规避实测**：sporttery.cn 拦截 Python urllib，curl 带 `Referer: lottery.gov.cn` 可过；被拦等 5-10 秒重试；`ssl._create_unverified_context()` 兜底 |
| **openclaw-marketplace dlt-lottery** | 数据源四层降级（体彩网→手机版→500→新浪）、`validate_draw()` 校验函数（期号/前区5个01-35/后区2个01-12/无重复） |
| **konglr/Lottery** | 期号规范化（体彩 5 位 `YYNNN` / 福彩 7 位 `YYYYNNN`）、增量更新 `>=` 覆盖策略、奖级归一化、特征工程字段清理 |

## 三、分析层（15 维度）

| 维度 | 来源 |
|------|------|
| z-score 异常检测（z<-2 欠出号） | **Lucasyao1985**（核心） |
| 当前遗漏 / 全历史最大遗漏 | Lucasyao1985 |
| 多窗口共识（10/20/30/50 期） | **Lucasyao1985** |
| 冷热号（近20期 >均值热 / <0.5均值冷） | Lucasyao1985 |
| 频次 / 和值 / 跨度 / 区间 / 奇偶大小 | **MilkyDragon**（500期窗口 6 维度） |
| 连号 / 重号 / 邻号 / 孤号 | konglr、mylottery |
| AC 值 / 012路 | konglr、ma-pony |
| 质合比 / 尾号分布 / 位差位和 | mylottery |
| 概率论框架（独立事件/赌徒谬误/回归均值/负期望） | **ma-pony** |

## 四、推荐层（6 策略 + 约束）

| 策略 | 来源 |
|------|------|
| 稳健·热号阵列（热池+中度遗漏+结构贴合） | **MilkyDragon** 双注对冲 |
| 进取·遗漏狙击（长漏>20期+大冷后区>50期） | **MilkyDragon** |
| 均衡（高频2+低频2+随机1） | **LeeX852** |
| 冷热·z-score 加权采样 | **Lucasyao1985** |
| 区间覆盖（5 段各取 1） | LeeX852、openclaw analyzer |
| 随机基准（对照组） | daletou-predictor |
| 结构评分（和值3/奇偶2/大小2/分区2/跨度1） | **Lucasyao1985** |
| 贪心最大覆盖（前区重叠≤3） | **Lucasyao1985** |
| 约束引擎（首位/末位/范围计数） | **AutoSkill** advanced generator |
| 复式方案计算（7+2=21注42元） | openclaw lottery-analyzer |
| 预算管理 | Konata9 |
| **三大铁律**：避开前1期号 / 副区冷号回补优先 / 不追漂亮组合 | **MilkyDragon** |

## 五、复盘层

| 来源 | 贡献 |
|------|------|
| daletou-predictor | 二项检验（log 空间精确计算）+ Wilson 95% CI + 判决词（样本<30 不下结论） |
| MilkyDragon | 复盘闭环（对奖→战绩→进化）、随机期望对照（前区 0.714/注、后区 0.333/注）、样本量门槛（<5 只展示 / 5-15 微调 / >15 改铁律） |

## 六、娱乐层（玄学，明确标注无预测效力）

| 来源 | 贡献 |
|------|------|
| **ma-pony/ssq-predictor** | 阴阳五行数字属性、天干地支六合三合、河图洛书生成数、梅花易数起卦、生命密码 |
| **carpenterma7/lottery_easy** | 20+ 系统全景参考（BVAR/八字三级权重/奇门遁甲/量子/符号回归），本 skill 仅取最常用三法 |

## 七、技术参考（研究存档，未直接采用）

- **zepen/predict_Lottery_ticket**（1023★）：LSTM+CRF 序列建模（红球整体建模避免重复号）——无随机基线对比，无法证明超越随机
- **hzhou81/Miracle_Lottery**：双向 LSTM+CRF 多彩种
- **luhao-worker/tf-lottery**：RNN/GRU/LSTM 预测平台
- **Pe0ny9-A/AI-Lottery-Predictor**：RF+XGB+LSTM+量子计算
- **LucianBuddy/lottery-pick3-skills**：位置级模型+置换检验+IRL 在线学习
- **zxz0119/lottery-ai-simulator**：Web 仪表盘+回测闭环
- **gitmen-lottery**：多策略+Telegram 推送
- **liangguifeng/lottery-analyzer**：胆码/毒胆分析 PHP 库
- **bytesagain/ai-skills**：JSONL 存储模式

## 八、为什么不采用 ML 模型

28 个仓库中所有 ML 方法（LSTM/Transformer/XGBoost/遗传/量子）都没有超越随机基线的实证——唯一的 2865 期大样本实证（daletou-predictor）证明它们与随机不可区分。**用更复杂的模型复现随机数生成器，是资源浪费**。本 skill 的价值在数据工程（真实/校验/留痕）与诚实实证（对奖/检验/防自我欺骗），不在"预测魔法"。

## 九、隔离声明

本项目与大乐透调研同属独立研究，**与北单比分预测项目（beidan-score-predictor）彻底隔离**：互不引用、互不套用、互不混用。详见 `references/isolation.md`。
