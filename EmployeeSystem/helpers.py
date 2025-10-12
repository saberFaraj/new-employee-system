import os
import json
import csv
from flask import send_file, session
from io import StringIO, BytesIO
import pandas as pd
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
import sqlite3
from datetime import datetime
from models import AuditLog, BackupLog, Notification, db

def export_to_excel(data, filename):
    """تصدير البيانات إلى ملف Excel"""
    df = pd.DataFrame(data)
    output = BytesIO()
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        df.to_excel(writer, sheet_name='Data', index=False)
    output.seek(0)
    return send_file(output, download_name=filename, as_attachment=True)

def export_to_pdf(data, filename, title):
    """تصدير البيانات إلى PDF"""
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    elements = []
    
    # العنوان
    title_para = Paragraph(title, styles['Title'])
    elements.append(title_para)
    
    # الجدول
    if data:
        table_data = [list(data[0].keys())]  # الرأس
        for row in data:
            table_data.append([str(x) for x in row.values()])
        
        table = Table(table_data)
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        elements.append(table)
    
    doc.build(elements)
    buffer.seek(0)
    return send_file(buffer, download_name=filename, as_attachment=True)

def create_backup():
    """إنشاء نسخة احتياطية من قاعدة البيانات"""
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_filename = f"backup_{timestamp}.db"
        backup_path = os.path.join('backups', backup_filename)
        
        # نسخ قاعدة البيانات
        with sqlite3.connect('employees.db') as source:
            with sqlite3.connect(backup_path) as target:
                source.backup(target)
        
        # تسجيل عملية النسخ الاحتياطي
        backup_log = BackupLog(
            filename=backup_filename,
            size=os.path.getsize(backup_path)
        )
        db.session.add(backup_log)
        db.session.commit()
        
        return True, backup_filename
    except Exception as e:
        return False, str(e)

def log_audit(action, table_name, record_id=None, old_values=None, new_values=None, request=None):
    """تسجيل أحداث النظام"""
    audit_log = AuditLog(
        user_id=session.get('user_id'),
        action=action,
        table_name=table_name,
        record_id=record_id,
        old_values=old_values,
        new_values=new_values,
        ip_address=request.remote_addr if request else None,
        user_agent=request.headers.get('User-Agent') if request else None
    )
    db.session.add(audit_log)
    db.session.commit()

def send_notification(user_id, title, message, type='info'):
    """إرسال إشعار للمستخدم"""
    notification = Notification(
        user_id=user_id,
        title=title,
        message=message,
        type=type
    )
    db.session.add(notification)
    db.session.commit()