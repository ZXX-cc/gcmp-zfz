#config/database.py
import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_CONFIG = {
    'host': os.getenv('DB_HOST', '192.168.88.193'),
    'port': int(os.getenv('DB_PORT', 5432)),
    'database': os.getenv('DB_NAME', 'drone_mission_db'),
    'user': os.getenv('DB_USER', 'drone_admin'),
    'password': os.getenv('DB_PASSWORD', '123456')
}

TIMESCALE_CONFIG = {
    'chunk_time_interval': '1 day',
    'compression_policy_interval': '7 days',
    'retention_policy_interval': '365 days'
}
