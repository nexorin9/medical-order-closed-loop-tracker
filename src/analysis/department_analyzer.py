"""
科室断点率分析器

按开医嘱科室统计闭环完整率和断点率，支持横向科室对比。
"""
from typing import List, Dict, Any, Optional, Tuple
from collections import defaultdict

import sys
import os

# 添加src路径以支持导入
_src_path = os.path.join(os.path.dirname(__file__), '..')
if _src_path not in sys.path:
    sys.path.insert(0, _src_path)

from models.order_types import OrderType, BreakpointType
from models.order_event import OrderEvent
from models.breakpoint_event import BreakpointEvent


class DepartmentBreakpointAnalyzer:
    """
    科室断点率分析器

    按开医嘱科室统计闭环完整率和断点率，支持横向科室对比。
    """

    def __init__(self, order_events: Optional[List[OrderEvent]] = None, breakpoints: Optional[List[BreakpointEvent]] = None):
        """
        初始化科室断点率分析器

        Args:
            order_events: 医嘱事件列表（用于计算科室医嘱总数）
            breakpoints: 断点事件列表（用于计算科室断点数）
        """
        self.order_events = order_events or []
        self.breakpoints = breakpoints or []

        # 预计算统计数据
        self._department_order_counts: Dict[str, int] = defaultdict(int)
        self._department_breakpoint_counts: Dict[str, int] = defaultdict(int)
        self._department_breakpoint_by_type: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
        self._department_order_by_type: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))

        self._calculate_stats()

    def _calculate_stats(self) -> None:
        """预计算科室统计数据"""
        # 统计各科室医嘱数量
        for event in self.order_events:
            dept = event.department
            order_type = event.order_type.value if isinstance(event.order_type, OrderType) else event.order_type
            self._department_order_counts[dept] += 1
            self._department_order_by_type[dept][order_type] += 1

        # 统计各科室断点数量
        for bp in self.breakpoints:
            dept = bp.department
            bp_type = bp.breakpoint_type.value if isinstance(bp.breakpoint_type, BreakpointType) else bp.breakpoint_type
            self._department_breakpoint_counts[dept] += 1
            self._department_breakpoint_by_type[dept][bp_type] += 1

    def calculate_department_breakpoint_rates(self) -> List[Dict[str, Any]]:
        """
        计算各科室断点率

        Returns:
            科室断点率列表，按断点率降序排列
        """
        rates = []

        # 获取所有科室
        all_departments = set(self._department_order_counts.keys()) | set(self._department_breakpoint_counts.keys())

        for dept in all_departments:
            total_orders = self._department_order_counts.get(dept, 0)
            total_breakpoints = self._department_breakpoint_counts.get(dept, 0)

            # 计算断点率（避免除以零）
            if total_orders > 0:
                breakpoint_rate = total_breakpoints / total_orders
            else:
                breakpoint_rate = 0.0

            # 计算各类型医嘱的断点率
            type_breakpoint_rates = {}
            for order_type in [OrderType.MEDICATION.value, OrderType.LAB.value, OrderType.IMAGING.value]:
                orders_of_type = self._department_order_by_type[dept].get(order_type, 0)
                bps_of_type = sum(
                    self._department_breakpoint_by_type[dept].get(bp_type, 0)
                    for bp_type in [BreakpointType.TIMEOUT.value, BreakpointType.MISSING_STATE.value, BreakpointType.REVERSE_FLOW.value]
                    if bp_type in self._department_breakpoint_by_type[dept]
                )
                # 简化计算：该类型医嘱的断点数 / 该类型医嘱总数
                # 需要重新按类型计算断点
                type_bps = 0
                for bp in self.breakpoints:
                    bp_type = bp.breakpoint_type.value if isinstance(bp.breakpoint_type, BreakpointType) else bp.breakpoint_type
                    bp_order_type = bp.order_type.value if isinstance(bp.order_type, OrderType) else bp.order_type
                    if bp.department == dept and bp_order_type == order_type:
                        type_bps += 1

                if orders_of_type > 0:
                    type_breakpoint_rates[order_type] = type_bps / orders_of_type
                else:
                    type_breakpoint_rates[order_type] = 0.0

            rates.append({
                "department": dept,
                "total_orders": total_orders,
                "total_breakpoints": total_breakpoints,
                "breakpoint_rate": breakpoint_rate,
                "breakpoint_rate_percent": breakpoint_rate * 100,
                "type_breakpoint_rates": type_breakpoint_rates,
                "complete_orders": total_orders - total_breakpoints,
            })

        # 按断点率降序排列
        rates.sort(key=lambda x: x["breakpoint_rate"], reverse=True)
        return rates

    def get_top_breakpoint_departments(self, n: int = 10) -> List[Dict[str, Any]]:
        """
        获取断点率最高的N个科室

        Args:
            n: 返回的科室数量，默认为10

        Returns:
            断点率最高的N个科室信息
        """
        rates = self.calculate_department_breakpoint_rates()
        return rates[:n]

    def get_department_breakpoint_type_distribution(self) -> Dict[str, Dict[str, int]]:
        """
        各科室各类型断点分布

        Returns:
            {科室: {断点类型: 数量}} 的字典
        """
        distribution = {}

        for dept in set(self._department_breakpoint_counts.keys()):
            dept_breakpoints = self._department_breakpoint_by_type[dept]
            distribution[dept] = {
                "TIMEOUT": dept_breakpoints.get(BreakpointType.TIMEOUT.value, 0),
                "MISSING_STATE": dept_breakpoints.get(BreakpointType.MISSING_STATE.value, 0),
                "REVERSE_FLOW": dept_breakpoints.get(BreakpointType.REVERSE_FLOW.value, 0),
                "TOTAL": self._department_breakpoint_counts[dept],
            }

        return distribution

    def get_department_summary(self) -> Dict[str, Any]:
        """
        获取科室汇总统计

        Returns:
            包含汇总统计信息的字典
        """
        rates = self.calculate_department_breakpoint_rates()

        if not rates:
            return {
                "total_departments": 0,
                "total_orders": 0,
                "total_breakpoints": 0,
                "overall_breakpoint_rate": 0.0,
                "departments_with_breakpoints": 0,
            }

        total_orders = sum(r["total_orders"] for r in rates)
        total_breakpoints = sum(r["total_breakpoints"] for r in rates)
        departments_with_breakpoints = sum(1 for r in rates if r["total_breakpoints"] > 0)

        return {
            "total_departments": len(rates),
            "total_orders": total_orders,
            "total_breakpoints": total_breakpoints,
            "overall_breakpoint_rate": total_breakpoints / total_orders if total_orders > 0 else 0.0,
            "overall_breakpoint_rate_percent": (total_breakpoints / total_orders * 100) if total_orders > 0 else 0.0,
            "departments_with_breakpoints": departments_with_breakpoints,
            "departments_without_breakpoints": len(rates) - departments_with_breakpoints,
        }

    def render_department_table(self, top_n: Optional[int] = None) -> str:
        """
        渲染科室断点率表格（Markdown格式）

        Args:
            top_n: 只显示前N个科室，默认为None（显示全部）

        Returns:
            Markdown格式的表格字符串
        """
        rates = self.calculate_department_breakpoint_rates()

        if top_n is not None:
            rates = rates[:top_n]

        if not rates:
            return "| 科室 | 医嘱总数 | 断点总数 | 断点率 | 完整率 |\n|------|---------|---------|--------|--------|\n| - | - | - | - | - |"

        # 构建表格
        lines = []
        lines.append("| 科室 | 医嘱总数 | 断点总数 | 断点率 | 完整率 |")
        lines.append("|------|---------|---------|--------|--------|")

        for r in rates:
            dept = r["department"]
            total_orders = r["total_orders"]
            total_breakpoints = r["total_breakpoints"]
            breakpoint_rate = r["breakpoint_rate_percent"]
            complete_rate = 100.0 - breakpoint_rate

            lines.append(f"| {dept} | {total_orders} | {total_breakpoints} | {breakpoint_rate:.1f}% | {complete_rate:.1f}% |")

        return "\n".join(lines)

    def render_department_type_table(self) -> str:
        """
        渲染科室各类型断点分布表格（Markdown格式）

        Returns:
            Markdown格式的表格字符串
        """
        distribution = self.get_department_breakpoint_type_distribution()

        if not distribution:
            return "| 科室 | 超时 | 缺失 | 逆流 | 合计 |\n|------|------|------|------|------|\n| - | - | - | - | - |"

        # 按总断点数降序排列
        sorted_depts = sorted(
            distribution.keys(),
            key=lambda d: distribution[d]["TOTAL"],
            reverse=True
        )

        # 构建表格
        lines = []
        lines.append("| 科室 | 超时(TIMEOUT) | 缺失(MISSING) | 逆流(REVERSE) | 合计 |")
        lines.append("|------|--------------|--------------|--------------|------|")

        for dept in sorted_depts:
            d = distribution[dept]
            lines.append(f"| {dept} | {d['TIMEOUT']} | {d['MISSING_STATE']} | {d['REVERSE_FLOW']} | {d['TOTAL']} |")

        return "\n".join(lines)

    def render_full_report(self) -> str:
        """
        生成完整的科室分析报告

        Returns:
            Markdown格式的完整报告
        """
        summary = self.get_department_summary()
        rates = self.calculate_department_breakpoint_rates()

        report_lines = []
        report_lines.append("# 科室断点率分析报告\n")

        # 汇总信息
        report_lines.append("## 汇总统计\n")
        report_lines.append(f"- 统计科室数：{summary['total_departments']}")
        report_lines.append(f"- 医嘱总数：{summary['total_orders']}")
        report_lines.append(f"- 断点总数：{summary['total_breakpoints']}")
        report_lines.append(f"- 整体断点率：{summary['overall_breakpoint_rate_percent']:.1f}%")
        report_lines.append(f"- 有断点科室数：{summary['departments_with_breakpoints']}")
        report_lines.append("")

        # 断点率排名表格
        report_lines.append("## 科室断点率排名\n")
        report_lines.append(self.render_department_table(top_n=15))
        report_lines.append("")

        # 各类型断点分布
        report_lines.append("## 科室断点类型分布\n")
        report_lines.append(self.render_department_type_table())
        report_lines.append("")

        return "\n".join(report_lines)