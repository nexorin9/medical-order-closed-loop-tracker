"""
配置管理模块

提供YAML配置加载、环境变量覆盖、CLI参数合并等功能。
"""
from .config_loader import (
    load_config,
    merge_cli_args,
    get_timeout_config,
    get_detection_config,
    get_llm_config,
    get_department_filter,
    should_exclude_department,
)

__all__ = [
    'load_config',
    'merge_cli_args',
    'get_timeout_config',
    'get_detection_config',
    'get_llm_config',
    'get_department_filter',
    'should_exclude_department',
]
