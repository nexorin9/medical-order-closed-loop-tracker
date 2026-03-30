"""
检验医嘱状态机
定义检验医嘱的完整状态流转规则，包括正常流转路径和超时阈值
"""
from typing import Optional, List


# 检验医嘱状态流转路径
LAB_STATUS_FLOW: List[str] = [
    "ORDER_CREATED",      # 医嘱创建
    "ORDER_审核",          # 审核
    "采样",                # 采样
    "送检",                # 送检
    "实验室接收",          # 实验室接收
    "检验",                # 检验
    "审核报告",            # 审核报告
    "病历记录",            # 病历记录（终态）
]

# 检验医嘱各状态超时阈值（小时）
LAB_TIMEOUT_HOURS: dict[str, float] = {
    "ORDER_CREATED": 1.0,   # 医嘱创建后应在1小时内被审核
    "ORDER_审核": 2.0,      # 审核应在2小时内完成
    "采样": 2.0,            # 采样应在2小时内完成
    "送检": 4.0,            # 送检应在4小时内完成
    "实验室接收": 1.0,      # 实验室接收应在1小时内完成
    "检验": 24.0,           # 检验应在24小时内完成
    "审核报告": 4.0,        # 审核报告应在4小时内完成
    "病历记录": 24.0,       # 病历记录应在24小时内完成
}


def get_next_expected_state(current_state: str) -> Optional[str]:
    """
    给定当前状态，返回期望的下一状态

    Args:
        current_state: 当前状态

    Returns:
        期望的下一状态，如果当前状态是终态则返回None
    """
    if current_state not in LAB_STATUS_FLOW:
        return None

    current_index = LAB_STATUS_FLOW.index(current_state)

    # 如果是最后一个状态（病历记录），没有下一状态
    if current_index >= len(LAB_STATUS_FLOW) - 1:
        return None

    return LAB_STATUS_FLOW[current_index + 1]


def is_final_state(state: str) -> bool:
    """
    判断是否为终态（病历记录完成后即为闭环终态）

    Args:
        state: 状态名称

    Returns:
        是否为终态
    """
    return state == "病历记录"


def get_timeout_for_state(state: str) -> Optional[float]:
    """
    获取某状态的超时阈值

    Args:
        state: 状态名称

    Returns:
        超时阈值（小时），如果状态不在定义中则返回None
    """
    return LAB_TIMEOUT_HOURS.get(state)


def get_flow() -> List[str]:
    """
    获取检验医嘱的完整流转路径

    Returns:
        状态流转列表
    """
    return LAB_STATUS_FLOW.copy()


def get_timeout_dict() -> dict[str, float]:
    """
    获取所有状态的超时阈值字典

    Returns:
        超时阈值字典副本
    """
    return LAB_TIMEOUT_HOURS.copy()


class LabStateMachine:
    """检验医嘱状态机类"""

    def __init__(self):
        self.flow = LAB_STATUS_FLOW
        self.timeout_hours = LAB_TIMEOUT_HOURS

    def get_next_expected_state(self, current_state: str) -> Optional[str]:
        """给定当前状态，返回期望的下一状态"""
        return get_next_expected_state(current_state)

    def is_final_state(self, state: str) -> bool:
        """判断是否为终态"""
        return is_final_state(state)

    def get_timeout_for_state(self, state: str) -> Optional[float]:
        """获取某状态的超时阈值"""
        return get_timeout_for_state(state)

    def get_flow(self) -> List[str]:
        """获取完整流转路径"""
        return self.flow.copy()

    def get_timeout_dict(self) -> dict[str, float]:
        """获取超时阈值字典"""
        return self.timeout_hours.copy()

    def validate_flow(self, state_sequence: List[str]) -> bool:
        """
        验证给定状态序列是否符合预期流转

        Args:
            state_sequence: 状态序列列表

        Returns:
            是否符合预期流转
        """
        if not state_sequence:
            return True

        # 检查每个状态是否在定义的流程中
        for state in state_sequence:
            if state not in self.flow:
                return False

        # 检查顺序是否正确（允许跳跃但不允许逆序）
        for i in range(len(state_sequence) - 1):
            current_idx = self.flow.index(state_sequence[i])
            next_idx = self.flow.index(state_sequence[i + 1])
            if next_idx <= current_idx:
                # 允许相同状态重复（如重审），但不允许跳回之前的状态
                if next_idx < current_idx:
                    return False

        return True