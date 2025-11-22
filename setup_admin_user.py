# =============================================================================
# FILE: setup_admin_user.py
# DESCRIPTION: A one-time script to create the first admin user.
# USAGE: Run 'python setup_admin_user.py' from your terminal.
# =============================================================================

import mysql.connector
from mysql.connector import Error
from werkzeug.security import generate_password_hash
import getpass

# --- IMPORTANT ---
# This config must match the one in your app.py
DB_CONFIG = {
    'host': 'localhost',
    'database': 'timetable_db',
    'user': 'root',
    'password': 'root'  
}

def create_admin():
    """Prompts for admin details and inserts them into the USER table."""
    try:
        # Get user input
        username = input("Enter admin username: ")
        password = getpass.getpass("Enter admin password: ")
        password_confirm = getpass.getpass("Confirm admin password: ")

        if not username or not password:
            print("Username and password cannot be empty.")
            return

        if password != password_confirm:
            print("Passwords do not match.")
            return

        # Hash the password
        password_hash = generate_password_hash(password)

        # Connect to the database
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()

        # Insert the new user
        query = "INSERT INTO USER (username, password_hash) VALUES (%s, %s)"
        cursor.execute(query, (username, password_hash))
        conn.commit()

        print(f"\nSuccessfully created admin user: '{username}'")

    except Error as e:
        if e.errno == 1062: # Duplicate entry
             print(f"\nError: A user with the username '{username}' already exists.")
        else:
            print(f"Database error: {e}")
    except Exception as e:
        print(f"An error occurred: {e}")
    finally:
        if 'conn' in locals() and conn.is_connected():
            cursor.close()
            conn.close()

if __name__ == "__main__":
    print("--- Create Admin User ---")
    create_admin()