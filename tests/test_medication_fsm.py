"""
药品医嘱状态机单元测试
"""
import sys
import os

# 将项目根目录添加到sys.path（项目根目录包含src包）
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.state_machine.medication_fsm import (
    MEDICATION_STATUS_FLOW,
    MEDICATION_TIMEOUT_HOURS,
    get_next_expected_state,
    is_final_state,
    get_timeout_for_state,
    get_flow,
    get_timeout_dict,
    MedicationStateMachine,
)

import pytest


class TestMedicationStatusFlow:
    """测试药品医嘱状态流转定义"""

    def test_flow_length(self):
        """验证流转路径长度"""
        assert len(MEDICATION_STATUS_FLOW) == 6

    def test_flow_states(self):
        """验证流转状态序列"""
        expected = [
            "ORDER_CREATED", "ORDER_审核", "药房配药", "药房发药", "护士执行", "病历记录"
        ]
        assert MEDICATION_STATUS_FLOW == expected

    def test_flow_first_state(self):
        """验证起始状态"""
        assert MEDICATION_STATUS_FLOW[0] == "ORDER_CREATED"

    def test_flow_final_state(self):
        """验证终态"""
        assert MEDICATION_STATUS_FLOW[-1] == "病历记录"


class TestMedicationTimeoutHours:
    """测试药品医嘱超时阈值"""

    def test_timeout_keys(self):
        """验证超时阈值覆盖所有状态"""
        for state in MEDICATION_STATUS_FLOW:
            assert state in MEDICATION_TIMEOUT_HOURS

    def test_timeout_values_positive(self):
        """验证超时阈值均为正数"""
        for hours in MEDICATION_TIMEOUT_HOURS.values():
            assert hours > 0

    def test_timeout_order_created(self):
        """验证ORDER_CREATED超时阈值"""
        assert MEDICATION_TIMEOUT_HOURS["ORDER_CREATED"] == 1.0

    def test_timeout_审核(self):
        """验证审核超时阈值"""
        assert MEDICATION_TIMEOUT_HOURS["ORDER_审核"] == 2.0

    def test_timeout_配药(self):
        """验证配药超时阈值"""
        assert MEDICATION_TIMEOUT_HOURS["药房配药"] == 4.0

    def test_timeout_发药(self):
        """验证发药超时阈值"""
        assert MEDICATION_TIMEOUT_HOURS["药房发药"] == 2.0

    def test_timeout_执行(self):
        """验证执行超时阈值"""
        assert MEDICATION_TIMEOUT_HOURS["护士执行"] == 8.0

    def test_timeout_记录(self):
        """验证记录超时阈值"""
        assert MEDICATION_TIMEOUT_HOURS["病历记录"] == 24.0


class TestGetNextExpectedState:
    """测试获取期望的下一状态"""

    def test_order_created_next(self):
        """ORDER_CREATED的下一状态应该是审核"""
        assert get_next_expected_state("ORDER_CREATED") == "ORDER_审核"

    def test_审核_next(self):
        """审核的下一状态应该是配药"""
        assert get_next_expected_state("ORDER_审核") == "药房配药"

    def test_配药_next(self):
        """配药的下一状态应该是发药"""
        assert get_next_expected_state("药房配药") == "药房发药"

    def test_发药_next(self):
        """发药的下一状态应该是执行"""
        assert get_next_expected_state("药房发药") == "护士执行"

    def test_执行_next(self):
        """执行的下一状态应该是记录"""
        assert get_next_expected_state("护士执行") == "病历记录"

    def test_病历记录_next(self):
        """病历记录是终态，下一状态为None"""
        assert get_next_expected_state("病历记录") is None

    def test_invalid_state(self):
        """无效状态返回None"""
        assert get_next_expected_state("不存在的状态") is None


class TestIsFinalState:
    """测试终态判断"""

    def test_病历记录_is_final(self):
        """病历记录是终态"""
        assert is_final_state("病历记录") is True

    def test_护士执行_not_final(self):
        """护士执行不是终态"""
        assert is_final_state("护士执行") is False

    def test_药房配药_not_final(self):
        """药房配药不是终态"""
        assert is_final_state("药房配药") is False

    def test_invalid_state(self):
        """无效状态返回False"""
        assert is_final_state("不存在的状态") is False


class TestGetTimeoutForState:
    """测试获取状态超时阈值"""

    def test_order_created_timeout(self):
        """获取ORDER_CREATED超时阈值"""
        assert get_timeout_for_state("ORDER_CREATED") == 1.0

    def test_审核_timeout(self):
        """获取审核超时阈值"""
        assert get_timeout_for_state("ORDER_审核") == 2.0

    def test_invalid_state_timeout(self):
        """无效状态返回None"""
        assert get_timeout_for_state("不存在的状态") is None


class TestGetFlow:
    """测试获取完整流转路径"""

    def test_get_flow_returns_list(self):
        """get_flow返回列表"""
        flow = get_flow()
        assert isinstance(flow, list)

    def test_get_flow_length(self):
        """get_flow返回完整路径"""
        assert len(get_flow()) == 6

    def test_get_flow_returns_copy(self):
        """get_flow返回副本，不影响原始数据"""
        flow1 = get_flow()
        flow2 = get_flow()
        assert flow1 == flow2
        assert flow1 is not flow2


class TestGetTimeoutDict:
    """测试获取超时阈值字典"""

    def test_get_timeout_dict_returns_dict(self):
        """get_timeout_dict返回字典"""
        timeout_dict = get_timeout_dict()
        assert isinstance(timeout_dict, dict)

    def test_get_timeout_dict_length(self):
        """get_timeout_dict返回完整阈值"""
        assert len(get_timeout_dict()) == 6

    def test_get_timeout_dict_returns_copy(self):
        """get_timeout_dict返回副本"""
        dict1 = get_timeout_dict()
        dict2 = get_timeout_dict()
        assert dict1 == dict2
        assert dict1 is not dict2


class TestMedicationStateMachineClass:
    """测试MedicationStateMachine类"""

    def test_instance_creation(self):
        """测试类实例化"""
        fsm = MedicationStateMachine()
        assert fsm is not None

    def test_get_next_expected_state(self):
        """测试实例方法get_next_expected_state"""
        fsm = MedicationStateMachine()
        assert fsm.get_next_expected_state("ORDER_CREATED") == "ORDER_审核"

    def test_is_final_state(self):
        """测试实例方法is_final_state"""
        fsm = MedicationStateMachine()
        assert fsm.is_final_state("病历记录") is True

    def test_get_timeout_for_state(self):
        """测试实例方法get_timeout_for_state"""
        fsm = MedicationStateMachine()
        assert fsm.get_timeout_for_state("ORDER_审核") == 2.0

    def test_get_flow(self):
        """测试实例方法get_flow"""
        fsm = MedicationStateMachine()
        flow = fsm.get_flow()
        assert len(flow) == 6

    def test_get_timeout_dict(self):
        """测试实例方法get_timeout_dict"""
        fsm = MedicationStateMachine()
        timeout_dict = fsm.get_timeout_dict()
        assert len(timeout_dict) == 6

    def test_validate_flow_valid_sequence(self):
        """验证正确的状态序列"""
        fsm = MedicationStateMachine()
        valid_sequence = ["ORDER_CREATED", "ORDER_审核", "药房配药", "药房发药", "护士执行", "病历记录"]
        assert fsm.validate_flow(valid_sequence) is True

    def test_validate_flow_empty_sequence(self):
        """空序列应该返回True"""
        fsm = MedicationStateMachine()
        assert fsm.validate_flow([]) is True

    def test_validate_flow_partial_sequence(self):
        """部分序列应该返回True"""
        fsm = MedicationStateMachine()
        partial_sequence = ["ORDER_CREATED", "ORDER_审核", "药房配药"]
        assert fsm.validate_flow(partial_sequence) is True

    def test_validate_flow_invalid_reverse(self):
        """逆向序列应该返回False"""
        fsm = MedicationStateMachine()
        invalid_sequence = ["ORDER_CREATED", "药房配药", "ORDER_审核"]  # 逆序
        assert fsm.validate_flow(invalid_sequence) is False

    def test_validate_flow_skip_allowed(self):
        """跳跃是允许的（应该返回True）"""
        fsm = MedicationStateMachine()
        # 跳过中间状态（如果业务允许）
        sequence = ["ORDER_CREATED", "ORDER_审核", "护士执行", "病历记录"]
        assert fsm.validate_flow(sequence) is True

    def test_validate_flow_unknown_state(self):
        """包含未知状态的序列返回False"""
        fsm = MedicationStateMachine()
        invalid_sequence = ["ORDER_CREATED", "不存在的状态", "药房配药"]
        assert fsm.validate_flow(invalid_sequence) is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])