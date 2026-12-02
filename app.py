import os
import io
import csv
import math
from flask import Flask, request, redirect, render_template_string, send_file, flash
from flask_sqlalchemy import SQLAlchemy

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "hesabaty-secret-change-me")

database_url = os.environ.get("DATABASE_URL", "sqlite:///hesabaty.db")

if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql+psycopg://", 1)
elif database_url.startswith("postgresql://"):
    database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)

app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}

db = SQLAlchemy(app)


# =========================
# قاعدة البيانات
# =========================

class Contractor(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    phone = db.Column(db.String(80))

    statements = db.relationship(
        "Statement",
        backref="contractor",
        cascade="all, delete-orphan"
    )


class Statement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    contractor_id = db.Column(
        db.Integer,
        db.ForeignKey("contractor.id"),
        nullable=False
    )
    project = db.Column(db.String(250), nullable=False)
    number = db.Column(db.String(100))
    date = db.Column(db.String(30))
    owner = db.Column(db.String(200))

    items = db.relationship(
        "Item",
        backref="statement",
        cascade="all, delete-orphan"
    )


class Item(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    statement_id = db.Column(
        db.Integer,
        db.ForeignKey("statement.id"),
        nullable=False
    )
    description = db.Column(db.String(500), nullable=False)
    unit = db.Column(db.String(80))
    previous = db.Column(db.Float, default=0)
    current = db.Column(db.Float, default=0)
    price = db.Column(db.Float, default=0)
    percentage = db.Column(db.Float, default=100)
    notes = db.Column(db.Text)


with app.app_context():
    db.create_all()


# =========================
# التصميم
# =========================

STYLE = """
<style>
* { box-sizing: border-box; }

body {
    font-family: Arial, sans-serif;
    direction: rtl;
    background: #f3eeff;
    padding: 15px;
    color: #333;
    margin: 0;
}

main {
    max-width: 1100px;
    margin: auto;
}

h1, h2, h3 {
    color: #7653a5;
}

.card {
    background: white;
    padding: 18px;
    border-radius: 12px;
    margin: 15px 0;
    box-shadow: 0 2px 8px #0000000a;
}

input {
    padding: 11px;
    margin: 5px;
    border: 1px solid #ddd;
    border-radius: 7px;
    max-width: 95%;
    font-size: 15px;
}

button, .btn {
    background: #7653a5;
    color: white;
    border: 0;
    padding: 10px 15px;
    border-radius: 7px;
    cursor: pointer;
    text-decoration: none;
    display: inline-block;
    margin: 4px;
}

.danger {
    background: #c16c85;
}

table {
    border-collapse: collapse;
    width: 100%;
    background: white;
    min-width: 950px;
}

th, td {
    border: 1px solid #ccc;
    padding: 8px;
    text-align: center;
}

th {
    background: #e8def5;
}

.scroll {
    overflow-x: auto;
}

a {
    color: #7653a5;
}

.total {
    color: #7653a5;
    font-size: 21px;
    font-weight: bold;
}

@media(max-width:600px) {
    body { padding: 9px; }
    input { width: 100%; max-width: 100%; }
    .card { padding: 13px; }
}
</style>
"""


def page(content):
    return render_template_string("""
    <!DOCTYPE html>
    <html lang="ar" dir="rtl">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport"
              content="width=device-width, initial-scale=1">
        <title>حساباتي</title>
    """ + STYLE + """
    </head>
    <body>
    <main>
        <h1>حساباتي</h1>
        <a href="/">الرئيسية</a>

        {% with messages = get_flashed_messages() %}
          {% for message in messages %}
            <div class="card">{{ message }}</div>
          {% endfor %}
        {% endwith %}

        """ + content + """
    </main>
    </body>
    </html>
    """)


# =========================
# الصفحة الرئيسية
# =========================

@app.route("/")
def home():

    people = Contractor.query.order_by(
        Contractor.id.desc()
    ).all()

    content = """
    <div class="card">
        <h2>إضافة مقاول جديد</h2>

        <form method="post" action="/add_contractor">
            <input name="name"
                   placeholder="اسم المقاول"
                   required>

            <input name="phone"
                   placeholder="رقم الهاتف">

            <button>إضافة مقاول</button>
        </form>
    </div>

    <h2>المقاولون</h2>

    {% for p in people %}
    <div class="card">
        <h3>{{ p.name }}</h3>
        <p>{{ p.phone or '' }}</p>

        <a class="btn"
           href="/contractor/{{ p.id }}">
           فتح الملف
        </a>

        <a class="btn"
           href="/edit_contractor/{{ p.id }}">
           تعديل
        </a>

        <form method="post"
              action="/delete_contractor/{{ p.id }}"
              style="display:inline"
              onsubmit="return confirm('حذف المقاول وكل مستخلصاته؟')">

            <button class="danger">حذف</button>
        </form>
    </div>
    {% else %}
        <p>لا يوجد مقاولون حتى الآن.</p>
    {% endfor %}
    """

    return page(render_template_string(content, people=people))


@app.post("/add_contractor")
def add_contractor():

    name = request.form.get("name", "").strip()

    if not name:
        flash("اكتبي اسم المقاول.")
        return redirect("/")

    p = Contractor(
        name=name,
        phone=request.form.get("phone", "").strip()
    )

    db.session.add(p)
    db.session.commit()

    return redirect("/")


@app.route("/edit_contractor/<int:cid>", methods=["GET", "POST"])
def edit_contractor(cid):

    p = db.get_or_404(Contractor, cid)

    if request.method == "POST":

        name = request.form.get("name", "").strip()

        if not name:
            flash("اسم المقاول مطلوب.")
        else:
            p.name = name
            p.phone = request.form.get("phone", "").strip()
            db.session.commit()
            return redirect("/")

    content = """
    <div class="card">
        <h2>تعديل المقاول</h2>

        <form method="post">
            <input name="name" value="{{ p.name }}" required>
            <input name="phone" value="{{ p.phone or '' }}">
            <button>حفظ التعديل</button>
        </form>
    </div>
    """

    return page(render_template_string(content, p=p))


@app.post("/delete_contractor/<int:cid>")
def delete_contractor(cid):

    p = db.get_or_404(Contractor, cid)

    db.session.delete(p)
    db.session.commit()

    return redirect("/")


# =========================
# المستخلصات
# =========================

@app.route("/contractor/<int:cid>")
def contractor(cid):

    p = db.get_or_404(Contractor, cid)

    statements = Statement.query.filter_by(
        contractor_id=cid
    ).order_by(Statement.id.desc()).all()

    content = """
    <div class="card">
        <h2>{{ p.name }}</h2>

        <h3>إنشاء مستخلص جديد</h3>

        <form method="post"
              action="/add_statement/{{ p.id }}">

            <input name="project"
                   placeholder="اسم المشروع"
                   required>

            <input name="number"
                   placeholder="رقم المستخلص">

            <input name="date" type="date">

            <input name="owner"
                   placeholder="اسم المالك">

            <button>إنشاء مستخلص</button>
        </form>
    </div>

    <h2>المستخلصات</h2>

    {% for s in statements %}
    <div class="card">
        <b>{{ s.project }}</b>

        <p>رقم المستخلص: {{ s.number or '' }}</p>
        <p>التاريخ: {{ s.date or '' }}</p>

        <a class="btn" href="/statement/{{ s.id }}">
            فتح المستخلص
        </a>
    </div>
    {% else %}
        <p>لا توجد مستخلصات.</p>
    {% endfor %}
    """

    return page(render_template_string(
        content, p=p, statements=statements
    ))


@app.post("/add_statement/<int:cid>")
def add_statement(cid):

    db.get_or_404(Contractor, cid)

    project = request.form.get("project", "").strip()

    if not project:
        flash("اسم المشروع مطلوب.")
        return redirect(f"/contractor/{cid}")

    s = Statement(
        contractor_id=cid,
        project=project,
        number=request.form.get("number", ""),
        date=request.form.get("date", ""),
        owner=request.form.get("owner", "")
    )

    db.session.add(s)
    db.session.commit()

    return redirect(f"/statement/{s.id}")


# =========================
# عرض المستخلص
# =========================

@app.route("/statement/<int:sid>")
def statement(sid):

    s = db.get_or_404(Statement, sid)

    items = Item.query.filter_by(
        statement_id=sid
    ).order_by(Item.id.asc()).all()

    total = sum(
        (i.previous + i.current) * i.price * i.percentage / 100
        for i in items
    )

    content = """
    <div class="card">
        <h2>مستخلص الأعمال رقم {{ s.number or '' }}</h2>

        <p>المقاول: {{ s.contractor.name }}</p>
        <p>المشروع: {{ s.project }}</p>
        <p>التاريخ: {{ s.date or '' }}</p>
        <p>المالك: {{ s.owner or '' }}</p>

        <h3>إضافة بند أعمال</h3>

        <form method="post" action="/add_item/{{ s.id }}">

            <input name="description"
                   placeholder="بيان الأعمال" required>

            <input name="unit"
                   placeholder="الوحدة">

            <input name="previous"
                   type="number" step="any" min="0"
                   placeholder="الكمية السابقة" value="0">

            <input name="current"
                   type="number" step="any" min="0"
                   placeholder="الكمية الحالية" value="0">

            <input name="price"
                   type="number" step="any" min="0"
                   placeholder="سعر الوحدة" value="0">

            <input name="percentage"
                   type="number" step="any"
                   min="0" max="100"
                   placeholder="النسبة %" value="100">

            <input name="notes"
                   placeholder="ملاحظات">

            <button>إضافة بند</button>
        </form>
    </div>

    <h2>جدول بيانات الأعمال</h2>

    <div class="scroll">
    <table>
        <tr>
            <th>م</th>
            <th>بيان الأعمال</th>
            <th>الوحدة</th>
            <th>سابقة</th>
            <th>حالية</th>
            <th>الإجمالي</th>
            <th>سعر الوحدة</th>
            <th>النسبة</th>
            <th>القيمة</th>
            <th>ملاحظات</th>
            <th>تعديل</th>
            <th>حذف</th>
        </tr>

        {% for i in items %}
        {% set qty = i.previous + i.current %}
        {% set amount = qty * i.price * i.percentage / 100 %}

        <tr>
            <td>{{ loop.index }}</td>
            <td>{{ i.description }}</td>
            <td>{{ i.unit or '' }}</td>
            <td>{{ '%g'|format(i.previous) }}</td>
            <td>{{ '%g'|format(i.current) }}</td>
            <td>{{ '%g'|format(qty) }}</td>
            <td>{{ '%g'|format(i.price) }}</td>
            <td>{{ '%g'|format(i.percentage) }}%</td>
            <td>{{ '{:,.2f}'.format(amount) }}</td>
            <td>{{ i.notes or '' }}</td>

            <td>
                <a href="/edit_item/{{ i.id }}">تعديل</a>
            </td>

            <td>
                <form method="post"
                      action="/delete_item/{{ i.id }}"
                      onsubmit="return confirm('حذف البند؟')">
                    <button class="danger">حذف</button>
                </form>
            </td>
        </tr>
        {% else %}
        <tr>
            <td colspan="12">لم تتم إضافة بنود بعد.</td>
        </tr>
        {% endfor %}
    </table>
    </div>

    <div class="card">
        <h2 class="total">
            إجمالي قيمة الأعمال:
            {{ '{:,.2f}'.format(total) }} جنيه
        </h2>

        <a class="btn" href="/export/{{ s.id }}">
            تصدير Excel CSV
        </a>
    </div>
    """

    return page(render_template_string(
        content, s=s, items=items, total=total
    ))


# =========================
# التحقق من بيانات البنود
# =========================

def read_item_data():

    description = request.form.get("description", "").strip()

    if not description:
        raise ValueError("بيان الأعمال مطلوب")

    previous = float(request.form.get("previous", 0) or 0)
    current = float(request.form.get("current", 0) or 0)
    price = float(request.form.get("price", 0) or 0)
    percentage = float(request.form.get("percentage", 100) or 0)

    values = [previous, current, price, percentage]

    if not all(math.isfinite(x) for x in values):
        raise ValueError("بيانات غير صحيحة")

    if min(values) < 0 or percentage > 100:
        raise ValueError("النسبة من 0 إلى 100")

    return {
        "description": description,
        "unit": request.form.get("unit", "").strip(),
        "previous": previous,
        "current": current,
        "price": price,
        "percentage": percentage,
        "notes": request.form.get("notes", "").strip()
    }


# =========================
# إضافة بند
# =========================

@app.post("/add_item/<int:sid>")
def add_item(sid):

    db.get_or_404(Statement, sid)

    try:
        values = read_item_data()

        item = Item(statement_id=sid, **values)

        db.session.add(item)
        db.session.commit()

    except (ValueError, TypeError):
        db.session.rollback()
        flash("راجعي البيانات. النسبة يجب أن تكون من 0 إلى 100.")

    return redirect(f"/statement/{sid}")


# =========================
# تعديل بند
# =========================

@app.route("/edit_item/<int:iid>", methods=["GET", "POST"])
def edit_item(iid):

    item = db.get_or_404(Item, iid)
    sid = item.statement_id

    if request.method == "POST":

        try:
            values = read_item_data()

            for key, value in values.items():
                setattr(item, key, value)

            db.session.commit()

            return redirect(f"/statement/{sid}")

        except (ValueError, TypeError):
            db.session.rollback()
            flash("راجعي البيانات المدخلة.")

    content = """
    <div class="card">
        <h2>تعديل البند</h2>

        <form method="post">

            <input name="description"
                   value="{{ i.description }}" required>

            <input name="unit"
                   value="{{ i.unit or '' }}">

            <input name="previous"
                   type="number" step="any" min="0"
                   value="{{ i.previous }}">

            <input name="current"
                   type="number" step="any" min="0"
                   value="{{ i.current }}">

            <input name="price"
                   type="number" step="any" min="0"
                   value="{{ i.price }}">

            <input name="percentage"
                   type="number" step="any"
                   min="0" max="100"
                   value="{{ i.percentage }}">

            <input name="notes"
                   value="{{ i.notes or '' }}">

            <button>حفظ التعديل</button>
        </form>
    </div>
    """

    return page(render_template_string(content, i=item))


# =========================
# حذف بند
# =========================

@app.post("/delete_item/<int:iid>")
def delete_item(iid):

    item = db.get_or_404(Item, iid)
    sid = item.statement_id

    db.session.delete(item)
    db.session.commit()

    return redirect(f"/statement/{sid}")


# =========================
# تصدير CSV لبرنامج Excel
# =========================

@app.route("/export/<int:sid>")
def export(sid):

    s = db.get_or_404(Statement, sid)

    items = Item.query.filter_by(
        statement_id=sid
    ).order_by(Item.id.asc()).all()

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow(["المقاول", s.contractor.name])
    writer.writerow(["المشروع", s.project])
    writer.writerow(["رقم المستخلص", s.number or ""])
    writer.writerow(["التاريخ", s.date or ""])
    writer.writerow(["المالك", s.owner or ""])
    writer.writerow([])

    writer.writerow([
        "م", "بيان الأعمال", "الوحدة", "سابقة",
        "حالية", "الإجمالي", "سعر الوحدة",
        "النسبة", "القيمة", "ملاحظات"
    ])

    for n, i in enumerate(items, 1):

        qty = i.previous + i.current

        amount = (
            qty * i.price * i.percentage / 100
        )

        writer.writerow([
            n,
            i.description,
            i.unit,
            i.previous,
            i.current,
            qty,
            i.price,
            i.percentage,
            round(amount, 2),
            i.notes
        ])

    data = io.BytesIO(
        ("\ufeff" + output.getvalue()).encode("utf-8")
    )

    return send_file(
        data,
        mimetype="text/csv",
        as_attachment=True,
        download_name=f"hesabaty_{sid}.csv"
    )


# =========================
# فحص تشغيل الموقع
# =========================

@app.get("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )
