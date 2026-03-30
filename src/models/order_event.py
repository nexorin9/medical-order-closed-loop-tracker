"""
医嘱事件数据模型
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from .order_types import OrderType, OrderStatus


@dataclass
class OrderEvent:
    """
    医嘱事件数据类

    Attributes:
        patient_id: 患者ID
        order_id: 医嘱ID
        order_type: 医嘱类型（药品/检验/检查）
        order_status: 当前状态
        created_at: 医嘱创建时间
        updated_at: 最后更新时间
        department: 开医嘱科室
        executor: 执行科室/执行人
    """
    patient_id: str
    order_id: str
    order_type: OrderType
    order_status: OrderStatus
    created_at: datetime
    updated_at: datetime
    department: str
    executor: Optional[str] = None

    def to_dict(self) -> dict:
        """转换为字典格式"""
        return {
            "patient_id": self.patient_id,
            "order_id": self.order_id,
            "order_type": self.order_type.value if isinstance(self.order_type, OrderType) else self.order_type,
            "order_status": self.order_status.value if isinstance(self.order_status, OrderStatus) else self.order_status,
            "created_at": self.created_at.isoformat() if isinstance(self.created_at, datetime) else self.created_at,
            "updated_at": self.updated_at.isoformat() if isinstance(self.updated_at, datetime) else self.updated_at,
            "department": self.department,
            "executor": self.executor,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "OrderEvent":
        """从字典创建实例"""
        return cls(
            patient_id=data["patient_id"],
            order_id=data["order_id"],
            order_type=OrderType(data["order_type"]) if isinstance(data["order_type"], str) else data["order_type"],
            order_status=OrderStatus(data["order_status"]) if isinstance(data["order_status"], str) else data["order_status"],
            created_at=datetime.fromisoformat(data["created_at"]) if isinstance(data["created_at"], str) else data["created_at"],
            updated_at=datetime.fromisoformat(data["updated_at"]) if isinstance(data["updated_at"], str) else data["updated_at"],
            department=data["department"],
            executor=data.get("executor"),
        )
