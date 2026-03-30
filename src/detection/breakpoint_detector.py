"""
断点检测引擎

实现核心断点检测逻辑：
- 超时检测：状态停留超过阈值
- 状态缺失检测：应有记录却缺失
- 逆向流转检测：状态异常回退
"""
from datetime import datetime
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


# ============================================================
# 状态机定义（内联，避免相对导入问题）
# ============================================================

# 药品医嘱状态流转路径
MEDICATION_STATUS_FLOW: List[str] = [
    "ORDER_CREATED", "ORDER_审核", "药房配药", "药房发药", "护士执行", "病历记录"
]

# 药品医嘱超时阈值（小时）
MEDICATION_TIMEOUT_HOURS: dict[str, float] = {
    "ORDER_CREATED": 1.0,
    "ORDER_审核": 2.0,
    "药房配药": 4.0,
    "药房发药": 2.0,
    "护士执行": 8.0,
    "病历记录": 24.0,
}

# 检验医嘱状态流转路径
LAB_STATUS_FLOW: List[str] = [
    "ORDER_CREATED", "ORDER_审核", "采样", "送检", "实验室接收", "检验", "审核报告", "病历记录"
]

# 检验医嘱超时阈值（小时）
LAB_TIMEOUT_HOURS: dict[str, float] = {
    "ORDER_CREATED": 1.0,
    "ORDER_审核": 2.0,
    "采样": 2.0,
    "送检": 4.0,
    "实验室接收": 1.0,
    "检验": 24.0,
    "审核报告": 4.0,
    "病历记录": 24.0,
}

# 检查医嘱状态流转路径
IMAGING_STATUS_FLOW: List[str] = [
    "ORDER_CREATED", "ORDER_审核", "预约", "检查执行", "出报告", "病历记录"
]

# 检查医嘱超时阈值（小时）
IMAGING_TIMEOUT_HOURS: dict[str, float] = {
    "ORDER_CREATED": 1.0,
    "ORDER_审核": 2.0,
    "预约": 24.0,
    "检查执行": 2.0,
    "出报告": 48.0,
    "病历记录": 24.0,
}


class BreakpointDetector:
    """
    断点检测器

    对医嘱事件序列进行断点检测，识别：
    - TIMEOUT：状态停留超过阈值
    - MISSING_STATE：应有记录却缺失
    - REVERSE_FLOW：状态异常回退
    """

    def __init__(self, engine=None):
        """
        初始化断点检测器

        Args:
            engine: 状态机引擎实例（保留参数，但不使用）
        """
        self.engine = engine

    def _get_flow_and_timeouts(self, order_type: str) -> Tuple[List[str], dict]:
        """获取指定医嘱类型的状态流和时间outs"""
        if order_type == OrderType.MEDICATION.value:
            return MEDICATION_STATUS_FLOW, MEDICATION_TIMEOUT_HOURS
        elif order_type == OrderType.LAB.value:
            return LAB_STATUS_FLOW, LAB_TIMEOUT_HOURS
        elif order_type == OrderType.IMAGING.value:
            return IMAGING_STATUS_FLOW, IMAGING_TIMEOUT_HOURS
        else:
            return [], {}

    def _get_next_expected_state(self, order_type: str, current_state: str) -> Optional[str]:
        """给定当前状态，返回期望的下一状态"""
        flow, _ = self._get_flow_and_timeouts(order_type)
        if current_state not in flow:
            return None
        idx = flow.index(current_state)
        if idx >= len(flow) - 1:
            return None
        return flow[idx + 1]

    def _get_timeout_for_state(self, order_type: str, state: str) -> Optional[float]:
        """获取某状态的超时阈值"""
        _, timeouts = self._get_flow_and_timeouts(order_type)
        return timeouts.get(state)

    def _is_final_state(self, order_type: str, state: str) -> bool:
        """判断是否为终态"""
        flow, _ = self._get_flow_and_timeouts(order_type)
        return state == flow[-1] if flow else False

    def detect_timeout_breakpoints(
        self,
        order_events: List[OrderEvent],
        reference_time: Optional[datetime] = None
    ) -> List[BreakpointEvent]:
        """
        检测超时断点（状态停留超过阈值）

        算法：
        1. 按order_id分组医嘱事件
        2. 对每个医嘱，按时间排序状态事件
        3. 检查每个状态的持续时间是否超过阈值
        4. 如果当前状态超过阈值，且没有进入下一状态，报告超时

        Args:
            order_events: 医嘱事件列表
            reference_time: 参考时间（用于计算未完成医嘱的超时），默认为当前时间

        Returns:
            超时断点事件列表
        """
        if reference_time is None:
            reference_time = datetime.now()

        breakpoints = []
        # 按order_id分组
        orders_by_id: Dict[str, List[OrderEvent]] = defaultdict(list)
        for event in order_events:
            orders_by_id[event.order_id].append(event)

        for order_id, events in orders_by_id.items():
            if not events:
                continue

            # 获取第一个事件来确定医嘱类型和科室
            first_event = events[0]
            order_type = first_event.order_type.value if isinstance(first_event.order_type, OrderType) else first_event.order_type
            department = first_event.department
            patient_id = first_event.patient_id

            # 按时间排序
            sorted_events = sorted(events, key=lambda e: e.updated_at)

            # 检查每个状态是否超时
            for i, event in enumerate(sorted_events):
                status = event.order_status.value if hasattr(event.order_status, 'value') else event.order_status
                timeout_hours = self._get_timeout_for_state(order_type, status)

                if timeout_hours is None:
                    continue

                # 确定下一状态的期望时间和实际时间
                next_expected_state = self._get_next_expected_state(order_type, status)

                # 如果是终态，不检测超时
                if next_expected_state is None:
                    continue

                # 计算从当前状态到下一状态的时间差
                if i < len(sorted_events) - 1:
                    # 存在下一状态，计算时间差
                    next_event = sorted_events[i + 1]
                    hours_elapsed = (next_event.updated_at - event.updated_at).total_seconds() / 3600
                else:
                    # 没有下一状态，以参考时间计算
                    hours_elapsed = (reference_time - event.updated_at).total_seconds() / 3600

                # 如果超过阈值，报告超时断点
                if hours_elapsed > timeout_hours:
                    bp = BreakpointEvent(
                        patient_id=patient_id,
                        order_id=order_id,
                        order_type=OrderType(order_type) if isinstance(order_type, str) else order_type,
                        breakpoint_type=BreakpointType.TIMEOUT,
                        expected_next_state=next_expected_state,
                        last_state=status,
                        last_state_at=event.updated_at,
                        hours_elapsed=hours_elapsed,
                        department=department,
                        description=f"状态「{status}」停留了{hours_elapsed:.1f}小时，超过阈值{timeout_hours}小时"
                    )
                    breakpoints.append(bp)

        return breakpoints

    def detect_missing_state_breakpoints(
        self,
        order_events: List[OrderEvent]
    ) -> List[BreakpointEvent]:
        """
        检测缺失环节断点（应有记录却缺失）

        算法：
        1. 按order_id分组医嘱事件
        2. 对每个医嘱，获取其完整流转路径
        3. 检查是否有必须经过的状态被跳过（不允许跳跃的路径）
        4. 如果中间状态缺失，报告缺失断点

        Args:
            order_events: 医嘱事件列表

        Returns:
            缺失环节断点事件列表
        """
        breakpoints = []

        # 按order_id分组
        orders_by_id: Dict[str, List[OrderEvent]] = defaultdict(list)
        for event in order_events:
            orders_by_id[event.order_id].append(event)

        for order_id, events in orders_by_id.items():
            if not events:
                continue

            # 获取第一个事件来确定医嘱类型和科室
            first_event = events[0]
            order_type = first_event.order_type.value if isinstance(first_event.order_type, OrderType) else first_event.order_type
            department = first_event.department
            patient_id = first_event.patient_id

            # 获取该医嘱类型的完整流转路径
            flow, _ = self._get_flow_and_timeouts(order_type)
            if not flow:
                continue

            # 按时间排序事件，获取实际经过的状态序列
            sorted_events = sorted(events, key=lambda e: e.updated_at)
            actual_states = []
            for event in sorted_events:
                status = event.order_status.value if hasattr(event.order_status, 'value') else event.order_status
                if status not in actual_states:
                    actual_states.append(status)

            # 检查缺失的状态（允许跳过首尾状态，但不允许跳过中间状态）
            for i, flow_state in enumerate(flow):
                # 跳过首尾状态
                if i == 0 or i == len(flow) - 1:
                    continue

                # 如果该状态不在实际状态中
                if flow_state not in actual_states:
                    # 检查是否是必须的中间状态被跳过
                    # 查找实际状态中最大的索引
                    max_actual_idx = -1
                    for state in actual_states:
                        if state in flow:
                            idx = flow.index(state)
                            if idx > max_actual_idx:
                                max_actual_idx = idx

                    # 如果某个中间状态缺失，且实际序列跳到了更后面的状态
                    if max_actual_idx > i:
                        # 确定最后一个状态
                        last_state = actual_states[-1] if actual_states else flow[0]
                        last_event = sorted_events[-1]
                        bp = BreakpointEvent(
                            patient_id=patient_id,
                            order_id=order_id,
                            order_type=OrderType(order_type) if isinstance(order_type, str) else order_type,
                            breakpoint_type=BreakpointType.MISSING_STATE,
                            expected_next_state=flow_state,
                            last_state=last_state,
                            last_state_at=last_event.updated_at,
                            hours_elapsed=0.0,
                            department=department,
                            description=f"缺失必要环节「{flow_state}」，医嘱从「{last_state}」直接跳到了后续状态"
                        )
                        breakpoints.append(bp)

        return breakpoints

    def detect_reverse_flow_breakpoints(
        self,
        order_events: List[OrderEvent]
    ) -> List[BreakpointEvent]:
        """
        检测逆向流转断点（状态异常回退）

        算法：
        1. 按order_id分组医嘱事件
        2. 对每个医嘱，按时间排序状态事件
        3. 检查状态序列是否出现逆序（后面的状态索引小于前面的状态索引）
        4. 如果出现逆序，报告逆向流转断点

        Args:
            order_events: 医嘱事件列表

        Returns:
            逆向流转断点事件列表
        """
        breakpoints = []

        # 按order_id分组
        orders_by_id: Dict[str, List[OrderEvent]] = defaultdict(list)
        for event in order_events:
            orders_by_id[event.order_id].append(event)

        for order_id, events in orders_by_id.items():
            if not events:
                continue

            # 获取第一个事件来确定医嘱类型和科室
            first_event = events[0]
            order_type = first_event.order_type.value if isinstance(first_event.order_type, OrderType) else first_event.order_type
            department = first_event.department
            patient_id = first_event.patient_id

            # 获取该医嘱类型的完整流转路径
            flow, _ = self._get_flow_and_timeouts(order_type)
            if not flow:
                continue

            # 按时间排序
            sorted_events = sorted(events, key=lambda e: e.updated_at)

            # 检查状态序列是否出现逆序
            prev_idx = -1
            for event in sorted_events:
                status = event.order_status.value if hasattr(event.order_status, 'value') else event.order_status
                if status not in flow:
                    continue

                current_idx = flow.index(status)

                # 如果当前状态索引小于前一个状态索引，说明出现了逆序
                if prev_idx >= 0 and current_idx < prev_idx:
                    bp = BreakpointEvent(
                        patient_id=patient_id,
                        order_id=order_id,
                        order_type=OrderType(order_type) if isinstance(order_type, str) else order_type,
                        breakpoint_type=BreakpointType.REVERSE_FLOW,
                        expected_next_state=flow[prev_idx + 1] if prev_idx + 1 < len(flow) else None,
                        last_state=status,
                        last_state_at=event.updated_at,
                        hours_elapsed=0.0,
                        department=department,
                        description=f"状态从「{flow[prev_idx]}」逆流回退到「{status}」，出现异常逆向流转"
                    )
                    breakpoints.append(bp)

                prev_idx = current_idx

        return breakpoints

    def detect_all(
        self,
        order_events: List[OrderEvent],
        reference_time: Optional[datetime] = None,
        enabled_types: Optional[List[str]] = None
    ) -> List[BreakpointEvent]:
        """
        运行全部检测规则，返回断点列表

        Args:
            order_events: 医嘱事件列表
            reference_time: 参考时间（用于计算未完成医嘱的超时）
            enabled_types: 启用的检测类型列表，默认为全部启用

        Returns:
            所有检测到的断点事件列表
        """
        if enabled_types is None:
            enabled_types = ["timeout", "missing_state", "reverse_flow"]

        all_breakpoints = []

        if "timeout" in enabled_types:
            timeout_bps = self.detect_timeout_breakpoints(order_events, reference_time)
            all_breakpoints.extend(timeout_bps)

        if "missing_state" in enabled_types:
            missing_bps = self.detect_missing_state_breakpoints(order_events)
            all_breakpoints.extend(missing_bps)

        if "reverse_flow" in enabled_types:
            reverse_bps = self.detect_reverse_flow_breakpoints(order_events)
            all_breakpoints.extend(reverse_bps)

        return all_breakpoints

    def get_breakpoint_summary(
        self,
        breakpoints: List[BreakpointEvent]
    ) -> Dict[str, Any]:
        """
        返回断点统计摘要

        Args:
            breakpoints: 断点事件列表

        Returns:
            包含各类统计信息的字典
        """
        if not breakpoints:
            return {
                "total": 0,
                "by_type": {},
                "by_order_type": {},
                "by_department": {},
                "by_breakpoint_type_and_department": {}
            }

        # 按类型统计
        by_type: Dict[str, int] = defaultdict(int)
        # 按医嘱类型统计
        by_order_type: Dict[str, int] = defaultdict(int)
        # 按科室统计
        by_department: Dict[str, int] = defaultdict(int)
        # 按断点类型和科室交叉统计
        by_type_and_dept: Dict[Tuple[str, str], int] = defaultdict(int)

        for bp in breakpoints:
            bp_type = bp.breakpoint_type.value if isinstance(bp.breakpoint_type, BreakpointType) else bp.breakpoint_type
            order_type = bp.order_type.value if isinstance(bp.order_type, OrderType) else bp.order_type

            by_type[bp_type] += 1
            by_order_type[order_type] += 1
            by_department[bp.department] += 1
            by_type_and_dept[(bp_type, bp.department)] += 1

        return {
            "total": len(breakpoints),
            "by_type": dict(by_type),
            "by_order_type": dict(by_order_type),
            "by_department": dict(by_department),
            "by_breakpoint_type_and_department": {f"{k[0]}|{k[1]}": v for k, v in by_type_and_dept.items()}
        }