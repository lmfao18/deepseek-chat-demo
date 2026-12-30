import os
import pymysql
from pymysql.cursors import DictCursor
from dotenv import load_dotenv

load_dotenv()


def get_connection():
    """
    每次调用都新建短连接。
    Flask 多线程下不要全局共享一个 conn。
    """
    return pymysql.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", "123456"),
        database=os.getenv("DB_NAME", "ai_chat_db"),
        charset="utf8mb4",
        cursorclass=DictCursor
    )


def insert_message(session_id, role, content):
    """
    插入一条聊天消息，成功返回新记录 id，失败返回 None。
    """
    conn = None
    cursor = None

    sql = """
        INSERT INTO chat_messages (session_id, role, content)
        VALUES (%s, %s, %s)
    """

    try:
        conn = get_connection()
        cursor = conn.cursor()

        # 参数化，元组顺序与 %s 一致
        cursor.execute(sql, (session_id, role, content))
        conn.commit()
        return cursor.lastrowid

    except Exception as e:
        if conn is not None:
            conn.rollback()
        print(f"[DB 错误] insert_message 失败：{e}")
        return None

    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


def get_recent_messages(limit=10):
    """
    查询最近 N 条消息，返回字典列表。
    """
    conn = None
    cursor = None

    sql = """
        SELECT id, session_id, role, content, created_at
        FROM chat_messages
        ORDER BY id DESC
        LIMIT %s
    """

    try:
        conn = get_connection()
        cursor = conn.cursor()

        # 单元素元组必须带逗号
        cursor.execute(sql, (int(limit),))
        return cursor.fetchall()

    except Exception as e:
        print(f"[DB 错误] get_recent_messages 失败：{e}")
        return []

    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


if __name__ == "__main__":
    # 测试插入 user 与 assistant 两条
    id1 = insert_message("default", "user", "这是一条数据库测试用户消息")
    id2 = insert_message("default", "assistant", "这是一条数据库测试助手回复")

    print("新插入 user id:", id1)
    print("新插入 assistant id:", id2)

    rows = get_recent_messages(5)
    print("最近消息：")
    for row in rows:
        print(row)