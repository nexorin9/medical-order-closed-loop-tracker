"""
检验医嘱状态机单元测试
"""
import sys
import os

# 将项目根目录添加到sys.path（项目根目录包含src包）
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.state_machine.lab_fsm import (
    LAB_STATUS_FLOW,
    LAB_TIMEOUT_HOURS,
    get_next_expected_state,
    is_final_state,
    get_timeout_for_state,
    get_flow,
    get_timeout_dict,
    LabStateMachine,
)

import pytest


class TestLabStatusFlow:
    """测试检验医嘱状态流转定义"""

    def test_flow_length(self):
        """验证流转路径长度"""
        assert len(LAB_STATUS_FLOW) == 8

    def test_flow_states(self):
        """验证流转状态序列"""
        expected = [
            "ORDER_CREATED", "ORDER_审核", "采样", "送检", "实验室接收", "检验", "审核报告", "病历记录"
        ]
        assert LAB_STATUS_FLOW == expected

    def test_flow_first_state(self):
        """验证起始状态"""
        assert LAB_STATUS_FLOW[0] == "ORDER_CREATED"

    def test_flow_final_state(self):
        """验证终态"""
        assert LAB_STATUS_FLOW[-1] == "病历记录"


class TestLabTimeoutHours:
    """测试检验医嘱超时阈值"""

    def test_timeout_keys(self):
        """验证超时阈值覆盖所有状态"""
        for state in LAB_STATUS_FLOW:
            assert state in LAB_TIMEOUT_HOURS

    def test_timeout_values_positive(self):
        """验证超时阈值均为正数"""
        for hours in LAB_TIMEOUT_HOURS.values():
            assert hours > 0

    def test_timeout_order_created(self):
        """验证ORDER_CREATED超时阈值"""
        assert LAB_TIMEOUT_HOURS["ORDER_CREATED"] == 1.0

    def test_timeout_审核(self):
        """验证审核超时阈值"""
        assert LAB_TIMEOUT_HOURS["ORDER_审核"] == 2.0

    def test_timeout_采样(self):
        """验证采样超时阈值"""
        assert LAB_TIMEOUT_HOURS["采样"] == 2.0

    def test_timeout_送检(self):
        """验证送检超时阈值"""
        assert LAB_TIMEOUT_HOURS["送检"] == 4.0

    def test_timeout_实验室接收(self):
        """验证实验室接收超时阈值"""
        assert LAB_TIMEOUT_HOURS["实验室接收"] == 1.0

    def test_timeout_检验(self):
        """验证检验超时阈值"""
        assert LAB_TIMEOUT_HOURS["检验"] == 24.0

    def test_timeout_审核报告(self):
        """验证审核报告超时阈值"""
        assert LAB_TIMEOUT_HOURS["审核报告"] == 4.0

    def test_timeout_病历记录(self):
        """验证病历记录超时阈值"""
        assert LAB_TIMEOUT_HOURS["病历记录"] == 24.0


class TestGetNextExpectedState:
    """测试获取期望的下一状态"""

    def test_order_created_next(self):
        """ORDER_CREATED的下一状态应该是审核"""
        assert get_next_expected_state("ORDER_CREATED") == "ORDER_审核"

    def test_审核_next(self):
        """审核的下一状态应该是采样"""
        assert get_next_expected_state("ORDER_审核") == "采样"

    def test_采样_next(self):
        """采样的下一状态应该是送检"""
        assert get_next_expected_state("采样") == "送检"

    def test_送检_next(self):
        """送检的下一状态应该是实验室接收"""
        assert get_next_expected_state("送检") == "实验室接收"

    def test_实验室接收_next(self):
        """实验室接收的下一状态应该是检验"""
        assert get_next_expected_state("实验室接收") == "检验"

    def test_检验_next(self):
        """检验的下一状态应该是审核报告"""
        assert get_next_expected_state("检验") == "审核报告"

    def test_审核报告_next(self):
        """审核报告的下一状态应该是病历记录"""
        assert get_next_expected_state("审核报告") == "病历记录"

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

    def test_检验_not_final(self):
        """检验不是终态"""
        assert is_final_state("检验") is False

    def test_采样_not_final(self):
        """采样不是终态"""
        assert is_final_state("采样") is False

    def test_invalid_state(self):
        """无效状态返回False"""
        assert is_final_state("不存在的状态") is False


class TestGetTimeoutForState:
    """测试获取状态超时阈值"""

    def test_order_created_timeout(self):
        """获取ORDER_CREATED超时阈值"""
        assert get_timeout_for_state("ORDER_CREATED") == 1.0

    def test_采样_timeout(self):
        """获取采样超时阈值"""
        assert get_timeout_for_state("采样") == 2.0

    def test_检验_timeout(self):
        """获取检验超时阈值"""
        assert get_timeout_for_state("检验") == 24.0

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
        assert len(get_flow()) == 8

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
        assert len(get_timeout_dict()) == 8

    def test_get_timeout_dict_returns_copy(self):
        """get_timeout_dict返回副本"""
        dict1 = get_timeout_dict()
        dict2 = get_timeout_dict()
        assert dict1 == dict2
        assert dict1 is not dict2


class TestLabStateMachineClass:
    """测试LabStateMachine类"""

    def test_instance_creation(self):
        """测试类实例化"""
        fsm = LabStateMachine()
        assert fsm is not None

    def test_get_next_expected_state(self):
        """测试实例方法get_next_expected_state"""
        fsm = LabStateMachine()
        assert fsm.get_next_expected_state("ORDER_CREATED") == "ORDER_审核"

    def test_is_final_state(self):
        """测试实例方法is_final_state"""
        fsm = LabStateMachine()
        assert fsm.is_final_state("病历记录") is True

    def test_get_timeout_for_state(self):
        """测试实例方法get_timeout_for_state"""
        fsm = LabStateMachine()
        assert fsm.get_timeout_for_state("采样") == 2.0

    def test_get_flow(self):
        """测试实例方法get_flow"""
        fsm = LabStateMachine()
        flow = fsm.get_flow()
        assert len(flow) == 8

    def test_get_timeout_dict(self):
        """测试实例方法get_timeout_dict"""
        fsm = LabStateMachine()
        timeout_dict = fsm.get_timeout_dict()
        assert len(timeout_dict) == 8

    def test_validate_flow_valid_sequence(self):
        """验证正确的状态序列"""
        fsm = LabStateMachine()
        valid_sequence = ["ORDER_CREATED", "ORDER_审核", "采样", "送检", "实验室接收", "检验", "审核报告", "病历记录"]
        assert fsm.validate_flow(valid_sequence) is True

    def test_validate_flow_empty_sequence(self):
        """空序列应该返回True"""
        fsm = LabStateMachine()
        assert fsm.validate_flow([]) is True

    def test_validate_flow_partial_sequence(self):
        """部分序列应该返回True"""
        fsm = LabStateMachine()
        partial_sequence = ["ORDER_CREATED", "ORDER_审核", "采样"]
        assert fsm.validate_flow(partial_sequence) is True

    def test_validate_flow_invalid_reverse(self):
        """逆向序列应该返回False"""
        fsm = LabStateMachine()
        invalid_sequence = ["ORDER_CREATED", "送检", "采样"]  # 逆序
        assert fsm.validate_flow(invalid_sequence) is False

    def test_validate_flow_skip_allowed(self):
        """跳跃是允许的（应该返回True）"""
        fsm = LabStateMachine()
        # 跳过中间状态（如果业务允许）
        sequence = ["ORDER_CREATED", "ORDER_审核", "实验室接收", "检验", "审核报告", "病历记录"]
        assert fsm.validate_flow(sequence) is True

    def test_validate_flow_unknown_state(self):
        """包含未知状态的序列返回False"""
        fsm = LabStateMachine()
        invalid_sequence = ["ORDER_CREATED", "不存在的状态", "采样"]
        assert fsm.validate_flow(invalid_sequence) is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])