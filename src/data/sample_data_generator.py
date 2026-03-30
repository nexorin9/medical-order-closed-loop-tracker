"""
模拟医嘱数据生成器

生成示例医嘱数据集（含正常和异常状态链），覆盖药品/检验/检查三类医嘱，
用于测试断点检测逻辑。

断点类型：
- TIMEOUT: 状态停留超过阈值
- MISSING_STATE: 应有记录却缺失
- REVERSE_FLOW: 状态异常回退
"""
import json
import random
from datetime import datetime, timedelta
from typing import List, Dict, Any

import sys
sys.path.insert(0, 'src')

from models.order_types import OrderType, OrderStatus
from models.order_event import OrderEvent


# 科室列表
DEPARTMENTS = ["心内科", "呼吸内科", "消化内科", "骨科", "神经内科", "儿科", "妇产科", "急诊科"]
EXECUTORS = ["护士站A", "护士站B", "药房", "检验科", "影像科", "手术室"]


def generate_order_id(order_type: str, index: int) -> str:
    """生成医嘱ID"""
    prefix_map = {
        "MEDICATION": "MED",
        "LAB": "LAB",
        "IMAGING": "IMG"
    }
    return f"{prefix_map.get(order_type, 'ORD')}{datetime.now().strftime('%Y%m%d')}{index:04d}"


def generate_patient_id(index: int) -> str:
    """生成患者ID"""
    return f"PAT{index:06d}"


def random_datetime(base_time: datetime, days_range: int = 7, hours_range: int = 24) -> datetime:
    """生成随机时间（基于基准时间浮动）"""
    delta_days = random.randint(0, days_range)
    delta_hours = random.randint(-hours_range, hours_range)
    return base_time + timedelta(days=delta_days, hours=delta_hours)


def create_order_event(
    patient_id: str,
    order_id: str,
    order_type: OrderType,
    order_status: OrderStatus,
    created_at: datetime,
    updated_at: datetime,
    department: str,
    executor: str = None
) -> Dict[str, Any]:
    """创建医嘱事件字典"""
    return {
        "patient_id": patient_id,
        "order_id": order_id,
        "order_type": order_type.value if isinstance(order_type, OrderType) else order_type,
        "order_status": order_status.value if isinstance(order_status, OrderStatus) else order_status,
        "created_at": created_at.isoformat(),
        "updated_at": updated_at.isoformat(),
        "department": department,
        "executor": executor
    }


def generate_medication_orders(base_time: datetime, num_normal: int = 10, num_abnormal: int = 10) -> List[Dict[str, Any]]:
    """
    生成药品医嘱数据

    正常流转：ORDER_CREATED -> ORDER_审核 -> 药房配药 -> 药房发药 -> 护士执行 -> 病历记录
    异常类型：
    - TIMEOUT: 某状态停留超过阈值
    - MISSING_STATE: 中间状态缺失
    - REVERSE_FLOW: 状态回退
    """
    orders = []

    # 药品医嘱正常流转路径
    MEDICATION_FLOW = [
        OrderStatus.ORDER_CREATED,
        OrderStatus.ORDER审核,
        OrderStatus.药房配药,
        OrderStatus.药房发药,
        OrderStatus.护士执行,
        OrderStatus.病历记录
    ]

    # 正常医嘱
    for i in range(num_normal):
        patient_id = generate_patient_id(i + 1)
        order_id = generate_order_id("MEDICATION", i + 1)
        department = random.choice(DEPARTMENTS)
        base = base_time - timedelta(days=random.randint(1, 5), hours=random.randint(0, 12))

        current_time = base
        for j, status in enumerate(MEDICATION_FLOW):
            # 每个状态间隔1-4小时
            current_time = current_time + timedelta(hours=random.randint(1, 4))
            executor = random.choice(EXECUTORS) if status in [OrderStatus.药房配药, OrderStatus.药房发药, OrderStatus.护士执行] else None
            orders.append(create_order_event(
                patient_id=patient_id,
                order_id=order_id,
                order_type=OrderType.MEDICATION,
                order_status=status,
                created_at=base,
                updated_at=current_time,
                department=department,
                executor=executor
            ))

    # 异常医嘱 - TIMEOUT（审核超时）
    for i in range(num_abnormal // 3):
        idx = num_normal + i
        patient_id = generate_patient_id(idx + 1)
        order_id = generate_order_id("MEDICATION", idx + 1)
        department = random.choice(DEPARTMENTS)
        base = base_time - timedelta(days=random.randint(3, 7))

        current_time = base
        # ORDER_CREATED
        current_time = current_time + timedelta(hours=2)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.MEDICATION, OrderStatus.ORDER_CREATED,
            base, current_time, department
        ))
        # ORDER_审核 - 但超时（比如等了10小时才审核）
        current_time = current_time + timedelta(hours=10)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.MEDICATION, OrderStatus.ORDER审核,
            base, current_time, department
        ))
        # 之后流程正常但已经超时
        for status in [OrderStatus.药房配药, OrderStatus.药房发药]:
            current_time = current_time + timedelta(hours=random.randint(1, 3))
            orders.append(create_order_event(
                patient_id, order_id, OrderType.MEDICATION, status,
                base, current_time, department
            ))

    # 异常医嘱 - MISSING_STATE（缺失环节）
    for i in range(num_abnormal // 3):
        idx = num_normal + num_abnormal // 3 + i
        patient_id = generate_patient_id(idx + 1)
        order_id = generate_order_id("MEDICATION", idx + 1)
        department = random.choice(DEPARTMENTS)
        base = base_time - timedelta(days=random.randint(1, 5))

        current_time = base
        # ORDER_CREATED
        current_time = current_time + timedelta(hours=1)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.MEDICATION, OrderStatus.ORDER_CREATED,
            base, current_time, department
        ))
        # 跳过审核直接到配药（缺失ORDER_审核）
        current_time = current_time + timedelta(hours=2)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.MEDICATION, OrderStatus.药房配药,
            base, current_time, department
        ))
        # 继续后续流程
        for status in [OrderStatus.药房发药, OrderStatus.护士执行]:
            current_time = current_time + timedelta(hours=random.randint(1, 3))
            orders.append(create_order_event(
                patient_id, order_id, OrderType.MEDICATION, status,
                base, current_time, department
            ))

    # 异常医嘱 - REVERSE_FLOW（逆向流转）
    for i in range(num_abnormal - num_abnormal // 3 - num_abnormal // 3):
        idx = num_normal + num_abnormal // 3 * 2 + i
        patient_id = generate_patient_id(idx + 1)
        order_id = generate_order_id("MEDICATION", idx + 1)
        department = random.choice(DEPARTMENTS)
        base = base_time - timedelta(days=random.randint(1, 5))

        current_time = base
        # ORDER_CREATED
        current_time = current_time + timedelta(hours=1)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.MEDICATION, OrderStatus.ORDER_CREATED,
            base, current_time, department
        ))
        # 审核
        current_time = current_time + timedelta(hours=2)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.MEDICATION, OrderStatus.ORDER审核,
            base, current_time, department
        ))
        # 配药
        current_time = current_time + timedelta(hours=3)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.MEDICATION, OrderStatus.药房配药,
            base, current_time, department
        ))
        # 回退到审核状态（异常！）
        current_time = current_time + timedelta(hours=1)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.MEDICATION, OrderStatus.ORDER审核,
            base, current_time, department
        ))

    return orders


def generate_lab_orders(base_time: datetime, num_normal: int = 10, num_abnormal: int = 10) -> List[Dict[str, Any]]:
    """
    生成检验医嘱数据

    正常流转：ORDER_CREATED -> ORDER_审核 -> 采样 -> 送检 -> 实验室接收 -> 检验 -> 审核报告 -> 病历记录
    异常类型：
    - TIMEOUT: 状态停留超过阈值
    - MISSING_STATE: 中间状态缺失
    - REVERSE_FLOW: 状态回退
    """
    orders = []

    # 检验医嘱正常流转路径
    LAB_FLOW = [
        OrderStatus.ORDER_CREATED,
        OrderStatus.ORDER审核,
        OrderStatus.采样,
        OrderStatus.送检,
        OrderStatus.实验室接收,
        OrderStatus.检验,
        OrderStatus.审核报告,
        OrderStatus.病历记录
    ]

    # 正常医嘱
    for i in range(num_normal):
        patient_id = generate_patient_id(100 + i)  # 从100开始避免与药品ID冲突
        order_id = generate_order_id("LAB", i + 1)
        department = random.choice(DEPARTMENTS)
        base = base_time - timedelta(days=random.randint(1, 5), hours=random.randint(0, 12))

        current_time = base
        for j, status in enumerate(LAB_FLOW):
            current_time = current_time + timedelta(hours=random.randint(1, 4))
            executor = random.choice(EXECUTORS) if status in [OrderStatus.采样, OrderStatus.送检, OrderStatus.检验] else None
            orders.append(create_order_event(
                patient_id=patient_id,
                order_id=order_id,
                order_type=OrderType.LAB,
                order_status=status,
                created_at=base,
                updated_at=current_time,
                department=department,
                executor=executor
            ))

    # 异常医嘱 - TIMEOUT（采样超时）
    for i in range(num_abnormal // 3):
        idx = num_abnormal // 3 + i
        patient_id = generate_patient_id(100 + num_normal + idx)
        order_id = generate_order_id("LAB", num_normal + idx + 1)
        department = random.choice(DEPARTMENTS)
        base = base_time - timedelta(days=random.randint(3, 7))

        current_time = base
        # ORDER_CREATED
        current_time = current_time + timedelta(hours=1)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.LAB, OrderStatus.ORDER_CREATED,
            base, current_time, department
        ))
        # 审核
        current_time = current_time + timedelta(hours=2)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.LAB, OrderStatus.ORDER审核,
            base, current_time, department
        ))
        # 采样 - 但等了12小时才采样（超时）
        current_time = current_time + timedelta(hours=12)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.LAB, OrderStatus.采样,
            base, current_time, department
        ))
        # 后续流程
        for status in [OrderStatus.送检, OrderStatus.实验室接收, OrderStatus.检验]:
            current_time = current_time + timedelta(hours=random.randint(1, 3))
            orders.append(create_order_event(
                patient_id, order_id, OrderType.LAB, status,
                base, current_time, department
            ))

    # 异常医嘱 - MISSING_STATE（缺失送检环节）
    for i in range(num_abnormal // 3):
        idx = num_abnormal // 3 * 2 + i
        patient_id = generate_patient_id(100 + num_normal + idx)
        order_id = generate_order_id("LAB", num_normal + idx + 1)
        department = random.choice(DEPARTMENTS)
        base = base_time - timedelta(days=random.randint(1, 5))

        current_time = base
        # ORDER_CREATED
        current_time = current_time + timedelta(hours=1)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.LAB, OrderStatus.ORDER_CREATED,
            base, current_time, department
        ))
        # 审核
        current_time = current_time + timedelta(hours=2)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.LAB, OrderStatus.ORDER审核,
            base, current_time, department
        ))
        # 采样
        current_time = current_time + timedelta(hours=1)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.LAB, OrderStatus.采样,
            base, current_time, department
        ))
        # 跳过送检直接到实验室接收（缺失送检）
        current_time = current_time + timedelta(hours=3)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.LAB, OrderStatus.实验室接收,
            base, current_time, department
        ))

    # 异常医嘱 - REVERSE_FLOW（审核后又回到创建状态）
    for i in range(num_abnormal - num_abnormal // 3 * 2):
        idx = num_abnormal // 3 * 2 + num_abnormal - num_abnormal // 3 * 2 + i
        patient_id = generate_patient_id(100 + num_normal + idx)
        order_id = generate_order_id("LAB", num_normal + idx + 1)
        department = random.choice(DEPARTMENTS)
        base = base_time - timedelta(days=random.randint(1, 5))

        current_time = base
        # ORDER_CREATED
        current_time = current_time + timedelta(hours=1)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.LAB, OrderStatus.ORDER_CREATED,
            base, current_time, department
        ))
        # 审核
        current_time = current_time + timedelta(hours=2)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.LAB, OrderStatus.ORDER审核,
            base, current_time, department
        ))
        # 回退到创建状态
        current_time = current_time + timedelta(hours=1)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.LAB, OrderStatus.ORDER_CREATED,
            base, current_time, department
        ))

    return orders


def generate_imaging_orders(base_time: datetime, num_normal: int = 10, num_abnormal: int = 10) -> List[Dict[str, Any]]:
    """
    生成检查/影像医嘱数据

    正常流转：ORDER_CREATED -> ORDER_审核 -> 预约 -> 检查执行 -> 出报告 -> 病历记录
    异常类型：
    - TIMEOUT: 状态停留超过阈值
    - MISSING_STATE: 中间状态缺失
    - REVERSE_FLOW: 状态回退
    """
    orders = []

    # 检查医嘱正常流转路径
    IMAGING_FLOW = [
        OrderStatus.ORDER_CREATED,
        OrderStatus.ORDER审核,
        OrderStatus.预约,
        OrderStatus.检查执行,
        OrderStatus.出报告,
        OrderStatus.病历记录
    ]

    # 正常医嘱
    for i in range(num_normal):
        patient_id = generate_patient_id(200 + i)  # 从200开始避免与药品、检验ID冲突
        order_id = generate_order_id("IMAGING", i + 1)
        department = random.choice(DEPARTMENTS)
        base = base_time - timedelta(days=random.randint(1, 5), hours=random.randint(0, 12))

        current_time = base
        for j, status in enumerate(IMAGING_FLOW):
            current_time = current_time + timedelta(hours=random.randint(2, 8))
            executor = random.choice(EXECUTORS) if status in [OrderStatus.检查执行] else None
            orders.append(create_order_event(
                patient_id=patient_id,
                order_id=order_id,
                order_type=OrderType.IMAGING,
                order_status=status,
                created_at=base,
                updated_at=current_time,
                department=department,
                executor=executor
            ))

    # 异常医嘱 - TIMEOUT（预约后长时间未检查）
    for i in range(num_abnormal // 3):
        idx = num_abnormal // 3 + i
        patient_id = generate_patient_id(200 + num_normal + idx)
        order_id = generate_order_id("IMAGING", num_normal + idx + 1)
        department = random.choice(DEPARTMENTS)
        base = base_time - timedelta(days=random.randint(5, 10))

        current_time = base
        # ORDER_CREATED
        current_time = current_time + timedelta(hours=2)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.IMAGING, OrderStatus.ORDER_CREATED,
            base, current_time, department
        ))
        # 审核
        current_time = current_time + timedelta(hours=3)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.IMAGING, OrderStatus.ORDER审核,
            base, current_time, department
        ))
        # 预约
        current_time = current_time + timedelta(hours=4)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.IMAGING, OrderStatus.预约,
            base, current_time, department
        ))
        # 检查执行 - 但等了48小时才执行（超时）
        current_time = current_time + timedelta(hours=48)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.IMAGING, OrderStatus.检查执行,
            base, current_time, department
        ))

    # 异常医嘱 - MISSING_STATE（缺失预约环节）
    for i in range(num_abnormal // 3):
        idx = num_abnormal // 3 * 2 + i
        patient_id = generate_patient_id(200 + num_normal + idx)
        order_id = generate_order_id("IMAGING", num_normal + idx + 1)
        department = random.choice(DEPARTMENTS)
        base = base_time - timedelta(days=random.randint(1, 5))

        current_time = base
        # ORDER_CREATED
        current_time = current_time + timedelta(hours=1)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.IMAGING, OrderStatus.ORDER_CREATED,
            base, current_time, department
        ))
        # 审核
        current_time = current_time + timedelta(hours=2)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.IMAGING, OrderStatus.ORDER审核,
            base, current_time, department
        ))
        # 跳过预约直接检查（缺失预约）
        current_time = current_time + timedelta(hours=3)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.IMAGING, OrderStatus.检查执行,
            base, current_time, department
        ))

    # 异常医嘱 - REVERSE_FLOW（检查后回退到预约）
    for i in range(num_abnormal - num_abnormal // 3 * 2):
        idx = num_abnormal // 3 * 2 + num_abnormal - num_abnormal // 3 * 2 + i
        patient_id = generate_patient_id(200 + num_normal + idx)
        order_id = generate_order_id("IMAGING", num_normal + idx + 1)
        department = random.choice(DEPARTMENTS)
        base = base_time - timedelta(days=random.randint(1, 5))

        current_time = base
        # ORDER_CREATED
        current_time = current_time + timedelta(hours=1)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.IMAGING, OrderStatus.ORDER_CREATED,
            base, current_time, department
        ))
        # 审核
        current_time = current_time + timedelta(hours=2)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.IMAGING, OrderStatus.ORDER审核,
            base, current_time, department
        ))
        # 预约
        current_time = current_time + timedelta(hours=4)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.IMAGING, OrderStatus.预约,
            base, current_time, department
        ))
        # 检查
        current_time = current_time + timedelta(hours=6)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.IMAGING, OrderStatus.检查执行,
            base, current_time, department
        ))
        # 回退到预约（异常！）
        current_time = current_time + timedelta(hours=1)
        orders.append(create_order_event(
            patient_id, order_id, OrderType.IMAGING, OrderStatus.预约,
            base, current_time, department
        ))

    return orders


def generate_all_orders(
    num_med_normal: int = 17,
    num_med_abnormal: int = 17,
    num_lab_normal: int = 17,
    num_lab_abnormal: int = 16,
    num_img_normal: int = 17,
    num_img_abnormal: int = 16,
    output_path: str = "data/sample_orders.json"
) -> List[Dict[str, Any]]:
    """
    生成合并数据集并写入JSON文件

    Args:
        num_med_normal: 药品正常医嘱数量
        num_med_abnormal: 药品异常医嘱数量
        num_lab_normal: 检验正常医嘱数量
        num_lab_abnormal: 检验异常医嘱数量
        num_img_normal: 检查正常医嘱数量
        num_img_abnormal: 检查异常医嘱数量
        output_path: 输出文件路径

    Returns:
        所有医嘱事件的合并列表
    """
    # 使用当前时间作为基准
    base_time = datetime.now()

    # 生成各类医嘱
    medication_orders = generate_medication_orders(
        base_time,
        num_normal=num_med_normal,
        num_abnormal=num_med_abnormal
    )

    lab_orders = generate_lab_orders(
        base_time,
        num_normal=num_lab_normal,
        num_abnormal=num_lab_abnormal
    )

    imaging_orders = generate_imaging_orders(
        base_time,
        num_normal=num_img_normal,
        num_abnormal=num_img_abnormal
    )

    # 合并所有医嘱
    all_orders = medication_orders + lab_orders + imaging_orders

    # 打乱顺序（模拟真实数据顺序）
    random.shuffle(all_orders)

    # 写入JSON文件
    import os
    os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else ".", exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(all_orders, f, ensure_ascii=False, indent=2)

    print(f"生成医嘱数据 {len(all_orders)} 条")
    print(f"  - 药品医嘱: {len(medication_orders)} 条 (正常 {num_med_normal}, 异常 {num_med_abnormal})")
    print(f"  - 检验医嘱: {len(lab_orders)} 条 (正常 {num_lab_normal}, 异常 {num_lab_abnormal})")
    print(f"  - 检查医嘱: {len(imaging_orders)} 条 (正常 {num_img_normal}, 异常 {num_img_abnormal})")
    print(f"输出到: {output_path}")

    return all_orders


if __name__ == "__main__":
    # 直接运行时生成示例数据
    generate_all_orders()
