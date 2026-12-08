> 🚀 **free trading signals — daily picks** — [start here](https://194-242-56-10.sslip.io/m/gh)

# 大乐透融合怪 (dlt-fusion) v1.0.0

融合 GitHub 28+ 个彩票开源项目的核心知识，构建的大乐透全维度分析 Skill。

## 一、融合来源清单（28+ 仓库）

### 实证与纪律（科学底线）
| 来源 | 贡献 |
|------|------|
| **616390260/daletou-predictor** | 9 模型 2865 期 walk-forward 回测实证（7/9 与随机不可区分）、二项检验+Wilson CI 方法、随机基线对照思想 |
| **Konata9/chinese-lottery-predict-skills** | skill 结构规范、真实数据强制、校验失败即终止、预算管理、风险提示 |
| **trangalinh/china-lottery-insight-skill** | 新鲜度检查、fail-closed 原则、报告必需区块 |

### 数据层
| 来源 | 贡献 |
|------|------|
| **Lucasyao1985/lottery-skills** | 体彩官方 API（webapi.sporttery.cn gameNo=85） |
| **saqinghui/lottery-data-analysis(-skill)** | WAF 规避（Referer=lottery.gov.cn、curl 而非 urllib）、官方 API 字段细节 |
| **openclaw dlt-lottery** | 数据源四层降级（官方→手机版→500→新浪）、数据校验函数 |
| **konglr/Lottery** | 期号规范化（体彩 5 位/福彩 7 位）、增量更新 ≥ 覆盖策略 |

### 分析层（15 维度）
| 来源 | 贡献 |
|------|------|
| **Lucasyao1985** | z-score 异常检测（z<-2 欠出号）、当前/最大遗漏、多窗口(10/20/30/50)共识、结构评分 |
| **MilkyDragon/lottery-master** | 500 期窗口 6 维度（频次/遗漏/和值/跨度/区间/奇偶大小） |
| **konglr/Lottery** | 连号/跳号/重号/邻号/孤号、AC 值、012路、特征工程 |
| **ma-pony/ssq-predictor** | 概率论（独立事件/赌徒谬误/大数定律/回归均值/期望值） |
| **mylottery** | 质合比、尾号分布、位差位和、除余数区间 |

### 推荐层（6+1 策略）
| 来源 | 贡献 |
|------|------|
| **MilkyDragon** | 稳健/进取双注对冲、三大铁律（避开前1期/副区冷号回补/不追漂亮组合） |
| **Lucasyao1985** | 加权采样、贪心最大覆盖（前区重叠≤3） |
| **LeeX852/skills** | 均衡/冷热/遗漏/区间/随机 5 策略 |
| **openclaw lottery-analyzer** | 复式方案计算（7+2=21注42元等） |
| **AutoSkill** | 约束引擎（首位/末位/范围计数） |

### 复盘层
| 来源 | 贡献 |
|------|------|
| **daletou-predictor** | 二项检验+Wilson CI 判决 |
| **MilkyDragon** | 复盘闭环（对奖→战绩→进化）、样本量门槛（<5/5-15/>15）、随机期望对照（前区0.714/注） |

### 娱乐层（玄学）
| 来源 | 贡献 |
|------|------|
| **ma-pony/ssq-predictor** | 阴阳五行/天干地支/河图洛书/梅花易数完整知识库 |
| **carpenterma7/lottery_easy** | 20+ 系统融合参考（BVAR/八字/奇门/量子/符号回归） |

### 技术参考（未直接使用，作为研究存档）
- **zepen/predict_Lottery_ticket**（1023★）：LSTM+CRF 序列建模
- **hzhou81/Miracle_Lottery**：双向 LSTM+CRF
- **luhao-worker/tf-lottery**：RNN/GRU/LSTM
- **Pe0ny9-A/AI-Lottery-Predictor**：RF+XGB+LSTM+量子
- **LucianBuddy/lottery-pick3-skills**：位置级模型+IRL 在线学习
- **bytesagain/ai-skills**：JSONL 存储模式
- **lottery-checker**：批量查奖报表

## 二、快速开始

```bash
# 1. 抓取数据（官方 API，WAF 已规避）
python3 ./scripts/fetch_dlt.py --periods 100

# 2. 全维度分析
python3 ./scripts/analyze_dlt.py --window 100

# 3. 多策略推荐（预算 10 元 = 5 注）
python3 ./scripts/recommend_dlt.py --budget 10

# 带约束推荐（首位 03/05，小于17的号≤4个）
python3 ./scripts/recommend_dlt.py --budget 12 \
  --constraints '{"first":[3,5],"count_lt":[17,4]}'

# 4. 开奖后对奖 + 实证复盘
python3 ./scripts/verify_dlt.py --backtest
```

## 三、科学定位（读我）

大乐透是 i.i.d. 随机。本 Skill 的推荐**不能提高中奖概率**——这是 2865 期回测证明的。它提供的是：

1. **完整统计画像**：15 个维度的历史数据呈现
2. **结构合理性**：组合形态贴近历史分布（可客观计算，但不等于中奖）
3. **策略多样性**：6 种不同哲学的号码组供自选
4. **严格实证**：每次推荐留痕、开奖对奖、二项检验防自我欺骗
5. **娱乐玄学**：五行/卦象（明确标注无预测效力）

> "彩票预测"的正确打开方式：用最诚实的工具做最好玩的娱乐，用最严格的统计防最深的自我欺骗。

## 四、隔离声明

本 Skill 与北单比分预测项目（beidan-score-predictor）**彻底隔离**：互不引用、互不套用、互不混用。详见 `references/isolation.md`。


---

### 📡 Follow

free trading signals — daily picks → https://194-242-56-10.sslip.io/m/gh
