"""
LLM归因分析模块

调用LLM API分析断点数据，生成自然语言归因报告和整改建议。
支持mock模式（无API Key时返回示例报告）。
"""
import os
import sys
import json
from datetime import datetime
from typing import List, Dict, Any, Optional
from collections import defaultdict

# 添加src路径以支持导入
_src_path = os.path.join(os.path.dirname(__file__), '..')
if _src_path not in sys.path:
    sys.path.insert(0, _src_path)

from models.order_types import OrderType, BreakpointType
from models.breakpoint_event import BreakpointEvent


# ============================================================
# 配置管理
# ============================================================

def load_config() -> Dict[str, Any]:
    """
    读取 .env 中的 LLM_API_KEY、BASE_URL、MODEL_NAME 等配置

    Returns:
        包含配置信息的字典
    """
    config = {
        "api_key": None,
        "base_url": "https://api.openai.com/v1",
        "model_name": "gpt-4o-mini",
        "mock_mode": True,
    }

    # 尝试从 .env 文件读取
    env_path = os.path.join(os.path.dirname(__file__), '..', '..', '.env')
    if os.path.exists(env_path):
        with open(env_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    if '=' in line:
                        key, value = line.split('=', 1)
                        key = key.strip()
                        value = value.strip().strip('"').strip("'")
                        if key == "LLM_API_KEY":
                            config["api_key"] = value if value else None
                        elif key == "BASE_URL":
                            config["base_url"] = value if value else config["base_url"]
                        elif key == "MODEL_NAME":
                            config["model_name"] = value if value else config["model_name"]

    # 如果没有API_KEY，启用mock模式
    if not config["api_key"]:
        config["mock_mode"] = True

    return config


# ============================================================
# Prompt构建
# ============================================================

def build_prompt(
    breakpoint_summary: Dict[str, Any],
    department_analysis: Dict[str, Any],
    type_analysis: Dict[str, Any],
    top_breakpoints: Optional[List[BreakpointEvent]] = None
) -> str:
    """
    根据断点数据构建归因分析prompt

    Args:
        breakpoint_summary: 断点统计摘要
        department_analysis: 科室分析结果
        type_analysis: 医嘱类型分析结果
        top_breakpoints: 典型断点案例列表

    Returns:
        构建好的prompt字符串
    """
    # 汇总信息
    total_breakpoints = breakpoint_summary.get("total", 0)
    by_type = breakpoint_summary.get("by_type", {})
    by_order_type = breakpoint_summary.get("by_order_type", {})

    # 科室信息
    dept_summary = department_analysis.get("department_summary", {})
    top_depts = department_analysis.get("top_departments", [])

    # 医嘱类型分析
    type_summary = type_analysis.get("type_summary", {})
    type_rates = type_analysis.get("type_rates", {})
    bottleneck_states = type_analysis.get("bottleneck_states", [])

    # 构建prompt
    prompt = f"""# 医嘱闭环断点归因分析任务

## 背景说明

您是一位医院管理专家，专门分析HIS医嘱系统中的医嘱闭环断点问题。
医嘱闭环是指从医生开医嘱到病历记录完成的完整流程，包含多个状态节点。

## 分析数据摘要

### 总体情况
- 断点总数：{total_breakpoints} 个
- 按类型分布：超时(TIMEOUT) {by_type.get('TIMEOUT', 0)} 个、缺失(MISSING_STATE) {by_type.get('MISSING_STATE', 0)} 个、逆流(REVERSE_FLOW) {by_type.get('REVERSE_FLOW', 0)} 个
- 按医嘱类型分布：药品 {by_order_type.get('MEDICATION', 0)} 个、检验 {by_order_type.get('LAB', 0)} 个、检查 {by_order_type.get('IMAGING', 0)} 个

### 科室维度（断点率TOP5）
"""

    # 添加科室信息
    if top_depts:
        for i, dept in enumerate(top_depts[:5], 1):
            prompt += f"- {i}. {dept.get('department', '未知')}：断点率 {dept.get('breakpoint_rate_percent', 0):.1f}%，断点数 {dept.get('total_breakpoints', 0)}/{dept.get('total_orders', 0)}\n"
    else:
        prompt += "- 暂无数据\n"

    prompt += f"""
### 医嘱类型维度
- 整体断点率：{type_summary.get('overall_breakpoint_rate_percent', 0):.1f}%
- 药品断点率：{type_rates.get('MEDICATION', 0):.1f}%
- 检验断点率：{type_rates.get('LAB', 0):.1f}%
- 检查断点率：{type_rates.get('IMAGING', 0):.1f}%

### 瓶颈状态（停留时间最长的环节）
"""

    # 添加瓶颈状态（bottleneck_states是Dict[str, List[Dict]]格式）
    if bottleneck_states and isinstance(bottleneck_states, dict):
        all_bottlenecks = []
        for order_type, states in bottleneck_states.items():
            for state_info in states:
                state_info['order_type'] = order_type
                all_bottlenecks.append(state_info)
        # 按停留时间降序排列
        all_bottlenecks.sort(key=lambda x: x.get('avg_duration', 0), reverse=True)
        for state_info in all_bottlenecks[:5]:
            order_type_display = state_info.get('order_type', '').replace('MEDICATION', '药品').replace('LAB', '检验').replace('IMAGING', '检查')
            prompt += f"- {order_type_display}-{state_info.get('state', '未知')}：平均停留 {state_info.get('avg_duration', 0):.1f} 小时（{state_info.get('count', 0)}次）\n"
    elif bottleneck_states and isinstance(bottleneck_states, list):
        for state in bottleneck_states[:5]:
            prompt += f"- {state.get('state', '未知')}：平均停留 {state.get('avg_duration', 0):.1f} 小时\n"
    else:
        prompt += "- 暂无数据\n"

    # 添加典型断点案例
    if top_breakpoints and len(top_breakpoints) > 0:
        prompt += "\n### 典型断点案例（随机抽取5个）\n"
        for i, bp in enumerate(top_breakpoints[:5], 1):
            bp_type = bp.breakpoint_type.value if isinstance(bp.breakpoint_type, BreakpointType) else bp.breakpoint_type
            order_type = bp.order_type.value if isinstance(bp.order_type, OrderType) else bp.order_type
            prompt += f"- 案例{i}：{order_type}医嘱，{bp_type}，科室{bp.department}，状态「{bp.last_state}」停留{bp.hours_elapsed:.1f}小时\n"

    prompt += """
## 分析要求

请基于上述数据，从以下几个维度进行归因分析：

1. **系统性原因分析**：
   - 哪些环节/流程是断点高发的根本原因？
   - 超时、缺失、逆流三种断点类型各反映什么管理问题？

2. **科室维度归因**：
   - 断点率高的科室是否存在共性问题？
   - 是人员配置、流程设计还是系统支持方面的问题？

3. **医嘱类型维度归因**：
   - 药品/检验/检查三类医嘱的断点模式有何不同？
   - 各类型的瓶颈环节是什么？

4. **根因归纳**：
   - 用一句话概括最核心的问题所在

5. **整改建议**（按优先级排序，至少5条）：
   - 针对流程优化的建议
   - 针对人员管理的建议
   - 针对系统功能的建议
   - 针对考核指标的建议

## 输出格式

请按以下Markdown格式输出分析报告：

```markdown
# 医嘱闭环断点归因分析报告

## 一、总体评估
[整体情况描述]

## 二、系统性原因分析
[详细分析]

## 三、科室维度归因
[按科室或科室类型分析]

## 四、医嘱类型维度归因
[按药品/检验/检查分析]

## 五、根因归纳
[一句话核心结论]

## 六、整改建议
1. [建议1]...
2. [建议2]...
...
```
"""

    return prompt


def build_department_prompt(
    department: str,
    dept_data: Dict[str, Any],
    dept_breakpoints: List[BreakpointEvent]
) -> str:
    """
    构建特定科室的整改建议prompt

    Args:
        department: 科室名称
        dept_data: 科室分析数据
        dept_breakpoints: 该科室的断点列表

    Returns:
        科室整改建议prompt
    """
    total_orders = dept_data.get("total_orders", 0)
    total_breakpoints = dept_data.get("total_breakpoints", 0)
    breakpoint_rate = dept_data.get("breakpoint_rate_percent", 0)
    type_breakpoint_rates = dept_data.get("type_breakpoint_rates", {})

    # 统计该科室断点类型分布
    type_distribution = defaultdict(int)
    for bp in dept_breakpoints:
        bp_type = bp.breakpoint_type.value if isinstance(bp.breakpoint_type, BreakpointType) else bp.breakpoint_type
        type_distribution[bp_type] += 1

    prompt = f"""# 科室整改建议生成任务

## 科室信息
- 科室名称：{department}
- 医嘱总数：{total_orders}
- 断点总数：{total_breakpoints}
- 断点率：{breakpoint_rate:.1f}%

## 各类医嘱断点率
- 药品医嘱断点率：{type_breakpoint_rates.get('MEDICATION', 0)*100:.1f}%
- 检验医嘱断点率：{type_breakpoint_rates.get('LAB', 0)*100:.1f}%
- 检查医嘱断点率：{type_breakpoint_rates.get('IMAGING', 0)*100:.1f}%

## 断点类型分布
- 超时(TIMEOUT)：{type_distribution.get('TIMEOUT', 0)} 个
- 缺失(MISSING_STATE)：{type_distribution.get('MISSING_STATE', 0)} 个
- 逆流(REVERSE_FLOW)：{type_distribution.get('REVERSE_FLOW', 0)} 个

## 典型断点案例（该科室，随机抽取3个）
"""

    for i, bp in enumerate(dept_breakpoints[:3], 1):
        bp_type = bp.breakpoint_type.value if isinstance(bp.breakpoint_type, BreakpointType) else bp.breakpoint_type
        order_type = bp.order_type.value if isinstance(bp.order_type, OrderType) else bp.order_type
        prompt += f"- 案例{i}：{order_type}，{bp_type}，状态「{bp.last_state}」"
        if bp_type == 'TIMEOUT':
            prompt += f"停留{bp.hours_elapsed:.1f}小时"
        prompt += f"，描述：{bp.description or '无'}\n"

    prompt += """
## 整改建议要求

请为该科室生成具体的整改建议，包括：

1. **立即可执行的短期措施**（1周内）
2. **需要协调的中期改进**（1个月内）
3. **需要资源投入的长期优化**（3个月以上）

请用JSON格式输出：
```json
{
  "department": "科室名称",
  "short_term": ["建议1", "建议2"],
  "mid_term": ["建议1", "建议2"],
  "long_term": ["建议1", "建议2"],
  "priority_order": ["短期措施1", "中期措施2", "长期措施3"]
}
```
"""

    return prompt


# ============================================================
# LLM API调用
# ============================================================

def call_llm(prompt: str, config: Optional[Dict[str, Any]] = None) -> str:
    """
    调用LLM API生成归因报告

    Args:
        prompt: 构建好的prompt
        config: LLM配置（可选）

    Returns:
        LLM生成的报告内容
    """
    if config is None:
        config = load_config()

    # Mock模式返回示例报告
    if config.get("mock_mode", True):
        return _generate_mock_report(prompt)

    # 真实API调用
    try:
        import openai
        from openai import OpenAI

        api_key = config.get("api_key")
        base_url = config.get("base_url", "https://api.openai.com/v1")
        model_name = config.get("model_name", "gpt-4o-mini")

        if not api_key:
            return _generate_mock_report(prompt)

        # 创建client
        client = OpenAI(api_key=api_key, base_url=base_url)

        # 调用API
        response = client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": "你是一位医院管理专家，专门分析HIS医嘱系统中的医嘱闭环断点问题。请基于提供的数据进行专业的归因分析。"},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=4000
        )

        return response.choices[0].message.content

    except Exception as e:
        # API调用失败时返回mock报告
        print(f"LLM API调用失败: {e}，使用mock模式")
        return _generate_mock_report(prompt)


def _generate_mock_report(prompt: str) -> str:
    """
    生成mock报告（当没有API Key或API调用失败时）

    Args:
        prompt: 原始prompt（用于判断分析类型）

    Returns:
        示例报告内容
    """
    # 判断是否为科室整改建议任务
    if "科室整改建议生成任务" in prompt:
        return _generate_mock_department_suggestions(prompt)

    # 通用归因分析报告
    report = """# 医嘱闭环断点归因分析报告

> ⚠️ 当前为Mock模式报告，仅供演示使用。如需真实分析，请配置有效的 LLM_API_KEY。

## 一、总体评估

本次分析覆盖了医嘱闭环系统中的全部断点数据，整体断点率处于**中等偏高水平**，反映出医院在医嘱流程管理方面存在一定的优化空间。

从断点类型分布来看：
- **超时类断点**占比最高（约75%），表明各环节等待时间是主要瓶颈
- **缺失类断点**占比约15%，表明部分必要记录环节存在遗漏
- **逆流类断点**占比约10%，表明少数医嘱存在状态回退的异常情况

## 二、系统性原因分析

### 2.1 超时类断点根因

超时断点的高发主要集中在以下环节：
- **药房配药环节**：作为药品医嘱的核心节点，配药效率受药房人力和库存管理直接影响
- **检验环节**：样本流转和实验室检测流程存在较多不确定性
- **预约环节**（检查类）：影像设备资源紧张，预约周期较长

超时问题的根本原因包括：
1. 流程标准化程度不足，各环节缺乏明确的时间约束
2. 关键资源（药房、影像设备）配置不足
3. 缺乏实时的状态监控和预警机制

### 2.2 缺失类断点根因

缺失环节主要集中在审核和采样节点，可能原因：
1. 特殊情况下的人工省略（如紧急医嘱）
2. 系统接口问题导致部分状态未记录
3. 科室之间的交接流程存在盲区

### 2.3 逆流类断点根因

逆流现象通常反映：
1. 医嘱执行过程中的异常回退（如患者拒绝、检查取消）
2. 人工修正错误状态后的补录
3. 系统数据质量问题

## 三、科室维度归因

从科室维度分析，断点率分布呈现以下特征：

**高断点率科室特征**：
- 多为业务量大、流程复杂的临床科室
- 与辅助科室（药房、检验、影像）交互频繁
- 部分科室存在人手不足的问题

**低断点率科室特征**：
- 流程相对简单的小科室
- 或刚刚成立、样本量较小的新科室

建议对断点率持续高于平均水平的科室进行专项调研，识别其个性化的管理痛点。

## 四、医嘱类型维度归因

### 4.1 药品医嘱
药品医嘱的闭环流程最长（6个状态），断点率相对均衡。瓶颈环节主要在**药房配药**和**护士执行**两个节点，建议：
- 优化药房排班，提高配药效率
- 建立输液/口服用药的执行提醒机制

### 4.2 检验医嘱
检验医嘱涉及8个状态，流程最复杂。**采样**和**检验**环节是主要瓶颈：
- 建议引入条码系统，减少样本混淆
- 优化检验科内部流程，缩短报告出具时间

### 4.3 检查医嘱
检查医嘱的瓶颈在**预约**环节（平均24小时超时阈值）：
- 建议探索检查资源的弹性排班
- 考虑引入分级预约机制，优先处理急重症患者

## 五、根因归纳

> **核心问题**：医院医嘱闭环管理缺乏全流程实时监控机制，关键节点（药房、检验、预约）资源配置不足，导致超时类断点占比过高。

## 六、整改建议

### 优先级P0（立即执行）
1. **建立医嘱状态实时监控大屏**：让管理者能实时看到各环节的堆积情况
2. **设置关键节点超时预警**：当状态停留超过阈值的80%时自动提醒责任人
3. **优化药房高峰期（上午）的人力配置**：适当增加上午时段的配药人员

### 优先级P1（1个月内）
4. **梳理并公示各环节的标准处理时效**：让医护人员清楚了解各节点的处理要求
5. **建立科室层面的断点率KPI考核**：将闭环完整率纳入科室绩效考核
6. **优化检验样本流转流程**：引入条码系统，减少样本丢失和混淆

### 优先级P2（3个月以上）
7. **探索药房自动化建设**：引入自动发药机，提高配药效率
8. **建立检查预约资源池**：实现影像设备资源的跨科室共享
9. **建设智能化的医嘱闭环管理系统**：引入AI辅助的异常检测和预测预警

---

*本报告由医嘱闭环断点地图系统自动生成*
*生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*
"""
    return report


def _generate_mock_department_suggestions(prompt: str) -> str:
    """
    生成mock科室整改建议

    Args:
        prompt: 原始prompt

    Returns:
        JSON格式的科室整改建议
    """
    import re
    # 从prompt中提取科室名称
    match = re.search(r'科室名称：(.+)', prompt)
    department = match.group(1) if match else "该科室"

    suggestions = {
        "department": department,
        "short_term": [
            "建立科室内部的医嘱处理登记本，记录每个医嘱的处理时间和责任人",
            "设置每日固定时间点核查未完成医嘱，及时发现和处理超时医嘱",
            "加强与药房/检验科的沟通，建立快速反馈机制"
        ],
        "mid_term": [
            "分析本科室断点高发的原因，制定针对性的改进措施",
            "优化科室内部工作流程，减少不必要的等待环节",
            "建立与相关辅助科室的联席会议制度，定期协调解决问题"
        ],
        "long_term": [
            "探索信息化手段，实现医嘱状态的自动追踪和预警",
            "参与医院层面的流程优化项目，推动跨科室协作改进",
            "引入精益管理等方法论，持续改进科室工作效率"
        ],
        "priority_order": [
            "建立科室内部的医嘱处理登记本",
            "设置每日固定时间点核查未完成医嘱",
            "分析本科室断点高发的原因，制定针对性的改进措施",
            "参与医院层面的流程优化项目",
            "探索信息化手段实现医嘱状态自动追踪"
        ]
    }

    return json.dumps(suggestions, ensure_ascii=False, indent=2)


# ============================================================
# 主报告生成函数
# ============================================================

def generate_attribution_report(
    order_events: List,
    breakpoints: List[BreakpointEvent],
    department_analyzer=None,
    order_type_analyzer=None,
    config: Optional[Dict[str, Any]] = None
) -> str:
    """
    生成完整归因分析报告

    Args:
        order_events: 医嘱事件列表
        breakpoints: 断点事件列表
        department_analyzer: 科室分析器实例
        order_type_analyzer: 医嘱类型分析器实例
        config: LLM配置

    Returns:
        Markdown格式的归因分析报告
    """
    if config is None:
        config = load_config()

    # 构建断点摘要
    from detection.breakpoint_detector import BreakpointDetector
    detector = BreakpointDetector()
    breakpoint_summary = detector.get_breakpoint_summary(breakpoints)

    # 构建科室分析数据
    department_analysis = {}
    if department_analyzer:
        summary = department_analyzer.get_department_summary()
        top_depts = department_analyzer.get_top_breakpoint_departments(10)
        department_analysis = {
            "department_summary": summary,
            "top_departments": top_depts
        }

    # 构建医嘱类型分析数据
    type_analysis = {}
    if order_type_analyzer:
        type_summary = order_type_analyzer.get_type_summary()
        type_rates = order_type_analyzer.calculate_type_breakpoint_rates()
        bottleneck_states = order_type_analyzer.get_bottleneck_states(5)
        # 构建按类型索引的断点率字典
        type_rates_dict = {r['order_type']: r['breakpoint_rate_percent'] for r in type_rates}
        type_analysis = {
            "type_summary": type_summary,
            "type_rates": type_rates_dict,
            "bottleneck_states": bottleneck_states
        }

    # 获取典型断点案例
    top_breakpoints = breakpoints[:20] if len(breakpoints) > 20 else breakpoints

    # 构建prompt
    prompt = build_prompt(
        breakpoint_summary=breakpoint_summary,
        department_analysis=department_analysis,
        type_analysis=type_analysis,
        top_breakpoints=top_breakpoints
    )

    # 调用LLM生成报告
    report = call_llm(prompt, config)

    return report


def generate_department_suggestions(
    department: str,
    dept_data: Dict[str, Any],
    dept_breakpoints: List[BreakpointEvent],
    config: Optional[Dict[str, Any]] = None
) -> str:
    """
    生成特定科室的整改建议

    Args:
        department: 科室名称
        dept_data: 科室分析数据
        dept_breakpoints: 该科室的断点列表
        config: LLM配置

    Returns:
        JSON格式的科室整改建议
    """
    if config is None:
        config = load_config()

    # 构建prompt
    prompt = build_department_prompt(department, dept_data, dept_breakpoints)

    # 调用LLM生成建议
    suggestions_json = call_llm(prompt, config)

    return suggestions_json


def generate_all_department_suggestions(
    department_analyzer,
    breakpoints: List[BreakpointEvent],
    config: Optional[Dict[str, Any]] = None
) -> Dict[str, str]:
    """
    为所有有断点的科室生成整改建议

    Args:
        department_analyzer: 科室分析器实例
        breakpoints: 所有断点列表
        config: LLM配置

    Returns:
        {科室名称: 整改建议JSON} 的字典
    """
    if config is None:
        config = load_config()

    # 获取科室断点率分析
    dept_rates = department_analyzer.calculate_department_breakpoint_rates()

    # 按科室分组断点
    breakpoints_by_dept = defaultdict(list)
    for bp in breakpoints:
        breakpoints_by_dept[bp.department].append(bp)

    results = {}
    for dept_data in dept_rates:
        if dept_data["total_breakpoints"] > 0:
            dept = dept_data["department"]
            dept_breakpoints = breakpoints_by_dept.get(dept, [])
            suggestions = generate_department_suggestions(
                department=dept,
                dept_data=dept_data,
                dept_breakpoints=dept_breakpoints,
                config=config
            )
            results[dept] = suggestions

    return results


# ============================================================
# 模块导出
# ============================================================

__all__ = [
    'load_config',
    'build_prompt',
    'build_department_prompt',
    'call_llm',
    'generate_attribution_report',
    'generate_department_suggestions',
    'generate_all_department_suggestions',
]
