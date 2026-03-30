"""
Sankey断点地图数据生成器

生成用于ECharts Sankey图的节点和链接数据，清晰展示医嘱流转路径和断点位置。
"""
from typing import List, Dict, Any, Optional
from collections import defaultdict
from datetime import datetime
import json
import os

import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from models.order_types import OrderType, BreakpointType
from models.order_event import OrderEvent
from models.breakpoint_event import BreakpointEvent


class SankeyDataGenerator:
    """
    Sankey断点地图数据生成器

    根据医嘱事件和断点数据生成ECharts Sankey图所需的节点和链接数据。
    Sankey图展示医嘱在各状态之间的流转情况，节点大小反映医嘱数量，
    链接粗细反映流转量，断点节点特殊标记。
    """

    # 医嘱类型中文名称映射
    ORDER_TYPE_NAMES = {
        OrderType.MEDICATION.value: "药品",
        OrderType.LAB.value: "检验",
        OrderType.IMAGING.value: "检查",
    }

    # 状态中文名称映射（用于显示）
    STATE_NAMES = {
        "ORDER_CREATED": "开医嘱",
        "ORDER_审核": "审核",
        "药房配药": "配药",
        "药房发药": "发药",
        "护士执行": "执行",
        "病历记录": "病历",
        "采样": "采样",
        "送检": "送检",
        "实验室接收": "实验室接收",
        "检验": "检验",
        "审核报告": "审核报告",
        "预约": "预约",
        "检查执行": "检查执行",
        "出报告": "出报告",
    }

    def __init__(
        self,
        order_events: Optional[List[OrderEvent]] = None,
        breakpoints: Optional[List[BreakpointEvent]] = None
    ):
        """
        初始化Sankey数据生成器

        Args:
            order_events: 医嘱事件列表
            breakpoints: 断点事件列表
        """
        self.order_events = order_events or []
        self.breakpoints = breakpoints or []

        # 状态流转路径定义
        self._flows = {
            OrderType.MEDICATION.value: [
                "ORDER_CREATED", "ORDER_审核", "药房配药", "药房发药", "护士执行", "病历记录"
            ],
            OrderType.LAB.value: [
                "ORDER_CREATED", "ORDER_审核", "采样", "送检", "实验室接收", "检验", "审核报告", "病历记录"
            ],
            OrderType.IMAGING.value: [
                "ORDER_CREATED", "ORDER_审核", "预约", "检查执行", "出报告", "病历记录"
            ],
        }

        # 预计算数据
        self._state_counts: Dict[str, int] = defaultdict(int)
        self._transition_counts: Dict[tuple, int] = defaultdict(int)
        self._state_breakpoint_counts: Dict[str, int] = defaultdict(int)
        self._order_type_counts: Dict[str, int] = defaultdict(int)

        self._calculate_stats()

    def _calculate_stats(self) -> None:
        """预计算统计数据"""
        # 按order_id分组事件
        orders_by_id: Dict[str, List[OrderEvent]] = defaultdict(list)
        for event in self.order_events:
            orders_by_id[event.order_id].append(event)

        # 统计各状态数量和流转次数
        for order_id, events in orders_by_id.items():
            if not events:
                continue

            # 获取医嘱类型
            first_event = events[0]
            order_type = first_event.order_type.value if isinstance(first_event.order_type, OrderType) else first_event.order_type
            self._order_type_counts[order_type] += 1

            # 按时间排序
            sorted_events = sorted(events, key=lambda e: e.updated_at)

            # 统计各状态出现次数
            seen_states = set()
            for event in sorted_events:
                status = event.order_status.value if hasattr(event.order_status, 'value') else event.order_status
                self._state_counts[status] += 1
                seen_states.add(status)

            # 统计状态流转次数
            for i in range(len(sorted_events) - 1):
                current_status = sorted_events[i].order_status.value if hasattr(sorted_events[i].order_status, 'value') else sorted_events[i].order_status
                next_status = sorted_events[i + 1].order_status.value if hasattr(sorted_events[i + 1].order_status, 'value') else sorted_events[i + 1].order_status
                self._transition_counts[(current_status, next_status)] += 1

        # 统计各状态的断点数量
        for bp in self.breakpoints:
            last_state = bp.last_state
            self._state_breakpoint_counts[last_state] += 1

    def build_sankey_nodes(self, include_breakpoint_info: bool = True) -> List[Dict[str, Any]]:
        """
        构建Sankey节点列表

        Args:
            include_breakpoint_info: 是否包含断点信息

        Returns:
            Sankey节点列表，每个节点包含name、value、breakpoint标记等信息
        """
        nodes = []

        # 收集所有状态
        all_states = set(self._state_counts.keys())

        # 为每种医嘱类型添加其完整流转路径上的状态
        for order_type, flow in self._flows.items():
            all_states.update(flow)

        # 按医嘱类型组织状态，生成节点
        node_order = []  # 维护节点顺序

        for order_type, flow in self._flows.items():
            type_name = self.ORDER_TYPE_NAMES.get(order_type, order_type)
            for state in flow:
                node_name = f"{type_name}-{state}"
                if node_name not in node_order:
                    node_order.append(node_name)

                    # 获取状态中文名
                state_name = self.STATE_NAMES.get(state, state)
                full_name = f"{type_name}-{state_name}"

                # 计算该状态的断点率
                state_total = self._state_counts.get(state, 0)
                breakpoint_count = self._state_breakpoint_counts.get(state, 0)
                breakpoint_rate = breakpoint_count / state_total if state_total > 0 else 0.0

                node = {
                    "name": full_name,
                    "order_type": order_type,
                    "state": state,
                    "state_name": state_name,
                    "value": state_total,
                    "breakpoint_count": breakpoint_count,
                }

                if include_breakpoint_info:
                    node["has_breakpoint"] = breakpoint_count > 0
                    node["breakpoint_rate"] = breakpoint_rate

                nodes.append(node)

        return nodes

    def build_sankey_links(self, include_breakpoint_rate: bool = True) -> List[Dict[str, Any]]:
        """
        构建Sankey链接列表

        Args:
            include_breakpoint_rate: 是否包含断点率信息

        Returns:
            Sankey链接列表，每个链接包含source、target、value等信息
        """
        links = []

        # 遍历所有流转类型
        for order_type, flow in self._flows.items():
            type_name = self.ORDER_TYPE_NAMES.get(order_type, order_type)

            # 为每对相邻状态创建链接
            for i in range(len(flow) - 1):
                source_state = flow[i]
                target_state = flow[i + 1]

                # 获取流转次数
                transition_count = self._transition_counts.get((source_state, target_state), 0)

                # 如果没有实际流转数据，使用估算
                if transition_count == 0:
                    # 使用源状态的订单数作为估算
                    transition_count = self._state_counts.get(source_state, 0)

                # 计算该流转的断点率
                source_breakpoints = self._state_breakpoint_counts.get(source_state, 0)
                breakpoint_rate = source_breakpoints / transition_count if transition_count > 0 else 0.0

                link = {
                    "source": f"{type_name}-{self.STATE_NAMES.get(source_state, source_state)}",
                    "target": f"{type_name}-{self.STATE_NAMES.get(target_state, target_state)}",
                    "value": transition_count,
                    "order_type": order_type,
                    "source_state": source_state,
                    "target_state": target_state,
                }

                if include_breakpoint_rate:
                    link["breakpoint_rate"] = breakpoint_rate

                links.append(link)

        return links

    def generate_sankey_json(self, output_path: Optional[str] = None) -> Dict[str, Any]:
        """
        生成完整的Sankey图JSON数据

        Args:
            output_path: 可选，输出文件路径

        Returns:
            包含nodes和links的完整Sankey数据字典
        """
        nodes = self.build_sankey_nodes()
        links = self.build_sankey_links()

        sankey_data = {
            "nodes": nodes,
            "links": links,
            "meta": {
                "generated_at": datetime.now().isoformat(),
                "total_orders": sum(self._order_type_counts.values()),
                "total_states": len(nodes),
                "total_transitions": len(links),
                "total_breakpoints": len(self.breakpoints),
                "order_type_counts": dict(self._order_type_counts),
            }
        }

        if output_path:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(sankey_data, f, ensure_ascii=False, indent=2)

        return sankey_data

    def get_order_type_flow(self, order_type: str) -> List[str]:
        """
        获取指定医嘱类型的完整流转路径

        Args:
            order_type: 医嘱类型

        Returns:
            状态列表
        """
        return self._flows.get(order_type, [])

    def get_all_flows(self) -> Dict[str, List[str]]:
        """
        获取所有医嘱类型的流转路径

        Returns:
            {医嘱类型: [状态列表]} 的字典
        """
        return self._flows.copy()

    def get_state_statistics(self) -> Dict[str, Any]:
        """
        获取各状态的详细统计信息

        Returns:
            包含各状态统计信息的字典
        """
        stats = {}

        for state, count in self._state_counts.items():
            breakpoint_count = self._state_breakpoint_counts.get(state, 0)
            stats[state] = {
                "total_count": count,
                "breakpoint_count": breakpoint_count,
                "breakpoint_rate": breakpoint_count / count if count > 0 else 0.0,
            }

        return stats

    def get_transition_statistics(self) -> Dict[str, Any]:
        """
        获取各状态流转的详细统计信息

        Returns:
            包含各流转统计信息的字典
        """
        stats = {}

        for (source, target), count in self._transition_counts.items():
            source_name = self.STATE_NAMES.get(source, source)
            target_name = self.STATE_NAMES.get(target, target)
            key = f"{source_name} -> {target_name}"

            stats[key] = {
                "source": source,
                "target": target,
                "source_name": source_name,
                "target_name": target_name,
                "transition_count": count,
            }

        return stats


def generate_sankey_from_data(
    order_events: List[OrderEvent],
    breakpoints: List[BreakpointEvent],
    output_path: str
) -> Dict[str, Any]:
    """
    便捷函数：从医嘱事件和断点数据生成Sankey JSON

    Args:
        order_events: 医嘱事件列表
        breakpoints: 断点事件列表
        output_path: 输出文件路径

    Returns:
        Sankey数据字典
    """
    generator = SankeyDataGenerator(order_events, breakpoints)
    return generator.generate_sankey_json(output_path)
