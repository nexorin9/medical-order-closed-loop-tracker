"""
医嘱类型和状态枚举定义
"""
from enum import Enum


class OrderType(str, Enum):
    """医嘱类型枚举"""
    MEDICATION = "MEDICATION"       # 药品医嘱
    LAB = "LAB"                     # 检验医嘱
    IMAGING = "IMAGING"             # 检查/影像医嘱


class OrderStatus(str, Enum):
    """医嘱状态枚举 - 通用状态"""
    # 通用状态
    ORDER_CREATED = "ORDER_CREATED"           # 医嘱创建
    ORDER_CANCELLED = "ORDER_CANCELLED"        # 医嘱取消
    ORDER_COMPLETED = "ORDER_COMPLETED"        # 医嘱完成

    # 审核相关
    ORDER审核 = "ORDER_审核"                   # 审核中
    ORDER_REVIEWED = "ORDER_REVIEWED"          # 已审核

    # 药房相关（药品）
    药房配药 = "药房配药"                       # 药房配药
    药房发药 = "药房发药"                       # 药房发药

    # 执行相关
    护士执行 = "护士执行"                       # 护士执行
    执行完成 = "执行完成"                       # 执行完成

    # 检验相关
    采样 = "采样"                              # 采样
    送检 = "送检"                              # 送检
    实验室接收 = "实验室接收"                    # 实验室接收
    检验 = "检验"                              # 检验中
    审核报告 = "审核报告"                       # 审核报告

    # 影像相关
    预约 = "预约"                              # 预约
    检查执行 = "检查执行"                        # 检查执行
    出报告 = "出报告"                           # 出报告

    # 病历相关
    病历记录 = "病历记录"                        # 病历记录


class BreakpointType(str, Enum):
    """断点类型枚举"""
    TIMEOUT = "TIMEOUT"                     # 超时断点
    MISSING_STATE = "MISSING_STATE"        # 缺失环节断点
    REVERSE_FLOW = "REVERSE_FLOW"           # 逆向流转断点
    UNKNOWN = "UNKNOWN"                     # 未知类型
