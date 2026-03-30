#!/usr/bin/env python3
"""
医嘱闭环断点地图 - 便捷分析入口脚本

提供快速运行分析的便捷方式。
"""
import os
import sys
import subprocess

# 获取项目根目录和src目录
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
SRC_DIR = os.path.join(PROJECT_ROOT, 'src')


def main():
    """运行主分析脚本"""
    # 将输出目录设置为项目根目录下的 outputs
    output_dir = os.path.join(PROJECT_ROOT, 'outputs')

    # 运行 main.py，传入绝对路径的输出目录
    result = subprocess.run(
        [sys.executable, os.path.join(SRC_DIR, 'main.py'),
         '-o', output_dir] + sys.argv[1:],
        cwd=PROJECT_ROOT
    )
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())