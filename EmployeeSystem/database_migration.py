import sqlite3
import os
from datetime import datetime

def migrate_database():
    """ترقية قاعدة البيانات إلى الإصدار الجديد"""
    
    # الاتصال بقاعدة البيانات
    conn = sqlite3.connect('employees.db')
    cursor = conn.cursor()
    
    try:
        # التحقق من وجود الجداول الجديدة
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS backup_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename VARCHAR(255) NOT NULL,
                size INTEGER,
                status VARCHAR(20) DEFAULT 'success',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS notification (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title VARCHAR(200) NOT NULL,
                message TEXT NOT NULL,
                is_read BOOLEAN DEFAULT 0,
                type VARCHAR(50) DEFAULT 'info',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES user (id)
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                action VARCHAR(100) NOT NULL,
                table_name VARCHAR(50) NOT NULL,
                record_id INTEGER,
                old_values TEXT,
                new_values TEXT,
                ip_address VARCHAR(45),
                user_agent TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # === الجداول الجديدة لاستمارات الموظفين ===
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS form_setting (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                field_name VARCHAR(100) UNIQUE NOT NULL,
                field_label VARCHAR(200) NOT NULL,
                field_type VARCHAR(50) NOT NULL,
                field_options TEXT,
                is_required BOOLEAN DEFAULT 0,
                display_order INTEGER DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS employee_form (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                employee_id INTEGER NOT NULL,
                field_name VARCHAR(100) NOT NULL,
                field_value TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (employee_id) REFERENCES employee (id)
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS employee_photo (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                employee_id INTEGER NOT NULL,
                photo_filename VARCHAR(255) NOT NULL,
                uploaded_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (employee_id) REFERENCES employee (id)
            )
        """)
        
        # تحديث جدول المستخدمين بإضافة الحقول الجديدة
        try:
            cursor.execute("ALTER TABLE user ADD COLUMN role VARCHAR(20) DEFAULT 'user'")
            print(" Added role column to user table")
        except sqlite3.OperationalError:
            print("  Role column already exists")
        
        try:
            cursor.execute("ALTER TABLE user ADD COLUMN email VARCHAR(120)")
            print(" Added email column to user table")
        except sqlite3.OperationalError:
            print("  Email column already exists")
            
        try:
            cursor.execute("ALTER TABLE user ADD COLUMN phone VARCHAR(20)")
            print(" Added phone column to user table")
        except sqlite3.OperationalError:
            print("  Phone column already exists")
            
        try:
            cursor.execute("ALTER TABLE user ADD COLUMN last_login DATETIME")
            print(" Added last_login column to user table")
        except sqlite3.OperationalError:
            print("  Last_login column already exists")
        
        # تحديث المستخدمين الحاليين ليكونوا مدراء نظام
        cursor.execute("UPDATE user SET role = 'admin' WHERE username = 'admin'")
        
        # حفظ التغييرات
        conn.commit()
        print(" Database migration completed successfully!")
        print(" Added new tables: form_setting, employee_form, employee_photo")
        
    except Exception as e:
        print(f" Migration error: {e}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == "__main__":
    migrate_database()