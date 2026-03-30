"""
断点事件数据模型
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from .order_types import OrderType, BreakpointType


@dataclass
class BreakpointEvent:
    """
    断点事件数据类

    Attributes:
        patient_id: 患者ID
        order_id: 医嘱ID
        order_type: 医嘱类型
        breakpoint_type: 断点类型
        expected_next_state: 期望的下一状态
        last_state: 最后已知状态
        last_state_at: 最后状态发生时间
        hours_elapsed: 距离最后状态的小时数
        department: 开医嘱科室
        description: 断点描述
    """
    patient_id: str
    order_id: str
    order_type: OrderType
    breakpoint_type: BreakpointType
    expected_next_state: str
    last_state: str
    last_state_at: datetime
    hours_elapsed: float
    department: str
    description: Optional[str] = None

    def to_dict(self) -> dict:
        """转换为字典格式"""
        return {
            "patient_id": self.patient_id,
            "order_id": self.order_id,
            "order_type": self.order_type.value if isinstance(self.order_type, OrderType) else self.order_type,
            "breakpoint_type": self.breakpoint_type.value if isinstance(self.breakpoint_type, BreakpointType) else self.breakpoint_type,
            "expected_next_state": self.expected_next_state,
            "last_state": self.last_state,
            "last_state_at": self.last_state_at.isoformat() if isinstance(self.last_state_at, datetime) else self.last_state_at,
            "hours_elapsed": self.hours_elapsed,
            "department": self.department,
            "description": self.description,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "BreakpointEvent":
        """从字典创建实例"""
        return cls(
            patient_id=data["patient_id"],
            order_id=data["order_id"],
            order_type=OrderType(data["order_type"]) if isinstance(data["order_type"], str) else data["order_type"],
            breakpoint_type=BreakpointType(data["breakpoint_type"]) if isinstance(data["breakpoint_type"], str) else data["breakpoint_type"],
            expected_next_state=data["expected_next_state"],
            last_state=data["last_state"],
            last_state_at=datetime.fromisoformat(data["last_state_at"]) if isinstance(data["last_state_at"], str) else data["last_state_at"],
            hours_elapsed=data["hours_elapsed"],
            department=data["department"],
            description=data.get("description"),
        )
