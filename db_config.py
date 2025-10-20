import cx_Oracle

def get_connection():
    conn = cx_Oracle.connect(
        user="expense",
        password="Ssr@8052",
        dsn="localhost:1521/xe"  # ← Looks like you're using Oracle 18c/19c with XEPDB1
    )
    return conn
