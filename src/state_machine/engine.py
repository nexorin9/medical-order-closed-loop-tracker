"""
通用状态机引擎
根据医嘱类型动态选择对应的状态机，并提供统一的检测接口
"""
from typing import Optional, List, Dict, Any, Tuple
from ..models.order_types import OrderType


class OrderStateMachineEngine:
    """
    通用状态机引擎
    统一管理各类医嘱状态机，提供通用接口
    """

    def __init__(self):
        self._fsm_registry: Dict[str, Any] = {}

    def register_fsm(self, order_type: str, fsm: Any) -> None:
        """
        注册各类型医嘱的状态机

        Args:
            order_type: 医嘱类型（如 MEDICATION, LAB, IMAGING）
            fsm: 状态机实例（需实现 get_flow, get_timeout_for_state,
                 get_next_expected_state, is_final_state, validate_flow 方法）
        """
        self._fsm_registry[order_type] = fsm

    def get_fsm(self, order_type: str) -> Optional[Any]:
        """
        根据order_type获取对应状态机

        Args:
            order_type: 医嘱类型

        Returns:
            状态机实例，如果未注册则返回None
        """
        return self._fsm_registry.get(order_type)

    def get_flow(self, order_type: str) -> Optional[List[str]]:
        """
        获取某医嘱类型的完整流转路径

        Args:
            order_type: 医嘱类型

        Returns:
            状态流转列表，如果类型未注册则返回None
        """
        fsm = self.get_fsm(order_type)
        if fsm is None:
            return None
        return fsm.get_flow()

    def get_timeout(self, order_type: str, state: str) -> Optional[Tuple[Optional[str], Optional[float]]]:
        """
        获取某状态下期望的下一状态和超时阈值

        Args:
            order_type: 医嘱类型
            state: 当前状态

        Returns:
            元组 (期望的下一状态, 超时阈值小时数)，
            如果类型未注册或状态不在流程中则返回None
        """
        fsm = self.get_fsm(order_type)
        if fsm is None:
            return None

        next_state = fsm.get_next_expected_state(state)
        timeout_hours = fsm.get_timeout_for_state(state)

        return (next_state, timeout_hours)

    def validate_flow(self, order_type: str, state_sequence: List[str]) -> bool:
        """
        验证给定状态序列是否符合预期流转

        Args:
            order_type: 医嘱类型
            state_sequence: 状态序列列表

        Returns:
            是否符合预期流转，如果类型未注册则返回False
        """
        fsm = self.get_fsm(order_type)
        if fsm is None:
            return False

        return fsm.validate_flow(state_sequence)

    def is_final_state(self, order_type: str, state: str) -> bool:
        """
        判断是否为终态

        Args:
            order_type: 医嘱类型
            state: 状态名称

        Returns:
            是否为终态，如果类型未注册则返回False
        """
        fsm = self.get_fsm(order_type)
        if fsm is None:
            return False

        return fsm.is_final_state(state)

    def get_timeout_for_state(self, order_type: str, state: str) -> Optional[float]:
        """
        获取某状态的超时阈值

        Args:
            order_type: 医嘱类型
            state: 状态名称

        Returns:
            超时阈值（小时），如果类型未注册或状态不在定义中则返回None
        """
        fsm = self.get_fsm(order_type)
        if fsm is None:
            return None

        return fsm.get_timeout_for_state(state)

    def get_next_expected_state(self, order_type: str, current_state: str) -> Optional[str]:
        """
        给定当前状态，返回期望的下一状态

        Args:
            order_type: 医嘱类型
            current_state: 当前状态

        Returns:
            期望的下一状态，如果当前状态是终态或类型未注册则返回None
        """
        fsm = self.get_fsm(order_type)
        if fsm is None:
            return None

        return fsm.get_next_expected_state(current_state)

    def get_all_order_types(self) -> List[str]:
        """
        获取所有已注册的医嘱类型

        Returns:
            医嘱类型列表
        """
        return list(self._fsm_registry.keys())

    def is_registered(self, order_type: str) -> bool:
        """
        检查某医嘱类型是否已注册

        Args:
            order_type: 医嘱类型

        Returns:
            是否已注册
        """
        return order_type in self._fsm_registry


# 创建全局单例引擎实例
_engine_instance: Optional[OrderStateMachineEngine] = None


def get_engine() -> OrderStateMachineEngine:
    """
    获取全局状态机引擎实例（单例模式）

    Returns:
        全局状态机引擎实例
    """
    global _engine_instance
    if _engine_instance is None:
        _engine_instance = OrderStateMachineEngine()
        # 自动注册所有已存在的状态机
        _register_default_fsms(_engine_instance)
    return _engine_instance


def _register_default_fsms(engine: OrderStateMachineEngine) -> None:
    """
    自动注册默认的三个医嘱类型状态机

    Args:
        engine: 状态机引擎实例
    """
    from .medication_fsm import MedicationStateMachine
    from .lab_fsm import LabStateMachine
    from .imaging_fsm import ImagingStateMachine

    engine.register_fsm(OrderType.MEDICATION.value, MedicationStateMachine())
    engine.register_fsm(OrderType.LAB.value, LabStateMachine())
    engine.register_fsm(OrderType.IMAGING.value, ImagingStateMachine())