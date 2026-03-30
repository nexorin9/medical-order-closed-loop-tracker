"""
可视化模块

包含Sankey断点地图数据生成器、HTML报告生成器等可视化组件。
"""
from .sankey_generator import SankeyDataGenerator, generate_sankey_from_data

__all__ = ['SankeyDataGenerator', 'generate_sankey_from_data']
