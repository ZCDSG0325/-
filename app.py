import os, sys, re, hashlib
from datetime import datetime, date, timedelta

_pylib = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pylib")
if os.path.isdir(_pylib):
    sys.path.insert(0, _pylib)

from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from models import db, HotelSetting, RoomType, Room, Guest, CheckinRecord, User

app = Flask(__name__)
app.secret_key = "hotel-management-secret-key-2024"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# ===== Persistent Data Directory =====
# Use HOTEL_DATA_DIR env var, otherwise default to %APPDATA%/ShangjuHotel/data
_data_dir = os.environ.get("HOTEL_DATA_DIR")
if not _data_dir:
    if sys.platform == "win32":
        _data_dir = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "ShangjuHotel", "data")
    else:
        _data_dir = os.path.join(os.path.expanduser("~"), ".shangju_hotel", "data")
os.makedirs(_data_dir, exist_ok=True)

_db_path = os.path.join(_data_dir, "hotel.db")
# Migrate old database if exists in app directory
_old_db = os.path.join(BASE_DIR, "hotel.db")
if os.path.isfile(_old_db) and not os.path.isfile(_db_path):
    import shutil
    shutil.copy2(_old_db, _db_path)

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + _db_path
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db.init_app(app)

# ===== ID Card Parser =====
ID_CARD_PATTERN = re.compile(r"^(?P<addr>\d{6})(?P<birth>\d{8})\d{3}(?P<gender>[\dXx])$")

def parse_id_card(id_card):
    if not id_card or len(id_card) != 18:
        return None
    m = ID_CARD_PATTERN.match(id_card)
    if not m: return None
    try:
        birthday = datetime.strptime(m.group("birth"), "%Y%m%d").date()
    except ValueError:
        return None
    gender_digit = int(id_card[16])
    gender = "male" if gender_digit % 2 == 1 else "female"
    return {"id_card": id_card, "birthday": birthday, "gender": gender,
            "age": (date.today().year - birthday.year -
                    ((date.today().month, date.today().day) < (birthday.month, birthday.day)))}

def parse_id_card_cn(id_card):
    parsed = parse_id_card(id_card)
    if not parsed: return None
    parsed["gender"] = "\u7537" if parsed["gender"] == "male" else "\u5973"
    return parsed

# ===== Context Processor =====
@app.context_processor
def utility_processor():
    settings = HotelSetting.query.first()
    user_id = session.get("user_id")
    current_user = User.query.get(user_id) if user_id else None
    return {"now": datetime.now, "settings": settings, "current_user": current_user}

# ===== Index / Dashboard =====

# ===== Login Required Decorator =====
def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("user_id"):
            flash("\u8bf7\u5148\u767b\u5f55\u7cfb\u7edf", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

# ===== Auth Routes =====
@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("index"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        if not username or not password:
            flash("\u8bf7\u8f93\u5165\u8d26\u53f7\u548c\u5bc6\u7801", "danger")
            return render_template("login.html")
        user = User.query.filter_by(username=username).first()
        if not user or user.password != hashlib.sha256(password.encode()).hexdigest():
            flash("\u8d26\u53f7\u6216\u5bc6\u7801\u9519\u8bef", "danger")
            return render_template("login.html")
        if not user.is_active:
            flash("\u8d26\u53f7\u5df2\u88ab\u7981\u7528", "danger")
            return render_template("login.html")
        session["user_id"] = user.id
        session["username"] = user.username
        session["real_name"] = user.real_name or user.username
        flash(f"\u6b22\u8fce\u56de\u6765\uff0c{user.real_name or user.username}", "success")
        return redirect(url_for("index"))
    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("index"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        confirm = request.form.get("confirm", "").strip()
        real_name = request.form.get("real_name", "").strip()
        if not username or not password:
            flash("\u8bf7\u586b\u5199\u8d26\u53f7\u548c\u5bc6\u7801", "danger")
            return render_template("register.html")
        if password != confirm:
            flash("\u4e24\u6b21\u5bc6\u7801\u8f93\u5165\u4e0d\u4e00\u81f4", "danger")
            return render_template("register.html")
        if User.query.filter_by(username=username).first():
            flash("\u8d26\u53f7\u5df2\u5b58\u5728", "danger")
            return render_template("register.html")
        user = User(username=username,
                    password=hashlib.sha256(password.encode()).hexdigest(),
                    real_name=real_name, role="\u524d\u53f0")
        db.session.add(user)
        db.session.commit()
        flash("\u6ce8\u518c\u6210\u529f\uff0c\u8bf7\u767b\u5f55", "success")
        return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("\u5df2\u5b89\u5168\u9000\u51fa", "success")
    return redirect(url_for("login"))

@app.route("/")
@login_required
def index():
    stats = {
        "room_types_count": RoomType.query.count(),
        "rooms_count": Room.query.count(),
        "available_rooms": Room.query.filter_by(status="\u7a7a\u95f2").count(),
        "occupied_rooms": Room.query.filter_by(status="\u5165\u4f4f\u4e2d").count(),
        "checked_in_guests": Guest.query.join(CheckinRecord).filter(
            CheckinRecord.status == "\u5728\u4f4f").distinct().count(),
        "today_checkins": CheckinRecord.query.filter(
            db.func.date(CheckinRecord.check_in_time) == date.today()).count(),
        "today_checkouts": CheckinRecord.query.filter(
            db.func.date(CheckinRecord.check_out_time) == date.today()).count(),
        "reserved_rooms": Room.query.filter_by(status="\u5df2\u9884\u8ba2").count(),
        "pending_clean": Room.query.filter_by(status="\u5f85\u6e05\u6d01").count(),
    }
    recent = CheckinRecord.query.filter_by(status="\u5728\u4f4f").order_by(
        CheckinRecord.check_in_time.desc()).limit(10).all()
    counts = db.session.query(Room.status, db.func.count(Room.id)).group_by(Room.status).all()
    labels = [r[0] for r in counts]
    values = [r[1] for r in counts]
    # Revenue stats (last 30 days)
    month_ago = datetime.now() - timedelta(days=30)
    revenue = db.session.query(db.func.sum(CheckinRecord.total_amount)).filter(
        CheckinRecord.status == "\u5df2\u9000\u623f",
        CheckinRecord.check_out_time >= month_ago).scalar() or 0
    return render_template("index.html", stats=stats, recent_checkins=recent,
                           status_labels=labels, status_values=values, revenue=revenue)


# ===== Hotel Settings =====
@app.route("/settings", methods=["GET", "POST"])
@login_required
def hotel_settings():
    s = HotelSetting.query.first()
    if not s:
        s = HotelSetting()
        db.session.add(s)
        db.session.commit()
    if request.method == "POST":
        s.name = request.form.get("name", "").strip()
        s.subtitle = request.form.get("subtitle", "").strip()
        s.icon_class = request.form.get("icon_class", "bi bi-building").strip()
        s.logo_url = request.form.get("logo_url", "").strip()
        db.session.commit()
        flash("\u9152\u5e97\u8bbe\u7f6e\u5df2\u4fdd\u5b58", "success")
        return redirect(url_for("index"))
    return render_template("hotel_settings.html", setting=s)


# ===== Room Types =====
@app.route("/room_types")
@login_required
def room_types():
    types = RoomType.query.order_by(RoomType.id).all()
    return render_template("room_types.html", room_types=types)

@app.route("/room_types/add", methods=["GET", "POST"])
@login_required
def room_type_add():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            flash("\u8bf7\u8f93\u5165\u623f\u578b\u540d\u79f0", "danger")
            return render_template("room_type_form.html")
        if RoomType.query.filter_by(name=name).first():
            flash("\u623f\u578b\u540d\u79f0\u5df2\u5b58\u5728", "danger")
            return render_template("room_type_form.html")
        rt = RoomType(name=name, price=request.form.get("price", 0),
                      capacity=request.form.get("capacity", 2),
                      bed_type=request.form.get("bed_type", "").strip(),
                      area=request.form.get("area", "").strip(),
                      amenities=request.form.get("amenities", "").strip(),
                      description=request.form.get("description", "").strip(),
                      color=request.form.get("color", "#4facfe").strip())
        db.session.add(rt)
        db.session.commit()
        flash(f"\u623f\u578b \"{name}\" \u6dfb\u52a0\u6210\u529f", "success")
        return redirect(url_for("room_types"))
    return render_template("room_type_form.html")

@app.route("/room_types/edit/<int:id>", methods=["GET", "POST"])
@login_required
def room_type_edit(id):
    rt = RoomType.query.get_or_404(id)
    if request.method == "POST":
        rt.name = request.form.get("name", "").strip()
        rt.price = request.form.get("price", 0)
        rt.capacity = request.form.get("capacity", 2)
        rt.bed_type = request.form.get("bed_type", "").strip()
        rt.area = request.form.get("area", "").strip()
        rt.amenities = request.form.get("amenities", "").strip()
        rt.description = request.form.get("description", "").strip()
        rt.color = request.form.get("color", "#4facfe").strip()
        db.session.commit()
        flash("\u623f\u578b\u5df2\u66f4\u65b0", "success")
        return redirect(url_for("room_types"))
    return render_template("room_type_form.html", room_type=rt)

@app.route("/room_types/delete/<int:id>", methods=["POST"])
@login_required
def room_type_delete(id):
    rt = RoomType.query.get_or_404(id)
    if rt.rooms.count() > 0:
        flash(f"\u8be5\u623f\u578b\u4e0b\u8fd8\u6709 {rt.rooms.count()} \u4e2a\u623f\u95f4\uff0c\u65e0\u6cd5\u5220\u9664", "danger")
    else:
        db.session.delete(rt)
        db.session.commit()
        flash("\u623f\u578b\u5df2\u5220\u9664", "success")
    return redirect(url_for("room_types"))


# ===== Rooms =====
@app.route("/rooms")
@login_required
def rooms():
    status_filter = request.args.get("status", "")
    type_filter = request.args.get("type_id", 0, type=int)
    query = Room.query
    if status_filter: query = query.filter_by(status=status_filter)
    if type_filter: query = query.filter_by(room_type_id=type_filter)
    all_rooms = query.order_by(Room.room_number).all()
    room_types = RoomType.query.all()
    return render_template("rooms.html", rooms=all_rooms, room_types=room_types,
                           current_status=status_filter, current_type=type_filter)

@app.route("/rooms/add", methods=["GET", "POST"])
@login_required
def room_add():
    room_types = RoomType.query.all()
    if not room_types:
        flash("\u8bf7\u5148\u6dfb\u52a0\u623f\u578b", "warning")
        return redirect(url_for("room_types"))
    if request.method == "POST":
        room_number = request.form.get("room_number", "").strip()
        if not room_number:
            flash("\u8bf7\u8f93\u5165\u623f\u95f4\u53f7", "danger")
            return render_template("room_form.html", room_types=room_types)
        if Room.query.filter_by(room_number=room_number).first():
            flash("\u623f\u95f4\u53f7\u5df2\u5b58\u5728", "danger")
            return render_template("room_form.html", room_types=room_types)
        r = Room(room_number=room_number,
                 room_type_id=request.form.get("room_type_id", type=int),
                 floor=request.form.get("floor", type=int),
                 status=request.form.get("status", "\u7a7a\u95f2"),
                 description=request.form.get("description", "").strip())
        db.session.add(r)
        db.session.commit()
        flash(f"\u623f\u95f4 \"{room_number}\" \u6dfb\u52a0\u6210\u529f", "success")
        return redirect(url_for("rooms"))
    return render_template("room_form.html", room_types=room_types)

@app.route("/rooms/edit/<int:id>", methods=["GET", "POST"])
@login_required
def room_edit(id):
    r = Room.query.get_or_404(id)
    room_types = RoomType.query.all()
    if request.method == "POST":
        r.room_number = request.form.get("room_number", "").strip()
        r.room_type_id = request.form.get("room_type_id", type=int)
        r.floor = request.form.get("floor", type=int)
        r.status = request.form.get("status", "\u7a7a\u95f2")
        r.description = request.form.get("description", "").strip()
        db.session.commit()
        flash("\u623f\u95f4\u5df2\u66f4\u65b0", "success")
        return redirect(url_for("rooms"))
    return render_template("room_form.html", room=r, room_types=room_types)

@app.route("/rooms/delete/<int:id>", methods=["POST"])
@login_required
def room_delete(id):
    r = Room.query.get_or_404(id)
    if r.checkins.filter(CheckinRecord.status == "\u5728\u4f4f").first():
        flash("\u8be5\u623f\u95f4\u5f53\u524d\u6709\u5ba2\u4eba\u5165\u4f4f\uff0c\u65e0\u6cd5\u5220\u9664", "danger")
    else:
        r.checkins.delete()
        db.session.delete(r)
        db.session.commit()
        flash("\u623f\u95f4\u5df2\u5220\u9664", "success")
    return redirect(url_for("rooms"))

@app.route("/rooms/status/<int:id>", methods=["POST"])
@login_required
def room_change_status(id):
    r = Room.query.get_or_404(id)
    new_status = request.form.get("status", "\u7a7a\u95f2")
    valid = ("\u7a7a\u95f2", "\u5df2\u9884\u8ba2", "\u5165\u4f4f\u4e2d", "\u5df2\u9884\u7ea6", "\u5f85\u6e05\u6d01", "\u7ef4\u4fee\u4e2d")
    if new_status in valid:
        r.status = new_status
        db.session.commit()
        flash(f"\u623f\u95f4 {r.room_number} \u72b6\u6001\u5df2\u66f4\u65b0\u4e3a \"{new_status}\"", "success")
    else:
        flash("\u65e0\u6548\u7684\u72b6\u6001\u503c", "danger")
    return redirect(url_for("rooms"))

# ===== API: Get rooms by type for hierarchical selection =====
@app.route("/api/rooms_by_type/<int:type_id>")
@login_required
def api_rooms_by_type(type_id):
    rooms = Room.query.filter_by(room_type_id=type_id, status="\u7a7a\u95f2").order_by(Room.room_number).all()
    return jsonify([{"id": r.id, "room_number": r.room_number,
                     "price": float(r.room_type.price) if r.room_type else 0}
                    for r in rooms])


# ===== Guests =====
@app.route("/guests")
@login_required
def guests():
    query = Guest.query
    keyword = request.args.get("keyword", "").strip()
    if keyword:
        query = query.filter(db.or_(Guest.name.contains(keyword),
                                     Guest.id_card.contains(keyword),
                                     Guest.phone.contains(keyword)))
    all_guests = query.order_by(Guest.id.desc()).all()
    return render_template("guests.html", guests=all_guests, keyword=keyword)

@app.route("/guests/add", methods=["GET", "POST"])
@login_required
def guest_add():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            flash("\u8bf7\u8f93\u5165\u5ba2\u4eba\u59d3\u540d", "danger")
            return render_template("guest_form.html")
        birthday = None
        bd = request.form.get("birthday", "").strip()
        if bd:
            try: birthday = datetime.strptime(bd, "%Y-%m-%d").date()
            except ValueError: pass
        g = Guest(name=name, id_card=request.form.get("id_card", "").strip(),
                  gender=request.form.get("gender", "").strip(),
                  phone=request.form.get("phone", "").strip(),
                  nationality=request.form.get("nationality", "").strip() or "\u4e2d\u56fd",
                  address=request.form.get("address", "").strip(),
                  birthday=birthday,
                  email=request.form.get("email", "").strip(),
                  remark=request.form.get("remark", "").strip())
        db.session.add(g)
        db.session.commit()
        flash(f"\u5ba2\u4eba \"{name}\" \u4fe1\u606f\u5f55\u5165\u6210\u529f", "success")
        return redirect(url_for("guests"))
    return render_template("guest_form.html")

@app.route("/guests/scan_id", methods=["POST"])
@login_required
def guest_scan_id():
    data = request.get_json()
    id_card = data.get("id_card", "").strip() if data else request.form.get("id_card", "").strip()
    parsed = parse_id_card_cn(id_card)
    if not parsed:
        return jsonify({"success": False, "message": "\u8eab\u4efd\u8bc1\u53f7\u683c\u5f0f\u65e0\u6548"})
    return jsonify({"success": True, "data": {"id_card": parsed["id_card"],
                    "gender": parsed["gender"],
                    "birthday": parsed["birthday"].strftime("%Y-%m-%d"),
                    "age": parsed["age"]}})

@app.route("/guests/edit/<int:id>", methods=["GET", "POST"])
@login_required
def guest_edit(id):
    g = Guest.query.get_or_404(id)
    if request.method == "POST":
        g.name = request.form.get("name", "").strip()
        g.id_card = request.form.get("id_card", "").strip()
        g.gender = request.form.get("gender", "").strip()
        g.phone = request.form.get("phone", "").strip()
        g.nationality = request.form.get("nationality", "").strip() or "\u4e2d\u56fd"
        g.address = request.form.get("address", "").strip()
        birthday_str = request.form.get("birthday", "").strip()
        if birthday_str:
            try: g.birthday = datetime.strptime(birthday_str, "%Y-%m-%d").date()
            except ValueError: pass
        g.email = request.form.get("email", "").strip()
        g.remark = request.form.get("remark", "").strip()
        db.session.commit()
        flash("\u5ba2\u4eba\u4fe1\u606f\u5df2\u66f4\u65b0", "success")
        return redirect(url_for("guests"))
    return render_template("guest_form.html", guest=g)

@app.route("/guests/delete/<int:id>", methods=["POST"])
@login_required
def guest_delete(id):
    g = Guest.query.get_or_404(id)
    if g.checkins.filter(CheckinRecord.status == "\u5728\u4f4f").first():
        flash("\u8be5\u5ba2\u4eba\u5f53\u524d\u5728\u4f4f\uff0c\u65e0\u6cd5\u5220\u9664", "danger")
    else:
        g.checkins.delete()
        db.session.delete(g)
        db.session.commit()
        flash("\u5ba2\u4eba\u5df2\u5220\u9664", "success")
    return redirect(url_for("guests"))


# ===== Checkin =====
@app.route("/checkin", methods=["GET", "POST"])
@login_required
def checkin():
    room_types = RoomType.query.all()
    guests = Guest.query.order_by(Guest.id.desc()).limit(100).all()
    if request.method == "POST":
        guest_id = request.form.get("guest_id", type=int)
        room_id = request.form.get("room_id", type=int)
        guest_count = request.form.get("guest_count", 1, type=int)
        deposit = request.form.get("deposit", 0)
        source = request.form.get("source", "\u524d\u53f0").strip()
        ci_str = request.form.get("check_in_date", "").strip()
        co_str = request.form.get("check_out_date", "").strip()
        remark = request.form.get("remark", "").strip()
        if not guest_id or not room_id:
            flash("\u8bf7\u9009\u62e9\u5ba2\u4eba\u548c\u623f\u95f4", "danger")
            return render_template("checkin.html", room_types=room_types, guests=guests)
        room = Room.query.get(room_id)
        if not room or room.status != "\u7a7a\u95f2":
            flash("\u6240\u9009\u623f\u95f4\u4e0d\u53ef\u7528", "danger")
            return render_template("checkin.html", room_types=room_types, guests=guests)
        try:
            ci_date = datetime.strptime(ci_str, "%Y-%m-%d")
            co_date = datetime.strptime(co_str, "%Y-%m-%d")
        except (ValueError, TypeError):
            flash("\u8bf7\u586b\u5199\u6709\u6548\u7684\u5165\u4f4f\u65e5\u671f\u548c\u79bb\u5e97\u65e5\u671f", "danger")
            return render_template("checkin.html", room_types=room_types, guests=guests)
        if co_date <= ci_date:
            flash("\u79bb\u5e97\u65e5\u671f\u5fc5\u987b\u665a\u4e8e\u5165\u4f4f\u65e5\u671f", "danger")
            return render_template("checkin.html", room_types=room_types, guests=guests)
        nights = (co_date - ci_date).days
        amount = float(room.room_type.price) * nights if room.room_type else 0
        cr = CheckinRecord(guest_id=guest_id, room_id=room_id,
                           check_in_time=ci_date, expected_checkout_time=co_date,
                           deposit=deposit, guest_count=guest_count,
                           total_amount=amount, source=source,
                           status="\u5728\u4f4f", remark=remark)
        room.status = "\u5165\u4f4f\u4e2d"
        db.session.add(cr)
        db.session.commit()
        flash(f"\u5165\u4f4f\u529e\u7406\u6210\u529f\uff01\u623f\u95f4 {room.room_number}\uff0c\u5171 {nights} \u665a", "success")
        return redirect(url_for("index"))
    return render_template("checkin.html", room_types=room_types, guests=guests)


# ===== Checkout =====
@app.route("/checkout/<int:record_id>", methods=["GET", "POST"])
@login_required
def checkout(record_id):
    cr = CheckinRecord.query.get_or_404(record_id)
    if request.method == "POST":
        actual_amount = request.form.get("actual_amount", type=float)
        remark = request.form.get("remark", "").strip()
        cr.check_out_time = datetime.now()
        cr.total_amount = actual_amount or cr.total_amount
        cr.status = "\u5df2\u9000\u623f"
        if remark:
            cr.remark = (cr.remark or "") + " | Checkout: " + remark
        cr.room.status = "\u5f85\u6e05\u6d01"
        db.session.commit()
        flash(f"\u9000\u623f\u6210\u529f \u2014\u2014 {cr.guest.name} \u5df2\u4ece {cr.room.room_number} \u9000\u623f", "success")
        return redirect(url_for("index"))
    return render_template("checkout.html", record=cr)


# ===== Records =====
@app.route("/records")
@login_required
def records():
    status = request.args.get("status", "")
    query = CheckinRecord.query
    if status: query = query.filter_by(status=status)
    all_records = query.order_by(CheckinRecord.check_in_time.desc()).all()
    return render_template("records.html", records=all_records, current_status=status)


# ===== OTA Import =====
OTA_PLATFORMS = {
    "\u643a\u7a0b": {"name": "\u643a\u7a0b", "icon": "bi bi-globe"},
    "\u7f8e\u56e2": {"name": "\u7f8e\u56e2", "icon": "bi bi-shop"},
    "\u6296\u97f3": {"name": "\u6296\u97f3", "icon": "bi bi-music-note-beamed"},
    "\u98de\u732a": {"name": "\u98de\u732a", "icon": "bi bi-airplane"},
}

@app.route("/ota_import", methods=["GET", "POST"])
@login_required
def ota_import():
    room_types = RoomType.query.all()
    all_rooms = Room.query.order_by(Room.room_number).all()
    if request.method == "POST":
        guest_name = request.form.get("guest_name", "").strip()
        guest_phone = request.form.get("guest_phone", "").strip()
        source = request.form.get("source", "").strip()
        room_id = request.form.get("room_id", type=int)
        ci_str = request.form.get("check_in_date", "").strip()
        co_str = request.form.get("check_out_date", "").strip()
        amount = request.form.get("amount", 0)
        remark = request.form.get("remark", "").strip()
        if not guest_name or not room_id or not source:
            flash("\u8bf7\u586b\u5199\u5ba2\u4eba\u59d3\u540d\u3001\u6765\u6e90\u5e73\u53f0\u548c\u623f\u95f4", "danger")
            return render_template("ota_import.html", room_types=room_types,
                                   rooms=all_rooms, platforms=OTA_PLATFORMS)
        room = Room.query.get(room_id)
        if not room:
            flash("\u623f\u95f4\u4e0d\u5b58\u5728", "danger")
            return render_template("ota_import.html", room_types=room_types,
                                   rooms=all_rooms, platforms=OTA_PLATFORMS)
        try:
            ci_date = datetime.strptime(ci_str, "%Y-%m-%d")
            co_date = datetime.strptime(co_str, "%Y-%m-%d") if co_str else ci_date + timedelta(days=1)
        except (ValueError, TypeError):
            flash("\u65e5\u671f\u683c\u5f0f\u65e0\u6548", "danger")
            return render_template("ota_import.html", room_types=room_types,
                                   rooms=all_rooms, platforms=OTA_PLATFORMS)
        # Find or create guest
        guest = Guest.query.filter_by(phone=guest_phone).first()
        if not guest:
            guest = Guest(name=guest_name, phone=guest_phone, source=source)
            db.session.add(guest)
            db.session.flush()
        nights = max((co_date - ci_date).days, 1)
        total = float(amount) if amount else float(room.room_type.price) * nights
        cr = CheckinRecord(guest_id=guest.id, room_id=room_id,
                           check_in_time=ci_date, expected_checkout_time=co_date,
                           total_amount=total, guest_count=1,
                           source=source, status="\u5728\u4f4f", remark=remark)
        room.status = "\u5165\u4f4f\u4e2d"
        if room.status == "\u7a7a\u95f2":
            room.status = "\u5df2\u9884\u7ea6"
        db.session.add(cr)
        db.session.commit()
        flash(f"[{source}] {guest_name} \u5df2\u5bfc\u5165\u5165\u4f4f\uff0c\u623f\u95f4 {room.room_number}", "success")
        return redirect(url_for("records"))
    return render_template("ota_import.html", room_types=room_types,
                           rooms=all_rooms, platforms=OTA_PLATFORMS)


# ===== Statistics =====
@app.route("/statistics")
@login_required
def statistics():
    # Revenue by month (last 6 months)
    six_months_ago = datetime.now() - timedelta(days=180)
    monthly_revenue = db.session.query(
        db.func.strftime("%Y-%m", CheckinRecord.check_out_time).label("month"),
        db.func.sum(CheckinRecord.total_amount).label("revenue"),
        db.func.count(CheckinRecord.id).label("orders")
    ).filter(CheckinRecord.status == "\u5df2\u9000\u623f",
             CheckinRecord.check_out_time >= six_months_ago
    ).group_by("month").order_by("month").all()
    
    # Revenue by source
    source_revenue = db.session.query(
        CheckinRecord.source,
        db.func.sum(CheckinRecord.total_amount).label("revenue"),
        db.func.count(CheckinRecord.id).label("count")
    ).filter(CheckinRecord.status == "\u5df2\u9000\u623f"
    ).group_by(CheckinRecord.source).all()
    
    # Room occupancy by type
    room_type_stats = []
    for rt in RoomType.query.all():
        total = rt.rooms.count()
        occupied = rt.rooms.filter(Room.status == "\u5165\u4f4f\u4e2d").count()
        room_type_stats.append({"name": rt.name, "total": total, "occupied": occupied,
                                "rate": f"{(occupied/total*100) if total > 0 else 0:.0f}%",
                                "color": rt.color})
    
    # Status distribution
    status_counts = db.session.query(
        Room.status, db.func.count(Room.id)
    ).group_by(Room.status).all()
    
    # Monthly checkin counts
    monthly_checkins = db.session.query(
        db.func.strftime("%Y-%m", CheckinRecord.check_in_time).label("month"),
        db.func.count(CheckinRecord.id).label("count")
    ).filter(CheckinRecord.check_in_time >= six_months_ago
    ).group_by("month").order_by("month").all()
    
    return render_template("statistics.html",
                           monthly_revenue=monthly_revenue,
                           source_revenue=source_revenue,
                           room_type_stats=room_type_stats,
                           status_counts=status_counts,
                           monthly_checkins=monthly_checkins,
                           ota_platforms=OTA_PLATFORMS)



@app.route("/export_excel")
@login_required
def export_excel():
    """Export check-in records to Excel."""
    records = CheckinRecord.query.order_by(CheckinRecord.check_in_time.desc()).all()
    
    import io
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "\u5165\u4f4f\u8bb0\u5f55"
    
    # Headers
    headers = ["\u5e8f\u53f7", "\u5ba2\u4eba\u59d3\u540d", "\u8eab\u4efd\u8bc1\u53f7", "\u624b\u673a\u53f7",
               "\u623f\u95f4\u53f7", "\u623f\u578b", "\u6765\u6e90", "\u5165\u4f4f\u65e5\u671f",
               "\u79bb\u5e97\u65e5\u671f", "\u5b9e\u9645\u9000\u623f", "\u4f4f\u51e0\u665a",
               "\u603b\u91d1\u989d", "\u62bc\u91d1", "\u72b6\u6001", "\u767b\u8bb0\u65f6\u95f4"]
    
    # Style
    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_fill = PatternFill(start_color="1a3a5c", end_color="1a3a5c", fill_type="solid")
    thin_border = Border(
        left=Side(style="thin"), right=Side(style="thin"),
        top=Side(style="thin"), bottom=Side(style="thin")
    )
    
    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=h)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")
        cell.border = thin_border
    
    # Data
    for i, rec in enumerate(records, 1):
        nights = ""
        if rec.check_in_time and rec.expected_checkout_time:
            nights = str((rec.expected_checkout_time - rec.check_in_time).days)
        row = [
            i,
            rec.guest.name if rec.guest else "",
            rec.guest.id_card if rec.guest else "",
            rec.guest.phone if rec.guest else "",
            rec.room.room_number if rec.room else "",
            rec.room.room_type.name if rec.room and rec.room.room_type else "",
            rec.source or "\u524d\u53f0",
            rec.check_in_time.strftime("%Y-%m-%d") if rec.check_in_time else "",
            rec.expected_checkout_time.strftime("%Y-%m-%d") if rec.expected_checkout_time else "",
            rec.check_out_time.strftime("%Y-%m-%d %H:%M:%S") if rec.check_out_time else "",
            nights,
            float(rec.total_amount) if rec.total_amount else 0,
            float(rec.deposit) if rec.deposit else 0,
            rec.status,
            rec.created_at.strftime("%Y-%m-%d %H:%M:%S") if rec.created_at else "",
        ]
        for col, val in enumerate(row, 1):
            cell = ws.cell(row=i+1, column=col, value=val)
            cell.border = thin_border
            cell.alignment = Alignment(horizontal="center")
    
    # Auto-width
    for col in ws.columns:
        max_len = 0
        col_letter = col[0].column_letter
        for cell in col:
            if cell.value:
                # Estimate width for Chinese chars
                val_len = sum(2 if ord(c) > 127 else 1 for c in str(cell.value))
                max_len = max(max_len, val_len)
        ws.column_dimensions[col_letter].width = min(max_len + 3, 30)
    
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    
    from flask import send_file
    today_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    return send_file(
        output,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=f"\u5165\u4f4f\u8bb0\u5f55_{today_str}.xlsx"
    )

# ===== Init =====
with app.app_context():
    db.create_all()
    # Create default hotel settings
    if HotelSetting.query.count() == 0:
        db.session.add(HotelSetting(name="\u4e91\u4eab\u9152\u5e97",
                                    subtitle="YunXiang Hotel",
                                    icon_class="bi bi-building"))
        db.session.commit()
    # Create default room types
    if RoomType.query.count() == 0:
        defaults = [
            RoomType(name="\u6807\u51c6\u5355\u4eba\u95f4", price=188.00, capacity=1, bed_type="\u5355\u4eba\u5e8a", area="18m2",
                     amenities="WiFi\u3001\u7535\u89c6\u3001\u7a7a\u8c03\u3001\u70ed\u6c34", color="#4facfe"),
            RoomType(name="\u6807\u51c6\u53cc\u4eba\u95f4", price=258.00, capacity=2, bed_type="\u53cc\u5e8a", area="25m2",
                     amenities="WiFi\u3001\u7535\u89c6\u3001\u7a7a\u8c03\u3001\u70ed\u6c34\u3001\u65e9\u9910", color="#67c23a"),
            RoomType(name="\u5927\u5e8a\u623f", price=298.00, capacity=2, bed_type="\u5927\u5e8a(1.8m)", area="28m2",
                     amenities="WiFi\u3001\u7535\u89c6\u3001\u7a7a\u8c03\u3001\u70ed\u6c34\u3001\u65e9\u9910\u3001\u6c99\u53d1", color="#e6a23c"),
            RoomType(name="\u8c6a\u534e\u5957\u623f", price=588.00, capacity=2, bed_type="\u5927\u5e8a(2.0m)", area="45m2",
                     amenities="WiFi\u3001\u7535\u89c6\u3001\u7a7a\u8c03\u3001\u70ed\u6c34\u3001\u65e9\u9910\u3001\u5ba2\u5385\u3001\u6d74\u7f38\u3001\u8ff7\u4f60\u5427", color="#f56c6c"),
            RoomType(name="\u5bb6\u5ead\u623f", price=398.00, capacity=4, bed_type="\u5927\u5e8a+\u5355\u4eba\u5e8a", area="35m2",
                     amenities="WiFi\u3001\u7535\u89c6\u3001\u7a7a\u8c03\u3001\u70ed\u6c34\u3001\u65e9\u9910\u3001\u513f\u7ae5\u8bbe\u65bd", color="#909399"),
            RoomType(name="\u603b\u7edf\u5957\u623f", price=1688.00, capacity=3, bed_type="\u5927\u5e8a(2.0m)+\u4e66\u623f", area="80m2",
                     amenities="WiFi\u3001\u7535\u89c6\u3001\u7a7a\u8c03\u3001\u70ed\u6c34\u3001\u65e9\u9910\u3001\u5ba2\u5385\u3001\u6d74\u7f38\u3001\u8ff7\u4f60\u5427\u3001\u7ba1\u5bb6\u670d\u52a1", color="#b37feb"),
        ]
        db.session.add_all(defaults)
        db.session.commit()
        type_ids = {t.name: t.id for t in RoomType.query.all()}
        rooms_data = []
        for floor in range(1, 7):
            for num in range(1, 9):
                rn = f"{floor}{num:02d}"
                if num <= 2: rt_name = "\u6807\u51c6\u5355\u4eba\u95f4"
                elif num <= 4: rt_name = "\u6807\u51c6\u53cc\u4eba\u95f4"
                elif num <= 6: rt_name = "\u5927\u5e8a\u623f"
                elif num == 7: rt_name = "\u8c6a\u534e\u5957\u623f"
                else: rt_name = "\u5bb6\u5ead\u623f"
                rooms_data.append(Room(room_number=rn, room_type_id=type_ids[rt_name],
                                       floor=floor, status="\u7a7a\u95f2"))
        rooms_data.append(Room(room_number="801", room_type_id=type_ids["\u603b\u7edf\u5957\u623f"],
                               floor=8, status="\u7a7a\u95f2"))
        db.session.add_all(rooms_data)
        db.session.commit()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)

