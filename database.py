import csv
import os
from getpass import getpass
from pathlib import Path


ROOT = Path(__file__).resolve().parent
STUDENT_QUERY = "SELECT student_id, full_name, program, expiry, barcode FROM students"


def demo_students():
    with (ROOT / "students.csv").open(encoding="utf-8", newline="") as file:
        return {row["barcode"]: row for row in csv.DictReader(file)}


def connect(use_database=True):
    import mysql.connector

    settings = {
        "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
        "port": int(os.getenv("MYSQL_PORT", "3306")),
        "user": os.getenv("MYSQL_USER", "root"),
        "password": os.environ["MYSQL_PASSWORD"],
        "connection_timeout": 5,
    }
    if use_database:
        settings["database"] = "cardlens_demo"
    return mysql.connector.connect(**settings)


def lookup(barcode):
    with connect() as connection, connection.cursor(dictionary=True) as cursor:
        cursor.execute(STUDENT_QUERY + " WHERE barcode = %s", (barcode,))
        return cursor.fetchone()


def create_registry():
    sql = (ROOT / "students.sql").read_text(encoding="utf-8")
    with connect(use_database=False) as connection, connection.cursor() as cursor:
        for statement in sql.split(";"):
            if statement.strip():
                cursor.execute(statement)
        connection.commit()


def start(setup=False):
    if "MYSQL_PASSWORD" not in os.environ:
        os.environ["MYSQL_PASSWORD"] = getpass("MySQL password: ")

    if setup:
        create_registry()

    with connect() as connection, connection.cursor(dictionary=True) as cursor:
        cursor.execute(STUDENT_QUERY)
        students = {row["barcode"]: row for row in cursor.fetchall()}

    if len(students) != 100 or students != demo_students():
        raise RuntimeError("The MySQL registry does not match the 100 demo students.")
    print("Verified all 100 student records in MySQL.")


if __name__ == "__main__":
    start(setup=True)
