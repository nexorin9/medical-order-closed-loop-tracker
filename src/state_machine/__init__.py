"""
状态机模块
包含各类医嘱的状态机定义和通用状态机引擎
"""
from .medication_fsm import (
    MedicationStateMachine,
    MEDICATION_STATUS_FLOW,
    MEDICATION_TIMEOUT_HOURS,
)
from .medication_fsm import (
    get_next_expected_state as medication_get_next_expected_state,
    is_final_state as medication_is_final_state,
    get_timeout_for_state as medication_get_timeout_for_state,
    get_flow as medication_get_flow,
    get_timeout_dict as medication_get_timeout_dict,
)

from .lab_fsm import (
    LabStateMachine,
    LAB_STATUS_FLOW,
    LAB_TIMEOUT_HOURS,
)
from .lab_fsm import (
    get_next_expected_state as lab_get_next_expected_state,
    is_final_state as lab_is_final_state,
    get_timeout_for_state as lab_get_timeout_for_state,
    get_flow as lab_get_flow,
    get_timeout_dict as lab_get_timeout_dict,
)

from .imaging_fsm import (
    ImagingStateMachine,
    IMAGING_STATUS_FLOW,
    IMAGING_TIMEOUT_HOURS,
)
from .imaging_fsm import (
    get_next_expected_state as imaging_get_next_expected_state,
    is_final_state as imaging_is_final_state,
    get_timeout_for_state as imaging_get_timeout_for_state,
    get_flow as imaging_get_flow,
    get_timeout_dict as imaging_get_timeout_dict,
)

from .engine import (
    OrderStateMachineEngine,
    get_engine,
)

__all__ = [
    # 药品医嘱状态机
    "MedicationStateMachine",
    "MEDICATION_STATUS_FLOW",
    "MEDICATION_TIMEOUT_HOURS",
    "medication_get_next_expected_state",
    "medication_is_final_state",
    "medication_get_timeout_for_state",
    "medication_get_flow",
    "medication_get_timeout_dict",
    # 检验医嘱状态机
    "LabStateMachine",
    "LAB_STATUS_FLOW",
    "LAB_TIMEOUT_HOURS",
    "lab_get_next_expected_state",
    "lab_is_final_state",
    "lab_get_timeout_for_state",
    "lab_get_flow",
    "lab_get_timeout_dict",
    # 检查医嘱状态机
    "ImagingStateMachine",
    "IMAGING_STATUS_FLOW",
    "IMAGING_TIMEOUT_HOURS",
    "imaging_get_next_expected_state",
    "imaging_is_final_state",
    "imaging_get_timeout_for_state",
    "imaging_get_flow",
    "imaging_get_timeout_dict",
    # 通用状态机引擎
    "OrderStateMachineEngine",
    "get_engine",
]
