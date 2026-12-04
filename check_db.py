import sqlite3
from pathlib import Path

files = [
    "storage/smartloan.db",
    "storage/smartloan_backup_before_recovery.db",
]

for file in files:
    if Path(file).exists():
        connection = sqlite3.connect(file)

        tables = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()

        print(f"\nDatabase: {file}")
        print("Tables:", [table[0] for table in tables])

        connection.close()
