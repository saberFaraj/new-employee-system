// وظائف JavaScript عامة
document.addEventListener('DOMContentLoaded', function () {
    // البحث التفاعلي العام (يشتغل على أي جدول أو قائمة فيها data-searchable)
    function liveSearch(inputSelector, containerSelector, itemSelector) {
        const input = document.querySelector(inputSelector);
        const container = document.querySelector(containerSelector);

        if (input && container) {
            input.addEventListener('input', function () {
                const query = this.value.toLowerCase();
                const items = container.querySelectorAll(itemSelector);

                items.forEach(function (item) {
                    const text = item.textContent.toLowerCase();
                    item.style.display = text.includes(query) ? '' : 'none';
                });
            });
        }
    }

    // تطبيق البحث على صفحات مختلفة
    liveSearch('input[name="q"]', '.table-responsive tbody', 'tr');       // البحث داخل الجداول
    liveSearch('input[name="q"]', '.list-group', '.list-group-item');     // البحث داخل القوائم
    liveSearch('input[name="q"]', '.card-body', '.card');                 // البحث داخل الكروت

    // إخفاء رسائل التنبيه تلقائياً بعد 5 ثوان
    setTimeout(function () {
        let alerts = document.querySelectorAll('.alert');
        alerts.forEach(function (alert) {
            let bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        });
    }, 5000);

    // تهيئة جميع عناصر collapse
    const collapseElements = document.querySelectorAll('.collapse');
    collapseElements.forEach(function (element) {
        new bootstrap.Collapse(element, {
            toggle: false
        });
    });
});

// وظائف JavaScript للتحقق من الرفع المتعدد
document.addEventListener('DOMContentLoaded', function () {
    const fileInputs = document.querySelectorAll('input[type="file"][multiple]');
    fileInputs.forEach(function (input) {
        input.addEventListener('change', function () {
            if (this.files.length > 100) {
                alert('يمكنك رفع حتى 100 ملف فقط في المرة الواحدة');
                this.value = '';
            }
        });
    });

    // تهيئة select
    const selectElements = document.querySelectorAll('select');
    selectElements.forEach(function (select) {
        select.classList.add('form-select');
    });

    // تأثير hover على أزرار العرض
    const viewButtons = document.querySelectorAll('.btn-success');
    viewButtons.forEach(function (button) {
        button.addEventListener('mouseenter', function () {
            this.style.transform = 'scale(1.05)';
        });
        button.addEventListener('mouseleave', function () {
            this.style.transform = 'scale(1)';
        });
    });
});

// وظائف JavaScript للأرشيف
document.addEventListener('DOMContentLoaded', function () {
    // فلترة حسب النوع بدون إعادة تحميل
    const archiveFilter = document.querySelector('select[name="type"]');
    if (archiveFilter) {
        archiveFilter.addEventListener('change', function () {
            const type = this.value.toLowerCase();
            const rows = document.querySelectorAll('.table-responsive tbody tr');
            rows.forEach(function (row) {
                row.style.display = row.textContent.toLowerCase().includes(type) || type === '' ? '' : 'none';
            });
        });
    }

    // تأكيد الحذف
    const deleteButtons = document.querySelectorAll('.btn-outline-danger');
    deleteButtons.forEach(function (button) {
        button.addEventListener('click', function (e) {
            if (!confirm('هل أنت متأكد من أنك تريد حذف هذا الملف؟')) {
                e.preventDefault();
            }
        });
    });
});

// وظائف JavaScript للجداول
document.addEventListener('DOMContentLoaded', function () {
    const tables = document.querySelectorAll('.table-responsive');
    tables.forEach(function (table) {
        const thead = table.querySelector('thead');
        if (thead) {
            table.addEventListener('scroll', function () {
                thead.style.transform = `translateY(${this.scrollTop}px)`;
            });
        }

        const rows = table.querySelectorAll('tbody tr');
        rows.forEach(function (row) {
            row.addEventListener('mouseenter', function () {
                this.style.backgroundColor = '#f8f9fa';
            });
            row.addEventListener('mouseleave', function () {
                this.style.backgroundColor = '';
            });
        });
    });
});

// تأثير hover على الأزرار
const actionButtons = document.querySelectorAll('.btn-group .btn');
actionButtons.forEach(function (button) {
    button.addEventListener('mouseenter', function () {
        this.style.transform = 'scale(1.1)';
        this.style.transition = 'transform 0.2s ease';
    });

    button.addEventListener('mouseleave', function () {
        this.style.transform = 'scale(1)';
    });
});

// معاينة الصورة قبل الرفع
document.getElementById('photo').addEventListener('change', function (e) {
    const file = e.target.files[0];
    if (file) {
        const reader = new FileReader();
        reader.onload = function (e) {
            document.getElementById('previewImage').src = e.target.result;
            document.getElementById('imagePreview').style.display = 'block';
            document.getElementById('currentPhoto').style.display = 'none';
        };
        reader.readAsDataURL(file);
    }
});

// إظهار رسالة نجاح إذا كانت موجودة في URL
document.addEventListener('DOMContentLoaded', function () {
    const urlParams = new URLSearchParams(window.location.search);
    if (urlParams.has('success')) {
        alert('تم حفظ البيانات بنجاح!');
    }
});

document.getElementById('fieldType').addEventListener('change', function () {
    const optionsField = document.getElementById('optionsField');
    if (this.value === 'select') {
        optionsField.style.display = 'block';
    } else {
        optionsField.style.display = 'none';
    }
});

// إضافة التاريخ الحالي للطباعة
document.addEventListener('DOMContentLoaded', function () {
    const now = new Date();
    const dateString = now.toLocaleDateString('ar-EG') + ' - ' + now.toLocaleTimeString('ar-EG', {
        hour: '2-digit',
        minute: '2-digit'
    });
    document.getElementById('printDate').textContent = dateString;

    // طباعة تلقائية (اختياري)
    // setTimeout(() => { window.print(); }, 1000);
});

// إضافة التاريخ الحالي للطباعة
document.addEventListener('DOMContentLoaded', function () {
    const now = new Date();
    const dateString = now.toLocaleDateString('ar-EG') + ' - ' + now.toLocaleTimeString('ar-EG', {
        hour: '2-digit',
        minute: '2-digit'
    });
    document.getElementById('printDate').textContent = dateString;

    // طباعة تلقائية (اختياري)
    // setTimeout(() => { window.print(); }, 1000);
});

// إضافة Bootstrap Icons للصورة البديلة
document.addEventListener('DOMContentLoaded', function () {
    const link = document.createElement('link');
    link.rel = 'stylesheet';
    //link.href = 'https://cdn.jsdelivr.net/npm/bootstrap-icons@1.10.5/font/bootstrap-icons.css';
    document.head.appendChild(link);
});

// إضافة هذه الوظائف في ملف script.js

// وظائف الحضور والانصراف
document.addEventListener('DOMContentLoaded', function () {
    // تحديث الوقت الحالي
    function updateCurrentTime() {
        const now = new Date();
        const timeElements = document.querySelectorAll('.current-time');
        timeElements.forEach(function (element) {
            element.textContent = now.toLocaleTimeString('ar-EG');
        });
    }

    setInterval(updateCurrentTime, 1000);
    updateCurrentTime();

    // تأكيد تسجيل الحضور والانصراف
    const checkInForms = document.querySelectorAll('form[action*="check_in"]');
    const checkOutForms = document.querySelectorAll('form[action*="check_out"]');

    checkInForms.forEach(function (form) {
        form.addEventListener('submit', function (e) {
            if (!confirm('هل تريد تسجيل الحضور الآن؟')) {
                e.preventDefault();
            }
        });
    });

    checkOutForms.forEach(function (form) {
        form.addEventListener('submit', function (e) {
            if (!confirm('هل تريد تسجيل الانصراف الآن؟')) {
                e.preventDefault();
            }
        });
    });

    // تحديث تلقائي للصفحة كل دقيقة
    if (window.location.pathname.includes('attendance')) {
        setTimeout(function () {
            window.location.reload();
        }, 60000); // كل دقيقة
    }
});

// تحسين تجربة المستخدم للقوائم المنسدلة
document.addEventListener('DOMContentLoaded', function () {
    // إضافة تأثير للقوائم المنسدلة
    const dropdowns = document.querySelectorAll('.dropdown');
    dropdowns.forEach(dropdown => {
        dropdown.addEventListener('show.bs.dropdown', function () {
            this.querySelector('.dropdown-menu').classList.add('animate__animated', 'animate__fadeIn');
        });
    });

    // إضافة تأثير للتنبيهات
    const alerts = document.querySelectorAll('.alert');
    alerts.forEach(alert => {
        alert.classList.add('animate__animated', 'animate__fadeInRight');
    });
});
