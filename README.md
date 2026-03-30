# 医嘱闭环断点地图

## 项目简介

医嘱闭环断点地图（Medical Order Closed-Loop Tracker）是一款用于检测HIS医嘱系统中从开医嘱到病历记录全链路断点的工具。通过自动分析医嘱状态流转，识别超时、缺失、逆向流转等异常，帮助医务科和护理部发现闭环缺陷，提升医疗质量安全。

## 功能特性

- **多类型医嘱支持**：覆盖药品、检验、检查三类医嘱的完整状态流转
- **断点智能检测**：
  - 超时断点：状态停留超过阈值
  - 缺失断点：应有记录却缺失
  - 逆向流转：状态异常回退
- **可视化报告**：ECharts Sankey图直观展示医嘱流转与断点分布
- **AI归因分析**：LLM驱动的断点原因分析与整改建议
- **科室维度分析**：按开医嘱科室统计断点率，支持横向对比

## 技术架构

```
medical-order-closed-loop-tracker/
├── src/
│   ├── models/           # 数据模型定义
│   ├── state_machine/   # 状态机引擎
│   ├── detection/       # 断点检测引擎
│   ├── analysis/        # 分析器模块
│   ├── visualization/   # 可视化报告生成
│   ├── ai/             # LLM归因分析
│   ├── config/          # 配置加载器
│   └── cli/            # CLI命令行工具
├── tests/              # 单元测试与集成测试
├── config/             # 配置文件
├── templates/          # HTML模板
├── data/               # 示例数据
└── outputs/            # 分析结果输出
```

### 模块关系图

```
┌─────────────────────────────────────────────────────────────────┐
│                         数据入口                                  │
│  JSON文件 / SQLite数据库 / CLI命令行                              │
└─────────────────┬───────────────────────────────────────────────┘
                  │
                  ▼
┌─────────────────────────────────────────────────────────────────┐
│  src/main.py   - 主分析入口（整合全流程）                          │
└─────────────────┬───────────────────────────────────────────────┘
                  │
        ┌─────────┴──────────┐
        ▼                    ▼
┌───────────────────┐  ┌──────────────────┐
│ src/models/       │  │ src/state_machine/ │
│ 数据模型           │  │ 通用状态机引擎      │
│ OrderEvent        │  │ OrderStateMachineEngine │
│ BreakpointEvent   │  │ (注册/调度三大FSM)  │
└───────────────────┘  └──────────────────┘
        │                    │
        │    ┌───────────────┼───────────────┐
        │    ▼               ▼               ▼
        │ ┌────────┐  ┌────────┐  ┌──────────┐
        │ │药品FSM  │  │检验FSM │  │检查FSM    │
        │ └────────┘  └────────┘  └──────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────┐
│  src/detection/breakpoint_detector.py - 断点检测引擎              │
│  (超时检测 · 缺失检测 · 逆向流转检测)                              │
└────────┬────────────────────────┬───────────────────────────────┘
         │                        │
         ▼                        ▼
┌─────────────────────┐  ┌──────────────────┐
│ src/analysis/       │  │ src/visualization/ │
│ 分析器模块           │  │ 可视化报告生成      │
│ DepartmentBreakpoint │  │ SankeyDataGenerator │
│ Analyzer            │  │ HTMLReportGenerator │
│ OrderTypeAnalyzer   │  └──────────────────┘
└─────────────────────┘           │
         │                        │
         │                        ▼
         │               ┌──────────────────┐
         │               │ outputs/         │
         │               │ 报告输出目录       │
         │               │ report.html      │
         │               │ sankey_data.json │
         │               │ department_report│
         └───────────────┴──────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────┐
│  src/ai/llm_reporter.py - LLM归因分析模块                         │
│  (调用LLM生成归因报告与科室整改建议)                                │
└─────────────────────────────────────────────────────────────────┘
```

**数据流向**：JSON/SQLite → main.py → models + state_machine → detection → analysis + visualization → outputs + LLM

**核心检测规则**：
- **超时断点**：某状态停留时长超过阈值（如审核>2小时）
- **缺失断点**：应有状态记录却缺失（如缺少采样环节）
- **逆向流转**：状态序列违反正向流转（如检查执行→预约）

**医嘱类型与状态流转**：

| 类型 | 状态流转（6~8步） |
|------|------------------|
| 药品 | 开医嘱 → 审核 → 配药 → 发药 → 执行 → 病历记录 |
| 检验 | 开医嘱 → 审核 → 采样 → 送检 → 实验室接收 → 检验 → 报告审核 → 病历记录 |
| 检查 | 开医嘱 → 审核 → 预约 → 检查执行 → 出报告 → 病历记录 |

## 安装

### 环境要求

- **Node.js** >= 18.0（用于CLI工具）
- **Python** >= 3.9（用于核心分析引擎）
- **npm** >= 8.0

### 安装步骤

```bash
# 1. 克隆项目
git clone <repository-url>
cd medical-order-closed-loop-tracker

# 2. 安装Python依赖
pip install -r requirements.txt

# 或使用 pip install -e . 安装为Python包（含 run-analysis 命令行入口）

# 3. 安装Node.js依赖（CLI工具）
npm install

# 4. 配置LLM API（如需AI归因分析）
cp .env.example .env
# 编辑 .env，填入真实的 LLM_API_KEY、BASE_URL、MODEL_NAME
```

### 快速验证安装

```bash
# 验证Python模块
python -c "from src.detection.breakpoint_detector import BreakpointDetector; print('OK')"

# 验证CLI工具
npx molc --help

# 运行示例分析
python scripts/run_analysis.py
```

## 使用方法

### 分析医嘱数据

```bash
# 使用示例数据进行分析
python scripts/run_analysis.py --input data/sample_orders.json

# 指定配置文件
python scripts/run_analysis.py --input data/sample_orders.json --config config/default_config.yaml
```

### 生成HTML报告

```bash
# 生成可视化报告
python -m src.visualization.report_generator --input outputs/breakpoints.json --output outputs/report.html
```

### 使用CLI工具

```bash
# 分析数据
molc analyze --input data/sample_orders.json

# 生成报告
molc report --input outputs/breakpoints.json --output outputs/report.html

# 查看配置
molc config --show
```

## 输出说明

分析完成后，`outputs/` 目录下会生成以下文件：

```
outputs/
├── report.html              # 可交互的HTML可视化报告（Sankey图+科室柱状图+饼图）
├── sankey_data.json         # Sankey断点地图的节点与链接数据（ECharts格式）
├── breakpoints.json         # 所有断点的详细列表（含类型、位置、时长）
├── department_report.md      # 科室维度断点分析报告（Markdown格式）
├── order_type_report.md     # 医嘱类型维度分析报告（Markdown格式）
└── attribution_report.md     # LLM归因分析报告（需配置API Key）
```

### 输出文件说明

| 文件 | 说明 |
|------|------|
| `report.html` | 核心可视化报告，在浏览器中打开即可查看交互式图表 |
| `breakpoints.json` | 结构化断点数据，可用于进一步分析或与外部系统对接 |
| `department_report.md` | 科室断点率排名、各类型断点分布、典型案例 |
| `sankey_data.json` | Sankey图原始数据，包含节点列表(nodes)和流转链接(links) |

## 配置说明

### 配置文件

编辑 `config/default_config.yaml` 可调整各项参数：

```yaml
# 超时阈值配置（单位：小时）
timeout:
  MEDICATION:
    ORDER_CREATED: 1
    ORDER_审核: 2
    药房配药: 4
    药房发药: 2
    护士执行: 8
    病历记录: 24
  LAB:
    ORDER_CREATED: 1
    ORDER_审核: 2
    采样: 2
    送检: 4
    实验室接收: 1
    检验: 24
    审核报告: 4
    病历记录: 24
  IMAGING:
    ORDER_CREATED: 1
    ORDER_审核: 2
    预约: 24
    检查执行: 2
    出报告: 48
    病历记录: 24

# 断点检测开关
detection:
  timeout: true        # 超时断点检测
  missing_state: true  # 缺失状态检测
  reverse_flow: true    # 逆向流转检测

# 科室过滤
department_filter:
  whitelist: []        # 白名单（空=不过滤）
  blacklist:           # 黑名单
    - 测试科室
    - 演示科室

# LLM归因分析配置
llm:
  api_key: ""          # 从.env读取
  base_url: ""         # 从.env读取
  model_name: ""       # 从.env读取
  temperature: 0.3
  max_tokens: 2000

# 科室分组
department_groups:
  门诊: [内科, 外科, 儿科, 妇产科]
  住院: [内科病房, 外科病房, ICU]
```

### 环境变量配置

如需使用LLM归因分析，请复制 `.env.example` 为 `.env` 并填入真实API密钥：

```bash
cp .env.example .env
```

`.env.example` 内容：

```env
# LLM API配置（支持 OpenAI 兼容格式）
LLM_API_KEY=your-api-key-here
BASE_URL=https://api.openai.com/v1
MODEL_NAME=gpt-4o-mini
```

## 截图展示

> 核心功能截图（待补充实际运行截图）

### Sankey断点地图
![Sankey断点地图](docs/screenshots/sankey-map.png)
*Sankey图直观展示医嘱从开立到病历记录的全链路流转，线条粗细代表流转数量，颜色深浅代表断点率高低。*

### 科室断点率分析
![科室断点率](docs/screenshots/department-breakpoint-rate.png)
*按开医嘱科室统计断点率，支持横向对比，红色标注断点率异常科室。*

### 医嘱类型断点分布
![断点分布](docs/screenshots/order-type-breakdown.png)
*按药品/检验/检查三类医嘱统计断点数量与断点类型分布。*

> **截图获取方式**：运行 `python scripts/run_analysis.py` 后，打开 `outputs/report.html` 即可查看完整交互式报告。

## 快速开始

**3步完成医嘱断点分析：**

```bash
# 第1步：安装依赖
pip install -r requirements.txt
npm install

# 第2步：运行分析（使用内置示例数据，自动生成100+条测试医嘱）
python scripts/run_analysis.py

# 第3步：查看报告
# 打开 outputs/report.html 查看交互式可视化报告
```

**如需分析自己的数据：**

```bash
python scripts/run_analysis.py --input /path/to/your/orders.json --output /path/to/outputs/
```

**使用CLI工具（molc）：**

```bash
# 分析数据
molc analyze --input data/sample_orders.json --output outputs/

# 生成HTML可视化报告
molc report --data outputs/breakpoints.json --output outputs/report.html

# 启动本地HTTP服务预览报告
molc serve --output outputs/

# 查看配置
molc config --show
```

## 示例

项目提供了完整的示例数据集和分析结果，位于 `data/sample_orders.json`。运行分析后可在 `outputs/` 目录查看生成的报告。

示例数据包含 **323条医嘱事件**，覆盖：
- **药品医嘱**：20个独立医嘱（含正常链、超时、缺失、逆向异常）
- **检验医嘱**：20个独立医嘱（含正常链、超时、缺失异常）
- **检查医嘱**：20个独立医嘱（含正常链、超时、缺失异常）

运行后可观察到约 **170+ 个断点**，涵盖 TIMEOUT、MISSING_STATE、REVERSE_FLOW 三种类型。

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
