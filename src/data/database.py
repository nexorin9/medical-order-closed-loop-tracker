"""
SQLite数据库层 - 医嘱事件和断点事件持久化
"""
import sqlite3
import os
from datetime import datetime
from typing import List, Optional, Tuple
from pathlib import Path

# 数据库文件路径
DB_DIR = Path(__file__).parent.parent.parent / "data"
DB_PATH = DB_DIR / "medical_order_loop.db"


def get_connection() -> sqlite3.Connection:
    """获取数据库连接"""
    DB_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def create_tables() -> None:
    """
    创建数据库表：
    - orders: 医嘱事件表
    - breakpoints: 断点事件表
    - analysis_results: 分析结果表
    """
    conn = get_connection()
    cursor = conn.cursor()

    # 医嘱事件表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id TEXT NOT NULL,
            order_id TEXT NOT NULL,
            order_type TEXT NOT NULL,
            order_status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            department TEXT NOT NULL,
            executor TEXT,
            UNIQUE(order_id, order_status, updated_at)
        )
    """)

    # 断点事件表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS breakpoints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id TEXT NOT NULL,
            order_id TEXT NOT NULL,
            order_type TEXT NOT NULL,
            breakpoint_type TEXT NOT NULL,
            expected_next_state TEXT,
            last_state TEXT NOT NULL,
            last_state_at TEXT NOT NULL,
            hours_elapsed REAL,
            department TEXT NOT NULL,
            description TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # 分析结果表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS analysis_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            analysis_type TEXT NOT NULL,
            result_data TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()


def insert_order_events(events: List[dict]) -> int:
    """
    批量插入医嘱事件

    Args:
        events: 医嘱事件字典列表

    Returns:
        插入的事件数量
    """
    if not events:
        return 0

    conn = get_connection()
    cursor = conn.cursor()

    inserted = 0
    for event in events:
        try:
            cursor.execute("""
                INSERT OR IGNORE INTO orders
                (patient_id, order_id, order_type, order_status, created_at, updated_at, department, executor)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                event["patient_id"],
                event["order_id"],
                event["order_type"],
                event["order_status"],
                event["created_at"],
                event["updated_at"],
                event["department"],
                event.get("executor"),
            ))
            if cursor.rowcount > 0:
                inserted += 1
        except Exception as e:
            print(f"插入医嘱事件失败: {e}")

    conn.commit()
    conn.close()
    return inserted


def get_orders_by_type(order_type: str) -> List[dict]:
    """
    按类型查询医嘱

    Args:
        order_type: 医嘱类型（MEDICATION/LAB/IMAGING）

    Returns:
        医嘱事件列表
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT DISTINCT order_id, patient_id, order_type, department, created_at
        FROM orders
        WHERE order_type = ?
        ORDER BY created_at DESC
    """, (order_type,))

    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]


def get_orders_by_id(order_id: str) -> List[dict]:
    """
    按order_id查询医嘱的所有状态事件

    Args:
        order_id: 医嘱ID

    Returns:
        医嘱事件列表（按时间排序）
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM orders
        WHERE order_id = ?
        ORDER BY updated_at ASC
    """, (order_id,))

    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]


def get_all_orders() -> List[dict]:
    """
    查询所有医嘱（去重，按order_id分组取最新记录）

    Returns:
        所有医嘱列表
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT DISTINCT order_id, patient_id, order_type, department, created_at,
               MAX(updated_at) as last_updated
        FROM orders
        GROUP BY order_id
        ORDER BY last_updated DESC
    """)

    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]


def insert_breakpoint(breakpoint: dict) -> int:
    """
    插入断点事件

    Args:
        breakpoint: 断点事件字典

    Returns:
        插入的断点ID
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO breakpoints
        (patient_id, order_id, order_type, breakpoint_type, expected_next_state,
         last_state, last_state_at, hours_elapsed, department, description)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        breakpoint["patient_id"],
        breakpoint["order_id"],
        breakpoint["order_type"],
        breakpoint["breakpoint_type"],
        breakpoint.get("expected_next_state"),
        breakpoint["last_state"],
        breakpoint["last_state_at"],
        breakpoint.get("hours_elapsed"),
        breakpoint["department"],
        breakpoint.get("description"),
    ))

    breakpoint_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return breakpoint_id


def insert_breakpoints(breakpoints: List[dict]) -> int:
    """
    批量插入断点事件

    Args:
        breakpoints: 断点事件字典列表

    Returns:
        插入的断点数量
    """
    if not breakpoints:
        return 0

    conn = get_connection()
    cursor = conn.cursor()

    inserted = 0
    for bp in breakpoints:
        try:
            cursor.execute("""
                INSERT INTO breakpoints
                (patient_id, order_id, order_type, breakpoint_type, expected_next_state,
                 last_state, last_state_at, hours_elapsed, department, description)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                bp["patient_id"],
                bp["order_id"],
                bp["order_type"],
                bp["breakpoint_type"],
                bp.get("expected_next_state"),
                bp["last_state"],
                bp["last_state_at"],
                bp.get("hours_elapsed"),
                bp["department"],
                bp.get("description"),
            ))
            inserted += 1
        except Exception as e:
            print(f"插入断点事件失败: {e}")

    conn.commit()
    conn.close()
    return inserted


def get_all_breakpoints() -> List[dict]:
    """
    查询所有断点

    Returns:
        断点事件列表
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM breakpoints
        ORDER BY last_state_at DESC
    """)

    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]


def get_breakpoints_by_type(breakpoint_type: str) -> List[dict]:
    """
    按类型查询断点

    Args:
        breakpoint_type: 断点类型（TIMEOUT/MISSING_STATE/REVERSE_FLOW）

    Returns:
        断点事件列表
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM breakpoints
        WHERE breakpoint_type = ?
        ORDER BY last_state_at DESC
    """, (breakpoint_type,))

    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]


def get_breakpoints_by_department(department: str) -> List[dict]:
    """
    按科室查询断点

    Args:
        department: 科室名称

    Returns:
        断点事件列表
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM breakpoints
        WHERE department = ?
        ORDER BY last_state_at DESC
    """, (department,))

    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]


def save_analysis_result(analysis_type: str, result_data: dict) -> int:
    """
    保存分析结果

    Args:
        analysis_type: 分析类型
        result_data: 分析结果数据

    Returns:
        分析结果ID
    """
    import json

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO analysis_results (analysis_type, result_data)
        VALUES (?, ?)
    """, (analysis_type, json.dumps(result_data, ensure_ascii=False)))

    result_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return result_id


def get_latest_analysis_result(analysis_type: str) -> Optional[dict]:
    """
    获取最新的分析结果

    Args:
        analysis_type: 分析类型

    Returns:
        分析结果字典
    """
    import json

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM analysis_results
        WHERE analysis_type = ?
        ORDER BY created_at DESC
        LIMIT 1
    """, (analysis_type,))

    row = cursor.fetchone()
    conn.close()

    if row:
        result = dict(row)
        result["result_data"] = json.loads(result["result_data"])
        return result
    return None


def reset_database() -> None:
    """重置数据库（删除所有数据，用于测试）"""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM orders")
    cursor.execute("DELETE FROM breakpoints")
    cursor.execute("DELETE FROM analysis_results")

    conn.commit()
    conn.close()


def get_database_stats() -> dict:
    """
    获取数据库统计信息

    Returns:
        包含表记录数的统计字典
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) as count FROM orders")
    orders_count = cursor.fetchone()["count"]

    cursor.execute("SELECT COUNT(*) as count FROM breakpoints")
    breakpoints_count = cursor.fetchone()["count"]

    cursor.execute("SELECT COUNT(*) as count FROM analysis_results")
    analysis_count = cursor.fetchone()["count"]

    conn.close()

    return {
        "orders_count": orders_count,
        "breakpoints_count": breakpoints_count,
        "analysis_results_count": analysis_count,
    }


# 初始化数据库
create_tables()