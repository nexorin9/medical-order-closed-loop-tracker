"""
医嘱闭环断点地图 - 主分析入口

整合数据加载、断点检测、报告生成全流程。
"""
import json
import os
import sys
import argparse
from datetime import datetime
from typing import List, Dict, Any, Optional

# 添加src路径以支持导入
_src_path = os.path.dirname(__file__)
if _src_path not in sys.path:
    sys.path.insert(0, _src_path)

from models.order_event import OrderEvent
from models.breakpoint_event import BreakpointEvent
from detection.breakpoint_detector import BreakpointDetector
from analysis.department_analyzer import DepartmentBreakpointAnalyzer
from analysis.order_type_analyzer import OrderTypeAnalyzer
from visualization.sankey_generator import SankeyDataGenerator
from visualization.report_generator import HTMLReportGenerator
from data.database import (
    insert_order_events,
    insert_breakpoints,
    get_all_breakpoints,
    create_tables,
    reset_database,
)
from data.sample_data_generator import generate_all_orders


def load_orders(input_path: Optional[str] = None, use_db: bool = False) -> List[OrderEvent]:
    """
    从JSON文件或SQLite数据库加载医嘱事件数据

    Args:
        input_path: JSON文件路径（如果为None，生成示例数据）
        use_db: 是否从数据库加载

    Returns:
        医嘱事件对象列表
    """
    order_events = []

    if input_path and os.path.exists(input_path):
        # 从JSON文件加载
        print(f"从JSON文件加载: {input_path}")
        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        for item in data:
            order_events.append(OrderEvent.from_dict(item))

        print(f"成功加载 {len(order_events)} 条医嘱事件")

    elif use_db:
        # 从SQLite数据库加载
        print("从SQLite数据库加载...")
        from data.database import get_connection

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT patient_id, order_id, order_type, order_status,
                   created_at, updated_at, department, executor
            FROM orders
            ORDER BY order_id, updated_at
        """)

        rows = cursor.fetchall()
        conn.close()

        for row in rows:
            order_events.append(OrderEvent(
                patient_id=row['patient_id'],
                order_id=row['order_id'],
                order_type=row['order_type'],
                order_status=row['order_status'],
                created_at=datetime.fromisoformat(row['created_at']),
                updated_at=datetime.fromisoformat(row['updated_at']),
                department=row['department'],
                executor=row['executor'],
            ))

        print(f"成功从数据库加载 {len(order_events)} 条医嘱事件")

    else:
        # 生成示例数据
        print("未指定输入文件，生成示例数据...")
        data_path = os.path.join(_src_path, '..', 'data', 'sample_orders.json')

        # 确保示例数据存在
        if not os.path.exists(data_path):
            generate_all_orders(output_path=data_path)

        # 加载生成的示例数据
        with open(data_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        for item in data:
            order_events.append(OrderEvent.from_dict(item))

        print(f"成功加载 {len(order_events)} 条示例医嘱事件")

    return order_events


def run_detection(order_events: List[OrderEvent], save_to_db: bool = False) -> List[BreakpointEvent]:
    """
    运行断点检测引擎

    Args:
        order_events: 医嘱事件列表
        save_to_db: 是否保存断点到数据库

    Returns:
        检测到的断点事件列表
    """
    print("运行断点检测...")

    detector = BreakpointDetector()
    breakpoints = detector.detect_all(order_events)

    print(f"检测到 {len(breakpoints)} 个断点")

    # 分类统计
    summary = detector.get_breakpoint_summary(breakpoints)
    for bp_type, count in summary.get("by_type", {}).items():
        print(f"  - {bp_type}: {count}")

    # 保存到数据库
    if save_to_db:
        print("保存断点到数据库...")
        bp_dicts = [bp.to_dict() for bp in breakpoints]
        inserted = insert_breakpoints(bp_dicts)
        print(f"已保存 {inserted} 个断点到数据库")

    return breakpoints


def generate_reports(
    order_events: List[OrderEvent],
    breakpoints: List[BreakpointEvent],
    output_dir: str = "outputs"
) -> Dict[str, Any]:
    """
    调用报告生成器生成 Sankey JSON 和分析报告

    Args:
        order_events: 医嘱事件列表
        breakpoints: 断点事件列表
        output_dir: 输出目录

    Returns:
        包含各报告路径的字典
    """
    print("生成报告...")

    os.makedirs(output_dir, exist_ok=True)

    results = {}

    # 1. 生成 Sankey 数据
    print("  - 生成 Sankey 数据...")
    sankey_generator = SankeyDataGenerator(order_events, breakpoints)
    sankey_path = os.path.join(output_dir, "sankey_data.json")
    sankey_data = sankey_generator.generate_sankey_json(sankey_path)
    results["sankey"] = sankey_path
    print(f"    -> {sankey_path}")

    # 2. 生成科室分析报告
    print("  - 生成科室分析报告...")
    dept_analyzer = DepartmentBreakpointAnalyzer(order_events, breakpoints)
    dept_report = dept_analyzer.render_full_report()
    dept_report_path = os.path.join(output_dir, "department_report.md")
    with open(dept_report_path, 'w', encoding='utf-8') as f:
        f.write(dept_report)
    results["department_report"] = dept_report_path
    print(f"    -> {dept_report_path}")

    # 3. 生成医嘱类型分析报告
    print("  - 生成医嘱类型分析报告...")
    type_analyzer = OrderTypeAnalyzer(order_events, breakpoints)
    type_report = type_analyzer.render_full_report()
    type_report_path = os.path.join(output_dir, "order_type_report.md")
    with open(type_report_path, 'w', encoding='utf-8') as f:
        f.write(type_report)
    results["order_type_report"] = type_report_path
    print(f"    -> {type_report_path}")

    # 4. 生成 HTML 可视化报告
    print("  - 生成 HTML 可视化报告...")
    html_generator = HTMLReportGenerator(order_events, breakpoints, sankey_data)
    html_path = os.path.join(output_dir, "report.html")
    html_generator.generate_html_report(html_path)
    results["html_report"] = html_path
    print(f"    -> {html_path}")

    # 5. 生成断点明细
    print("  - 生成断点明细...")
    breakpoint_list = []
    for bp in breakpoints:
        bp_dict = bp.to_dict()
        bp_dict['last_state_at'] = bp_dict['last_state_at'].isoformat() if isinstance(bp_dict['last_state_at'], datetime) else bp_dict['last_state_at']
        breakpoint_list.append(bp_dict)

    breakpoint_path = os.path.join(output_dir, "breakpoints.json")
    with open(breakpoint_path, 'w', encoding='utf-8') as f:
        json.dump(breakpoint_list, f, ensure_ascii=False, indent=2)
    results["breakpoints"] = breakpoint_path
    print(f"    -> {breakpoint_path}")

    return results


def save_outputs(
    order_events: List[OrderEvent],
    breakpoints: List[BreakpointEvent],
    reports: Dict[str, Any],
    output_dir: str = "outputs"
) -> None:
    """
    保存所有输出到 outputs/ 目录

    Args:
        order_events: 医嘱事件列表
        breakpoints: 断点事件列表
        reports: 报告路径字典
        output_dir: 输出目录
    """
    print(f"\n所有输出已保存到: {output_dir}/")
    print("\n输出文件列表:")
    print(f"  - Sankey 数据: {reports.get('sankey', 'N/A')}")
    print(f"  - 科室分析报告: {reports.get('department_report', 'N/A')}")
    print(f"  - 医嘱类型报告: {reports.get('order_type_report', 'N/A')}")
    print(f"  - HTML 报告: {reports.get('html_report', 'N/A')}")
    print(f"  - 断点明细: {reports.get('breakpoints', 'N/A')}")

    # 打印统计摘要
    print("\n=== 分析摘要 ===")
    print(f"医嘱总数: {len(set(e.order_id for e in order_events))}")
    print(f"断点总数: {len(breakpoints)}")

    # 断点分类统计
    from collections import Counter
    bp_types = Counter()
    for bp in breakpoints:
        bp_type = bp.breakpoint_type.value if hasattr(bp.breakpoint_type, 'value') else bp.breakpoint_type
        bp_types[bp_type] += 1

    print("\n断点类型分布:")
    for bp_type, count in bp_types.items():
        print(f"  - {bp_type}: {count}")


def main():
    """主入口函数"""
    parser = argparse.ArgumentParser(
        description="医嘱闭环断点地图 - 主分析入口",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python main.py                           # 使用示例数据运行
  python main.py -i data/orders.json       # 从JSON文件加载数据
  python main.py --db                      # 从SQLite数据库加载数据
  python main.py -i data/orders.json -o out # 指定输入输出
        """
    )

    parser.add_argument(
        "-i", "--input",
        type=str,
        default=None,
        help="医嘱数据JSON文件路径（默认使用示例数据）"
    )

    parser.add_argument(
        "-o", "--output",
        type=str,
        default="outputs",
        help="输出目录路径（默认: outputs）"
    )

    parser.add_argument(
        "--db",
        action="store_true",
        help="从SQLite数据库加载数据"
    )

    parser.add_argument(
        "--save-db",
        action="store_true",
        help="保存断点到数据库"
    )

    parser.add_argument(
        "--reset-db",
        action="store_true",
        help="重置数据库（删除所有数据）"
    )

    args = parser.parse_args()

    # 重置数据库
    if args.reset_db:
        print("重置数据库...")
        reset_database()
        print("数据库已重置")

    # 加载数据
    order_events = load_orders(args.input, args.db)

    # 保存医嘱数据到数据库（如果指定）
    if args.save_db or args.db:
        print("保存医嘱数据到数据库...")
        event_dicts = [e.to_dict() for e in order_events]
        inserted = insert_order_events(event_dicts)
        print(f"已保存 {inserted} 条医嘱事件到数据库")

    # 运行检测
    breakpoints = run_detection(order_events, args.save_db)

    # 生成报告
    reports = generate_reports(order_events, breakpoints, args.output)

    # 保存输出
    save_outputs(order_events, breakpoints, reports, args.output)

    print("\n分析完成!")


if __name__ == "__main__":
    main()