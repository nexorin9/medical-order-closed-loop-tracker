"""
配置加载模块

支持YAML配置文件管理和环境变量覆盖。
"""
import os
import sys
from typing import Any, Dict, Optional
import yaml


# 获取项目根目录
def _get_project_root() -> str:
    """获取项目根目录"""
    # 当前文件：src/config/config_loader.py
    # 项目根目录：上一级的上一级
    current_file = os.path.abspath(__file__)
    src_dir = os.path.dirname(current_file)  # src/config
    project_root = os.path.dirname(os.path.dirname(src_dir))  # 项目根目录
    return project_root


def load_config(config_path: Optional[str] = None) -> Dict[str, Any]:
    """
    加载配置文件

    加载顺序（后者覆盖前者）：
    1. config/default_config.yaml（默认配置）
    2. 用户指定的配置文件（如果有）
    3. .env 文件中的环境变量覆盖

    Args:
        config_path: 配置文件路径，默认使用 config/default_config.yaml

    Returns:
        配置字典
    """
    project_root = _get_project_root()

    # 确定配置文件路径
    if config_path is None:
        config_path = os.path.join(project_root, 'config', 'default_config.yaml')
    else:
        if not os.path.isabs(config_path):
            config_path = os.path.join(project_root, config_path)

    # 加载默认配置
    default_config = _load_yaml(config_path)

    # 尝试加载.env文件进行环境变量覆盖
    env_config = _load_env()

    # 合并配置（env覆盖yaml）
    merged_config = _deep_merge(default_config, env_config)

    return merged_config


def _load_yaml(file_path: str) -> Dict[str, Any]:
    """
    加载YAML配置文件

    Args:
        file_path: YAML文件路径

    Returns:
        配置字典
    """
    if not os.path.exists(file_path):
        print(f"警告：配置文件 {file_path} 不存在，使用空配置")
        return {}

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
            return config if config else {}
    except Exception as e:
        print(f"警告：加载配置文件失败 {file_path}: {e}")
        return {}


def _load_env() -> Dict[str, Any]:
    """
    从.env文件加载环境变量

    Returns:
        配置字典
    """
    project_root = _get_project_root()
    env_path = os.path.join(project_root, '.env')
    config = {}

    if not os.path.exists(env_path):
        return config

    try:
        with open(env_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    key = key.strip()
                    value = value.strip().strip('"').strip("'")

                    # LLM API配置
                    if key == "LLM_API_KEY":
                        config.setdefault('llm', {})['api_key'] = value if value else ""
                    elif key == "BASE_URL":
                        config.setdefault('llm', {})['base_url'] = value if value else config.get('llm', {}).get('base_url', '')
                    elif key == "MODEL_NAME":
                        config.setdefault('llm', {})['model_name'] = value if value else config.get('llm', {}).get('model_name', '')

    except Exception as e:
        print(f"警告：加载.env文件失败: {e}")

    return config


def merge_cli_args(config: Dict[str, Any], cli_args: Dict[str, Any]) -> Dict[str, Any]:
    """
    合并CLI参数到配置

    CLI参数优先级最高，会覆盖配置文件和环境变量。

    Args:
        config: 原始配置字典
        cli_args: CLI参数字典

    Returns:
        合并后的配置字典
    """
    # 支持的CLI参数映射
    cli_mapping = {
        # 超时配置
        'timeout': 'timeout',
        # 断点检测开关
        'no-timeout': ('detection', 'breakpoint_types', 'timeout'),
        'no-missing': ('detection', 'breakpoint_types', 'missing_state'),
        'no-reverse': ('detection', 'breakpoint_types', 'reverse_flow'),
        # 科室过滤
        'whitelist': ('department_filter', 'whitelist'),
        'blacklist': ('department_filter', 'blacklist'),
        # LLM配置
        'api-key': ('llm', 'api_key'),
        'base-url': ('llm', 'base_url'),
        'model': ('llm', 'model_name'),
        # 报表配置
        'output-dir': ('report', 'output_dir'),
        'no-llm': ('llm', 'mock_mode'),
        # 数据源配置
        'data-format': ('data', 'format'),
        'db-path': ('data', 'sqlite', 'db_path'),
        'json-path': ('data', 'json', 'data_path'),
    }

    merged = _deep_merge(config, {})

    for arg_key, arg_value in cli_args.items():
        if arg_value is None:
            continue

        # 处理布尔开关
        if arg_key.startswith('no-'):
            base_key = arg_key[3:]  # 去掉 'no-' 前缀
            if base_key in cli_mapping:
                path = cli_mapping[base_key]
                if isinstance(path, tuple):
                    _set_nested_value(merged, path, False)

        # 处理普通参数
        if arg_key in cli_mapping:
            path = cli_mapping[arg_key]
            if isinstance(path, tuple):
                _set_nested_value(merged, path, arg_value)
            else:
                merged[path] = arg_value

    return merged


def _set_nested_value(config: Dict[str, Any], path: tuple, value: Any) -> None:
    """
    设置嵌套字典的值

    Args:
        config: 字典
        path: 路径元组，如 ('llm', 'api_key')
        value: 要设置的值
    """
    current = config
    for key in path[:-1]:
        if key not in current:
            current[key] = {}
        current = current[key]
    current[path[-1]] = value


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """
    深度合并两个字典

    Args:
        base: 基础字典
        override: 覆盖字典

    Returns:
        合并后的字典
    """
    result = base.copy()

    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value

    return result


def get_timeout_config(config: Dict[str, Any], order_type: str) -> Dict[str, float]:
    """
    获取指定医嘱类型的超时配置

    Args:
        config: 完整配置字典
        order_type: 医嘱类型（medication/lab/imaging）

    Returns:
        超时阈值字典
    """
    timeout_config = config.get('timeout', {})

    if order_type == 'MEDICATION':
        return timeout_config.get('medication', {})
    elif order_type == 'LAB':
        return timeout_config.get('lab', {})
    elif order_type == 'IMAGING':
        return timeout_config.get('imaging', {})

    return {}


def get_detection_config(config: Dict[str, Any]) -> Dict[str, bool]:
    """
    获取断点检测开关配置

    Args:
        config: 完整配置字典

    Returns:
        断点类型开关字典
    """
    detection = config.get('detection', {})
    breakpoint_types = detection.get('breakpoint_types', {})

    return {
        'timeout': breakpoint_types.get('timeout', True),
        'missing_state': breakpoint_types.get('missing_state', True),
        'reverse_flow': breakpoint_types.get('reverse_flow', True),
    }


def get_llm_config(config: Dict[str, Any]) -> Dict[str, Any]:
    """
    获取LLM API配置

    Args:
        config: 完整配置字典

    Returns:
        LLM配置字典
    """
    llm_config = config.get('llm', {})

    # 判断是否应该启用mock模式
    api_key = llm_config.get('api_key', '')
    mock_mode = llm_config.get('mock_mode', True)

    if not api_key and mock_mode:
        return {
            'api_key': None,
            'base_url': llm_config.get('base_url', 'https://api.openai.com/v1'),
            'model_name': llm_config.get('model_name', 'gpt-4o-mini'),
            'temperature': llm_config.get('temperature', 0.3),
            'max_tokens': llm_config.get('max_tokens', 4000),
            'mock_mode': True,
        }

    return {
        'api_key': api_key if api_key else None,
        'base_url': llm_config.get('base_url', 'https://api.openai.com/v1'),
        'model_name': llm_config.get('model_name', 'gpt-4o-mini'),
        'temperature': llm_config.get('temperature', 0.3),
        'max_tokens': llm_config.get('max_tokens', 4000),
        'mock_mode': mock_mode and not api_key,
    }


def get_department_filter(config: Dict[str, Any]) -> Dict[str, Any]:
    """
    获取科室过滤配置

    Args:
        config: 完整配置字典

    Returns:
        科室过滤配置字典
    """
    dept_filter = config.get('department_filter', {})

    return {
        'whitelist': dept_filter.get('whitelist', []),
        'blacklist': dept_filter.get('blacklist', []),
        'ignore_case': dept_filter.get('ignore_case', True),
    }


def should_exclude_department(config: Dict[str, Any], department: str) -> bool:
    """
    判断科室是否应被排除

    Args:
        config: 完整配置字典
        department: 科室名称

    Returns:
        True=应被排除，False=应保留
    """
    dept_filter = get_department_filter(config)
    ignore_case = dept_filter.get('ignore_case', True)

    # 检查白名单（如果非空，则只在白名单中的科室被包含）
    whitelist = dept_filter.get('whitelist', [])
    if whitelist:
        departments_to_check = [d.lower() for d in whitelist] if ignore_case else whitelist
        dept_to_check = department.lower() if ignore_case else department
        if dept_to_check not in departments_to_check:
            return True

    # 检查黑名单
    blacklist = dept_filter.get('blacklist', [])
    if blacklist:
        departments_to_check = [d.lower() for d in blacklist] if ignore_case else blacklist
        dept_to_check = department.lower() if ignore_case else department
        if dept_to_check in departments_to_check:
            return True

    return False


# 模块导出
__all__ = [
    'load_config',
    'merge_cli_args',
    'get_timeout_config',
    'get_detection_config',
    'get_llm_config',
    'get_department_filter',
    'should_exclude_department',
]
