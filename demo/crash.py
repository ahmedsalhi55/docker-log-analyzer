"""Pretends to be a web app that can't reach its database, then crashes."""
import os
import socket
import time

print("INFO Starting order-service v1.4.2")
print("INFO Loading config from environment")
db_host = os.getenv("DATABASE_HOST", "postgres")
print(f"INFO Connecting to database at {db_host}:5432")
for attempt in range(1, 4):
    try:
        socket.create_connection((db_host, 5432), timeout=2)
    except OSError as e:
        print(f"WARN Attempt {attempt}/3 failed: {e}")
        time.sleep(1)
print("ERROR Could not connect to database after 3 attempts")
config = {}
print("Port is", config["PORT"])  # KeyError -> Traceback
