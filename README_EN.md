# Order Court Judge

A legal reasoning framework for judging every medication decision. AI plays the role of "Prosecutor" (listing medication risk evidence), "Defense" (providing clinical justification), and "Judge" (comprehensively ruling on reasonableness), generating multi-dimensional order rationality assessment reports to help hospitals discover medication risks and reduce medical errors.

## Project Background

Medical errors are a major safety concern worldwide, with medication errors accounting for a significant proportion. This project innovatively applies a legal reasoning framework to medication rationality evaluation. Through an AI-simulated court trial model, it conducts a three-stage analysis of "prosecution-defense-ruling" on medical orders, generating structured assessment reports.

## Core Features

- **Three-Role Trial Mode**: Prosecutor lists risk evidence, Defense provides clinical justification, Judge makes comprehensive ruling
- **Multi-Dimensional Evidence Extraction**: Dosage, drug interactions, contraindications, diagnosis matching, etc.
- **Structured Report Generation**: Supports JSON, Markdown, and colored terminal output
- **Flexible Input Support**: CSV, JSON, Excel format medical order data
- **Batch Trial**: Supports batch processing of multiple orders

## Tech Stack

- **Language**: Python 3.10+
- **AI Model**: Anthropic Claude API
- **Data Processing**: pandas
- **CLI Enhancement**: rich
- **Knowledge Graph**: networkx (for drug interaction modeling)

## Installation

```bash
pip install -r requirements.txt
```

## Configuration

Create a `.env` file in the project root directory:

```env
ANTHROPIC_API_KEY=your_api_key_here
```

Or export environment variable:

```bash
export ANTHROPIC_API_KEY=your_api_key_here
```

## Usage

### Command Line Trial

```bash
# Trial a single order
python -m src.cli --input data/sample_orders.json

# Output to file
python -m src.cli --input data/sample_orders.json --output verdict.md --format markdown

# Interactive trial
python -m src.cli --interactive

# Verbose output
python -m src.cli --input data/sample_orders.json --verbose
```

### Use as Library

```python
from src.trial.trial_engine import TrialEngine
from src.data.order_reader import OrderReader

# Read order data
reader = OrderReader()
orders = reader.read_json("data/sample_orders.json")

# Execute trial
engine = TrialEngine()
verdicts = engine.judge_batch(orders)

# Output results
for verdict in verdicts:
    print(verdict.to_markdown())
```

## Input Data Format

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

## Trial Report Example

```
========== Order Court Judge - Verdict ==========

Case No: ORD001
Patient: P001 (65 years old Male)
Diagnosis: hypertension, diabetes

【Prosecution】
The prosecution lists the following risk evidence:
- Evidence 1: Warfarin and aspirin have drug interactions...
- Evidence 2: Patient has mild renal impairment, drug clearance may be affected...

【Defense】
The defense provides the following clinical justification:
- Justification 1: Patient has history of deep vein thrombosis, requires anticoagulant therapy...
- Justification 2: Current dosage is within safe range...

【Verdict】
Decision: Reasonable (with suggestions)
Reasoning: Considering both sides' opinions, this order's medication is basically reasonable...
Suggestions: Recommend strengthening coagulation function monitoring...

=========================================
```

## Technical Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         CLI Entry (cli.py)                        │
│              argparse / Interactive Mode / Verbose Output         │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Trial Engine (TrialEngine)                     │
│              Three-Stage Flow Control: Prosecution → Defense → Verdict │
└──────────────────────────┬──────────────────────────────────────┘
                           │
        ┌──────────────────┼──────────────────┐
        ▼                  ▼                  ▼
┌───────────────┐  ┌───────────────┐  ┌───────────────┐
│  Prosecutor   │  │    Defense    │  │     Judge     │
│   Agent       │  │    Agent      │  │     Agent     │
│               │  │               │  │               │
│ • Risk Evidence│  │ • Clinical   │  │ • Evidence   │
│ • Adverse Args │  │   Justification│ │   Weighting │
│ • Accusatory  │  │ • Necessity   │  │ • Comprehensive│
│   Tone        │  │ • Rebuttal    │  │   Ruling     │
│               │  │   Tone        │  │ • Verdict    │
│               │  │               │  │   Reasoning  │
└───────┬───────┘  └───────┬───────┘  └───────┬───────┘
        │                  │                  │
        └──────────────────┼──────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│              Evidence Extractor (EvidenceExtractor)              │
│        Risk Evidence + Reasonable Evidence + Evidence Scoring     │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                Drug Database (DrugDatabase)                       │
│         Drug Interactions + Contraindications + Dosage Range     │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│            Verdict Report Generator (VerdictReportGenerator)      │
│              JSON / Markdown / Rich Terminal Color Output         │
└─────────────────────────────────────────────────────────────────┘
```

## Output Format Description

### JSON Format Output

```bash
python -m src.cli --input data/sample_orders.json --output verdict.json --format json
```

JSON output structure:
```json
{
  "order_id": "ORD001",
  "patient_id": "P001",
  "patient_info": {...},
  "verdict": {
    "decision": "reasonable|unreasonable|reasonable (with suggestions)",
    "confidence": 0.85,
    "reasoning": "Considering both sides' opinions...",
    "suggestions": ["suggestion1", "suggestion2"]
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

### Markdown Format Output

```bash
python -m src.cli --input data/sample_orders.json --output verdict.md --format markdown
```

Generates structured Markdown report containing three parts: Prosecution, Defense, and Verdict.

### Terminal Color Output (Rich)

```bash
python -m src.cli --input data/sample_orders.json --verbose
```

Uses rich library for colored terminal output with progress bar and timestamps.

## Project Structure

```
order-court-judge/
├── src/
│   ├── models/          # Data models (Order, Patient, Drug, Evidence, Verdict)
│   ├── data/            # Data reading (CSV, JSON, Excel)
│   ├── knowledge/       # Drug knowledge base (interactions, contraindications, dosage)
│   ├── evidence/        # Evidence extractor engine
│   ├── agents/          # AI Agent (Prosecutor, Defense, Judge)
│   ├── trial/           # Trial engine (three-stage flow)
│   ├── reports/         # Report generation (JSON, Markdown, Rich)
│   ├── cli.py           # Command line entry
│   ├── config.py        # Configuration management (.env, env variables)
│   └── exceptions.py    # Custom exceptions
├── data/
│   ├── sample_orders.json      # Sample order data (10 cases)
│   └── drug_knowledge.json     # Drug knowledge base
├── tests/               # Unit tests and integration tests
├── requirements.txt      # Python dependencies
├── .env.example         # Environment variable example
└── README.md
```

## License

MIT License

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
