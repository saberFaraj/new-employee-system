import os
import sys
from flask import Flask, Response, render_template, request, redirect, url_for, flash, send_file, session
from werkzeug.utils import secure_filename
from datetime import datetime
from models import AttendanceRecord, AttendanceSettings, ComplaintFile, EmployeeForm, EmployeePhoto, FormSetting, db, Employee, EmployeeFile, ArchiveFile, HumanRightsComplaint, User, AuditLog, Notification, BackupLog
from database import init_db
from functools import wraps
import sqlite3
from io import BytesIO
import csv
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from io import BytesIO
import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.units import cm
from database_migration import migrate_database


# تحديد المسار الأساسي للمشروع
BASE_DIR = os.path.abspath(os.path.dirname(__file__))


app = Flask(__name__, 
            template_folder=os.path.join(BASE_DIR, 'templates'),
            static_folder=os.path.join(BASE_DIR, 'static'))
app.config['SECRET_KEY'] = 'your-secret-key-here-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///employees.db'
app.config['UPLOAD_FOLDER'] = os.path.join(BASE_DIR, 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# إنشاء مجلدات الرفع
for folder in ['employees', 'archive', 'human_rights', 'backups', 'employee_photos']:
    os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], folder), exist_ok=True)

# تهيئة قاعدة البيانات
db.init_app(app)

def create_tables():
    """إنشاء الجداول"""
    with app.app_context():
        try:
            db.create_all()
            return True
        except Exception as e:
            return False

def create_default_user():
    """إنشاء المستخدم الافتراضي"""
    with app.app_context():
        try:
            if not User.query.filter_by(username='admin').first():
                default_user = User(username='admin', role='admin')
                default_user.set_password('123')
                db.session.add(default_user)
                db.session.commit()
        except Exception as e:
            return False

def create_default_attendance_settings():
    """إنشاء إعدادات الحضور الافتراضية"""
    with app.app_context():
        try:
            if not AttendanceSettings.query.first():
                settings = AttendanceSettings()
                db.session.add(settings)
                db.session.commit()
                
        except Exception as e:
            return False

# السماح بامتدادات الملفات
ALLOWED_EXTENSIONS = {
    'word': ['doc', 'docx'],
    'excel': ['xls', 'xlsx'],
    'pdf': ['pdf'],
    'image': ['png', 'jpg', 'jpeg', 'gif']
}

# خيارات الأقسام المحددة مسبقاً
DEPARTMENT_OPTIONS = ['الشئون المالية', 'الشئون الأدارية', 'مكتب الأتصال' , 'العهدة' , 'الحملة' , 'المشروعات والأشغالات' , 'المطبخ' , 'حقوق الإنسان' , 'الرياضة' , 'العلاقات' , 'حاسب ألي']

sys.path.insert(0, 'libraries')

# ========== الدوال المساعدة الجديدة (بدون pandas/reportlab) ==========

def export_to_csv(data, filename):
    """تصدير البيانات إلى ملف CSV"""
    if not data:
        return None
        
    output = BytesIO()
    output.write('\ufeff'.encode('utf-8'))  # BOM for UTF-8
    
    if data:
        writer = csv.writer(output)
        writer.writerow(data[0].keys())  # header
        for row in data:
            writer.writerow([str(x) for x in row.values()])
    
    output.seek(0)
    return send_file(output, download_name=filename, as_attachment=True, mimetype='text/csv')

def export_to_html_table(data, filename, title):
    """تصدير البيانات إلى HTML table"""
    if not data:
        return None
        
    html_content = f"""
    <!DOCTYPE html>
    <html dir="rtl" lang="ar">
    <head>
        <meta charset="UTF-8">
        <title>{title}</title>
        <style>
            body {{ font-family: Arial, sans-serif; margin: 20px; direction: rtl; }}
            table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
            th, td {{ border: 1px solid #ddd; padding: 12px; text-align: center; }}
            th {{ background-color: #f2f2f2; font-weight: bold; }}
            tr:nth-child(even) {{ background-color: #f9f9f9; }}
            .header {{ text-align: center; margin-bottom: 30px; }}
        </style>
    </head>
    <body>
        <div class="header">
            <h1>{title}</h1>
            <p>تاريخ التصدير: {datetime.now().strftime('%Y-%m-%d %H:%M')}</p>
        </div>
        <table>
            <thead>
                <tr>
    """
    
    if data:
        for key in data[0].keys():
            html_content += f"<th>{key}</th>"
        html_content += "</tr></thead><tbody>"
        
        for row in data:
            html_content += "<tr>"
            for value in row.values():
                html_content += f"<td>{value}</td>"
            html_content += "</tr>"
    
    html_content += """
            </tbody>
        </table>
    </body>
    </html>
    """
    
    output = BytesIO()
    output.write(html_content.encode('utf-8'))
    output.seek(0)
    return send_file(output, download_name=filename, as_attachment=True, mimetype='text/html')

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
    try:
        audit_log = AuditLog(
            user_id=session.get('user_id'),
            action=action,
            table_name=table_name,
            record_id=record_id,
            old_values=str(old_values) if old_values else None,
            new_values=str(new_values) if new_values else None,
            ip_address=request.remote_addr if request else None,
            user_agent=request.headers.get('User-Agent') if request else None
        )
        db.session.add(audit_log)
        db.session.commit()
    except Exception as e:
        print(f"Audit log error: {e}")

def send_notification(user_id, title, message, type='info'):
    """إرسال إشعار للمستخدم"""
    try:
        notification = Notification(
            user_id=user_id,
            title=title,
            message=message,
            type=type,
            is_read=False  # تأكد أن هذا موجود
        )
        db.session.add(notification)
        db.session.commit()
    except Exception as e:
        print(f"خطأ في إرسال الإشعار: {e}")

# ========== نظام الصلاحيات ==========

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('يجب تسجيل الدخول أولاً', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def permission_required(permission):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                flash('يجب تسجيل الدخول أولاً', 'error')
                return redirect(url_for('login'))
            
            user = User.query.get(session['user_id'])
            if not user or not user.has_permission(permission):
                flash('ليس لديك صلاحية للوصول إلى هذه الصفحة', 'error')
                return redirect(url_for('dashboard'))
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# ========== الدوال الأساسية ==========

def safe_arabic_filename(filename):
    """إنشاء اسم ملف آمن مع الحفاظ على الأحرف العربية"""
    if '.' in filename:
        name, ext = filename.rsplit('.', 1)
        name = name.replace(' ', '_').replace('/', '_').replace('\\', '_')
        name = ''.join(c if c.isalpha() or c.isdigit() or c in ['_', '-', ' ', 'ء', 'آ', 'أ', 'ؤ', 'إ', 'ئ', 'ا', 'ب', 'ت', 'ث', 'ج', 'ح', 'خ', 'د', 'ذ', 'ر', 'ز', 'س', 'ش', 'ص', 'ض', 'ط', 'ظ', 'ع', 'غ', 'ف', 'ق', 'ك', 'ل', 'م', 'ن', 'ه', 'و', 'ى', 'ي', 'ة', 'ـ'] else '_' for c in name)
        return f"{name}.{ext}"
    else:
        return filename.replace(' ', '_').replace('/', '_').replace('\\', '_')

def allowed_file(filetype, filename):
    if filetype not in ALLOWED_EXTENSIONS:
        return False
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS[filetype]

def create_default_user():
    """إنشاء المستخدم الافتراضي"""
    with app.app_context():
        try:
            if not User.query.filter_by(username='admin').first():
                default_user = User(username='admin', role='admin')
                default_user.set_password('123')
                db.session.add(default_user)
                db.session.commit()
                print(" Default user created successfully")
        except Exception as e:
            print(f" Warning: Could not create default user: {e}")

def run_database_migration():
    """ترقية قاعدة البيانات"""
    try:
        with app.app_context():
            # إنشاء جميع الجداول
            db.create_all()
            
            # تحديث المستخدم الافتراضي
            admin_user = User.query.filter_by(username='admin').first()
            if admin_user and not admin_user.role:
                admin_user.role = 'admin'
                db.session.commit()
                
        return True
    except Exception as e:
        print(f" Migration failed: {e}")
        return False

# ========== المسارات الأساسية ==========

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password) and user.is_active:
            session['user_id'] = user.id
            session['username'] = user.username
            
            # تحديث وقت آخر دخول
            user.last_login = datetime.utcnow()
            db.session.commit()
            
            log_audit('login', 'user', user.id, None, None, request)
            send_notification(user.id, 'تسجيل دخول ناجح', 'تم تسجيل دخولك إلى النظام بنجاح', 'success')
            
            flash('تم تسجيل الدخول بنجاح', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('اسم المستخدم أو كلمة المرور غير صحيحة', 'error')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    user_id = session.get('user_id')
    log_audit('logout', 'user', user_id, None, None, request)
    session.clear()
    flash('تم تسجيل الخروج بنجاح', 'success')
    return redirect(url_for('login'))

@app.route('/')
def root():
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    employees_count = Employee.query.count()
    files_count = EmployeeFile.query.count()
    archive_count = ArchiveFile.query.count()
    complaints_count = HumanRightsComplaint.query.count()
    
    # إشعارات المستخدم
    user_notifications = Notification.query.filter_by(user_id=session['user_id'], is_read=False).count()
    
    return render_template('dashboard.html',
                         employees_count=employees_count,
                         files_count=files_count,
                         archive_count=archive_count,
                         complaints_count=complaints_count,
                         notifications_count=user_notifications)

# ========== مسارات الموظفين ==========

@app.route('/home')
@login_required
def index():
    employees = Employee.query.all()
    return render_template('index.html', employees=employees)

@app.route('/search_employees')
def search_employees():
    query = request.args.get('q', '')
    if query:
        employees = Employee.query.filter(Employee.name.contains(query)).all()
    else:
        employees = Employee.query.all()
    
    return render_template('index.html', employees=employees, search_query=query, department_options=DEPARTMENT_OPTIONS)

@app.route('/add_employee', methods=['POST'])
@login_required
def add_employee():
    name = request.form.get('name')
    department = request.form.get('department')
    
    if name and department:
        if department not in DEPARTMENT_OPTIONS:
            flash('القسم المحدد غير صحيح', 'error')
            return redirect(url_for('index'))
            
        employee = Employee(name=name, department=department)
        db.session.add(employee)
        db.session.commit()
        
        log_audit('add_employee', 'employee', employee.id, None, f'name: {name}, department: {department}', request)
        send_notification(session['user_id'], 'موظف جديد', f'تم إضافة الموظف {name}', 'info')
        
        flash('تم إضافة الموظف بنجاح', 'success')
    else:
        flash('يرجى ملء جميع الحقول', 'error')
    
    return redirect(url_for('index'))

@app.route('/delete_employee/<int:employee_id>')
@login_required
def delete_employee(employee_id):
    employee = Employee.query.get_or_404(employee_id)
    
    try:
        # حذف جميع ملفات الموظف أولاً
        files = EmployeeFile.query.filter_by(employee_id=employee_id).all()
        for file in files:
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], 'employees', file.filename)
            if os.path.exists(file_path):
                os.remove(file_path)
            db.session.delete(file)
        
        # حذف بيانات الاستمارة
        EmployeeForm.query.filter_by(employee_id=employee_id).delete()
        
        # حذف الصور
        photos = EmployeePhoto.query.filter_by(employee_id=employee_id).all()
        for photo in photos:
            photo_path = os.path.join(app.config['UPLOAD_FOLDER'], 'employee_photos', photo.photo_filename)
            if os.path.exists(photo_path):
                os.remove(photo_path)
            db.session.delete(photo)
        
        log_audit('delete_employee', 'employee', employee.id, 
                 f'name: {employee.name}, department: {employee.department}', None, request)
        
        # حذف الموظف
        db.session.delete(employee)
        db.session.commit()
        
        flash('تم حذف الموظف وملفاته بنجاح', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'حدث خطأ أثناء حذف الموظف: {str(e)}', 'error')
        print(f"Error deleting employee: {e}")
    
    return redirect(url_for('index'))

@app.route('/delete_all_employees')
@login_required
@permission_required('delete')
def delete_all_employees():
    try:
        # أولاً: عمل rollback لأي transaction فاشلة
        db.session.rollback()
        
        # ثانياً: حذف جميع بيانات الاستمارات أولاً
        employee_forms = EmployeeForm.query.all()
        for form_data in employee_forms:
            db.session.delete(form_data)
        
        # ثالثاً: حذف جميع الصور
        employee_photos = EmployeePhoto.query.all()
        for photo in employee_photos:
            photo_path = os.path.join(app.config['UPLOAD_FOLDER'], 'employee_photos', photo.photo_filename)
            if os.path.exists(photo_path):
                os.remove(photo_path)
            db.session.delete(photo)
        
        # رابعاً: حذف جميع ملفات الموظفين
        files = EmployeeFile.query.all()
        for file in files:
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], 'employees', file.filename)
            if os.path.exists(file_path):
                os.remove(file_path)
            db.session.delete(file)
        
        # خامساً: حذف جميع الموظفين
        employees = Employee.query.all()
        for employee in employees:
            db.session.delete(employee)
        
        # سادساً: حفظ كل التغييرات معاً
        db.session.commit()
        
        log_audit('delete_all_employees', 'employee', None, None, None, request)
        flash('تم حذف جميع الموظفين وملفاتهم بنجاح', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'حدث خطأ أثناء حذف الموظفين: {str(e)}', 'error')
        print(f"Error deleting all employees: {e}")
    
    return redirect(url_for('index'))

@app.route('/employee/<int:employee_id>')
@login_required
def employee_detail(employee_id):
    employee = Employee.query.get_or_404(employee_id)
    
    file_type_filter = request.args.get('type', 'all')
    search_query = request.args.get('q', '')
    
    files = EmployeeFile.query.filter_by(employee_id=employee_id).all()
    
    if file_type_filter != 'all':
        files = [f for f in files if f.file_type == file_type_filter]
    
    if search_query:
        files = [f for f in files if search_query.lower() in f.filename.lower()]
    
    file_categories = {
        'word': [f for f in files if f.file_type == 'word'],
        'excel': [f for f in files if f.file_type == 'excel'],
        'pdf': [f for f in files if f.file_type == 'pdf'],
        'image': [f for f in files if f.file_type == 'image']
    }
    
    return render_template('employee.html', employee=employee, file_categories=file_categories, file_type=file_type_filter, search_query=search_query)

@app.route('/upload_any_files/<int:employee_id>', methods=['POST'])
@login_required
def upload_any_files(employee_id):
    employee = Employee.query.get_or_404(employee_id)
    files = request.files.getlist('files')
    
    if not files or all(file.filename == '' for file in files):
        flash('لم يتم اختيار أي ملف', 'error')
        return redirect(url_for('employee_detail', employee_id=employee_id))
    
    uploaded_count = 0
    for file in files:
        if file and file.filename != '':
            filename = safe_arabic_filename(file.filename)
            file_type = 'other'
            
            if '.' in filename:
                ext = filename.rsplit('.', 1)[1].lower()
                if ext in ['doc', 'docx']:
                    file_type = 'word'
                elif ext in ['xls', 'xlsx']:
                    file_type = 'excel'
                elif ext == 'pdf':
                    file_type = 'pdf'
                elif ext in ['png', 'jpg', 'jpeg', 'gif', 'bmp', 'svg']:
                    file_type = 'image'
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            unique_filename = f"{timestamp}_{filename}"
            
            save_path = os.path.join(app.config['UPLOAD_FOLDER'], 'employees', unique_filename)
            file.save(save_path)
            
            employee_file = EmployeeFile(
                employee_id=employee_id,
                filename=unique_filename,
                file_type=file_type
            )
            db.session.add(employee_file)
            uploaded_count += 1
    
    if uploaded_count > 0:
        db.session.commit()
        log_audit('upload_files', 'employee_file', employee_id, None, f'count: {uploaded_count}', request)
        flash(f'تم رفع {uploaded_count} ملف بنجاح', 'success')
    else:
        flash('لم يتم رفع أي ملف', 'error')
    
    return redirect(url_for('employee_detail', employee_id=employee_id))

@app.route('/delete_file/<int:file_id>')
@login_required
def delete_file(file_id):
    file = EmployeeFile.query.get_or_404(file_id)
    employee_id = file.employee_id
    
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], 'employees', file.filename)
    if os.path.exists(file_path):
        os.remove(file_path)
    
    log_audit('delete_file', 'employee_file', file.id, f'filename: {file.filename}', None, request)
    
    db.session.delete(file)
    db.session.commit()
    
    flash('تم حذف الملف بنجاح', 'success')
    return redirect(url_for('employee_detail', employee_id=employee_id))

@app.route('/delete_all_files/<int:employee_id>')
@login_required
def delete_all_files(employee_id):
    file_type = request.args.get('file_type', None)
    
    if file_type:
        files = EmployeeFile.query.filter_by(employee_id=employee_id, file_type=file_type).all()
        message = f'تم حذف جميع ملفات {file_type} للموظف بنجاح'
    else:
        files = EmployeeFile.query.filter_by(employee_id=employee_id).all()
        message = 'تم حذف جميع ملفات الموظف بنجاح'
    
    for file in files:
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], 'employees', file.filename)
        if os.path.exists(file_path):
            os.remove(file_path)
        db.session.delete(file)
    
    log_audit('delete_all_files', 'employee_file', employee_id, None, f'file_type: {file_type}', request)
    db.session.commit()
    
    flash(message, 'success')
    return redirect(url_for('employee_detail', employee_id=employee_id))

# ========== مسارات الأرشيف ==========

@app.route('/archive')
@login_required
def archive():
    archive_files = ArchiveFile.query.all()
    return render_template('archive.html', archive_files=archive_files)

@app.route('/upload_multiple_archive', methods=['POST'])
@login_required
def upload_multiple_archive():
    title = request.form.get('title')
    description = request.form.get('description')
    files = request.files.getlist('files')
    
    if not files or all(file.filename == '' for file in files):
        flash('لم يتم اختيار أي ملف', 'error')
        return redirect(url_for('archive'))
    
    uploaded_count = 0
    for file in files:
        if file and file.filename != '':
            filename = safe_arabic_filename(file.filename)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            unique_filename = f"{timestamp}_{filename}"
            
            save_path = os.path.join(app.config['UPLOAD_FOLDER'], 'archive', unique_filename)
            file.save(save_path)
            
            archive_file = ArchiveFile(
                title=title,
                description=description,
                filename=unique_filename
            )
            db.session.add(archive_file)
            uploaded_count += 1
    
    if uploaded_count > 0:
        db.session.commit()
        log_audit('upload_archive', 'archive_file', None, None, f'count: {uploaded_count}, title: {title}', request)
        flash(f'تم رفع {uploaded_count} ملف بنجاح', 'success')
    else:
        flash('لم يتم رفع أي ملف', 'error')
    
    return redirect(url_for('archive'))

@app.route('/search_archive')
@login_required
def search_archive():
    query = request.args.get('q', '')
    file_type = request.args.get('type', 'all')
    
    if query:
        archive_files = ArchiveFile.query.filter(ArchiveFile.title.contains(query) | 
                                               ArchiveFile.description.contains(query))
    else:
        archive_files = ArchiveFile.query
    
    if file_type != 'all':
        if file_type == 'word':
            archive_files = archive_files.filter(ArchiveFile.filename.ilike('%.doc') | 
                                               ArchiveFile.filename.ilike('%.docx'))
        elif file_type == 'excel':
            archive_files = archive_files.filter(ArchiveFile.filename.ilike('%.xls') | 
                                               ArchiveFile.filename.ilike('%.xlsx'))
        elif file_type == 'pdf':
            archive_files = archive_files.filter(ArchiveFile.filename.ilike('%.pdf'))
        elif file_type == 'image':
            archive_files = archive_files.filter(ArchiveFile.filename.ilike('%.png') | 
                                               ArchiveFile.filename.ilike('%.jpg') | 
                                               ArchiveFile.filename.ilike('%.jpeg') | 
                                               ArchiveFile.filename.ilike('%.gif'))
    
    archive_files = archive_files.all()
    
    return render_template('archive.html', archive_files=archive_files, search_query=query, file_type=file_type)

@app.route('/delete_archive_file/<int:file_id>')
@login_required
def delete_archive_file(file_id):
    file = ArchiveFile.query.get_or_404(file_id)
    
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], 'archive', file.filename)
    if os.path.exists(file_path):
        os.remove(file_path)
    
    log_audit('delete_archive_file', 'archive_file', file.id, f'title: {file.title}', None, request)
    
    db.session.delete(file)
    db.session.commit()
    
    flash('تم حذف الملف الأرشيفي بنجاح', 'success')
    return redirect(url_for('archive'))

@app.route('/delete_all_archive_files')
@login_required
@permission_required('delete')
def delete_all_archive_files():
    files = ArchiveFile.query.all()
    for file in files:
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], 'archive', file.filename)
        if os.path.exists(file_path):
            os.remove(file_path)
        db.session.delete(file)
    
    log_audit('delete_all_archive_files', 'archive_file', None, None, None, request)
    db.session.commit()
    
    flash('تم حذف جميع الملفات الأرشيفية بنجاح', 'success')
    return redirect(url_for('archive'))

@app.route('/edit_archive_file/<int:file_id>', methods=['GET', 'POST'])
@login_required
def edit_archive_file(file_id):
    file = ArchiveFile.query.get_or_404(file_id)
    
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        new_file = request.files.get('new_file')
        
        if title:
            old_data = f'title: {file.title}, description: {file.description}'
            file.title = title
            file.description = description
            
            if new_file and new_file.filename != '':
                old_file_path = os.path.join(app.config['UPLOAD_FOLDER'], 'archive', file.filename)
                if os.path.exists(old_file_path):
                    os.remove(old_file_path)
                
                filename = safe_arabic_filename(new_file.filename)
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                unique_filename = f"{timestamp}_{filename}"
                
                save_path = os.path.join(app.config['UPLOAD_FOLDER'], 'archive', unique_filename)
                new_file.save(save_path)
                
                file.filename = unique_filename
            
            db.session.commit()
            log_audit('edit_archive_file', 'archive_file', file.id, old_data, f'title: {title}, description: {description}', request)
            flash('تم تعديل الملف الأرشيفي بنجاح', 'success')
            return redirect(url_for('archive'))
        else:
            flash('يرجى إدخال عنوان للملف', 'error')
    
    return render_template('edit_archive.html', file=file)

# ========== مسارات حقوق الإنسان ==========

@app.route('/human_rights')
@login_required
def human_rights():
    search_query = request.args.get('q', '')
    status_filter = request.args.get('status', 'all')
    
    if search_query:
        complaints = HumanRightsComplaint.query.filter(
            (HumanRightsComplaint.employee_name.contains(search_query)) |
            (HumanRightsComplaint.department.contains(search_query)) |
            (HumanRightsComplaint.complaint.contains(search_query))
        )
    else:
        complaints = HumanRightsComplaint.query
    
    if status_filter != 'all':
        complaints = complaints.filter_by(status=status_filter)
    
    complaints = complaints.order_by(HumanRightsComplaint.created_at.desc()).all()
    
    return render_template('human_rights.html', complaints=complaints, 
                         search_query=search_query, status_filter=status_filter,
                         department_options=DEPARTMENT_OPTIONS)

@app.route('/submit_complaint', methods=['POST'])
@login_required
def submit_complaint():
    employee_name = request.form.get('employee_name')
    department = request.form.get('department')
    complaint_text = request.form.get('complaint')
    
    if employee_name and department and complaint_text:
        complaint = HumanRightsComplaint(
            employee_name=employee_name,
            department=department,
            complaint=complaint_text
        )
        db.session.add(complaint)
        db.session.commit()
        
        log_audit('submit_complaint', 'human_rights_complaint', complaint.id, None, f'employee: {employee_name}', request)
        send_notification(session['user_id'], 'شكوى جديدة', f'تم تقديم شكوى من {employee_name}', 'info')
        
        flash('تم تقديم الشكوى بنجاح', 'success')
    else:
        flash('يرجى ملء جميع الحقول', 'error')
    
    return redirect(url_for('human_rights'))

@app.route('/delete_complaint/<int:complaint_id>')
@login_required
def delete_complaint(complaint_id):
    complaint = HumanRightsComplaint.query.get_or_404(complaint_id)
    
    for file in complaint.files:
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], 'human_rights', file.filename)
        if os.path.exists(file_path):
            os.remove(file_path)
    
    log_audit('delete_complaint', 'human_rights_complaint', complaint.id, f'employee: {complaint.employee_name}', None, request)
    
    db.session.delete(complaint)
    db.session.commit()
    
    flash('تم حذف الشكوى وملفاتها بنجاح', 'success')
    return redirect(url_for('human_rights'))

@app.route('/delete_all_complaints')
@login_required
@permission_required('delete')
def delete_all_complaints():
    complaints = HumanRightsComplaint.query.all()
    
    for complaint in complaints:
        for file in complaint.files:
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], 'human_rights', file.filename)
            if os.path.exists(file_path):
                os.remove(file_path)
    
    for complaint in complaints:
        db.session.delete(complaint)
    
    log_audit('delete_all_complaints', 'human_rights_complaint', None, None, None, request)
    db.session.commit()
    
    flash('تم حذف جميع الشكاوى وملفاتها بنجاح', 'success')
    return redirect(url_for('human_rights'))

@app.route('/edit_complaint/<int:complaint_id>', methods=['GET', 'POST'])
@login_required
def edit_complaint(complaint_id):
    complaint = HumanRightsComplaint.query.get_or_404(complaint_id)
    
    if request.method == 'POST':
        employee_name = request.form.get('employee_name')
        department = request.form.get('department')
        complaint_text = request.form.get('complaint')
        response = request.form.get('response')
        status = request.form.get('status')
        
        if employee_name and department and complaint_text:
            old_data = f'employee: {complaint.employee_name}, department: {complaint.department}, status: {complaint.status}'
            
            complaint.employee_name = employee_name
            complaint.department = department
            complaint.complaint = complaint_text
            complaint.response = response
            complaint.status = status
            
            if response and not complaint.responded_at:
                complaint.responded_at = datetime.utcnow()
            
            db.session.commit()
            
            log_audit('edit_complaint', 'human_rights_complaint', complaint.id, old_data, 
                     f'employee: {employee_name}, department: {department}, status: {status}', request)
                     
            flash('تم تعديل الشكوى بنجاح', 'success')
            return redirect(url_for('human_rights'))
        else:
            flash('يرجى ملء جميع الحقول المطلوبة', 'error')
    
    return render_template('edit_complaint.html', complaint=complaint)

@app.route('/respond_complaint/<int:complaint_id>', methods=['POST'])
@login_required
def respond_complaint(complaint_id):
    complaint = HumanRightsComplaint.query.get_or_404(complaint_id)
    response = request.form.get('response')
    
    if response:
        complaint.response = response
        complaint.status = 'تم الرد'
        complaint.responded_at = datetime.utcnow()
        db.session.commit()
        
        log_audit('respond_complaint', 'human_rights_complaint', complaint.id, 
                 f'status: {complaint.status}', f'status: تم الرد', request)
                 
        flash('تم إرسال الرد بنجاح', 'success')
    else:
        flash('يرجى كتابة رد', 'error')
    
    return redirect(url_for('human_rights'))

@app.route('/view_response/<int:complaint_id>')
@login_required
def view_response(complaint_id):
    complaint = HumanRightsComplaint.query.get_or_404(complaint_id)
    search_query = request.args.get('q', '')
    
    files = ComplaintFile.query.filter_by(complaint_id=complaint_id)
    
    if search_query:
        files = files.filter(ComplaintFile.filename.contains(search_query))
    
    files = files.all()
    
    return render_template('complaint_response.html', complaint=complaint, files=files, search_query=search_query)

@app.route('/upload_complaint_files/<int:complaint_id>', methods=['POST'])
@login_required
def upload_complaint_files(complaint_id):
    complaint = HumanRightsComplaint.query.get_or_404(complaint_id)
    files = request.files.getlist('files')
    
    if not files or all(file.filename == '' for file in files):
        flash('لم يتم اختيار أي ملف', 'error')
        return redirect(url_for('view_response', complaint_id=complaint_id))
    
    uploaded_count = 0
    for file in files:
        if file and file.filename != '':
            filename = safe_arabic_filename(file.filename)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            unique_filename = f"{timestamp}_{filename}"
            
            save_path = os.path.join(app.config['UPLOAD_FOLDER'], 'human_rights', unique_filename)
            file.save(save_path)
            
            complaint_file = ComplaintFile(
                complaint_id=complaint_id,
                filename=unique_filename
            )
            db.session.add(complaint_file)
            uploaded_count += 1
    
    if uploaded_count > 0:
        db.session.commit()
        log_audit('upload_complaint_files', 'complaint_file', complaint_id, None, f'count: {uploaded_count}', request)
        flash(f'تم رفع {uploaded_count} ملف بنجاح', 'success')
    else:
        flash('لم يتم رفع أي ملف', 'error')
    
    return redirect(url_for('view_response', complaint_id=complaint_id))

@app.route('/delete_complaint_file/<int:file_id>')
@login_required
def delete_complaint_file(file_id):
    file = ComplaintFile.query.get_or_404(file_id)
    complaint_id = file.complaint_id
    
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], 'human_rights', file.filename)
    if os.path.exists(file_path):
        os.remove(file_path)
    
    log_audit('delete_complaint_file', 'complaint_file', file.id, f'filename: {file.filename}', None, request)
    
    db.session.delete(file)
    db.session.commit()
    
    flash('تم حذف الملف بنجاح', 'success')
    return redirect(url_for('view_response', complaint_id=complaint_id))

@app.route('/delete_all_complaint_files/<int:complaint_id>')
@login_required
def delete_all_complaint_files(complaint_id):
    files = ComplaintFile.query.filter_by(complaint_id=complaint_id).all()
    
    for file in files:
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], 'human_rights', file.filename)
        if os.path.exists(file_path):
            os.remove(file_path)
        
        db.session.delete(file)
    
    log_audit('delete_all_complaint_files', 'complaint_file', complaint_id, None, None, request)
    db.session.commit()
    
    flash('تم حذف جميع ملفات الشكوى بنجاح', 'success')
    return redirect(url_for('view_response', complaint_id=complaint_id))

# ========== المسارات الجديدة ==========

@app.route('/reports/employees')
@login_required
def employee_reports():
    report_type = request.args.get('type', 'all')
    format = request.args.get('format', 'html')
    
    if report_type == 'department':
        data = db.session.query(Employee.department, db.func.count(Employee.id))\
               .group_by(Employee.department).all()
        data = [{'القسم': dept, 'العدد': count} for dept, count in data]
    elif report_type == 'files':
        data = db.session.query(EmployeeFile.file_type, db.func.count(EmployeeFile.id))\
               .group_by(EmployeeFile.file_type).all()
        data = [{'نوع الملف': file_type, 'العدد': count} for file_type, count in data]
    else:
        employees = Employee.query.all()
        data = [{
            'الاسم': emp.name,
            'القسم': emp.department,
            'عدد الملفات': len(emp.files),
            'تاريخ الإضافة': emp.created_at.strftime('%Y-%m-%d')
        } for emp in employees]
    
    if format == 'csv':
        return export_to_csv(data, f'employees_report_{datetime.now().strftime("%Y%m%d")}.csv')
    elif format == 'html':
        return export_to_html_table(data, f'employees_report_{datetime.now().strftime("%Y%m%d")}.html', 'تقرير الموظفين')
    
    return render_template('employee_reports.html', data=data, report_type=report_type)

@app.route('/admin/users')
@login_required
@permission_required('manage_users')
def admin_users():
    users = User.query.all()
    return render_template('admin_users.html', users=users)

@app.route('/admin/users/add', methods=['POST'])
@login_required
@permission_required('manage_users')
def add_user():
    username = request.form.get('username')
    password = request.form.get('password')
    role = request.form.get('role')
    email = request.form.get('email')
    
    if User.query.filter_by(username=username).first():
        flash('اسم المستخدم موجود مسبقاً', 'error')
        return redirect(url_for('admin_users'))
    
    user = User(username=username, role=role, email=email)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    
    log_audit('create_user', 'user', user.id, None, f'username: {username}, role: {role}', request)
    flash('تم إضافة المستخدم بنجاح', 'success')
    return redirect(url_for('admin_users'))

@app.route('/admin/backup')
@login_required
@permission_required('manage_users')
def admin_backup():
    success, result = create_backup()
    if success:
        flash(f'تم إنشاء نسخة احتياطية: {result}', 'success')
    else:
        flash(f'فشل في إنشاء النسخة الاحتياطية: {result}', 'error')
    return redirect(url_for('admin_settings'))

@app.route('/notifications')
@login_required
def notifications():
    user_notifications = Notification.query.filter_by(user_id=session['user_id'])\
                         .order_by(Notification.created_at.desc()).all()
    return render_template('notifications.html', notifications=user_notifications)

@app.route('/notifications/mark_read/<int:notification_id>')
@login_required
def mark_notification_read(notification_id):
    """تحديد إشعار كمقروء"""
    notification = Notification.query.get_or_404(notification_id)
    if notification.user_id == session['user_id']:
        notification.is_read = True
        db.session.commit()
        flash('تم تحديد الإشعار كمقروء', 'success')
    return redirect(url_for('notifications'))

@app.route('/admin/settings')
@login_required
@permission_required('manage_users')
def admin_settings():
    backup_logs = BackupLog.query.order_by(BackupLog.created_at.desc()).limit(10).all()
    return render_template('admin_settings.html', backup_logs=backup_logs)

@app.route('/admin/audit_log')
@login_required
@permission_required('manage_users')
def audit_log():
    page = request.args.get('page', 1, type=int)
    logs = AuditLog.query.order_by(AuditLog.created_at.desc())\
            .paginate(page=page, per_page=50, error_out=False)
    return render_template('audit_log.html', logs=logs)

@app.route('/edit_employee/<int:employee_id>', methods=['GET', 'POST'])
@login_required
def edit_employee(employee_id):
    employee = Employee.query.get_or_404(employee_id)
    
    if request.method == 'POST':
        name = request.form.get('name')
        department = request.form.get('department')
        
        if name and department:
            if department not in DEPARTMENT_OPTIONS:
                flash('القسم المحدد غير صحيح', 'error')
                return redirect(url_for('edit_employee', employee_id=employee_id))
            
            old_data = f'name: {employee.name}, department: {employee.department}'
            employee.name = name
            employee.department = department
            db.session.commit()
            
            log_audit('edit_employee', 'employee', employee.id, old_data, f'name: {name}, department: {department}', request)
            flash('تم تعديل بيانات الموظف بنجاح', 'success')
            return redirect(url_for('index'))
        else:
            flash('يرجى ملء جميع الحقول', 'error')
    
    return render_template('edit_employee.html', employee=employee, department_options=DEPARTMENT_OPTIONS)

# ========== المسارات الجديدة للإدارة ==========

@app.route('/edit_user/<int:user_id>', methods=['POST'])
@login_required
@permission_required('manage_users')
def edit_user(user_id):
    """تعديل بيانات المستخدم"""
    user = User.query.get_or_404(user_id)
    
    username = request.form.get('username')
    email = request.form.get('email')
    role = request.form.get('role')
    new_password = request.form.get('new_password')
    is_active = request.form.get('is_active') == 'true'
    
    if username:
        # التحقق من عدم تكرار اسم المستخدم
        existing_user = User.query.filter(User.username == username, User.id != user_id).first()
        if existing_user:
            flash('اسم المستخدم موجود مسبقاً', 'error')
            return redirect(url_for('admin_users'))
        
        user.username = username
        user.email = email
        user.role = role
        user.is_active = is_active
        
        if new_password:
            user.set_password(new_password)
        
        db.session.commit()
        
        log_audit('edit_user', 'user', user.id, None, f'username: {username}, role: {role}', request)
        flash('تم تعديل بيانات المستخدم بنجاح', 'success')
    else:
        flash('يرجى إدخال اسم المستخدم', 'error')
    
    return redirect(url_for('admin_users'))

@app.route('/delete_user/<int:user_id>')
@login_required
@permission_required('manage_users')
def delete_user(user_id):
    """حذف مستخدم"""
    user = User.query.get_or_404(user_id)
    
    # منع حذف المستخدم admin
    if user.username == 'admin':
        flash('لا يمكن حذف المستخدم الرئيسي', 'error')
        return redirect(url_for('admin_users'))
    
    # منع حذف المستخدم الحالي
    if user.id == session['user_id']:
        flash('لا يمكن حذف حسابك الشخصي', 'error')
        return redirect(url_for('admin_users'))
    
    # حفظ اسم المستخدم قبل الحذف للتسجيل
    username = user.username
    
    try:
        # 1. أولاً: تحديث سجلات الأحداث المرتبطة بهذا المستخدم
        audit_logs = AuditLog.query.filter_by(user_id=user_id).all()
        for log in audit_logs:
            log.user_id = None  # تعيين إلى NULL بدلاً من الحذف
        
        # 2. ثانياً: حذف إشعارات المستخدم
        notifications = Notification.query.filter_by(user_id=user_id).all()
        for notification in notifications:
            db.session.delete(notification)
        
        # 3. ثالثاً: حذف المستخدم نفسه
        db.session.delete(user)
        
        # 4. حفظ كل التغييرات
        db.session.commit()
        
        log_audit('delete_user', 'user', user_id, f'username: {username}', None, request)
        flash('تم حذف المستخدم بنجاح', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'حدث خطأ أثناء حذف المستخدم: {str(e)}', 'error')
        print(f"Error deleting user: {e}")
    
    return redirect(url_for('admin_users'))

@app.route('/delete_notification/<int:notification_id>')
@login_required
def delete_notification(notification_id):
    """حذف إشعار"""
    notification = Notification.query.get_or_404(notification_id)
    
    # التحقق من أن الإشعار يخص المستخدم الحالي
    if notification.user_id != session['user_id']:
        flash('ليس لديك صلاحية لحذف هذا الإشعار', 'error')
        return redirect(url_for('notifications'))
    
    db.session.delete(notification)
    db.session.commit()
    
    flash('تم حذف الإشعار بنجاح', 'success')
    return redirect(url_for('notifications'))

@app.route('/delete_all_notifications')
@login_required
def delete_all_notifications():
    """حذف جميع إشعارات المستخدم"""
    notifications = Notification.query.filter_by(user_id=session['user_id']).all()
    
    for notification in notifications:
        db.session.delete(notification)
    
    db.session.commit()
    
    flash('تم حذف جميع الإشعارات بنجاح', 'success')
    return redirect(url_for('notifications'))

@app.route('/delete_audit_log/<int:log_id>')
@login_required
@permission_required('manage_users')
def delete_audit_log(log_id):
    """حذف سجل أحداث"""
    audit_log = AuditLog.query.get_or_404(log_id)
    
    db.session.delete(audit_log)
    db.session.commit()
    
    flash('تم حذف سجل الأحداث بنجاح', 'success')
    return redirect(url_for('audit_log'))

@app.route('/delete_all_audit_logs')
@login_required
@permission_required('manage_users')
def delete_all_audit_logs():
    """حذف جميع سجلات الأحداث"""
    audit_logs = AuditLog.query.all()
    
    for log in audit_logs:
        db.session.delete(log)
    
    db.session.commit()
    
    flash('تم حذف جميع سجلات الأحداث بنجاح', 'success')
    return redirect(url_for('audit_log'))

@app.route('/statistics')
@login_required
def statistics():
    total_employees = Employee.query.count()
    departments = db.session.query(Employee.department, db.func.count(Employee.id)).group_by(Employee.department).all()
    
    total_files = EmployeeFile.query.count()
    files_by_type = db.session.query(EmployeeFile.file_type, db.func.count(EmployeeFile.id)).group_by(EmployeeFile.file_type).all()
    
    total_archive_files = ArchiveFile.query.count()
    
    total_complaints = HumanRightsComplaint.query.count()
    complaints_by_status = db.session.query(HumanRightsComplaint.status, db.func.count(HumanRightsComplaint.id)).group_by(HumanRightsComplaint.status).all()
    
    return render_template('statistics.html', 
                         total_employees=total_employees,
                         departments=departments,
                         total_files=total_files,
                         files_by_type=files_by_type,
                         total_archive_files=total_archive_files,
                         total_complaints=total_complaints,
                         complaints_by_status=complaints_by_status)

@app.route('/download/<file_type>/<filename>')
@login_required
def download_file(file_type, filename):
    if file_type == 'employee':
        directory = 'employees'
    elif file_type == 'archive':
        directory = 'archive'
    elif file_type == 'human_rights':
        directory = 'human_rights'
    else:
        flash('نوع الملف غير صحيح', 'error')
        return redirect(url_for('index'))
    
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], directory, filename)
    
    if not os.path.exists(file_path):
        flash('الملف غير موجود', 'error')
        return redirect(url_for('index'))
    
    log_audit('download_file', file_type, None, None, f'filename: {filename}', request)
    return send_file(file_path, as_attachment=True)


# ========== إضافة المتغيرات للقوالب ==========

@app.context_processor
def inject_user():
    """إضافة المتغيرات للقوالب تلقائياً"""
    def get_current_user():
        if 'user_id' in session:
            return User.query.get(session['user_id'])
        return None
    
    def get_notifications_count():
        if 'user_id' in session:
            return Notification.query.filter_by(user_id=session['user_id'], is_read=False).count()
        return 0
    
    return dict(
        current_user=get_current_user(),
        notifications_count=get_notifications_count()
    )

# ========== إضافة المتغيرات للقوالب تلقائياً ==========

@app.context_processor
def inject_notifications_count():
    """إضافة عدد الإشعارات غير المقروءة للقوالب"""
    if 'user_id' in session:
        notifications_count = Notification.query.filter_by(
            user_id=session['user_id'], 
            is_read=False
        ).count()
        return {'notifications_count': notifications_count}
    return {'notifications_count': 0}

@app.route('/notifications/mark_all_read')
@login_required
def mark_all_notifications_read():
    """تحديد جميع الإشعارات كمقروءة"""
    notifications = Notification.query.filter_by(
        user_id=session['user_id'], 
        is_read=False
    ).all()
    
    for notification in notifications:
        notification.is_read = True
    
    db.session.commit()
    flash('تم تحديد جميع الإشعارات كمقروءة', 'success')
    return redirect(url_for('notifications'))

# ========== مسارات استمارات الموظفين ==========


@app.route('/employee_forms')
@login_required
def employee_forms():
    employees = Employee.query.all()
    return render_template('employee_forms.html', employees=employees)

@app.route('/employee_form/<int:employee_id>')
@login_required
def employee_form(employee_id):
    employee = Employee.query.get_or_404(employee_id)
    form_settings = FormSetting.query.order_by(FormSetting.display_order).all()
    form_data = {data.field_name: data.field_value for data in employee.form_data}
    photos = employee.photos
    return render_template('employee_form.html', 
                         employee=employee, 
                         form_settings=form_settings,
                         form_data=form_data,
                         photos=photos)

@app.route('/print_employee_form/<int:employee_id>')
@login_required
def print_employee_form(employee_id):
    employee = Employee.query.get_or_404(employee_id)
    form_settings = FormSetting.query.order_by(FormSetting.display_order).all()
    form_data = {data.field_name: data.field_value for data in employee.form_data}
    photos = employee.photos
    return render_template('print_employee_form.html', 
                         employee=employee, 
                         form_settings=form_settings,
                         form_data=form_data,
                         photos=photos)

@app.route('/save_employee_form/<int:employee_id>', methods=['POST'])
@login_required
def save_employee_form(employee_id):
    employee = Employee.query.get_or_404(employee_id)
    
    try:
        # 1. حفظ بيانات النموذج
        for field_name, field_value in request.form.items():
            if field_name not in ['csrf_token', 'photo']:
                existing_data = EmployeeForm.query.filter_by(
                    employee_id=employee_id, 
                    field_name=field_name
                ).first()
                
                if existing_data:
                    existing_data.field_value = field_value
                    existing_data.updated_at = datetime.utcnow()
                else:
                    new_data = EmployeeForm(
                        employee_id=employee_id,
                        field_name=field_name,
                        field_value=field_value
                    )
                    db.session.add(new_data)
        
        # 2. معالجة رفع الصورة إذا كانت موجودة
        file = request.files.get('photo')
        if file and file.filename:
            print(f" جاري رفع صورة: {file.filename}")
            
            # التحقق من نوع الملف
            allowed_extensions = {'png', 'jpg', 'jpeg', 'gif'}
            file_ext = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else ''
            
            if file_ext not in allowed_extensions:
                flash('نوع الملف غير مسموح. المسموح: PNG, JPG, JPEG, GIF', 'error')
                return redirect(url_for('employee_form', employee_id=employee_id))
            
            # إنشاء اسم فريد للملف
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
            filename = secure_filename(file.filename)
            unique_filename = f"{timestamp}_{filename}"
            
            # التأكد من وجود مجلد الصور
            photos_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'employee_photos')
            os.makedirs(photos_dir, exist_ok=True)
            
            # حفظ الملف
            file_path = os.path.join(photos_dir, unique_filename)
            file.save(file_path)
            
            # حذف الصور القديمة
            old_photos = EmployeePhoto.query.filter_by(employee_id=employee_id).all()
            for old_photo in old_photos:
                old_path = os.path.join(photos_dir, old_photo.photo_filename)
                if os.path.exists(old_path):
                    os.remove(old_path)
                db.session.delete(old_photo)
            
            # حفظ الصورة الجديدة
            new_photo = EmployeePhoto(
                employee_id=employee_id,
                photo_filename=unique_filename
            )
            db.session.add(new_photo)
            
            print(f" تم رفع وحفظ الصورة: {unique_filename}")
        
        # 3. حفظ كل التغييرات
        db.session.commit()
        
        flash('تم حفظ البيانات والصورة بنجاح', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'حدث خطأ أثناء حفظ البيانات: {str(e)}', 'error')
        print(f"Error saving form: {e}")
    
    return redirect(url_for('employee_form', employee_id=employee_id))

@app.route('/upload_employee_photo/<int:employee_id>', methods=['POST'])
@login_required
def upload_employee_photo(employee_id):
    employee = Employee.query.get_or_404(employee_id)
    file = request.files.get('photo')
    
    if file and file.filename:
        print(f" جاري رفع ملف: {file.filename}")  # ديبقنج
        
        # التحقق من نوع الملف
        allowed_extensions = {'png', 'jpg', 'jpeg', 'gif'}
        file_ext = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else ''
        
        if file_ext not in allowed_extensions:
            return {'success': False, 'message': 'نوع الملف غير مسموح. المسموح: PNG, JPG, JPEG, GIF'}
        
        # التحقق من حجم الملف (5MB كحد أقصى)
        file.seek(0, 2)  # الانتقال لنهاية الملف
        file_size = file.tell()
        file.seek(0)  # العودة لبداية الملف
        
        if file_size > 5 * 1024 * 1024:
            return {'success': False, 'message': 'حجم الملف كبير جداً. الحد الأقصى 5MB'}
        
        # إنشاء اسم فريد للملف
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        filename = secure_filename(file.filename)
        unique_filename = f"{timestamp}_{filename}"
        
        # التأكد من وجود مجلد الصور
        photos_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'employee_photos')
        os.makedirs(photos_dir, exist_ok=True)
        
        print(f" سيتم الحفظ في: {photos_dir}")  # ديبقنج
        
        # حفظ الملف
        file_path = os.path.join(photos_dir, unique_filename)
        file.save(file_path)
        
        # التحقق من أن الملف تم حفظه
        if os.path.exists(file_path):
            print(f" تم حفظ الملف بنجاح: {file_path}")  # ديبقنج
        else:
            print(f" فشل في حفظ الملف: {file_path}")  # ديبقنج
            return {'success': False, 'message': 'فشل في حفظ الملف'}
        
        # حذف الصور القديمة
        old_photos = EmployeePhoto.query.filter_by(employee_id=employee_id).all()
        for old_photo in old_photos:
            old_path = os.path.join(photos_dir, old_photo.photo_filename)
            if os.path.exists(old_path):
                os.remove(old_path)
            db.session.delete(old_photo)
        
        # حفظ الصورة الجديدة في قاعدة البيانات
        new_photo = EmployeePhoto(
            employee_id=employee_id,
            photo_filename=unique_filename
        )
        db.session.add(new_photo)
        db.session.commit()
        
        print(f" تم حفظ الصورة في قاعدة البيانات للموظف: {employee_id}")  # ديبقنج
        
        log_audit('upload_employee_photo', 'employee_photo', employee_id, None, f'filename: {filename}', request)
        return {'success': True, 'message': 'تم رفع الصورة بنجاح'}
    
    return {'success': False, 'message': 'لم يتم اختيار ملف'}

@app.route('/download_employee_photo/<filename>')
@login_required
def download_employee_photo(filename):
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], 'employee_photos', filename)
    if os.path.exists(file_path):
        return send_file(file_path)
    return "الصورة غير موجودة", 404


@app.route('/form_settings')
@login_required
@permission_required('manage_users')
def form_settings():
    """إعدادات حقول الاستمارة"""
    form_settings = FormSetting.query.order_by(FormSetting.display_order).all()
    return render_template('form_settings.html', form_settings=form_settings)

@app.route('/add_form_field', methods=['POST'])
@login_required
@permission_required('manage_users')
def add_form_field():
    """إضافة حقل جديد للاستمارة"""
    field_name = request.form.get('field_name')
    field_label = request.form.get('field_label')
    field_type = request.form.get('field_type')
    field_options = request.form.get('field_options', '')
    is_required = request.form.get('is_required') == 'on'
    
    if field_name and field_label and field_type:
        # التحقق من عدم تكرار اسم الحقل
        existing_field = FormSetting.query.filter_by(field_name=field_name).first()
        if existing_field:
            flash('اسم الحقل موجود مسبقاً', 'error')
            return redirect(url_for('form_settings'))
        
        # تحديد ترتيب العرض
        max_order = db.session.query(db.func.max(FormSetting.display_order)).scalar() or 0
        
        form_field = FormSetting(
            field_name=field_name,
            field_label=field_label,
            field_type=field_type,
            field_options=field_options,
            is_required=is_required,
            display_order=max_order + 1
        )
        
        db.session.add(form_field)
        db.session.commit()
        
        log_audit('add_form_field', 'form_setting', form_field.id, None, 
                 f'field: {field_name}, type: {field_type}', request)
        flash('تم إضافة الحقل بنجاح', 'success')
    else:
        flash('يرجى ملء جميع الحقول المطلوبة', 'error')
    
    return redirect(url_for('form_settings'))

@app.route('/delete_form_field/<int:field_id>')
@login_required
@permission_required('manage_users')
def delete_form_field(field_id):
    """حذف حقل من الاستمارة"""
    field = FormSetting.query.get_or_404(field_id)
    
    # حذف البيانات المرتبطة بهذا الحقل
    EmployeeForm.query.filter_by(field_name=field.field_name).delete()
    
    db.session.delete(field)
    db.session.commit()
    
    log_audit('delete_form_field', 'form_setting', field_id, 
             f'field: {field.field_name}', None, request)
    flash('تم حذف الحقل بنجاح', 'success')
    return redirect(url_for('form_settings'))


@app.route('/debug_photos')
@login_required
def debug_photos():
    """صفحة تصحيح لأجل الاختبار"""
    photos_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'employee_photos')
    files = os.listdir(photos_dir) if os.path.exists(photos_dir) else []
    
    return f"""
    <h1>تصحيح الصور</h1>
    <p>المسار: {photos_dir}</p>
    <p>الملفات: {files}</p>
    <p>المجلد موجود: {os.path.exists(photos_dir)}</p>
    """

# ========== مسارات طباعة وتصدير شكاوى حقوق الإنسان ==========

@app.route('/print_complaint/<int:complaint_id>')
@login_required
def print_complaint(complaint_id):
    """طباعة شكوى حقوق الإنسان"""
    complaint = HumanRightsComplaint.query.get_or_404(complaint_id)
    return render_template('print_complaint.html', complaint=complaint)

@app.route('/export_complaint_word/<int:complaint_id>')
@login_required
def export_complaint_word(complaint_id):
    """تصدير شكوى إلى ملف Word"""
    try:
        from docx import Document
        from docx.shared import Inches
        from io import BytesIO
        import arabic_reshaper
        from bidi.algorithm import get_display
        
        complaint = HumanRightsComplaint.query.get_or_404(complaint_id)
        
        # إنشاء مستند Word جديد
        doc = Document()
        
        # إضافة عنوان المستند
        title = doc.add_heading('شكوى حقوق الإنسان', level=1)
        title.alignment = 2  # محاذاة لليمين
        
        # إضافة معلومات الشكوى
        doc.add_heading('معلومات الشكوى', level=2).alignment = 2
        
        # إنشاء جدول للمعلومات
        table = doc.add_table(rows=0, cols=2)
        table.style = 'Light Grid Accent 1'
        
        # إضافة البيانات للجدول
        def add_table_row(table, label, value):
            row_cells = table.add_row().cells
            # الخلية الأولى (التسمية)
            reshaped_text = arabic_reshaper.reshape(label)
            bidi_text = get_display(reshaped_text)
            row_cells[0].text = bidi_text
            row_cells[0].paragraphs[0].alignment = 2
            
            # الخلية الثانية (القيمة)
            reshaped_value = arabic_reshaper.reshape(str(value))
            bidi_value = get_display(reshaped_value)
            row_cells[1].text = bidi_value
            row_cells[1].paragraphs[0].alignment = 2
        
        add_table_row(table, 'رقم الشكوى:', complaint.id)
        add_table_row(table, 'اسم مقدم الشكوى:', complaint.employee_name)
        add_table_row(table, 'القسم / التفاصيل:', complaint.department)
        add_table_row(table, 'تاريخ تقديم الشكوى:', complaint.created_at.strftime('%Y-%m-%d %H:%M'))
        add_table_row(table, 'حالة الشكوى:', complaint.status)
        
        if complaint.responded_at:
            add_table_row(table, 'تاريخ الرد:', complaint.responded_at.strftime('%Y-%m-%d %H:%M'))
        
        # إضافة تفاصيل الشكوى
        doc.add_heading('تفاصيل الشكوى', level=2).alignment = 2
        complaint_para = doc.add_paragraph()
        reshaped_complaint = arabic_reshaper.reshape(complaint.complaint)
        bidi_complaint = get_display(reshaped_complaint)
        complaint_para.add_run(bidi_complaint)
        complaint_para.alignment = 2
        
        # إضافة الرد إذا موجود
        if complaint.response:
            doc.add_heading('الرد على الشكوى', level=2).alignment = 2
            response_para = doc.add_paragraph()
            reshaped_response = arabic_reshaper.reshape(complaint.response)
            bidi_response = get_display(reshaped_response)
            response_para.add_run(bidi_response)
            response_para.alignment = 2
        
        # إضافة تذييل
        doc.add_paragraph()
        footer = doc.add_paragraph('تم الإنشاء تلقائياً من نظام إدارة الموظفين - الإدارة العامة لتدريب قوات الأمن')
        footer.alignment = 2
        
        # حفظ المستند في memory
        output = BytesIO()
        doc.save(output)
        output.seek(0)
        
        # إرسال الملف للمستخدم
        filename = f"شكوى_حقوق_إنسان_{complaint.id}_{complaint.employee_name}.docx"
        return send_file(output, download_name=filename, as_attachment=True, 
                        mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document')
        
    except ImportError:
        flash('لم يتم تثبيت مكتبة python-docx. قم بتثبيتها باستخدام: pip install python-docx', 'error')
        return redirect(url_for('view_response', complaint_id=complaint_id))
    except Exception as e:
        flash(f'حدث خطأ أثناء تصدير الملف: {str(e)}', 'error')
        return redirect(url_for('view_response', complaint_id=complaint_id))

@app.route('/export_complaint_pdf/<int:complaint_id>')
@login_required
def export_complaint_pdf(complaint_id):
    """تصدير شكوى إلى ملف PDF مع دعم العربية"""
    try:
        
        complaint = HumanRightsComplaint.query.get_or_404(complaint_id)
        
        # تسجيل خط عربي (استخدم خط افتراضي أو رفع خط عربي)
        try:
            # جرب استخدام خط Arial الذي يدعم العربية في معظم الأنظمة
            pdfmetrics.registerFont(TTFont('Arial', 'arial.ttf'))
            font_name = 'Arial'
        except:
            try:
                # إذا لم يعمل، جرب خط DejaVu الذي يدعم العربية
                pdfmetrics.registerFont(TTFont('DejaVuSans', 'DejaVuSans.ttf'))
                font_name = 'DejaVuSans'
            except:
                # استخدام الخط الافتراضي
                font_name = 'Helvetica'
        
        # إنشاء مستند PDF
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, 
                              rightMargin=2*cm, leftMargin=2*cm, 
                              topMargin=2*cm, bottomMargin=2*cm)
        
        styles = getSampleStyleSheet()
        
        # إنشاء أنماط نصية للعربية
        arabic_style_normal = ParagraphStyle(
            'ArabicNormal',
            parent=styles['Normal'],
            fontName=font_name,
            fontSize=12,
            leading=14,
            alignment=2,  # محاذاة لليمين
            rightIndent=0,
            wordWrap='CJK'
        )
        
        arabic_style_heading = ParagraphStyle(
            'ArabicHeading',
            parent=styles['Heading1'],
            fontName=font_name,
            fontSize=16,
            leading=18,
            alignment=2,
            spaceAfter=12,
            textColor=colors.HexColor('#2c3e50')
        )
        
        arabic_style_subheading = ParagraphStyle(
            'ArabicSubheading',
            parent=styles['Heading2'],
            fontName=font_name,
            fontSize=14,
            leading=16,
            alignment=2,
            spaceAfter=8,
            textColor=colors.HexColor('#34495e')
        )
        
        story = []
        
        # عنوان المستند
        title_text = arabic_reshaper.reshape('شكوى حقوق الإنسان')
        title = Paragraph(get_display(title_text), arabic_style_heading)
        story.append(title)
        story.append(Spacer(1, 0.5*cm))
        
        # معلومات الشكوى
        info_title = Paragraph(get_display(arabic_reshaper.reshape('معلومات الشكوى')), arabic_style_subheading)
        story.append(info_title)
        story.append(Spacer(1, 0.3*cm))
        
        # بيانات الشكوى كنص عادي بدلاً من جدول (أكثر موثوقية مع العربية)
        complaint_data = [
            f"<b>رقم الشكوى:</b> {complaint.id}",
            f"<b>اسم مقدم الشكوى:</b> {complaint.employee_name}",
            f"<b>القسم / التفاصيل:</b> {complaint.department}",
            f"<b>تاريخ تقديم الشكوى:</b> {complaint.created_at.strftime('%Y-%m-%d %H:%M')}",
            f"<b>حالة الشكوى:</b> {complaint.status}",
        ]
        
        if complaint.responded_at:
            complaint_data.append(f"<b>تاريخ الرد:</b> {complaint.responded_at.strftime('%Y-%m-%d %H:%M')}")
        
        for data in complaint_data:
            reshaped_data = arabic_reshaper.reshape(data)
            bidi_data = get_display(reshaped_data)
            para = Paragraph(bidi_data, arabic_style_normal)
            story.append(para)
            story.append(Spacer(1, 0.2*cm))
        
        story.append(Spacer(1, 0.5*cm))
        
        # تفاصيل الشكوى
        complaint_title = Paragraph(get_display(arabic_reshaper.reshape('تفاصيل الشكوى')), arabic_style_subheading)
        story.append(complaint_title)
        story.append(Spacer(1, 0.3*cm))
        
        complaint_text = complaint.complaint.replace('\n', '<br/>')
        reshaped_complaint = arabic_reshaper.reshape(complaint_text)
        bidi_complaint = get_display(reshaped_complaint)
        complaint_para = Paragraph(bidi_complaint, arabic_style_normal)
        story.append(complaint_para)
        story.append(Spacer(1, 0.5*cm))
        
        # الرد على الشكوى
        if complaint.response:
            response_title = Paragraph(get_display(arabic_reshaper.reshape('الرد على الشكوى')), arabic_style_subheading)
            story.append(response_title)
            story.append(Spacer(1, 0.3*cm))
            
            response_text = complaint.response.replace('\n', '<br/>')
            reshaped_response = arabic_reshaper.reshape(response_text)
            bidi_response = get_display(reshaped_response)
            response_para = Paragraph(bidi_response, arabic_style_normal)
            story.append(response_para)
            story.append(Spacer(1, 0.5*cm))
        
        # تذييل
        footer_text = arabic_reshaper.reshape('تم الإنشاء تلقائياً من نظام إدارة الموظفين - الإدارة العامة لتدريب قوات الأمن')
        footer = Paragraph(get_display(footer_text), arabic_style_normal)
        story.append(footer)
        
        # بناء المستند
        doc.build(story)
        buffer.seek(0)
        
        # إرسال الملف للمستخدم
        filename = f"شكوى_حقوق_إنسان_{complaint.id}.pdf"
        return send_file(buffer, download_name=filename, as_attachment=True, 
                        mimetype='application/pdf')
        
    except Exception as e:
        flash(f'حدث خطأ أثناء تصدير الملف PDF: {str(e)}', 'error')
        return redirect(url_for('view_response', complaint_id=complaint_id))

# إضافة هذه المسارات في ملف app.py

@app.route('/employee/<int:employee_id>/attendance')
@login_required
def employee_attendance(employee_id):
    """صفحة الحضور والانصراف للموظف"""
    employee = Employee.query.get_or_404(employee_id)
    today_date = datetime.now().date()
    
    # الحصول على سجل اليوم
    today_record = AttendanceRecord.query.filter_by(
        employee_id=employee_id, 
        attendance_date=today_date
    ).first()
    
    # الحصول على سجلات الشهر الحالي
    attendance_records = AttendanceRecord.query.filter_by(
        employee_id=employee_id
    ).order_by(AttendanceRecord.attendance_date.desc()).limit(30).all()
    
    # حساب الإحصائيات المحدثة
    total_records = AttendanceRecord.query.filter_by(employee_id=employee_id).count()
    present_days = AttendanceRecord.query.filter_by(
        employee_id=employee_id, 
        status='حاضر'
    ).count()
    
    vacation_days = AttendanceRecord.query.filter_by(
        employee_id=employee_id, 
        status='إجازة'
    ).count()
    
    total_hours = db.session.query(db.func.sum(AttendanceRecord.work_hours)).filter_by(
        employee_id=employee_id
    ).scalar() or 0
    
    stats = {
        'total_days': total_records,
        'present_days': present_days,
        'vacation_days': vacation_days,
        'average_hours': round(total_hours / present_days, 2) if present_days > 0 else 0,
        'attendance_rate': round((present_days / total_records) * 100, 2) if total_records > 0 else 0
    }
    
    return render_template('employee_attendance.html',
                         employee=employee,
                         today_date=today_date,
                         today_record=today_record,
                         attendance_records=attendance_records,
                         stats=stats)

@app.route('/employee/<int:employee_id>/check_in', methods=['POST'])
@login_required
def check_in(employee_id):
    """تسجيل الحضور"""
    employee = Employee.query.get_or_404(employee_id)
    today_date = datetime.now().date()
    current_time = datetime.now().time()
    
    # التحقق من عدم تسجيل الحضور مسبقاً
    existing_record = AttendanceRecord.query.filter_by(
        employee_id=employee_id,
        attendance_date=today_date
    ).first()
    
    if existing_record:
        if existing_record.check_in:
            flash('تم تسجيل الحضور مسبقاً', 'warning')
            return redirect(url_for('employee_attendance', employee_id=employee_id))
        else:
            existing_record.check_in = current_time
            existing_record.status = 'حاضر'
            existing_record.calculate_work_hours()
    else:
        # إنشاء سجل جديد
        new_record = AttendanceRecord(
            employee_id=employee_id,
            attendance_date=today_date,
            check_in=current_time,
            status='حاضر'
        )
        db.session.add(new_record)
    
    db.session.commit()
    
    log_audit('check_in', 'attendance_record', employee_id, 
             None, f'time: {current_time.strftime("%H:%M")}', request)
    flash('تم تسجيل الحضور بنجاح', 'success')
    
    return redirect(url_for('employee_attendance', employee_id=employee_id))

@app.route('/employee/<int:employee_id>/check_out', methods=['POST'])
@login_required
def check_out(employee_id):
    """تسجيل الانصراف"""
    employee = Employee.query.get_or_404(employee_id)
    today_date = datetime.now().date()
    current_time = datetime.now().time()
    
    # البحث عن سجل اليوم
    today_record = AttendanceRecord.query.filter_by(
        employee_id=employee_id,
        attendance_date=today_date
    ).first()
    
    if not today_record or not today_record.check_in:
        flash('يجب تسجيل الحضور أولاً', 'error')
        return redirect(url_for('employee_attendance', employee_id=employee_id))
    
    if today_record.check_out:
        flash('تم تسجيل الانصراف مسبقاً', 'warning')
        return redirect(url_for('employee_attendance', employee_id=employee_id))
    
    today_record.check_out = current_time
    today_record.calculate_work_hours()
    db.session.commit()
    
    log_audit('check_out', 'attendance_record', employee_id,
             None, f'time: {current_time.strftime("%H:%M")}', request)
    flash('تم تسجيل الانصراف بنجاح', 'success')
    
    return redirect(url_for('employee_attendance', employee_id=employee_id))

@app.route('/attendance/dashboard')
@login_required
def attendance_dashboard():
    """لوحة إحصائيات الحضور"""
    today_date = datetime.now().date()
    current_month = datetime.now().month
    current_year = datetime.now().year
    
    # إحصائيات عامة
    total_employees = Employee.query.count()
    
    # الموظفين الحاضرين اليوم
    present_today = db.session.query(AttendanceRecord).filter(
        AttendanceRecord.attendance_date == today_date,
        AttendanceRecord.check_in.isnot(None)
    ).count()
    
    # الموظفين في إجازة اليوم
    vacation_today = db.session.query(AttendanceRecord).filter(
        AttendanceRecord.attendance_date == today_date,
        AttendanceRecord.status == 'إجازة'
    ).count()
    
    # الغائبين اليوم
    absent_today = total_employees - present_today - vacation_today
    
    # متوسط ساعات العمل
    avg_hours = db.session.query(db.func.avg(AttendanceRecord.work_hours)).filter(
        AttendanceRecord.work_hours.isnot(None)
    ).scalar() or 0
    
    overall_stats = {
        'total_employees': total_employees,
        'present_today': present_today,
        'vacation_today': vacation_today,
        'absent_today': absent_today,
        'average_hours': round(avg_hours, 2)
    }
    
    # الحضور اليومي لجميع الموظفين
    employees = Employee.query.all()
    today_attendance = []
    absent_today_list = []
    
    for employee in employees:
        today_record = AttendanceRecord.query.filter_by(
            employee_id=employee.id,
            attendance_date=today_date
        ).first()
        employee.today_record = today_record
        today_attendance.append(employee)
        
        # إضافة الموظفين الغائبين إلى القائمة
        if not today_record or (today_record and not today_record.check_in and today_record.status != 'إجازة'):
            absent_today_list.append(employee)
    
    # إحصائيات حسب الأقسام
    departments = db.session.query(Employee.department).distinct().all()
    department_stats = []
    
    for dept in departments:
        dept_name = dept[0]
        total_in_dept = Employee.query.filter_by(department=dept_name).count()
        present_in_dept = db.session.query(AttendanceRecord).join(Employee).filter(
            Employee.department == dept_name,
            AttendanceRecord.attendance_date == today_date,
            AttendanceRecord.check_in.isnot(None)
        ).count()
        
        attendance_rate = round((present_in_dept / total_in_dept) * 100, 2) if total_in_dept > 0 else 0
        
        department_stats.append({
            'department': dept_name,
            'total_employees': total_in_dept,
            'present_today': present_in_dept,
            'attendance_rate': attendance_rate
        })
    
    # أفضل الموظفين
    top_employees_query = db.session.query(
        Employee.id,
        Employee.name,
        Employee.department,
        db.func.avg(AttendanceRecord.work_hours).label('avg_hours'),
        db.func.count(AttendanceRecord.id).label('total_days')
    ).join(AttendanceRecord).group_by(Employee.id).order_by(
        db.func.avg(AttendanceRecord.work_hours).desc()
    ).limit(10).all()
    
    top_employees = []
    for emp in top_employees_query:
        total_days = AttendanceRecord.query.filter_by(employee_id=emp.id).count()
        present_days = AttendanceRecord.query.filter_by(employee_id=emp.id, status='حاضر').count()
        attendance_rate = round((present_days / total_days) * 100, 2) if total_days > 0 else 0
        
        top_employees.append({
            'name': emp.name,
            'department': emp.department,
            'avg_hours': round(emp.avg_hours or 0, 2),
            'attendance_rate': attendance_rate
        })
    
    # إحصائيات شهرية
    monthly_stats = calculate_monthly_stats(current_month, current_year)
    
    return render_template('attendance_dashboard.html',
                         overall_stats=overall_stats,
                         today_attendance=today_attendance,
                         absent_today_list=absent_today_list,
                         department_stats=department_stats,
                         top_employees=top_employees,
                         monthly_stats=monthly_stats,
                         today_date=today_date)

def calculate_monthly_stats(month, year):
    """حساب الإحصائيات الشهرية"""
    # عدد أيام العمل في الشهر
    working_days = db.session.query(db.func.count(db.func.distinct(AttendanceRecord.attendance_date))).filter(
        db.extract('month', AttendanceRecord.attendance_date) == month,
        db.extract('year', AttendanceRecord.attendance_date) == year
    ).scalar() or 0
    
    # متوسط الحضور اليومي
    daily_attendance = []
    for day in range(1, 32):
        day_records = AttendanceRecord.query.filter(
            db.extract('day', AttendanceRecord.attendance_date) == day,
            db.extract('month', AttendanceRecord.attendance_date) == month,
            db.extract('year', AttendanceRecord.attendance_date) == year
        ).count()
        
        total_employees = Employee.query.count()
        if total_employees > 0:
            attendance_rate = (day_records / total_employees) * 100
            daily_attendance.append(attendance_rate)
    
    avg_daily_attendance = round(sum(daily_attendance) / len(daily_attendance), 2) if daily_attendance else 0
    
    # إجمالي ساعات العمل
    total_hours = db.session.query(db.func.sum(AttendanceRecord.work_hours)).filter(
        db.extract('month', AttendanceRecord.attendance_date) == month,
        db.extract('year', AttendanceRecord.attendance_date) == year
    ).scalar() or 0
    
    # متوسط الساعات اليومي
    avg_hours_per_day = round(total_hours / working_days, 2) if working_days > 0 else 0
    
    return {
        'total_working_days': working_days,
        'avg_daily_attendance': avg_daily_attendance,
        'total_work_hours': round(total_hours, 2),
        'avg_hours_per_day': avg_hours_per_day
    }

# تحديث inject_user لإضافة today_date
@app.context_processor
def inject_user():
    """إضافة المتغيرات للقوالب تلقائياً"""
    def get_current_user():
        if 'user_id' in session:
            return User.query.get(session['user_id'])
        return None
    
    def get_notifications_count():
        if 'user_id' in session:
            return Notification.query.filter_by(user_id=session['user_id'], is_read=False).count()
        return 0
    
    def get_today_date():
        return datetime.now().date()
    
    return dict(
        current_user=get_current_user(),
        notifications_count=get_notifications_count(),
        today_date=get_today_date()
    )

# مسارات الأرشيف والطباعة
@app.route('/attendance/archive')
@login_required
def attendance_archive():
    """صفحة أرشيف الحضور والانصراف"""
    page = request.args.get('page', 1, type=int)
    search_query = request.args.get('search', '')
    day_filter = request.args.get('day_filter', '')
    month_filter = request.args.get('month_filter', '')
    year_filter = request.args.get('year_filter', '')
    status_filter = request.args.get('status_filter', '')
    
    # بناء الاستعلام
    query = AttendanceRecord.query.join(Employee)
    
    # تطبيق الفلاتر
    if search_query:
        query = query.filter(Employee.name.contains(search_query))
    
    if day_filter:
        if day_filter == 'today':
            today = datetime.now().date()
            query = query.filter(AttendanceRecord.attendance_date == today)
        else:
            query = query.filter(db.extract('day', AttendanceRecord.attendance_date) == int(day_filter))
    
    if month_filter:
        query = query.filter(db.extract('month', AttendanceRecord.attendance_date) == int(month_filter))
    
    if year_filter:
        query = query.filter(db.extract('year', AttendanceRecord.attendance_date) == int(year_filter))
    
    if status_filter:
        query = query.filter(AttendanceRecord.status == status_filter)
    
    # الحصول على السجلات مع التصفح
    attendance_records = query.order_by(AttendanceRecord.attendance_date.desc()).paginate(
        page=page, per_page=50, error_out=False
    )
    
    # حساب إحصائيات الأرشيف
    total_records = AttendanceRecord.query.count()
    present_count = AttendanceRecord.query.filter_by(status='حاضر').count()
    total_hours = db.session.query(db.func.sum(AttendanceRecord.work_hours)).scalar() or 0
    attendance_rate = round((present_count / total_records) * 100, 2) if total_records > 0 else 0
    
    archive_stats = {
        'total_records': total_records,
        'present_count': present_count,
        'average_hours': round(total_hours / total_records, 2) if total_records > 0 else 0,
        'attendance_rate': attendance_rate
    }
    
    return render_template('attendance_archive.html',
                         attendance_records=attendance_records,
                         archive_stats=archive_stats,
                         search_query=search_query,
                         day_filter=day_filter,
                         month_filter=month_filter,
                         year_filter=year_filter,
                         status_filter=status_filter)

@app.route('/attendance/print/daily')
@login_required
def print_daily_report():
    """طباعة تقرير اليوم"""
    today_date = datetime.now().date()
    
    # الحصول على سجلات اليوم
    today_records = AttendanceRecord.query.filter_by(attendance_date=today_date)\
                        .join(Employee)\
                        .order_by(Employee.name)\
                        .all()
    
    # إحصائيات اليوم
    total_employees = Employee.query.count()
    present_today = len([r for r in today_records if r.check_in])
    absent_today = total_employees - present_today
    
    return render_template('print_daily_report.html',
                         today_date=today_date,
                         today_records=today_records,
                         total_employees=total_employees,
                         present_today=present_today,
                         absent_today=absent_today)

@app.route('/attendance/print/archive')
@login_required
def print_archive_report():
    """طباعة تقرير الأرشيف"""
    search_query = request.args.get('search', '')
    day_filter = request.args.get('day_filter', '')
    month_filter = request.args.get('month_filter', '')
    year_filter = request.args.get('year_filter', '')
    status_filter = request.args.get('status_filter', '')
    
    # بناء الاستعلام
    query = AttendanceRecord.query.join(Employee)
    
    if search_query:
        query = query.filter(Employee.name.contains(search_query))
    
    if day_filter:
        if day_filter == 'today':
            today = datetime.now().date()
            query = query.filter(AttendanceRecord.attendance_date == today)
        else:
            query = query.filter(db.extract('day', AttendanceRecord.attendance_date) == int(day_filter))
    
    if month_filter:
        query = query.filter(db.extract('month', AttendanceRecord.attendance_date) == int(month_filter))
    
    if year_filter:
        query = query.filter(db.extract('year', AttendanceRecord.attendance_date) == int(year_filter))
    
    if status_filter:
        query = query.filter(AttendanceRecord.status == status_filter)
    
    # استخدام all() بدلاً من paginate للطباعة
    attendance_records = query.order_by(AttendanceRecord.attendance_date.desc()).all()
    
    return render_template('print_archive_report.html',
                         attendance_records=attendance_records,
                         search_query=search_query,
                         day_filter=day_filter,
                         month_filter=month_filter,
                         year_filter=year_filter,
                         status_filter=status_filter)

@app.route('/attendance/delete/<int:record_id>')
@login_required
def delete_attendance_record(record_id):
    """حذف سجل حضور"""
    record = AttendanceRecord.query.get_or_404(record_id)
    
    employee_name = record.employee.name
    date_str = record.attendance_date.strftime('%Y-%m-%d')
    
    db.session.delete(record)
    db.session.commit()
    
    log_audit('delete_attendance_record', 'attendance_record', record_id, 
             f'employee: {employee_name}, date: {date_str}', None, request)
    flash(f'تم حذف سجل الحضور للموظف {employee_name} بتاريخ {date_str}', 'success')
    
    return redirect(url_for('attendance_archive'))

@app.route('/attendance/delete_all')
@login_required
@permission_required('delete')
def delete_all_attendance_records():
    """حذف جميع سجلات الحضور"""
    records = AttendanceRecord.query.all()
    
    for record in records:
        db.session.delete(record)
    
    db.session.commit()
    
    log_audit('delete_all_attendance_records', 'attendance_record', None, None, None, request)
    flash('تم حذف جميع سجلات الحضور والانصراف', 'success')
    
    return redirect(url_for('attendance_archive'))


@app.route('/employee/<int:employee_id>/vacation', methods=['POST'])
@login_required
def mark_vacation(employee_id):
    """تسجيل إجازة للموظف"""
    employee = Employee.query.get_or_404(employee_id)
    today_date = datetime.now().date()
    vacation_type = request.form.get('vacation_type', 'إجازة عادية')
    notes = request.form.get('notes', '')
    
    # التحقق من وجود سجل اليوم
    today_record = AttendanceRecord.query.filter_by(
        employee_id=employee_id,
        attendance_date=today_date
    ).first()
    
    if today_record:
        # تحديث السجل الحالي
        today_record.status = 'إجازة'
        today_record.notes = f"{vacation_type} - {notes}" if notes else vacation_type
        today_record.check_in = None
        today_record.check_out = None
        today_record.work_hours = 0
    else:
        # إنشاء سجل جديد للإجازة
        new_record = AttendanceRecord(
            employee_id=employee_id,
            attendance_date=today_date,
            status='إجازة',
            notes=f"{vacation_type} - {notes}" if notes else vacation_type,
            work_hours=0
        )
        db.session.add(new_record)
    
    db.session.commit()
    
    log_audit('mark_vacation', 'attendance_record', employee_id, 
             None, f'vacation_type: {vacation_type}', request)
    flash(f'تم تسجيل إجازة للموظف {employee.name} بنجاح', 'success')
    
    return redirect(url_for('employee_attendance', employee_id=employee_id))

@app.route('/employee/<int:employee_id>/attendance/note', methods=['POST'])
@login_required
def add_attendance_note(employee_id):
    """إضافة ملاحظة لسجل الحضور"""
    employee = Employee.query.get_or_404(employee_id)
    today_date = datetime.now().date()
    notes = request.form.get('notes', '')
    
    # البحث عن سجل اليوم
    today_record = AttendanceRecord.query.filter_by(
        employee_id=employee_id,
        attendance_date=today_date
    ).first()
    
    if today_record:
        today_record.notes = notes
        db.session.commit()
        flash('تم حفظ الملاحظات بنجاح', 'success')
    else:
        flash('لا يوجد سجل حضور لهذا اليوم', 'error')
    
    return redirect(url_for('employee_attendance', employee_id=employee_id))

@app.route('/attendance/edit/<int:record_id>', methods=['POST'])
@login_required
def edit_attendance_record(record_id):
    """تعديل سجل الحضور"""
    record = AttendanceRecord.query.get_or_404(record_id)
    
    check_in_str = request.form.get('check_in')
    check_out_str = request.form.get('check_out')
    status = request.form.get('status')
    notes = request.form.get('notes', '')
    
    # تحديث البيانات
    if check_in_str:
        record.check_in = datetime.strptime(check_in_str, '%H:%M').time()
    else:
        record.check_in = None
    
    if check_out_str:
        record.check_out = datetime.strptime(check_out_str, '%H:%M').time()
    else:
        record.check_out = None
    
    record.status = status
    record.notes = notes
    
    # إعادة حساب ساعات العمل إذا كان حاضراً
    if status == 'حاضر' and record.check_in and record.check_out:
        record.calculate_work_hours()
    else:
        record.work_hours = 0
    
    db.session.commit()
    
    log_audit('edit_attendance_record', 'attendance_record', record_id, 
             None, f'status: {status}', request)
    flash('تم تعديل سجل الحضور بنجاح', 'success')
    
    return redirect(url_for('employee_attendance', employee_id=record.employee_id))

@app.route('/attendance/clear_today')
@login_required
@permission_required('delete')
def clear_today_attendance():
    """تصفية جميع سجلات اليوم"""
    today_date = datetime.now().date()
    
    try:
        # حساب عدد السجلات قبل الحذف
        records_count = AttendanceRecord.query.filter_by(attendance_date=today_date).count()
        
        # حذف جميع سجلات اليوم
        AttendanceRecord.query.filter_by(attendance_date=today_date).delete()
        db.session.commit()
        
        log_audit('clear_today_attendance', 'attendance_record', None, 
                 f'records_count: {records_count}', None, request)
        flash(f'تم تصفية {records_count} سجل حضور ليوم {today_date}', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'حدث خطأ أثناء تصفية سجلات اليوم: {str(e)}', 'error')
    
    return redirect(url_for('attendance_dashboard'))

# ========== تشغيل التطبيق ==========

if __name__ == '__main__':

    print("=========================welcome========================\n loading to opening the app\n powered by planning and follwing re-search || IT department devoleper--saberFaraj--")

    if create_tables():
        create_default_user()
        create_default_attendance_settings()
        migrate_database()
        app.run(debug=True)
         