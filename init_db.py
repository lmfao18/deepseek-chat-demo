import os
import pymysql
from dotenv import load_dotenv

load_dotenv()

def init_db_and_table():
    conn=None
    cursor=None

    host=os.getenv("DB_HOST")
    port=int(os.getenv("DB_PORT"))
    user=os.getenv("DB_USER")
    password=os.getenv("DB_PASSWORD")
    db_name=os.getenv("DB_NAME")

    try:
        conn=pymysql.connect(
            host=host,
            port=port,
            user=user,
            password=password
        )

        cursor=conn.cursor()

        cursor.execute(f"create database if not exists `{db_name}` default charset utf8mb4")
        print(f"数据库 {db_name} 创建成功")

        cursor.execute(f"USE `{db_name}`")
        print(f"已切换到数据库 '{db_name}'")

        create_table_sql = """
        CREATE TABLE IF NOT EXISTS chat_messages (
            id INT AUTO_INCREMENT PRIMARY KEY,
            session_id VARCHAR(64) NOT NULL DEFAULT 'default',
            role VARCHAR(20) NOT NULL,
            content TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        ) DEFAULT CHARSET utf8mb4
        """
        cursor.execute(create_table_sql)
        conn.commit()
        print("✅ 数据表 chat_messages 检查/创建成功")


    except Exception as e:
        if conn is not None:
            conn.rollback()
        print(f"数据库创建失败{e}")
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()

if __name__ == "__main__":
    print("--- 开始初始化数据库 ---")
    init_db_and_table()
    print("--- 初始化完成 ---")