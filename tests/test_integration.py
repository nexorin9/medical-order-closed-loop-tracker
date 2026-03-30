"""
集成测试 - 完整分析流程

测试完整的数据加载→检测→报告生成流程，验证各模块协作正确性。
"""
import sys
import os
import json
import tempfile
import shutil
from datetime import datetime, timedelta
from collections import Counter

# 将项目根目录添加到sys.path（项目根目录包含src包）
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.models.order_types import OrderType, OrderStatus, BreakpointType
from src.models.order_event import OrderEvent
from src.models.breakpoint_event import BreakpointEvent
from src.detection.breakpoint_detector import BreakpointDetector
from src.analysis.department_analyzer import DepartmentBreakpointAnalyzer
from src.analysis.order_type_analyzer import OrderTypeAnalyzer
from src.visualization.sankey_generator import SankeyDataGenerator
from src.visualization.report_generator import HTMLReportGenerator
from src.data.sample_data_generator import generate_all_orders

import pytest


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


def create_known_breakpoint_data():
    """
    创建已知的测试数据，其中包含：
    - 正常医嘱（无断点）
    - 超时医嘱（TIMEOUT断点）
    - 缺失状态医嘱（MISSING_STATE断点）
    - 逆向流转医嘱（REVERSE_FLOW断点）
    """
    events = []

    # 1. 正常药品医嘱（无断点）- ORDER_CREATED -> 审核 -> 配药 -> 发药 -> 执行 -> 病历记录
    # 时间间隔要小于各状态超时阈值（ORDER_CREATED:1h, ORDER_审核:2h, 药房配药:4h, 药房发药:2h, 护士执行:8h）
    normal_med_events = [
        create_order_event("P001", "MED001", OrderType.MEDICATION, OrderStatus.ORDER_CREATED, "心内科", hours_ago=10),
        create_order_event("P001", "MED001", OrderType.MEDICATION, OrderStatus.ORDER审核, "心内科", hours_ago=9.5),  # 差0.5h < 1h ✓
        create_order_event("P001", "MED001", OrderType.MEDICATION, OrderStatus.药房配药, "心内科", hours_ago=8),     # 差1.5h < 2h ✓
        create_order_event("P001", "MED001", OrderType.MEDICATION, OrderStatus.药房发药, "心内科", hours_ago=6),     # 差2h < 4h ✓
        create_order_event("P001", "MED001", OrderType.MEDICATION, OrderStatus.护士执行, "心内科", hours_ago=4),     # 差2h < 2h ✓
        create_order_event("P001", "MED001", OrderType.MEDICATION, OrderStatus.病历记录, "心内科", hours_ago=0.5),  # 差3.5h < 8h ✓
    ]
    events.extend(normal_med_events)

    # 2. 检验正常医嘱（无断点）
    # 时间间隔要小于各状态超时阈值
    normal_lab_events = [
        create_order_event("P002", "LAB001", OrderType.LAB, OrderStatus.ORDER_CREATED, "消化内科", hours_ago=15),
        create_order_event("P002", "LAB001", OrderType.LAB, OrderStatus.ORDER审核, "消化内科", hours_ago=14),
        create_order_event("P002", "LAB001", OrderType.LAB, OrderStatus.采样, "消化内科", hours_ago=12),
        create_order_event("P002", "LAB001", OrderType.LAB, OrderStatus.送检, "消化内科", hours_ago=10),
        create_order_event("P002", "LAB001", OrderType.LAB, OrderStatus.实验室接收, "消化内科", hours_ago=9),
        create_order_event("P002", "LAB001", OrderType.LAB, OrderStatus.检验, "消化内科", hours_ago=5),
        create_order_event("P002", "LAB001", OrderType.LAB, OrderStatus.审核报告, "消化内科", hours_ago=2),
        create_order_event("P002", "LAB001", OrderType.LAB, OrderStatus.病历记录, "消化内科", hours_ago=0.5),
    ]
    events.extend(normal_lab_events)

    # 3. 超时药品医嘱（TIMEOUT断点）- ORDER_CREATED 超时
    timeout_med_events = [
        create_order_event("P003", "MED002", OrderType.MEDICATION, OrderStatus.ORDER_CREATED, "呼吸内科", hours_ago=15),  # 超时（阈值1h）
        create_order_event("P003", "MED002", OrderType.MEDICATION, OrderStatus.ORDER审核, "呼吸内科", hours_ago=10),
        create_order_event("P003", "MED002", OrderType.MEDICATION, OrderStatus.药房配药, "呼吸内科", hours_ago=5),
    ]
    events.extend(timeout_med_events)

    # 4. 缺失状态检验医嘱（MISSING_STATE断点）- 跳过送检
    missing_lab_events = [
        create_order_event("P004", "LAB002", OrderType.LAB, OrderStatus.ORDER_CREATED, "骨科", hours_ago=20),
        create_order_event("P004", "LAB002", OrderType.LAB, OrderStatus.ORDER审核, "骨科", hours_ago=18),
        create_order_event("P004", "LAB002", OrderType.LAB, OrderStatus.采样, "骨科", hours_ago=16),
        # 缺失：送检
        create_order_event("P004", "LAB002", OrderType.LAB, OrderStatus.实验室接收, "骨科", hours_ago=12),
        create_order_event("P004", "LAB002", OrderType.LAB, OrderStatus.检验, "骨科", hours_ago=8),
    ]
    events.extend(missing_lab_events)

    # 5. 逆向流转检查医嘱（REVERSE_FLOW断点）
    reverse_img_events = [
        create_order_event("P005", "IMG001", OrderType.IMAGING, OrderStatus.ORDER_CREATED, "神经内科", hours_ago=40),
        create_order_event("P005", "IMG001", OrderType.IMAGING, OrderStatus.ORDER审核, "神经内科", hours_ago=38),
        create_order_event("P005", "IMG001", OrderType.IMAGING, OrderStatus.预约, "神经内科", hours_ago=32),
        create_order_event("P005", "IMG001", OrderType.IMAGING, OrderStatus.检查执行, "神经内科", hours_ago=20),
        # 逆向回退到预约
        create_order_event("P005", "IMG001", OrderType.IMAGING, OrderStatus.预约, "神经内科", hours_ago=15),
    ]
    events.extend(reverse_img_events)

    # 6. 多异常医嘱（同一医嘱有多个断点）
    # 包含TIMEOUT + REVERSE_FLOW
    multi_error_events = [
        create_order_event("P006", "MED003", OrderType.MEDICATION, OrderStatus.ORDER_CREATED, "急诊科", hours_ago=30),
        create_order_event("P006", "MED003", OrderType.MEDICATION, OrderStatus.ORDER审核, "急诊科", hours_ago=25),  # 超时（差5h > 2h阈值）
        create_order_event("P006", "MED003", OrderType.MEDICATION, OrderStatus.药房配药, "急诊科", hours_ago=15),
        # 逆向流转：配药后又回到审核状态
        create_order_event("P006", "MED003", OrderType.MEDICATION, OrderStatus.ORDER审核, "急诊科", hours_ago=10),
        create_order_event("P006", "MED003", OrderType.MEDICATION, OrderStatus.药房配药, "急诊科", hours_ago=5),
    ]
    events.extend(multi_error_events)

    return events


class TestSimulateFullPipeline:
    """测试完整流程：加载数据 -> 运行检测 -> 生成报告"""

    def test_full_pipeline_execution(self):
        """测试完整分析流程能正确执行"""
        # 1. 加载测试数据
        events = create_known_breakpoint_data()
        assert len(events) > 0, "测试数据不应为空"

        # 2. 运行断点检测
        detector = BreakpointDetector()
        breakpoints = detector.detect_all(events)
        assert isinstance(breakpoints, list), "断点列表应为list类型"

        # 3. 生成科室分析
        dept_analyzer = DepartmentBreakpointAnalyzer(events, breakpoints)
        dept_summary = dept_analyzer.get_department_summary()
        assert "total_departments" in dept_summary
        assert "total_orders" in dept_summary
        assert "total_breakpoints" in dept_summary

        # 4. 生成医嘱类型分析
        type_analyzer = OrderTypeAnalyzer(events, breakpoints)
        type_summary = type_analyzer.get_type_summary()
        assert "total_types" in type_summary
        assert "total_orders" in type_summary

        # 5. 生成Sankey数据
        sankey_generator = SankeyDataGenerator(events, breakpoints)
        sankey_data = sankey_generator.generate_sankey_json()
        assert "nodes" in sankey_data
        assert "links" in sankey_data

    def test_pipeline_with_sample_data_generator(self):
        """测试使用sample_data_generator生成的数据运行完整流程"""
        # 使用生成器创建测试数据
        events = create_known_breakpoint_data()

        # 转换为字典并验证
        event_dicts = [e.to_dict() for e in events]
        assert len(event_dicts) > 0

        # 从字典恢复
        restored_events = [OrderEvent.from_dict(d) for d in event_dicts]
        assert len(restored_events) == len(events)

        # 运行检测
        detector = BreakpointDetector()
        breakpoints = detector.detect_all(restored_events)

        # 验证断点类型覆盖
        bp_types = set()
        for bp in breakpoints:
            bp_type = bp.breakpoint_type.value if isinstance(bp.breakpoint_type, BreakpointType) else bp.breakpoint_type
            bp_types.add(bp_type)

        # 已知数据中应包含多种断点类型
        assert len(bp_types) >= 1  # 至少有一种断点类型

    def test_pipeline_output_files_generation(self):
        """测试输出文件能够正确生成"""
        # 创建临时输出目录
        temp_dir = tempfile.mkdtemp()
        try:
            # 准备测试数据
            events = create_known_breakpoint_data()
            detector = BreakpointDetector()
            breakpoints = detector.detect_all(events)

            # 生成Sankey数据
            sankey_generator = SankeyDataGenerator(events, breakpoints)
            sankey_path = os.path.join(temp_dir, "sankey_data.json")
            sankey_data = sankey_generator.generate_sankey_json(sankey_path)
            assert os.path.exists(sankey_path), "Sankey数据文件应被创建"

            # 生成科室报告
            dept_analyzer = DepartmentBreakpointAnalyzer(events, breakpoints)
            dept_report = dept_analyzer.render_full_report()
            dept_report_path = os.path.join(temp_dir, "department_report.md")
            with open(dept_report_path, 'w', encoding='utf-8') as f:
                f.write(dept_report)
            assert os.path.exists(dept_report_path), "科室报告应被创建"

            # 生成医嘱类型报告
            type_analyzer = OrderTypeAnalyzer(events, breakpoints)
            type_report = type_analyzer.render_full_report()
            type_report_path = os.path.join(temp_dir, "order_type_report.md")
            with open(type_report_path, 'w', encoding='utf-8') as f:
                f.write(type_report)
            assert os.path.exists(type_report_path), "医嘱类型报告应被创建"

            # 生成断点明细
            breakpoint_list = []
            for bp in breakpoints:
                bp_dict = bp.to_dict()
                if 'last_state_at' in bp_dict and isinstance(bp_dict['last_state_at'], datetime):
                    bp_dict['last_state_at'] = bp_dict['last_state_at'].isoformat()
                breakpoint_list.append(bp_dict)
            breakpoint_path = os.path.join(temp_dir, "breakpoints.json")
            with open(breakpoint_path, 'w', encoding='utf-8') as f:
                json.dump(breakpoint_list, f, ensure_ascii=False, indent=2)
            assert os.path.exists(breakpoint_path), "断点明细文件应被创建"

        finally:
            # 清理临时目录
            shutil.rmtree(temp_dir, ignore_errors=True)


class TestBreakpointCountCorrectness:
    """测试断点数量正确性（已知异常数据应检出对应断点）"""

    def test_detects_timeout_breakpoints(self):
        """测试能检测到超时断点"""
        events = create_known_breakpoint_data()
        detector = BreakpointDetector()

        # 只检测超时
        timeout_breakpoints = detector.detect_timeout_breakpoints(events)
        timeout_bps = [bp for bp in timeout_breakpoints
                      if (bp.breakpoint_type.value if isinstance(bp.breakpoint_type, BreakpointType) else bp.breakpoint_type) == BreakpointType.TIMEOUT.value]

        # 已知数据中有TIMEOUT断点
        assert len(timeout_bps) >= 2, f"应至少检测到2个TIMEOUT断点，实际检测到{len(timeout_bps)}个"

    def test_detects_missing_state_breakpoints(self):
        """测试能检测到缺失状态断点"""
        events = create_known_breakpoint_data()
        detector = BreakpointDetector()

        # 只检测缺失状态
        missing_breakpoints = detector.detect_missing_state_breakpoints(events)
        missing_bps = [bp for bp in missing_breakpoints
                      if (bp.breakpoint_type.value if isinstance(bp.breakpoint_type, BreakpointType) else bp.breakpoint_type) == BreakpointType.MISSING_STATE.value]

        # 已知数据中有MISSING_STATE断点（LAB002缺失送检）
        # MED003由于逆向流转，不产生MISSING_STATE断点
        assert len(missing_bps) >= 1, f"应至少检测到1个MISSING_STATE断点，实际检测到{len(missing_bps)}个"

    def test_detects_reverse_flow_breakpoints(self):
        """测试能检测到逆向流转断点"""
        events = create_known_breakpoint_data()
        detector = BreakpointDetector()

        # 只检测逆向流转
        reverse_breakpoints = detector.detect_reverse_flow_breakpoints(events)
        reverse_bps = [bp for bp in reverse_breakpoints
                      if (bp.breakpoint_type.value if isinstance(bp.breakpoint_type, BreakpointType) else bp.breakpoint_type) == BreakpointType.REVERSE_FLOW.value]

        # 已知数据中有REVERSE_FLOW断点（IMG001逆流，MED003逆流）
        assert len(reverse_bps) >= 2, f"应至少检测到2个REVERSE_FLOW断点，实际检测到{len(reverse_bps)}个"

    def test_detects_all_breakpoint_types(self):
        """测试能检测到所有三种断点类型"""
        events = create_known_breakpoint_data()
        detector = BreakpointDetector()
        all_breakpoints = detector.detect_all(events)

        # 按类型分组
        bp_by_type: dict[str, int] = {}
        for bp in all_breakpoints:
            bp_type = bp.breakpoint_type.value if isinstance(bp.breakpoint_type, BreakpointType) else bp.breakpoint_type
            bp_by_type[bp_type] = bp_by_type.get(bp_type, 0) + 1

        # 应包含所有三种断点类型
        assert BreakpointType.TIMEOUT.value in bp_by_type, "应包含TIMEOUT断点"
        assert BreakpointType.MISSING_STATE.value in bp_by_type, "应包含MISSING_STATE断点"
        assert BreakpointType.REVERSE_FLOW.value in bp_by_type, "应包含REVERSE_FLOW断点"

    def test_normal_orders_no_breakpoint(self):
        """测试正常医嘱不产生断点"""
        # 创建只有正常流转的医嘱
        # 注意：各状态间隔必须小于阈值（ORDER_CREATED:1h, ORDER_审核:2h, 药房配药:4h, 药房发药:2h, 护士执行:8h）
        normal_events = [
            create_order_event("P100", "NORM001", OrderType.MEDICATION, OrderStatus.ORDER_CREATED, "心内科", hours_ago=10),
            create_order_event("P100", "NORM001", OrderType.MEDICATION, OrderStatus.ORDER审核, "心内科", hours_ago=9.5),  # 差0.5h < 1h
            create_order_event("P100", "NORM001", OrderType.MEDICATION, OrderStatus.药房配药, "心内科", hours_ago=8),     # 差1.5h < 2h
            create_order_event("P100", "NORM001", OrderType.MEDICATION, OrderStatus.药房发药, "心内科", hours_ago=6),     # 差2h < 4h
            create_order_event("P100", "NORM001", OrderType.MEDICATION, OrderStatus.护士执行, "心内科", hours_ago=4),    # 差2h < 2h
            create_order_event("P100", "NORM001", OrderType.MEDICATION, OrderStatus.病历记录, "心内科", hours_ago=0.5),  # 差3.5h < 8h
        ]

        detector = BreakpointDetector()
        breakpoints = detector.detect_all(normal_events)

        # 正常流转不应产生断点
        assert len(breakpoints) == 0, f"正常流转不应产生断点，实际检测到{len(breakpoints)}个: {[bp.description for bp in breakpoints]}"


class TestDepartmentBreakpointRateCalculation:
    """测试科室断点率计算正确性"""

    def test_department_analyzer_basic(self):
        """测试科室分析器基本功能"""
        events = create_known_breakpoint_data()
        detector = BreakpointDetector()
        breakpoints = detector.detect_all(events)

        analyzer = DepartmentBreakpointAnalyzer(events, breakpoints)
        rates = analyzer.calculate_department_breakpoint_rates()

        assert len(rates) > 0, "应有科室断点率数据"
        assert all("department" in r for r in rates), "每条记录应包含department字段"
        assert all("breakpoint_rate" in r for r in rates), "每条记录应包含breakpoint_rate字段"

    def test_department_breakpoint_counts(self):
        """测试科室断点数量统计"""
        events = create_known_breakpoint_data()
        detector = BreakpointDetector()
        breakpoints = detector.detect_all(events)

        analyzer = DepartmentBreakpointAnalyzer(events, breakpoints)
        distribution = analyzer.get_department_breakpoint_type_distribution()

        # 验证分布数据
        assert len(distribution) > 0, "应有科室断点分布数据"

        # 验证每个科室的数据结构
        for dept, data in distribution.items():
            assert "TIMEOUT" in data, f"科室 {dept} 应有TIMEOUT统计"
            assert "MISSING_STATE" in data, f"科室 {dept} 应有MISSING_STATE统计"
            assert "REVERSE_FLOW" in data, f"科室 {dept} 应有REVERSE_FLOW统计"
            assert "TOTAL" in data, f"科室 {dept} 应有TOTAL统计"

    def test_department_summary(self):
        """测试科室汇总统计"""
        events = create_known_breakpoint_data()
        detector = BreakpointDetector()
        breakpoints = detector.detect_all(events)

        analyzer = DepartmentBreakpointAnalyzer(events, breakpoints)
        summary = analyzer.get_department_summary()

        # 验证汇总字段
        assert "total_departments" in summary
        assert "total_orders" in summary
        assert "total_breakpoints" in summary
        assert "overall_breakpoint_rate" in summary

        # 验证数值合理性
        assert summary["total_departments"] >= 0
        assert summary["total_orders"] > 0
        assert summary["total_breakpoints"] >= 0
        assert summary["overall_breakpoint_rate"] >= 0

    def test_top_breakpoint_departments(self):
        """测试获取断点率最高的科室"""
        events = create_known_breakpoint_data()
        detector = BreakpointDetector()
        breakpoints = detector.detect_all(events)

        analyzer = DepartmentBreakpointAnalyzer(events, breakpoints)
        top_depts = analyzer.get_top_breakpoint_departments(n=3)

        # 验证返回数量
        assert len(top_depts) <= 3

        # 验证已按断点率降序排列
        if len(top_depts) >= 2:
            for i in range(len(top_depts) - 1):
                assert top_depts[i]["breakpoint_rate"] >= top_depts[i+1]["breakpoint_rate"], \
                    "结果应按断点率降序排列"

    def test_department_table_rendering(self):
        """测试科室表格渲染"""
        events = create_known_breakpoint_data()
        detector = BreakpointDetector()
        breakpoints = detector.detect_all(events)

        analyzer = DepartmentBreakpointAnalyzer(events, breakpoints)
        table = analyzer.render_department_table(top_n=5)

        # 验证表格格式
        assert "|" in table, "表格应包含分隔符"
        assert "科室" in table, "表格应包含科室列"
        assert "断点率" in table, "表格应包含断点率列"


class TestOrderTypeAnalyzerCalculation:
    """测试医嘱类型断点分布分析"""

    def test_type_analyzer_basic(self):
        """测试医嘱类型分析器基本功能"""
        events = create_known_breakpoint_data()
        detector = BreakpointDetector()
        breakpoints = detector.detect_all(events)

        analyzer = OrderTypeAnalyzer(events, breakpoints)
        rates = analyzer.calculate_type_breakpoint_rates()

        assert len(rates) == 3, "应有三种医嘱类型的统计（药品、检验、检查）"
        for r in rates:
            assert "order_type" in r
            assert "breakpoint_rate" in r

    def test_type_breakdown_by_category(self):
        """测试各类型医嘱的断点分类统计"""
        events = create_known_breakpoint_data()
        detector = BreakpointDetector()
        breakpoints = detector.detect_all(events)

        analyzer = OrderTypeAnalyzer(events, breakpoints)
        rates = analyzer.calculate_type_breakpoint_rates()

        # 验证每种类型都有分类统计
        for r in rates:
            breakdown = r.get("type_breakdown", {})
            assert BreakpointType.TIMEOUT.value in breakdown
            assert BreakpointType.MISSING_STATE.value in breakdown
            assert BreakpointType.REVERSE_FLOW.value in breakdown

    def test_type_summary(self):
        """测试医嘱类型汇总统计"""
        events = create_known_breakpoint_data()
        detector = BreakpointDetector()
        breakpoints = detector.detect_all(events)

        analyzer = OrderTypeAnalyzer(events, breakpoints)
        summary = analyzer.get_type_summary()

        # 验证汇总字段
        assert "total_types" in summary
        assert "total_orders" in summary
        assert "total_breakpoints" in summary
        assert "overall_breakpoint_rate" in summary

    def test_bottleneck_states(self):
        """测试瓶颈状态识别"""
        events = create_known_breakpoint_data()
        detector = BreakpointDetector()
        breakpoints = detector.detect_all(events)

        analyzer = OrderTypeAnalyzer(events, breakpoints)
        bottlenecks = analyzer.get_bottleneck_states(top_n=3)

        # 验证返回值结构
        assert isinstance(bottlenecks, dict), "返回值应为字典"
        for order_type, states in bottlenecks.items():
            assert isinstance(states, list), f"{order_type}的瓶颈状态应为列表"
            for state in states:
                assert "state" in state
                assert "avg_duration" in state
                assert "timeout_count" in state

    def test_type_report_rendering(self):
        """测试医嘱类型报告渲染"""
        events = create_known_breakpoint_data()
        detector = BreakpointDetector()
        breakpoints = detector.detect_all(events)

        analyzer = OrderTypeAnalyzer(events, breakpoints)
        report = analyzer.render_type_summary()

        # 验证报告包含关键内容
        assert "医嘱类型断点分析" in report
        assert "汇总统计" in report
        assert "断点率" in report


class TestOutputFilesCorrectness:
    """测试输出文件内容正确性"""

    def test_sankey_nodes_structure(self):
        """测试Sankey图节点结构"""
        events = create_known_breakpoint_data()
        detector = BreakpointDetector()
        breakpoints = detector.detect_all(events)

        sankey_generator = SankeyDataGenerator(events, breakpoints)
        sankey_data = sankey_generator.generate_sankey_json()

        # 验证节点结构
        assert "nodes" in sankey_data
        nodes = sankey_data["nodes"]
        assert len(nodes) > 0, "应有节点数据"

        for node in nodes:
            assert "name" in node, "节点应包含name字段"
            assert "value" in node, "节点应包含value字段（表示该状态的医嘱数量）"

    def test_sankey_links_structure(self):
        """测试Sankey图链接结构"""
        events = create_known_breakpoint_data()
        detector = BreakpointDetector()
        breakpoints = detector.detect_all(events)

        sankey_generator = SankeyDataGenerator(events, breakpoints)
        sankey_data = sankey_generator.generate_sankey_json()

        # 验证链接结构
        assert "links" in sankey_data
        links = sankey_data["links"]
        assert len(links) > 0, "应有链接数据"

        for link in links:
            assert "source" in link, "链接应包含source字段"
            assert "target" in link, "链接应包含target字段"
            assert "value" in link, "链接应包含value字段"

    def test_breakpoints_json_structure(self):
        """测试断点JSON文件结构"""
        events = create_known_breakpoint_data()
        detector = BreakpointDetector()
        breakpoints = detector.detect_all(events)

        # 序列化为字典
        bp_list = []
        for bp in breakpoints:
            bp_dict = bp.to_dict()
            if 'last_state_at' in bp_dict and isinstance(bp_dict['last_state_at'], datetime):
                bp_dict['last_state_at'] = bp_dict['last_state_at'].isoformat()
            bp_list.append(bp_dict)

        # 验证JSON可序列化
        json_str = json.dumps(bp_list, ensure_ascii=False)
        parsed = json.loads(json_str)
        assert len(parsed) == len(breakpoints)

        # 验证字段
        for bp_dict in parsed:
            assert "patient_id" in bp_dict
            assert "order_id" in bp_dict
            assert "breakpoint_type" in bp_dict


class TestEdgeCases:
    """测试边界情况"""

    def test_empty_events(self):
        """测试空事件列表"""
        detector = BreakpointDetector()
        breakpoints = detector.detect_all([])

        assert len(breakpoints) == 0, "空事件列表不应产生断点"

        # 分析器也应注意空数据
        dept_analyzer = DepartmentBreakpointAnalyzer([], [])
        summary = dept_analyzer.get_department_summary()
        assert summary["total_orders"] == 0

    def test_single_event_order(self):
        """测试只有单个事件的医嘱"""
        events = [
            create_order_event("P900", "SINGLE001", OrderType.MEDICATION, OrderStatus.ORDER_CREATED, "内科", hours_ago=5),
        ]

        detector = BreakpointDetector()
        breakpoints = detector.detect_all(events)

        # 单事件医嘱可能会产生超时断点（取决于阈值）
        assert isinstance(breakpoints, list)

    def test_unknown_order_type(self):
        """测试未知医嘱类型"""
        # 创建一个事件但其order_type是未知的
        from src.models.order_event import OrderEvent

        # 直接使用字符串创建
        event = OrderEvent(
            patient_id="P999",
            order_id="UNK001",
            order_type="UNKNOWN_TYPE",
            order_status="ORDER_CREATED",
            created_at=datetime.now() - timedelta(hours=1),
            updated_at=datetime.now(),
            department="测试科",
            executor=None
        )

        detector = BreakpointDetector()
        # 不应崩溃
        breakpoints = detector.detect_timeout_breakpoints([event])
        assert isinstance(breakpoints, list)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])