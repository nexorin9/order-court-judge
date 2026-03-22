# 医嘱审判官 (Order Court Judge)

用法律推理框架审判每个用药决策。AI 扮演"起诉方"（列举用药风险证据）、"辩护方"（提供临床依据）、"法官"（综合裁决合理性），生成多维度医嘱合理性评估报告，帮助医院发现用药风险，减少医疗差错。

## 项目背景

医疗差错是全球关注的重大安全问题，其中用药错误占相当比例。本项目创新性地将法律推理框架引入用药合理性评估，通过 AI 模拟法庭审判模式，对医嘱进行"起诉-辩护-裁决"三阶段分析，生成结构化的评估报告。

## 核心功能

- **三角色审判模式**：起诉方列举风险证据、辩护方提供临床依据、法官综合裁决
- **多维度证据提取**：剂量、药物相互作用、禁忌症、诊断匹配等
- **结构化报告生成**：支持 JSON、Markdown、终端彩色输出
- **灵活的输入支持**：CSV、JSON、Excel 格式的医嘱数据
- **批量审判**：支持多医嘱批量处理

## 技术栈

- **语言**：Python 3.10+
- **AI 模型**：Anthropic Claude API
- **数据处理**：pandas
- **CLI 美化**：rich
- **知识图谱**：networkx（用于药物相互作用建模）

## 安装

```bash
pip install -r requirements.txt
```

## 配置

在项目根目录创建 `.env` 文件：

```env
ANTHROPIC_API_KEY=your_api_key_here
```

或导出环境变量：

```bash
export ANTHROPIC_API_KEY=your_api_key_here
```

## 使用方法

### 命令行审判

```bash
# 审判单条医嘱
python -m src.cli --input data/sample_orders.json

# 输出到文件
python -m src.cli --input data/sample_orders.json --output verdict.md --format markdown

# 交互式审判
python -m src.cli --interactive

# 详细输出
python -m src.cli --input data/sample_orders.json --verbose
```

### 作为库使用

```python
from src.trial.trial_engine import TrialEngine
from src.data.order_reader import OrderReader

# 读取医嘱数据
reader = OrderReader()
orders = reader.read_json("data/sample_orders.json")

# 执行审判
engine = TrialEngine()
verdicts = engine.judge_batch(orders)

# 输出结果
for verdict in verdicts:
    print(verdict.to_markdown())
```

## 输入数据格式

```json
{
  "orders": [
    {
      "order_id": "ORD001",
      "patient_id": "P001",
      "patient_info": {
        "age": 65,
        "gender": "M",
        "diagnosis": [" hypertension", "diabetes"],
        "allergies": ["penicillin"],
        "liver_function": "normal",
        "kidney_function": "mild_impairment"
      },
      "drugs": [
        {
          "name": "warfarin",
          "dosage": "5mg",
          "frequency": "QD",
          "route": "oral",
          "duration": "7d"
        }
      ]
    }
  ]
}
```

## 审判报告示例

```
========== 医嘱审判官 - 裁决书 ==========

案号: ORD001
患者: P001 (65岁 男性)
诊断: hypertension, diabetes

【起诉状】
起诉方列举以下风险证据：
- 证据1: 华法林与阿司匹林存在药物相互作用...
- 证据2: 患者肾功能轻度受损，药物清除可能受影响...

【辩护词】
辩护方提供以下临床依据：
- 依据1: 患者有深静脉血栓形成史，需抗凝治疗...
- 依据2: 当前剂量在安全范围内...

【裁决书】
裁决: 合理（附加建议）
理由: 综合双方意见，该医嘱用药基本合理...
建议: 建议加强凝血功能监测...

=========================================
```

## 技术架构

```
┌─────────────────────────────────────────────────────────────────┐
│                         CLI 入口 (cli.py)                        │
│              argparse / 交互式模式 / verbose 输出                 │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                    审判引擎 (TrialEngine)                         │
│              三阶段流程控制：起诉 → 辩护 → 裁决                    │
└──────────────────────────┬──────────────────────────────────────┘
                           │
        ┌──────────────────┼──────────────────┐
        ▼                  ▼                  ▼
┌───────────────┐  ┌───────────────┐  ┌───────────────┐
│   起诉方Agent  │  │   辩护方Agent │  │   法官Agent    │
│ Prosecutor    │  │   Defense     │  │   Judge       │
│               │  │               │  │               │
│ • 风险证据    │  │ • 临床依据    │  │ • 证据权重    │
│ • 不利论证    │  │ • 用药必要性  │  │ • 综合裁决    │
│ • 指控语气    │  │ • 辩驳语气    │  │ • 裁决理由    │
└───────┬───────┘  └───────┬───────┘  └───────┬───────┘
        │                  │                  │
        └──────────────────┼──────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                    证据提取引擎 (EvidenceExtractor)                │
│              风险证据提取 + 合理性证据 + 证据评分排序              │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                    药品知识库 (DrugDatabase)                      │
│              药物相互作用 + 禁忌症 + 剂量范围检查                  │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                    报告生成器 (VerdictReportGenerator)            │
│              JSON / Markdown / Rich 终端彩色输出                   │
└─────────────────────────────────────────────────────────────────┘
```

## 输出格式说明

### JSON 格式输出

```bash
python -m src.cli --input data/sample_orders.json --output verdict.json --format json
```

JSON 输出结构：
```json
{
  "order_id": "ORD001",
  "patient_id": "P001",
  "patient_info": {...},
  "verdict": {
    "decision": "合理|不合理|合理（附加建议）",
    "confidence": 0.85,
    "reasoning": "综合双方意见...",
    "suggestions": ["建议1", "建议2"]
  },
  "prosecution": {
    "evidence": [...],
    "arguments": [...]
  },
  "defense": {
    "evidence": [...],
    "arguments": [...]
  }
}
```

### Markdown 格式输出

```bash
python -m src.cli --input data/sample_orders.json --output verdict.md --format markdown
```

生成结构化 Markdown 报告，包含起诉状、辩护词、裁决书三部分。

### 终端彩色输出（Rich）

```bash
python -m src.cli --input data/sample_orders.json --verbose
```

使用 rich 库实现彩色终端输出，带进度条和时间戳。

## 项目结构

```
order-court-judge/
├── src/
│   ├── models/          # 数据模型（Order, Patient, Drug, Evidence, Verdict）
│   ├── data/            # 数据读取（CSV, JSON, Excel）
│   ├── knowledge/       # 药品知识库（相互作用、禁忌、剂量）
│   ├── evidence/        # 证据提取引擎
│   ├── agents/          # AI Agent（起诉方、辩护方、法官）
│   ├── trial/           # 审判引擎（三阶段流程）
│   ├── reports/         # 报告生成（JSON, Markdown, Rich）
│   ├── cli.py           # 命令行入口
│   ├── config.py        # 配置管理（.env, 环境变量）
│   └── exceptions.py    # 自定义异常
├── data/
│   ├── sample_orders.json      # 示例医嘱数据（10个案例）
│   └── drug_knowledge.json     # 药品知识库
├── tests/               # 单元测试和集成测试
├── requirements.txt      # Python 依赖
├── .env.example         # 环境变量示例
└── README.md
```

## 许可证

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
