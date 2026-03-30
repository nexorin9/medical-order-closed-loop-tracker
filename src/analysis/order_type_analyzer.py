"""
医嘱类型断点分布分析器

按医嘱类型（药品/检验/检查）统计断点分布和各环节平均停留时间。
"""
from typing import List, Dict, Any, Optional
from collections import defaultdict
from datetime import datetime

import sys
import os

# 添加src路径以支持导入
_src_path = os.path.join(os.path.dirname(__file__), '..')
if _src_path not in sys.path:
    sys.path.insert(0, _src_path)

from models.order_types import OrderType, BreakpointType
from models.order_event import OrderEvent
from models.breakpoint_event import BreakpointEvent


class OrderTypeAnalyzer:
    """
    医嘱类型断点分布分析器

    按医嘱类型统计闭环完整率和断点率，识别各类型医嘱的瓶颈环节。
    """

    def __init__(self, order_events: Optional[List[OrderEvent]] = None, breakpoints: Optional[List[BreakpointEvent]] = None):
        """
        初始化医嘱类型断点分布分析器

        Args:
            order_events: 医嘱事件列表（用于计算各类型医嘱总数）
            breakpoints: 断点事件列表（用于计算各类型断点数）
        """
        self.order_events = order_events or []
        self.breakpoints = breakpoints or []

        # 预计算统计数据
        self._type_order_counts: Dict[str, int] = defaultdict(int)
        self._type_breakpoint_counts: Dict[str, int] = defaultdict(int)
        self._type_breakpoint_by_type: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))

        # 状态停留时间统计
        self._state_durations: Dict[str, List[float]] = defaultdict(list)

        self._calculate_stats()

    def _calculate_stats(self) -> None:
        """预计算医嘱类型统计数据"""
        # 统计各类型医嘱数量
        for event in self.order_events:
            order_type = event.order_type.value if isinstance(event.order_type, OrderType) else event.order_type
            self._type_order_counts[order_type] += 1

        # 统计各类型断点数量
        for bp in self.breakpoints:
            order_type = bp.order_type.value if isinstance(bp.order_type, OrderType) else bp.order_type
            bp_type = bp.breakpoint_type.value if isinstance(bp.breakpoint_type, BreakpointType) else bp.breakpoint_type
            self._type_breakpoint_counts[order_type] += 1
            self._type_breakpoint_by_type[order_type][bp_type] += 1

    def calculate_type_breakpoint_rates(self) -> List[Dict[str, Any]]:
        """
        计算各类型医嘱断点率

        Returns:
            医嘱类型断点率列表
        """
        rates = []

        for order_type in [OrderType.MEDICATION.value, OrderType.LAB.value, OrderType.IMAGING.value]:
            total_orders = self._type_order_counts.get(order_type, 0)
            total_breakpoints = self._type_breakpoint_counts.get(order_type, 0)

            # 计算整体断点率
            if total_orders > 0:
                breakpoint_rate = total_breakpoints / total_orders
            else:
                breakpoint_rate = 0.0

            # 计算各断点类型的分布
            type_breakdown = {}
            for bp_type in [BreakpointType.TIMEOUT.value, BreakpointType.MISSING_STATE.value, BreakpointType.REVERSE_FLOW.value]:
                count = self._type_breakpoint_by_type[order_type].get(bp_type, 0)
                type_breakdown[bp_type] = {
                    "count": count,
                    "rate": count / total_orders if total_orders > 0 else 0.0
                }

            rates.append({
                "order_type": order_type,
                "total_orders": total_orders,
                "total_breakpoints": total_breakpoints,
                "breakpoint_rate": breakpoint_rate,
                "breakpoint_rate_percent": breakpoint_rate * 100,
                "complete_orders": total_orders - total_breakpoints,
                "type_breakdown": type_breakdown,
            })

        return rates

    def calculate_avg_state_duration(self) -> Dict[str, Dict[str, float]]:
        """
        计算各类型医嘱各状态的平均停留时间

        Returns:
            {医嘱类型: {状态: 平均停留时间(小时)}} 的字典
        """
        # 从断点数据中提取状态停留时间
        # 对于TIMEOUT类型的断点，hours_elapsed就是该状态的停留时间
        state_durations_by_type: Dict[str, Dict[str, List[float]]] = defaultdict(lambda: defaultdict(list))

        for bp in self.breakpoints:
            order_type = bp.order_type.value if isinstance(bp.order_type, OrderType) else bp.order_type
            bp_type = bp.breakpoint_type.value if isinstance(bp.breakpoint_type, BreakpointType) else bp.breakpoint_type

            if bp_type == BreakpointType.TIMEOUT.value:
                state_durations_by_type[order_type][bp.last_state].append(bp.hours_elapsed)

        # 计算平均值
        avg_durations: Dict[str, Dict[str, float]] = {}
        for order_type in [OrderType.MEDICATION.value, OrderType.LAB.value, OrderType.IMAGING.value]:
            avg_durations[order_type] = {}
            for state, durations in state_durations_by_type[order_type].items():
                if durations:
                    avg_durations[order_type][state] = sum(durations) / len(durations)
                else:
                    avg_durations[order_type][state] = 0.0

        return avg_durations

    def get_bottleneck_states(self, top_n: int = 5) -> Dict[str, List[Dict[str, Any]]]:
        """
        识别停留时间最长的瓶颈状态

        Args:
            top_n: 每种医嘱类型返回的瓶颈状态数量，默认为5

        Returns:
            {医嘱类型: [{state, avg_duration, count}]} 的字典，按停留时间降序排列
        """
        avg_durations = self.calculate_avg_state_duration()
        bottlenecks: Dict[str, List[Dict[str, Any]]] = {}

        for order_type, state_durations in avg_durations.items():
            if not state_durations:
                bottlenecks[order_type] = []
                continue

            # 计算每个状态的统计数据
            state_stats: List[Dict[str, Any]] = []
            for state, avg_duration in state_durations.items():
                # 统计该状态的超时断点数量
                count = sum(
                    1 for bp in self.breakpoints
                    if (bp.order_type.value if isinstance(bp.order_type, OrderType) else bp.order_type) == order_type
                    and (bp.breakpoint_type.value if isinstance(bp.breakpoint_type, BreakpointType) else bp.breakpoint_type) == BreakpointType.TIMEOUT.value
                    and bp.last_state == state
                )
                state_stats.append({
                    "state": state,
                    "avg_duration": avg_duration,
                    "timeout_count": count,
                })

            # 按平均停留时间降序排列
            state_stats.sort(key=lambda x: x["avg_duration"], reverse=True)
            bottlenecks[order_type] = state_stats[:top_n]

        return bottlenecks

    def get_type_summary(self) -> Dict[str, Any]:
        """
        获取医嘱类型汇总统计

        Returns:
            包含汇总统计信息的字典
        """
        rates = self.calculate_type_breakpoint_rates()

        if not rates:
            return {
                "total_types": 0,
                "total_orders": 0,
                "total_breakpoints": 0,
                "overall_breakpoint_rate": 0.0,
            }

        total_orders = sum(r["total_orders"] for r in rates)
        total_breakpoints = sum(r["total_breakpoints"] for r in rates)

        return {
            "total_types": len(rates),
            "total_orders": total_orders,
            "total_breakpoints": total_breakpoints,
            "overall_breakpoint_rate": total_breakpoints / total_orders if total_orders > 0 else 0.0,
            "overall_breakpoint_rate_percent": (total_breakpoints / total_orders * 100) if total_orders > 0 else 0.0,
        }

    def render_type_summary(self) -> str:
        """
        渲染医嘱类型断点摘要（Markdown格式）

        Returns:
            Markdown格式的摘要字符串
        """
        rates = self.calculate_type_breakpoint_rates()
        bottlenecks = self.get_bottleneck_states()

        if not rates:
            return "# 医嘱类型断点分析\n\n暂无数据"

        lines = []
        lines.append("# 医嘱类型断点分析\n")

        # 汇总信息
        summary = self.get_type_summary()
        lines.append("## 汇总统计\n")
        lines.append(f"- 医嘱类型数：{summary['total_types']}")
        lines.append(f"- 医嘱总数：{summary['total_orders']}")
        lines.append(f"- 断点总数：{summary['total_breakpoints']}")
        lines.append(f"- 整体断点率：{summary['overall_breakpoint_rate_percent']:.1f}%")
        lines.append("")

        # 医嘱类型断点率表格
        lines.append("## 各类医嘱断点率\n")
        lines.append("| 医嘱类型 | 医嘱总数 | 断点总数 | 断点率 | 完整率 |")
        lines.append("|---------|---------|---------|--------|--------|")

        for r in rates:
            order_type = r["order_type"]
            # 中文名称映射
            type_name_map = {
                OrderType.MEDICATION.value: "药品",
                OrderType.LAB.value: "检验",
                OrderType.IMAGING.value: "检查",
            }
            type_name = type_name_map.get(order_type, order_type)
            total_orders = r["total_orders"]
            total_breakpoints = r["total_breakpoints"]
            breakpoint_rate = r["breakpoint_rate_percent"]
            complete_rate = 100.0 - breakpoint_rate

            lines.append(f"| {type_name} | {total_orders} | {total_breakpoints} | {breakpoint_rate:.1f}% | {complete_rate:.1f}% |")

        lines.append("")

        # 各类型断点类型分布
        lines.append("## 各类医嘱断点类型分布\n")
        lines.append("| 医嘱类型 | 超时(TIMEOUT) | 缺失(MISSING) | 逆流(REVERSE) |")
        lines.append("|---------|--------------|--------------|--------------|")

        type_name_map = {
            OrderType.MEDICATION.value: "药品",
            OrderType.LAB.value: "检验",
            OrderType.IMAGING.value: "检查",
        }

        for r in rates:
            order_type = r["order_type"]
            type_name = type_name_map.get(order_type, order_type)
            breakdown = r.get("type_breakdown", {})
            timeout_count = breakdown.get(BreakpointType.TIMEOUT.value, {}).get("count", 0)
            missing_count = breakdown.get(BreakpointType.MISSING_STATE.value, {}).get("count", 0)
            reverse_count = breakdown.get(BreakpointType.REVERSE_FLOW.value, {}).get("count", 0)

            lines.append(f"| {type_name} | {timeout_count} | {missing_count} | {reverse_count} |")

        lines.append("")

        # 瓶颈状态分析
        lines.append("## 瓶颈状态分析（平均停留时间最长）\n")

        for order_type, type_bottlenecks in bottlenecks.items():
            type_name = type_name_map.get(order_type, order_type)
            lines.append(f"### {type_name}医嘱\n")

            if not type_bottlenecks:
                lines.append("暂无瓶颈数据\n")
                continue

            lines.append("| 状态 | 平均停留时间(小时) | 超时断点数 |")
            lines.append("|------|------------------|-----------|")

            for bs in type_bottlenecks:
                lines.append(f"| {bs['state']} | {bs['avg_duration']:.1f} | {bs['timeout_count']} |")

            lines.append("")

        return "\n".join(lines)

    def render_full_report(self) -> str:
        """
        生成完整的医嘱类型分析报告

        Returns:
            Markdown格式的完整报告
        """
        return self.render_type_summary()