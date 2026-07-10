import mysql.connector
import time
import hashlib
import os

db_config = {
    #"host": os.getenv("DB_HOST", "ecmo-db"),
    "host": os.getenv("DB_HOST", "localhost"),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", "admin"),
    "database": os.getenv("DB_NAME", "ecmo_users")
}

class Authentication:

    def __get_db_connection(self):

        for _ in range(10):
            try:
                return mysql.connector.connect(**db_config)
            except mysql.connector.Error:
                time.sleep(2)
        raise Exception("Database not available")

    def authenticate(self, username: str, password: str):
        conn = self.__get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            f"SELECT id, username, password_hash, role_id FROM users WHERE username = '{username}'")
        user = cursor.fetchone()

        cursor.close()
        conn.close()

        if user:
            encoded_pwd = hashlib.md5(password.encode()).hexdigest()
            if username == user['username'] and encoded_pwd == user['password_hash']:
                return user
            else:
                return None