# Medical Order Closed-Loop Tracker

## Project Overview

The Medical Order Closed-Loop Tracker is a tool for detecting breakpoints across the full chain of HIS medical orders—from order creation to medical record documentation. By automatically analyzing order status transitions, it identifies anomalies such as timeouts, missing records, and reverse flows, helping the medical affairs and nursing departments discover closed-loop deficiencies and improve medical quality and safety.

## Features

- **Multi-type Order Support**: Covers complete status transitions for medication, laboratory, and imaging orders
- **Intelligent Breakpoint Detection**:
  - Timeout breakpoints: Status停留 exceeds threshold
  - Missing breakpoints: Required records are absent
  - Reverse flow: Abnormal status regression
- **Visual Report**: ECharts Sankey diagram for intuitive order flow and breakpoint distribution visualization
- **AI Attribution Analysis**: LLM-driven breakpoint cause analysis and corrective recommendations
- **Department-level Analysis**: Breakpoint rate statistics by ordering department, supporting horizontal comparison

## Technical Architecture

```
medical-order-closed-loop-tracker/
├── src/
│   ├── models/           # Data model definitions
│   ├── state_machine/   # State machine engine
│   ├── detection/       # Breakpoint detection engine
│   ├── analysis/        # Analyzer module
│   ├── visualization/   # Visualization report generation
│   ├── ai/             # LLM attribution analysis
│   ├── config/          # Configuration loader
│   └── cli/            # CLI command-line tool
├── tests/              # Unit tests and integration tests
├── config/             # Configuration files
├── templates/          # HTML templates
├── data/               # Sample data
└── outputs/            # Analysis result output
```

### Module Relationship Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         Data Entry                               │
│  JSON File / SQLite Database / CLI Command                       │
└─────────────────┬───────────────────────────────────────────────┘
                  │
                  ▼
┌─────────────────────────────────────────────────────────────────┐
│  src/main.py   - Main analysis entry (integrates full flow)     │
└─────────────────┬───────────────────────────────────────────────┘
                  │
        ┌─────────┴──────────┐
        ▼                    ▼
┌───────────────────┐  ┌──────────────────┐
│ src/models/       │  │ src/state_machine/ │
│ Data Models        │  │ Generic State Machine │
│ OrderEvent        │  │ OrderStateMachineEngine │
│ BreakpointEvent   │  │ (register/dispatch 3 FSMs) │
└───────────────────┘  └──────────────────┘
        │                    │
        │    ┌───────────────┼───────────────┐
        │    ▼               ▼               ▼
        │ ┌────────┐  ┌────────┐  ┌──────────┐
        │ │Medication│  │ Lab FSM │  │Imaging FSM│
        │ │FSM      │  │        │  │          │
        │ └────────┘  └────────┘  └──────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────┐
│  src/detection/breakpoint_detector.py - Breakpoint Detection    │
│  (Timeout · Missing State · Reverse Flow Detection)              │
└────────┬────────────────────────┬───────────────────────────────┘
         │                        │
         ▼                        ▼
┌─────────────────────┐  ┌──────────────────┐
│ src/analysis/       │  │ src/visualization/ │
│ Analyzer Module     │  │ Visualization Report│
│ DepartmentBreakpoint │  │ SankeyDataGenerator │
│ Analyzer           │  │ HTMLReportGenerator │
│ OrderTypeAnalyzer  │  └──────────────────┘
└─────────────────────┘           │
         │                        │
         │                        ▼
         │               ┌──────────────────┐
         │               │ outputs/         │
         │               │ Report Output Dir│
         │               │ report.html      │
         │               │ sankey_data.json │
         │               │ department_report│
         └───────────────┴──────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────┐
│  src/ai/llm_reporter.py - LLM Attribution Analysis Module       │
│  (Generate attribution reports & department corrective suggestions)│
└─────────────────────────────────────────────────────────────────┘
```

**Data Flow**: JSON/SQLite → main.py → models + state_machine → detection → analysis + visualization → outputs + LLM

**Core Detection Rules**:
- **Timeout Breakpoint**: Status duration exceeds threshold (e.g., review > 2 hours)
- **Missing Breakpoint**: Required status record is absent (e.g., missing sampling step)
- **Reverse Flow**: Status sequence violates forward flow (e.g., imaging execution → appointment)

**Order Types and Status Transitions**:

| Type | Status Flow (6-8 steps) |
|------|------------------------|
| Medication | Order Created → Review → Dispensing → Distribution → Execution → Medical Record |
| Lab | Order Created → Review → Sampling → Transport → Lab Receipt → Testing → Report Review → Medical Record |
| Imaging | Order Created → Review → Appointment → Imaging Execution → Report Generation → Medical Record |

## Installation

### Environment Requirements

- **Node.js** >= 18.0 (for CLI tools)
- **Python** >= 3.9 (for core analysis engine)
- **npm** >= 8.0

### Installation Steps

```bash
# 1. Clone the project
git clone <repository-url>
cd medical-order-closed-loop-tracker

# 2. Install Python dependencies
pip install -r requirements.txt

# Or use pip install -e . to install as Python package (includes run-analysis CLI entry)

# 3. Install Node.js dependencies (CLI tools)
npm install

# 4. Configure LLM API (for AI attribution analysis)
cp .env.example .env
# Edit .env, fill in real LLM_API_KEY, BASE_URL, MODEL_NAME
```

### Quick Installation Verification

```bash
# Verify Python module
python -c "from src.detection.breakpoint_detector import BreakpointDetector; print('OK')"

# Verify CLI tool
npx molc --help

# Run example analysis
python scripts/run_analysis.py
```

## Usage

### Analyze Order Data

```bash
# Analyze using sample data
python scripts/run_analysis.py --input data/sample_orders.json

# Specify configuration file
python scripts/run_analysis.py --input data/sample_orders.json --config config/default_config.yaml
```

### Generate HTML Report

```bash
# Generate visualization report
python -m src.visualization.report_generator --input outputs/breakpoints.json --output outputs/report.html
```

### Using CLI Tools

```bash
# Analyze data
molc analyze --input data/sample_orders.json

# Generate report
molc report --input outputs/breakpoints.json --output outputs/report.html

# View configuration
molc config --show
```

## Output Description

After analysis, the `outputs/` directory generates the following files:

```
outputs/
├── report.html              # Interactive HTML visualization report (Sankey + department bar + pie charts)
├── sankey_data.json         # Sankey breakpoint map node and link data (ECharts format)
├── breakpoints.json         # Detailed list of all breakpoints (type, location, duration)
├── department_report.md      # Department-level breakpoint analysis report (Markdown format)
├── order_type_report.md     # Order type dimension analysis report (Markdown format)
└── attribution_report.md     # LLM attribution analysis report (requires API Key)
```

### Output File Description

| File | Description |
|------|-------------|
| `report.html` | Core visualization report, open in browser to view interactive charts |
| `breakpoints.json` | Structured breakpoint data for further analysis or external system integration |
| `department_report.md` | Department breakpoint rate ranking, type distribution, typical cases |
| `sankey_data.json` | Sankey diagram raw data, containing node list and flow links |

## Configuration

### Configuration File

Edit `config/default_config.yaml` to adjust parameters:

```yaml
# Timeout threshold configuration (unit: hours)
timeout:
  MEDICATION:
    ORDER_CREATED: 1
    ORDER_REVIEW: 2
    PHARMACY_DISPENSING: 4
    PHARMACY_DISTRIBUTION: 2
    NURSE_EXECUTION: 8
    MEDICAL_RECORD: 24
  LAB:
    ORDER_CREATED: 1
    ORDER_REVIEW: 2
    SAMPLING: 2
    TRANSPORT: 4
    LAB_RECEIPT: 1
    TESTING: 24
    REPORT_REVIEW: 4
    MEDICAL_RECORD: 24
  IMAGING:
    ORDER_CREATED: 1
    ORDER_REVIEW: 2
    APPOINTMENT: 24
    IMAGING_EXECUTION: 2
    REPORT_GENERATION: 48
    MEDICAL_RECORD: 24

# Breakpoint detection switches
detection:
  timeout: true        # Timeout breakpoint detection
  missing_state: true  # Missing state detection
  reverse_flow: true   # Reverse flow detection

# Department filter
department_filter:
  whitelist: []        # Whitelist (empty = no filter)
  blacklist:           # Blacklist
    - Test Department
    - Demo Department

# LLM attribution analysis configuration
llm:
  api_key: ""          # Read from .env
  base_url: ""         # Read from .env
  model_name: ""       # Read from .env
  temperature: 0.3
  max_tokens: 2000

# Department grouping
department_groups:
  Outpatient: [Internal Medicine, Surgery, Pediatrics, Obstetrics]
  Inpatient: [Internal Medicine Ward, Surgery Ward, ICU]
```

### Environment Variable Configuration

To use LLM attribution analysis, copy `.env.example` to `.env` and fill in the real API key:

```bash
cp .env.example .env
```

`.env.example` content:

```env
# LLM API Configuration (supports OpenAI compatible format)
LLM_API_KEY=your-api-key-here
BASE_URL=https://api.openai.com/v1
MODEL_NAME=gpt-4o-mini
```

## Screenshots

> Core feature screenshots (pending actual runtime screenshots)

### Sankey Breakpoint Map
![Sankey Breakpoint Map](docs/screenshots/sankey-map.png)
*Sankey diagram intuitively displays the full-chain flow of orders from creation to medical record documentation. Line thickness represents flow volume, color depth represents breakpoint rate.*

### Department Breakpoint Rate Analysis
![Department Breakpoint Rate](docs/screenshots/department-breakpoint-rate.png)
*Breakpoint rate statistics by ordering department, supporting horizontal comparison. Red marks departments with abnormal breakpoint rates.*

### Order Type Breakpoint Distribution
![Breakpoint Distribution](docs/screenshots/order-type-breakdown.png)
*Breakpoint count and type distribution statistics by medication/lab/imaging three categories of orders.*

> **Screenshot Acquisition**: After running `python scripts/run_analysis.py`, open `outputs/report.html` to view the complete interactive report.

## Quick Start

**3 Steps to Complete Order Breakpoint Analysis:**

```bash
# Step 1: Install dependencies
pip install -r requirements.txt
npm install

# Step 2: Run analysis (using built-in sample data, automatically generates 100+ test orders)
python scripts/run_analysis.py

# Step 3: View report
# Open outputs/report.html to view interactive visualization report
```

**To analyze your own data:**

```bash
python scripts/run_analysis.py --input /path/to/your/orders.json --output /path/to/outputs/
```

**Using CLI tools (molc):**

```bash
# Analyze data
molc analyze --input data/sample_orders.json --output outputs/

# Generate HTML visualization report
molc report --data outputs/breakpoints.json --output outputs/report.html

# Start local HTTP server to preview report
molc serve --output outputs/

# View configuration
molc config --show
```

## Examples

The project provides a complete sample dataset and analysis results, located in `data/sample_orders.json`. After running the analysis, you can view the generated reports in the `outputs/` directory.

The sample data contains **323 order events**, covering:
- **Medication Orders**: 20 independent orders (including normal chains, timeout, missing, reverse anomalies)
- **Lab Orders**: 20 independent orders (including normal chains, timeout, missing anomalies)
- **Imaging Orders**: 20 independent orders (including normal chains, timeout, missing anomalies)

After running, you can observe approximately **170+ breakpoints**, covering TIMEOUT, MISSING_STATE, REVERSE_FLOW three types.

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
