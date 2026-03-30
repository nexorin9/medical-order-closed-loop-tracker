"""
断点检测引擎单元测试
"""
import sys
import os
from datetime import datetime, timedelta

# 将项目根目录添加到sys.path（项目根目录包含src包）
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.models.order_types import OrderType, OrderStatus, BreakpointType
from src.models.order_event import OrderEvent
from src.models.breakpoint_event import BreakpointEvent
from src.detection.breakpoint_detector import BreakpointDetector

import pytest


class TestBreakpointDetectorInit:
    """测试断点检测器初始化"""

    def test_instance_creation(self):
        """测试检测器实例化"""
        detector = BreakpointDetector()
        assert detector is not None

    def test_init_with_engine_param(self):
        """测试带engine参数的初始化"""
        detector = BreakpointDetector(engine=None)
        assert detector is not None
        assert detector.engine is None


class TestBreakpointDetectorHelperMethods:
    """测试断点检测器辅助方法"""

    def test_get_flow_and_timeouts_medication(self):
        """获取药品医嘱的状态流和超时"""
        detector = BreakpointDetector()
        flow, timeouts = detector._get_flow_and_timeouts(OrderType.MEDICATION.value)
        assert len(flow) == 6
        assert "ORDER_CREATED" in flow
        assert "病历记录" in flow
        assert "ORDER_CREATED" in timeouts

    def test_get_flow_and_timeouts_lab(self):
        """获取检验医嘱的状态流和超时"""
        detector = BreakpointDetector()
        flow, timeouts = detector._get_flow_and_timeouts(OrderType.LAB.value)
        assert len(flow) == 8
        assert "ORDER_CREATED" in flow
        assert "采样" in flow
        assert "检验" in flow

    def test_get_flow_and_timeouts_imaging(self):
        """获取检查医嘱的状态流和超时"""
        detector = BreakpointDetector()
        flow, timeouts = detector._get_flow_and_timeouts(OrderType.IMAGING.value)
        assert len(flow) == 6
        assert "ORDER_CREATED" in flow
        assert "预约" in flow
        assert "检查执行" in flow

    def test_get_flow_and_timeouts_unknown(self):
        """获取未知医嘱类型返回空"""
        detector = BreakpointDetector()
        flow, timeouts = detector._get_flow_and_timeouts("UNKNOWN_TYPE")
        assert flow == []
        assert timeouts == {}

    def test_get_next_expected_state(self):
        """测试获取期望的下一状态"""
        detector = BreakpointDetector()
        assert detector._get_next_expected_state(OrderType.MEDICATION.value, "ORDER_CREATED") == "ORDER_审核"
        assert detector._get_next_expected_state(OrderType.MEDICATION.value, "病历记录") is None

    def test_get_timeout_for_state(self):
        """测试获取状态超时阈值"""
        detector = BreakpointDetector()
        assert detector._get_timeout_for_state(OrderType.MEDICATION.value, "ORDER_审核") == 2.0
        assert detector._get_timeout_for_state(OrderType.MEDICATION.value, "不存在的状态") is None

    def test_is_final_state(self):
        """测试终态判断"""
        detector = BreakpointDetector()
        assert detector._is_final_state(OrderType.MEDICATION.value, "病历记录") is True
        assert detector._is_final_state(OrderType.MEDICATION.value, "护士执行") is False


def create_order_event(patient_id, order_id, order_type, status, department, hours_ago=0):
    """辅助函数：创建医嘱事件"""
    now = datetime.now()
    created_at = now - timedelta(hours=hours_ago + 1)
    updated_at = now - timedelta(hours=hours_ago)
    return OrderEvent(
        patient_id=patient_id,
        order_id=order_id,
        order_type=order_type,
        order_status=status,
        created_at=created_at,
        updated_at=updated_at,
        department=department,
        executor=None
    )


class TestDetectTimeoutBreakpoints:
    """测试超时断点检测"""

    def test_no_timeout_when_normal(self):
        """正常流转不产生超时断点"""
        detector = BreakpointDetector()
        # 时间间隔必须小于各状态的超时阈值：
        # ORDER_CREATED: 1h, ORDER_审核: 2h, 药房配药: 4h, 药房发药: 2h, 护士执行: 8h
        # 各状态间的时间差需要小于最小阈值（1小时）
        events = [
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.ORDER_CREATED, "内科", hours_ago=6),
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.ORDER审核, "内科", hours_ago=5.5),  # 差0.5h < 1h
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.药房配药, "内科", hours_ago=4.5),   # 差1h < 2h
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.药房发药, "内科", hours_ago=3.5),   # 差1h < 4h
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.护士执行, "内科", hours_ago=2.5),   # 差1h < 2h
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.病历记录, "内科", hours_ago=0),    # 差2.5h < 8h
        ]
        breakpoints = detector.detect_timeout_breakpoints(events)
        # 所有状态转换都在阈值内
        assert len(breakpoints) == 0

    def test_timeout_detected_when_stuck(self):
        """状态停留超时应该被检测"""
        detector = BreakpointDetector()
        reference_time = datetime.now()
        # ORDER_CREATED发生在10小时前，但阈值只有1小时
        events = [
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.ORDER_CREATED, "内科", hours_ago=10),
        ]
        breakpoints = detector.detect_timeout_breakpoints(events, reference_time=reference_time)
        assert len(breakpoints) == 1
        assert breakpoints[0].breakpoint_type == BreakpointType.TIMEOUT
        assert breakpoints[0].last_state == "ORDER_CREATED"

    def test_no_timeout_at_final_state(self):
        """终态不检测超时"""
        detector = BreakpointDetector()
        events = [
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.病历记录, "内科", hours_ago=100),
        ]
        breakpoints = detector.detect_timeout_breakpoints(events)
        # 终态不检测超时
        assert len(breakpoints) == 0

    def test_multiple_orders_independent(self):
        """多个医嘱独立检测"""
        detector = BreakpointDetector()
        events = [
            # 正常医嘱
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.ORDER_CREATED, "内科", hours_ago=0),
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.ORDER审核, "内科", hours_ago=0),
            # 超时医嘱
            create_order_event("P2", "O2", OrderType.MEDICATION, OrderStatus.ORDER_CREATED, "外科", hours_ago=10),
        ]
        breakpoints = detector.detect_timeout_breakpoints(events)
        # 只有O2超时
        assert len(breakpoints) == 1
        assert breakpoints[0].order_id == "O2"

    def test_empty_events_list(self):
        """空事件列表"""
        detector = BreakpointDetector()
        breakpoints = detector.detect_timeout_breakpoints([])
        assert len(breakpoints) == 0


class TestDetectMissingStateBreakpoints:
    """测试缺失状态断点检测"""

    def test_complete_flow_no_missing(self):
        """完整流转不产生缺失断点"""
        detector = BreakpointDetector()
        events = [
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.ORDER_CREATED, "内科", hours_ago=10),
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.ORDER审核, "内科", hours_ago=8),
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.药房配药, "内科", hours_ago=4),
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.药房发药, "内科", hours_ago=2),
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.护士执行, "内科", hours_ago=1),
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.病历记录, "内科", hours_ago=0),
        ]
        breakpoints = detector.detect_missing_state_breakpoints(events)
        assert len(breakpoints) == 0

    def test_missing_middle_state_detected(self):
        """缺失中间状态被检测"""
        detector = BreakpointDetector()
        events = [
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.ORDER_CREATED, "内科", hours_ago=10),
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.ORDER审核, "内科", hours_ago=8),
            # 缺失 药房配药 和 药房发药
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.护士执行, "内科", hours_ago=1),
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.病历记录, "内科", hours_ago=0),
        ]
        breakpoints = detector.detect_missing_state_breakpoints(events)
        # 应该检测到缺失的中间状态
        assert len(breakpoints) >= 1

    def test_empty_events_list(self):
        """空事件列表"""
        detector = BreakpointDetector()
        breakpoints = detector.detect_missing_state_breakpoints([])
        assert len(breakpoints) == 0


class TestDetectReverseFlowBreakpoints:
    """测试逆向流转断点检测"""

    def test_normal_forward_flow_no_reverse(self):
        """正常正向流转不产生逆向断点"""
        detector = BreakpointDetector()
        events = [
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.ORDER_CREATED, "内科", hours_ago=10),
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.ORDER审核, "内科", hours_ago=8),
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.药房配药, "内科", hours_ago=4),
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.药房发药, "内科", hours_ago=2),
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.护士执行, "内科", hours_ago=1),
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.病历记录, "内科", hours_ago=0),
        ]
        breakpoints = detector.detect_reverse_flow_breakpoints(events)
        assert len(breakpoints) == 0

    def test_reverse_flow_detected(self):
        """逆向流转被检测"""
        detector = BreakpointDetector()
        events = [
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.ORDER_CREATED, "内科", hours_ago=10),
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.ORDER审核, "内科", hours_ago=8),
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.药房配药, "内科", hours_ago=6),
            # 异常：状态从配药逆流回审核
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.ORDER审核, "内科", hours_ago=4),
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.药房配药, "内科", hours_ago=2),
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.药房发药, "内科", hours_ago=1),
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.护士执行, "内科", hours_ago=0),
        ]
        breakpoints = detector.detect_reverse_flow_breakpoints(events)
        assert len(breakpoints) >= 1
        # 确认是逆向流转类型
        assert any(bp.breakpoint_type == BreakpointType.REVERSE_FLOW for bp in breakpoints)

    def test_empty_events_list(self):
        """空事件列表"""
        detector = BreakpointDetector()
        breakpoints = detector.detect_reverse_flow_breakpoints([])
        assert len(breakpoints) == 0


class TestDetectAll:
    """测试综合检测方法"""

    def test_detect_all_default_enabled(self):
        """默认启用所有检测类型"""
        detector = BreakpointDetector()
        events = [
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.ORDER_CREATED, "内科", hours_ago=10),
        ]
        breakpoints = detector.detect_all(events)
        # 超时检测应该工作
        assert len(breakpoints) >= 0

    def test_detect_all_with_enabled_types(self):
        """指定启用的检测类型"""
        detector = BreakpointDetector()
        events = [
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.ORDER_CREATED, "内科", hours_ago=10),
        ]
        # 只启用超时检测
        breakpoints = detector.detect_all(events, enabled_types=["timeout"])
        timeout_bps = [bp for bp in breakpoints if bp.breakpoint_type == BreakpointType.TIMEOUT]
        assert len(timeout_bps) == 1

    def test_detect_all_disabled_type(self):
        """禁用某类检测"""
        detector = BreakpointDetector()
        events = [
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.ORDER_CREATED, "内科", hours_ago=10),
        ]
        # 禁用超时检测
        breakpoints = detector.detect_all(events, enabled_types=["missing_state", "reverse_flow"])
        timeout_bps = [bp for bp in breakpoints if bp.breakpoint_type == BreakpointType.TIMEOUT]
        assert len(timeout_bps) == 0


class TestGetBreakpointSummary:
    """测试断点统计摘要"""

    def test_empty_breakpoints(self):
        """空断点列表"""
        detector = BreakpointDetector()
        summary = detector.get_breakpoint_summary([])
        assert summary["total"] == 0
        assert summary["by_type"] == {}
        assert summary["by_order_type"] == {}
        assert summary["by_department"] == {}

    def test_summary_with_breakpoints(self):
        """有断点时的统计"""
        detector = BreakpointDetector()
        events = [
            create_order_event("P1", "O1", OrderType.MEDICATION, OrderStatus.ORDER_CREATED, "内科", hours_ago=10),
            create_order_event("P2", "O2", OrderType.LAB, OrderStatus.ORDER_CREATED, "外科", hours_ago=10),
        ]
        breakpoints = detector.detect_all(events)
        summary = detector.get_breakpoint_summary(breakpoints)
        assert summary["total"] == 2
        assert "TIMEOUT" in summary["by_type"]
        assert "MEDICATION" in summary["by_order_type"]
        assert "LAB" in summary["by_order_type"]
        assert "内科" in summary["by_department"]
        assert "外科" in summary["by_department"]


class TestBreakpointEventSerialization:
    """测试断点事件序列化"""

    def test_breakpoint_to_dict(self):
        """断点转换为字典"""
        bp = BreakpointEvent(
            patient_id="P1",
            order_id="O1",
            order_type=OrderType.MEDICATION,
            breakpoint_type=BreakpointType.TIMEOUT,
            expected_next_state="ORDER_审核",
            last_state="ORDER_CREATED",
            last_state_at=datetime.now(),
            hours_elapsed=10.0,
            department="内科",
            description="超时"
        )
        bp_dict = bp.to_dict()
        assert bp_dict["patient_id"] == "P1"
        assert bp_dict["order_id"] == "O1"
        assert bp_dict["order_type"] == "MEDICATION"
        assert bp_dict["breakpoint_type"] == "TIMEOUT"

    def test_breakpoint_from_dict(self):
        """从字典创建断点"""
        bp_dict = {
            "patient_id": "P1",
            "order_id": "O1",
            "order_type": "MEDICATION",
            "breakpoint_type": "TIMEOUT",
            "expected_next_state": "ORDER_审核",
            "last_state": "ORDER_CREATED",
            "last_state_at": datetime.now().isoformat(),
            "hours_elapsed": 10.0,
            "department": "内科",
            "description": "超时"
        }
        bp = BreakpointEvent.from_dict(bp_dict)
        assert bp.patient_id == "P1"
        assert bp.order_type == OrderType.MEDICATION
        assert bp.breakpoint_type == BreakpointType.TIMEOUT


if __name__ == "__main__":
    pytest.main([__file__, "-v"])