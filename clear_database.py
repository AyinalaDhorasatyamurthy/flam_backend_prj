import os
import sqlite3
from pathlib import Path

def clear_database():
    """Clear the SQLite database."""
    import sys
    db_path = os.path.join(os.path.dirname(__file__), 'queuectl.db')
    
    if not os.path.exists(db_path):
        print("Database file does not exist.")
        return True
        
    try:
        # Connect to the SQLite database
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Disable foreign key constraints
        cursor.execute("PRAGMA foreign_keys = OFF;")
        
        # Get list of all tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [table[0] for table in cursor.fetchall()]
        
        # Delete all data from each table
        for table_name in tables:
            if table_name != 'sqlite_sequence':  # Skip SQLite system table
                try:
                    cursor.execute(f'DELETE FROM {table_name};')
                    print(f"Cleared data from table: {table_name}")
                except sqlite3.Error as e:
                    print(f"Warning: Could not clear table {table_name}: {e}")
        
        # Reset SQLite sequence if it exists
        if 'sqlite_sequence' in tables:
            try:
                cursor.execute("DELETE FROM sqlite_sequence;")
            except sqlite3.Error:
                pass  # Ignore errors
        
        # Re-enable foreign key constraints
        cursor.execute("PRAGMA foreign_keys = ON;")
        
        # Commit changes and close connection
        conn.commit()
        conn.close()
        
        print("Database cleared successfully!")
        return True
        
    except Exception as e:
        print(f"Error clearing database: {e}", file=sys.stderr)
        if 'conn' in locals():
            try:
                conn.rollback()
                conn.close()
            except:
                pass
        return False

if __name__ == "__main__":
    clear_database()
