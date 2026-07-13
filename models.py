from datetime import datetime, date
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class HotelSetting(db.Model):
    __tablename__ = "hotel_settings"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), default="云享酒店", comment="酒店名称")
    subtitle = db.Column(db.String(100), default="YunXiang Hotel", comment="副标题")
    icon_class = db.Column(db.String(50), default="bi bi-building", comment="图标CSS类")
    logo_url = db.Column(db.String(200), comment="Logo图片URL")
    created_at = db.Column(db.DateTime, default=datetime.now)


class RoomType(db.Model):
    __tablename__ = "room_types"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(50), nullable=False, unique=True, comment="房型名称")
    price = db.Column(db.Numeric(10, 2), nullable=False, comment="标准价格")
    capacity = db.Column(db.Integer, nullable=False, default=2, comment="可住人数")
    bed_type = db.Column(db.String(50), default="大床", comment="床型")
    area = db.Column(db.String(20), comment="房间面积")
    amenities = db.Column(db.Text, comment="配套设施")
    description = db.Column(db.Text, comment="房型描述")
    color = db.Column(db.String(20), default="#4facfe", comment="房型颜色标记")
    created_at = db.Column(db.DateTime, default=datetime.now)

    rooms = db.relationship("Room", backref="room_type", lazy="dynamic")

    def __repr__(self):
        return f"<RoomType {self.name}>"


class Room(db.Model):
    __tablename__ = "rooms"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    room_number = db.Column(db.String(10), unique=True, nullable=False, comment="房间号")
    room_type_id = db.Column(db.Integer, db.ForeignKey("room_types.id"), nullable=False, comment="房型ID")
    floor = db.Column(db.Integer, comment="所在楼层")
    status = db.Column(db.String(20), nullable=False, default="空闲",
                       comment="房间状态: 空闲/已预订/入住中/已预约/待清洁/维修中")
    description = db.Column(db.Text, comment="房间备注")
    created_at = db.Column(db.DateTime, default=datetime.now)

    checkins = db.relationship("CheckinRecord", backref="room", lazy="dynamic")

    def __repr__(self):
        return f"<Room {self.room_number}>"


class Guest(db.Model):
    __tablename__ = "guests"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(50), nullable=False, comment="姓名")
    id_card = db.Column(db.String(18), comment="身份证号")
    gender = db.Column(db.String(10), comment="性别")
    nationality = db.Column(db.String(50), default="中国", comment="国籍")
    phone = db.Column(db.String(20), comment="手机号码")
    address = db.Column(db.Text, comment="住址")
    birthday = db.Column(db.Date, comment="出生日期")
    email = db.Column(db.String(100), comment="电子邮箱")
    remark = db.Column(db.Text, comment="备注")
    created_at = db.Column(db.DateTime, default=datetime.now)

    checkins = db.relationship("CheckinRecord", backref="guest", lazy="dynamic")

    def __repr__(self):
        return f"<Guest {self.name}>"

    @property
    def age(self):
        if self.birthday:
            today = date.today()
            return today.year - self.birthday.year - (
                    (today.month, today.day) < (self.birthday.month, self.birthday.day)
            )
        return None


class CheckinRecord(db.Model):
    __tablename__ = "checkin_records"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    guest_id = db.Column(db.Integer, db.ForeignKey("guests.id"), nullable=False)
    room_id = db.Column(db.Integer, db.ForeignKey("rooms.id"), nullable=False)
    check_in_time = db.Column(db.DateTime, nullable=False, default=datetime.now, comment="入住时间")
    expected_checkout_time = db.Column(db.DateTime, comment="预期退房时间")
    check_out_time = db.Column(db.DateTime, comment="实际退房时间")
    total_amount = db.Column(db.Numeric(10, 2), comment="总金额")
    deposit = db.Column(db.Numeric(10, 2), default=0.00, comment="押金")
    guest_count = db.Column(db.Integer, default=1, comment="入住人数")
    source = db.Column(db.String(20), default="前台", comment="来源: 前台/携程/美团/抖音/飞猪")
    status = db.Column(db.String(20), nullable=False, default="在住",
                       comment="记录状态: 在住/已退房/已取消")
    remark = db.Column(db.Text, comment="备注")
    created_at = db.Column(db.DateTime, default=datetime.now)

    def __repr__(self):
        return f"<CheckinRecord {self.id}: {self.guest.name} -> {self.room.room_number}>"


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    username = db.Column(db.String(50), unique=True, nullable=False, comment="账号")
    password = db.Column(db.String(200), nullable=False, comment="密码")
    real_name = db.Column(db.String(50), comment="真实姓名")
    role = db.Column(db.String(20), default="前台", comment="角色: 前台/管理员")
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.now)

    def __repr__(self):
        return f"<User {self.username}>"
