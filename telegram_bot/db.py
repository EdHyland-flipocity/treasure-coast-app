import os
import pymysql
from dotenv import load_dotenv

load_dotenv(override=True)

def get_connection():
    return pymysql.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME", "rt_realestate"),
        cursorclass=pymysql.cursors.DictCursor,
        charset="utf8mb4",
    )
