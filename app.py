
from flask import Flask, render_template, request, redirect, url_for, session, flash
import mysql.connector
from mysql.connector import IntegrityError
from datetime import datetime, timedelta
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "change-this-secret-key"
DATABASE = "taxi_booking.db"



# MySQL database connection

class DatabaseConnection:

    def __init__(self):
        self.connection = mysql.connector.connect(
    host="localhost",
    user="root",
    password="knoxgod#123@",
    database="taxi_booking"
)

    def execute(self, sql, parameters=()):
        cursor = self.connection.cursor(dictionary=True)

        # Convert SQLite-style placeholders to MySQL placeholders.
        sql = sql.replace("?", "%s")

        cursor.execute(sql, parameters)
        return cursor

    def commit(self):
        self.connection.commit()

    def close(self):
        self.connection.close()


def get_db():
    return DatabaseConnection()



def login_required(role=None):
    def decorator(function):
        @wraps(function)
        def wrapper(*args, **kwargs):
            if "user_id" not in session:
                flash("Please log in first.")
                return redirect(url_for("login"))

            if role and session.get("role") != role:
                flash("You do not have permission to access that page.")
                return redirect(url_for("dashboard"))

            return function(*args, **kwargs)
        return wrapper
    return decorator



def initialise_database():
    db = get_db()

    db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(150) NOT NULL,
            email VARCHAR(255) UNIQUE NOT NULL,
            phone VARCHAR(30),
            address VARCHAR(255),
            password VARCHAR(255) NOT NULL,
            role VARCHAR(20) NOT NULL
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            id INT AUTO_INCREMENT PRIMARY KEY,
            customer_id INT NOT NULL,
            driver_id INT NULL,
            pickup VARCHAR(255) NOT NULL,
            destination VARCHAR(255) NOT NULL,
            start_at VARCHAR(16) NOT NULL,
            end_at VARCHAR(16) NOT NULL,
            status VARCHAR(30) NOT NULL DEFAULT 'Pending',

            FOREIGN KEY (customer_id) REFERENCES users(id),
            FOREIGN KEY (driver_id) REFERENCES users(id)
        )
    """)

    demo_accounts = [
        (
            "System Administrator",
            "admin@ridego.com",
            "0000000000",
            "RideGo Office",
            "admin123",
            "admin"
        ),
        (
            "Demo Driver",
            "driver@ridego.com",
            "9800000000",
            "Kathmandu",
            "driver123",
            "driver"
        )
    ]

    for name, email, phone, address, password, role in demo_accounts:

        existing = db.execute(
            "SELECT id FROM users WHERE email = ?",
            (email,)
        ).fetchone()

        if not existing:
            db.execute("""
                INSERT INTO users
                (name, email, phone, address, password, role)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                name,
                email,
                phone,
                address,
                generate_password_hash(password),
                role
            ))

    db.commit()
    db.close()

    db = get_db()

    db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT,
            address TEXT,
            password TEXT NOT NULL,
            role TEXT NOT NULL
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            driver_id INTEGER,
            pickup TEXT NOT NULL,
            destination TEXT NOT NULL,
            start_at TEXT NOT NULL,
            end_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending',
            FOREIGN KEY(customer_id) REFERENCES users(id),
            FOREIGN KEY(driver_id) REFERENCES users(id)
        )
    """)

    demo_accounts = [
        ("System Administrator", "admin@ridego.com", "0000000000",
         "RideGo Office", "admin123", "admin"),
        ("Demo Driver", "driver@ridego.com", "9800000000",
         "Kathmandu", "driver123", "driver")
    ]

    for name, email, phone, address, password, role in demo_accounts:
        exists = db.execute(
            "SELECT id FROM users WHERE email = ?", (email,)
        ).fetchone()

        if not exists:
            db.execute("""
                INSERT INTO users
                (name, email, phone, address, password, role)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (name, email, phone, address,
                  generate_password_hash(password), role))

    db.commit()
    db.close()


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        phone = request.form["phone"].strip()
        address = request.form["address"].strip()
        password = request.form["password"]

        if not all([name, email, phone, address, password]):
            flash("Please complete all fields.")
            return redirect(url_for("register"))

        db = get_db()
        try:
            db.execute("""
                INSERT INTO users
                (name, email, phone, address, password, role)
                VALUES (?, ?, ?, ?, ?, 'customer')
            """, (name, email, phone, address,
                  generate_password_hash(password)))
            db.commit()
            flash("Account created. Please log in.")
            return redirect(url_for("login"))
        except IntegrityError:
            flash("That email address is already registered.")
        finally:
            db.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        db = get_db()
        user = db.execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()
        db.close()

        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["role"] = user["role"]
            return redirect(url_for("dashboard"))

        flash("Incorrect email or password.")

    return render_template("login.html")


@app.route("/dashboard")
@login_required()
def dashboard():
    role = session["role"]

    if role == "customer":
        return redirect(url_for("customer_dashboard"))
    if role == "driver":
        return redirect(url_for("driver_dashboard"))
    if role == "admin":
        return redirect(url_for("admin_dashboard"))

    return redirect(url_for("home"))


@app.route("/customer")
@login_required("customer")
def customer_dashboard():
    db = get_db()
    bookings = db.execute("""
        SELECT bookings.*, users.name AS driver_name
        FROM bookings
        LEFT JOIN users ON bookings.driver_id = users.id
        WHERE bookings.customer_id = ?
        ORDER BY bookings.start_at DESC
    """, (session["user_id"],)).fetchall()
    db.close()

    return render_template("customer.html", bookings=bookings)


@app.route("/book", methods=["GET", "POST"])
@login_required("customer")
def book_taxi():
    if request.method == "POST":
        pickup = request.form["pickup"].strip()
        destination = request.form["destination"].strip()
        date = request.form["date"]
        time = request.form["time"]

        try:
            start = datetime.strptime(
                date + " " + time, "%Y-%m-%d %H:%M"
            )
            end = start + timedelta(hours=1)

            if start <= datetime.now():
                flash("Please choose a future date and time.")
                return redirect(url_for("book_taxi"))

            if not pickup or not destination:
                flash("Enter both pickup and destination.")
                return redirect(url_for("book_taxi"))

        except ValueError:
            flash("Please enter a valid date and time.")
            return redirect(url_for("book_taxi"))

        db = get_db()
        db.execute("""
            INSERT INTO bookings
            (customer_id, pickup, destination, start_at, end_at, status)
            VALUES (?, ?, ?, ?, ?, 'Pending')
        """, (
            session["user_id"], pickup, destination,
            start.strftime("%Y-%m-%d %H:%M"),
            end.strftime("%Y-%m-%d %H:%M")
        ))
        db.commit()
        db.close()

        flash("Taxi booking created successfully.")
        return redirect(url_for("customer_dashboard"))

    return render_template("booking_form.html")


@app.route("/booking/<int:booking_id>/edit", methods=["GET", "POST"])
@login_required("customer")
def edit_booking(booking_id):
    db = get_db()
    booking = db.execute("""
        SELECT * FROM bookings
        WHERE id = ? AND customer_id = ?
    """, (booking_id, session["user_id"])).fetchone()

    if not booking or booking["status"] != "Pending":
        db.close()
        flash("Only your pending bookings can be updated.")
        return redirect(url_for("customer_dashboard"))

    if request.method == "POST":
        pickup = request.form["pickup"].strip()
        destination = request.form["destination"].strip()

        try:
            start = datetime.strptime(
                request.form["date"] + " " + request.form["time"],
                "%Y-%m-%d %H:%M"
            )
            if start <= datetime.now() or not pickup or not destination:
                raise ValueError()

            end = start + timedelta(hours=1)
        except ValueError:
            db.close()
            flash("Enter valid locations and a future date and time.")
            return redirect(url_for("edit_booking", booking_id=booking_id))

        db.execute("""
            UPDATE bookings
            SET pickup = ?, destination = ?, start_at = ?, end_at = ?
            WHERE id = ? AND customer_id = ?
        """, (
            pickup, destination,
            start.strftime("%Y-%m-%d %H:%M"),
            end.strftime("%Y-%m-%d %H:%M"),
            booking_id, session["user_id"]
        ))
        db.commit()
        db.close()
        flash("Booking updated.")
        return redirect(url_for("customer_dashboard"))

    db.close()
    return render_template("booking_form.html", booking=booking)


@app.route("/booking/<int:booking_id>/cancel", methods=["POST"])
@login_required("customer")
def cancel_booking(booking_id):
    db = get_db()
    db.execute("""
        UPDATE bookings SET status = 'Cancelled'
        WHERE id = ? AND customer_id = ?
        AND status != 'Cancelled'
    """, (booking_id, session["user_id"]))
    db.commit()
    db.close()

    flash("Booking cancelled.")
    return redirect(url_for("customer_dashboard"))


@app.route("/driver")
@login_required("driver")
def driver_dashboard():
    db = get_db()
    trips = db.execute("""
        SELECT bookings.*, users.name AS customer_name,
               users.phone AS customer_phone
        FROM bookings
        JOIN users ON bookings.customer_id = users.id
        WHERE bookings.driver_id = ?
        AND bookings.status = 'Assigned'
        ORDER BY bookings.start_at
    """, (session["user_id"],)).fetchall()
    db.close()

    return render_template("driver.html", trips=trips)


@app.route("/admin")
@login_required("admin")
def admin_dashboard():
    db = get_db()
    bookings = db.execute("""
        SELECT bookings.*, customers.name AS customer_name,
               drivers.name AS driver_name
        FROM bookings
        JOIN users AS customers ON bookings.customer_id = customers.id
        LEFT JOIN users AS drivers ON bookings.driver_id = drivers.id
        ORDER BY bookings.start_at DESC
    """).fetchall()

    drivers = db.execute("""
        SELECT id, name, email FROM users
        WHERE role = 'driver'
        ORDER BY name
    """).fetchall()
    db.close()

    return render_template(
        "admin.html", bookings=bookings, drivers=drivers
    )


@app.route("/admin/add-driver", methods=["POST"])
@login_required("admin")
def add_driver():
    name = request.form["name"].strip()
    email = request.form["email"].strip().lower()
    phone = request.form["phone"].strip()
    password = request.form["password"]

    if not all([name, email, phone, password]):
        flash("Complete all driver details.")
        return redirect(url_for("admin_dashboard"))

    db = get_db()
    try:
        db.execute("""
            INSERT INTO users (name, email, phone, password, role)
            VALUES (?, ?, ?, ?, 'driver')
        """, (name, email, phone, generate_password_hash(password)))
        db.commit()
        flash("New driver account created.")
    except sqlite3.IntegrityError:
        flash("That email address is already registered.")
    finally:
        db.close()

    return redirect(url_for("admin_dashboard"))


@app.route("/admin/assign/<int:booking_id>", methods=["POST"])
@login_required("admin")
def assign_driver(booking_id):
    driver_id = request.form.get("driver_id", type=int)

    db = get_db()
    booking = db.execute("""
        SELECT * FROM bookings WHERE id = ?
    """, (booking_id,)).fetchone()

    driver = db.execute("""
        SELECT id FROM users WHERE id = ? AND role = 'driver'
    """, (driver_id,)).fetchone() if driver_id else None

    if not booking or booking["status"] == "Cancelled" or not driver:
        db.close()
        flash("Invalid booking or driver.")
        return redirect(url_for("admin_dashboard"))

    conflict = db.execute("""
        SELECT id FROM bookings
        WHERE driver_id = ?
        AND status = 'Assigned'
        AND NOT (end_at <= ? OR start_at >= ?)
    """, (
        driver_id, booking["start_at"], booking["end_at"]
    )).fetchone()

    if conflict:
        db.close()
        flash("This driver already has a booking at that time.")
        return redirect(url_for("admin_dashboard"))

    db.execute("""
        UPDATE bookings
        SET driver_id = ?, status = 'Assigned'
        WHERE id = ?
    """, (driver_id, booking_id))

    db.commit()
    db.close()

    flash("Driver assigned successfully.")
    return redirect(url_for("admin_dashboard"))


@app.route("/logout")
def logout():
    session.clear()
    flash("You have logged out.")
    return redirect(url_for("home"))


if __name__ == "__main__":
    initialise_database()
    app.run(debug=True)
