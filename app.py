from flask import Flask, render_template, request, redirect, url_for, session, jsonify
import pymysql
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
import re
import os
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "supersecretkey123"

# Folder to save uploaded images
UPLOAD_FOLDER = "static/uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# --------------------------
# Database helper
# --------------------------
def get_db_connection():
    try:
        return pymysql.connect(
            host="ballast.proxy.rlwy.net",
            user="root",
            password="jiDddPNoPEWhDHltetqMMULgJXmHUMPa",
            database="railway",
            port=49335,
            cursorclass=pymysql.cursors.DictCursor
        )
    except Exception as e:
        print("Database connection failed:", e)
        return None

# ===== Home Page =====
@app.route("/")
def index():
    db = get_db_connection()
    cursor = db.cursor()
    cursor.execute("""
        SELECT clinic_name, profile_image, address, doctor_name, specialization, phone_number, email
        FROM clinic_table
        ORDER BY created_at DESC
    """)
    clinics = cursor.fetchall()
    db.close()
    return render_template("index.html", clinics=clinics)



# ===== User Register =====
@app.route("/user/register", methods=["GET", "POST"])
def user_register():
    if request.method == "POST":
        name = request.form.get("name")
        email = request.form.get("email")
        password = request.form.get("password")
        confirm_password = request.form.get("confirm_password")

        if password != confirm_password:
            return "<script>alert('Passwords do not match!');window.location.href='/user/register';</script>"

        db = get_db_connection()
        if not db:
            return "<script>alert('Database connection failed!');window.location.href='/user/register';</script>"

        try:
            cursor = db.cursor()
            cursor.execute("SELECT id FROM users_table WHERE email=%s", (email,))
            if cursor.fetchone():
                db.close()
                return "<script>alert('Email already exists!');window.location.href='/user/register';</script>"

            hashed_password = generate_password_hash(password)
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            sql = "INSERT INTO users_table (name,email,password,created_at,updated_at) VALUES (%s,%s,%s,%s,%s)"
            cursor.execute(sql, (name,email,hashed_password,now,now))
            db.commit()
            db.close()
            return "<script>alert('Account registered successfully!');window.location.href='/user/login';</script>"
        except Exception as e:
            db.close()
            return f"<script>alert('Error: {e}');window.location.href='/user/register';</script>"
    return render_template("user_register.html")

# ===== User Login =====
@app.route("/user/login", methods=["GET","POST"])
def user_login():
    if request.method=="POST":
        email = request.form.get("email")
        password = request.form.get("password")

        db = get_db_connection()
        if not db:
            return "<script>alert('Database connection failed!');window.location.href='/user/login';</script>"

        cursor = db.cursor()
        cursor.execute("SELECT id,name,password FROM users_table WHERE email=%s",(email,))
        user = cursor.fetchone()
        db.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            return f"<script>alert('Login successful! Welcome, {user['name']}');window.location.href='/user/dashboard';</script>"
        return "<script>alert('Invalid email or password!');window.location.href='/user/login';</script>"
    return render_template("user_login.html")

# ===== User Dashboard =====
@app.route("/user/dashboard")
def user_dashboard():
    user_id = session.get('user_id')
    if not user_id:
        return redirect('/login')

    db = get_db_connection()
    cursor = db.cursor(pymysql.cursors.DictCursor)

    # ======================
    # FETCH ALL CLINICS
    # ======================
    cursor.execute("""
        SELECT id, clinic_name, profile_image, address, specialization, phone_number, email
        FROM clinic_table
        ORDER BY created_at DESC
    """)
    clinics = cursor.fetchall()

    # ======================
    # FETCH FEEDBACK FOR EACH CLINIC
    # ======================
    for clinic in clinics:
        cursor.execute("""
            SELECT f.rating, f.comment, u.name AS user_name, f.created_at
            FROM feedback_table f
            JOIN users_table u ON f.user_id = u.id
            WHERE f.clinic_id = %s
            ORDER BY f.created_at DESC
        """, (clinic['id'],))
        feedback_list = cursor.fetchall()
        clinic['feedback_list'] = feedback_list

        if feedback_list:
            avg_rating = sum(f['rating'] for f in feedback_list) / len(feedback_list)
            clinic['avg_rating'] = round(avg_rating, 1)
        else:
            clinic['avg_rating'] = 0

    # ======================
    # FETCH USER INFO
    # ======================
    cursor.execute("SELECT id, name, email FROM users_table WHERE id = %s", (user_id,))
    user = cursor.fetchone()

    # ======================
    # FETCH USER APPOINTMENTS
    # ======================
    cursor.execute("""
        SELECT 
            a.id,
            a.appointment_date,
            a.appointment_time,
            a.patient_name,
            a.patient_age,
            a.guardian,
            a.contact_number,
            a.status,
            c.clinic_name,
            c.address,
            c.profile_image
        FROM appointment_table a
        JOIN clinic_table c ON a.clinic_id = c.id
        WHERE a.user_id = %s
        ORDER BY a.appointment_date DESC
    """, (user_id,))
    appointments = cursor.fetchall()

    db.close()

    # Render all in dashboard
    return render_template(
        "user_dashboard.html",
        clinics=clinics,
        user=user,
        appointments=appointments
    )


# ===== Get Feedback for a Clinic =====
@app.route('/clinic/<int:clinic_id>/feedbacks')
def get_clinic_feedbacks(clinic_id):
    db = get_db_connection()
    cursor = db.cursor()
    cursor.execute("""
        SELECT f.rating, f.comment, f.created_at, u.name AS user_name
        FROM feedback_table f
        JOIN users_table u ON f.user_id = u.id
        WHERE f.clinic_id = %s
        ORDER BY f.created_at DESC
    """, (clinic_id,))
    feedbacks = cursor.fetchall()
    db.close()
    return jsonify(feedbacks)

# ===== Clinic Register =====
@app.route("/clinic/register", methods=["GET","POST"])
def clinic_register():
    if request.method=="POST":
        clinic_name = request.form.get("clinic_name").strip()
        email = request.form.get("email").strip()
        phone = request.form.get("phone").strip()
        password = request.form.get("password")
        confirm_password = request.form.get("confirm_password")

        if password != confirm_password:
            return "<script>alert('Passwords do not match!');window.history.back();</script>"
        if not re.fullmatch(r"09\d{9}", phone):
            return "<script>alert('Invalid phone number! Must be 11 digits starting with 09.');window.history.back();</script>"

        hashed_password = generate_password_hash(password)
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        db = get_db_connection()
        if not db:
            return "<script>alert('Database connection failed!');window.history.back();</script>"
        try:
            cursor = db.cursor()
            cursor.execute("SELECT id FROM clinic_table WHERE email=%s",(email,))
            if cursor.fetchone():
                db.close()
                return "<script>alert('Email already exists!');window.history.back();</script>"

            sql = "INSERT INTO clinic_table (clinic_name,email,password,created_at,updated_at,phone_number) VALUES (%s,%s,%s,%s,%s,%s)"
            cursor.execute(sql, (clinic_name,email,hashed_password,now,now,phone))
            db.commit()
            db.close()
            return "<script>alert('Clinic registered successfully!');window.location.href='/clinic/login';</script>"
        except Exception as e:
            db.close()
            return f"<script>alert('Error: {e}');window.history.back();</script>"
    return render_template("clinic_register.html")

# ===== Clinic Login =====
@app.route("/clinic/login", methods=["GET","POST"])
def clinic_login():
    if request.method=="POST":
        email = request.form.get("email")
        password = request.form.get("password")

        db = get_db_connection()
        if not db:
            return "<script>alert('Database connection failed!');window.location.href='/clinic/login';</script>"

        cursor = db.cursor()
        cursor.execute("SELECT * FROM clinic_table WHERE email=%s",(email,))
        clinic = cursor.fetchone()
        db.close()

        if clinic and check_password_hash(clinic["password"], password):
            session.update({
                "clinic_id": clinic["id"],
                "clinic_email": clinic["email"],
                "clinic_name": clinic.get("clinic_name",""),
                "clinic_phone": clinic.get("phone_number",""),
                "profile_image": clinic.get("profile_image","/static/img/no-image.png"),
                "address": clinic.get("address",""),
                "doctor_name": clinic.get("doctor_name",""),
                "specialization": clinic.get("specialization","")
            })
            return f"<script>alert('Login successful! Welcome, {clinic['clinic_name']}');window.location.href='/clinic/dashboard';</script>"
        return "<script>alert('Invalid email or password!');window.location.href='/clinic/login';</script>"
    return render_template("clinic_login.html")

from datetime import datetime, date, timedelta

# ===== Clinic Dashboard =====


@app.route("/clinic/dashboard")
def clinic_dashboard():
    if "clinic_id" not in session:
        return redirect("/clinic/login")

    db = get_db_connection()
    cursor = db.cursor(pymysql.cursors.DictCursor)

    # Fetch clinic info
    cursor.execute("SELECT * FROM clinic_table WHERE id=%s", (session["clinic_id"],))
    clinic = cursor.fetchone()
    if not clinic:
        db.close()
        return "<script>alert('Clinic not found!');window.location.href='/clinic/login';</script>"

    profile_image = clinic.get("profile_image") or "/static/img/no-image.png"

    # --- Stats: Patients Today & Tomorrow ---
    today = date.today()
    tomorrow = today + timedelta(days=1)

    cursor.execute("""
        SELECT COUNT(*) AS count
        FROM appointment_table
        WHERE clinic_id=%s AND appointment_date=%s AND status=%s
    """, (session["clinic_id"], today, "accepted"))
    today_count = cursor.fetchone()["count"]

    cursor.execute("""
        SELECT COUNT(*) AS count
        FROM appointment_table
        WHERE clinic_id=%s AND appointment_date=%s AND status=%s
    """, (session["clinic_id"], tomorrow, "accepted"))
    tomorrow_count = cursor.fetchone()["count"]

    # Fetch pending appointments
    cursor.execute("""
        SELECT id, patient_name, patient_age, guardian, contact_number,
               appointment_date, appointment_time, status, created_at
        FROM appointment_table
        WHERE clinic_id=%s AND status=%s
        ORDER BY appointment_date, appointment_time
    """, (session["clinic_id"], "pending"))
    pending_appointments = cursor.fetchall()

    # Fetch accepted appointments
    cursor.execute("""
        SELECT id, patient_name, patient_age, guardian, contact_number,
               appointment_date, appointment_time, status, created_at
        FROM appointment_table
        WHERE clinic_id=%s AND status=%s
        ORDER BY appointment_date, appointment_time
    """, (session["clinic_id"], "accepted"))
    accepted_appointments = cursor.fetchall()

    # Fetch declined appointments
    cursor.execute("""
        SELECT id, patient_name, patient_age, guardian, contact_number,
               appointment_date, appointment_time, status, created_at
        FROM appointment_table
        WHERE clinic_id=%s AND status=%s
        ORDER BY appointment_date, appointment_time
    """, (session["clinic_id"], "declined"))
    declined_appointments = cursor.fetchall()

    # Fetch DONE appointments (records)
    cursor.execute("""
        SELECT id, patient_name, patient_age, guardian, contact_number,
               appointment_date, appointment_time, status, created_at
        FROM appointment_table
        WHERE clinic_id=%s AND status=%s
        ORDER BY appointment_date DESC, appointment_time DESC
    """, (session["clinic_id"], "Done"))
    done_appointments = cursor.fetchall()

    # Fetch feedback for this clinic
    cursor.execute("""
        SELECT fb.id, u.name AS patient_name, fb.rating, fb.comment AS feedback_text, fb.created_at AS date_submitted
        FROM feedback_table fb
        JOIN users_table u ON fb.user_id = u.id
        WHERE fb.clinic_id = %s
        ORDER BY fb.created_at DESC
    """, (session["clinic_id"],))
    feedback_list = cursor.fetchall()

    # Calculate average rating and feedback count
    if feedback_list:
        total_rating = sum(fb['rating'] for fb in feedback_list)
        feedback_count = len(feedback_list)
        average_rating = round(total_rating / feedback_count, 1)
    else:
        average_rating = None
        feedback_count = 0

    db.close()

    return render_template("clinic_dashboard.html",
        clinic_name=clinic.get("clinic_name",""),
        clinic_email=clinic.get("email",""),
        clinic_phone=clinic.get("phone_number",""),
        profile_image=profile_image,
        doctor_name=clinic.get("doctor_name",""),
        specialization=clinic.get("specialization",""),
        address=clinic.get("address",""),
        today_count=today_count,
        tomorrow_count=tomorrow_count,
        pending_appointments=pending_appointments,
        accepted_appointments=accepted_appointments,
        declined_appointments=declined_appointments,
        done_appointments=done_appointments,
        feedback_list=feedback_list,
        average_rating=average_rating,  # ✅ Overall average
        feedback_count=feedback_count   # ✅ Total number of feedbacks
    )



from datetime import datetime

# Example: format a time string or datetime object
@app.template_filter('datetimeformat')
def datetimeformat(value, format="%I:%M %p"):
    """
    Converts a time or datetime string into a formatted time.
    Default format: '03:30 PM'
    """
    if isinstance(value, str):
        try:
            # try parsing time like "14:30:00"
            dt = datetime.strptime(value, "%H:%M:%S")
        except ValueError:
            return value  # return original if parsing fails
    elif isinstance(value, datetime):
        dt = value
    else:
        return value
    return dt.strftime(format)


# ===== Clinic Profile Update =====
@app.route("/clinic/update_profile", methods=["POST"])
def update_profile():
    if "clinic_id" not in session:
        return jsonify({"success": False, "message": "Not logged in"}), 401

    clinic_id = session["clinic_id"]

    clinic_name = request.form.get("clinic_name","").strip()
    clinic_email = request.form.get("clinic_email","").strip()
    phone = request.form.get("phone","").strip()
    address = request.form.get("address","").strip()
    doctor_name = request.form.get("doctor_name","").strip()
    specialization = request.form.get("specialization","").strip()

    # ===== Email Validation =====
    email_pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    if not re.match(email_pattern, clinic_email):
        return jsonify({"success": False, "message": "Invalid email address"}), 400

    # ===== Phone Validation =====
    if not re.fullmatch(r"09\d{9}", phone):
        return jsonify({"success": False, "message": "Phone number must be 11 digits starting with 09"}), 400

    # ===== Check for unique email =====
    db = get_db_connection()
    cursor = db.cursor()
    cursor.execute("SELECT id FROM clinic_table WHERE email=%s AND id!=%s", (clinic_email, clinic_id))
    if cursor.fetchone():
        db.close()
        return jsonify({"success": False, "message": "Email already exists"}), 400

    # ===== Profile Image =====
    profile_image_file = request.files.get("profile_image")
    profile_image_path = session.get("profile_image","/static/img/no-image.png")
    if profile_image_file:
        filename = secure_filename(profile_image_file.filename)
        save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        profile_image_file.save(save_path)
        profile_image_path = "/" + save_path.replace("\\","/")  # path for Flask template

    try:
        sql = """
        UPDATE clinic_table
        SET clinic_name=%s, email=%s, phone_number=%s,
            address=%s, doctor_name=%s, specialization=%s, profile_image=%s,
            updated_at=NOW()
        WHERE id=%s
        """
        cursor.execute(sql,(clinic_name, clinic_email, phone, address, doctor_name, specialization, profile_image_path, clinic_id))
        db.commit()
        db.close()

        # update session
        session.update({
            "clinic_name": clinic_name,
            "clinic_email": clinic_email,
            "clinic_phone": phone,
            "address": address,
            "doctor_name": doctor_name,
            "specialization": specialization,
            "profile_image": profile_image_path
        })
        return jsonify({"success": True, "profile_image": profile_image_path})

    except Exception as e:
        db.close()
        return jsonify({"success": False, "message": str(e)})
@app.route('/appointments/book', methods=['POST'])
def book_appointment():
    try:
        user_id = request.form['user_id']
        clinic_id = request.form['clinic_id']
        appointment_date = request.form['appointment_date']
        appointment_time = request.form['appointment_time']
        patient_name = request.form['patient_name']
        patient_age = request.form['patient_age']
        guardian = request.form.get('guardian', '')
        contact_number = request.form['contact_number']

        db = get_db_connection()
        cursor = db.cursor(pymysql.cursors.DictCursor)

        # Insert appointment
        sql = """
            INSERT INTO appointment_table
            (user_id, clinic_id, appointment_date, appointment_time, status, patient_name, patient_age, guardian, contact_number, created_at, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        now = datetime.now()
        cursor.execute(sql, (user_id, clinic_id, appointment_date, appointment_time, 'Pending', patient_name, patient_age, guardian, contact_number, now, now))
        db.commit()

        # Get the inserted appointment_id
        appointment_id = cursor.lastrowid

        # Get clinic name for the notification message
        cursor.execute("SELECT clinic_name FROM clinic_table WHERE id=%s", (clinic_id,))
        clinic = cursor.fetchone()
        clinic_name = clinic['clinic_name'] if clinic else "the clinic"

        # Determine notification message based on appointment status
        notification_message = f"Your appointment with {clinic_name} is pending. Please wait for confirmation."

        # Insert notification
        cursor.execute("""
            INSERT INTO notifications (user_id, clinic_id, appointment_id, message, status, created_at)
            VALUES (%s, %s, %s, %s, %s, NOW())
        """, (user_id, clinic_id, appointment_id, notification_message, 'Unread'))
        db.commit()
        db.close()

        return jsonify({"success": True, "message": "Appointment booked successfully!"})

    except Exception as e:
        print(e)
        return jsonify({"success": False, "message": "Failed to book appointment."})


@app.route('/feedback/submit', methods=['POST'])
def submit_feedback():
    try:
        user_id = request.form.get('user_id')
        clinic_id = request.form.get('clinic_id')
        rating = request.form.get('rating')
        comment = request.form.get('comment', '').strip()

        print("🟢 FEEDBACK SUBMIT DEBUG:", user_id, clinic_id, rating, comment)

        if not user_id or not clinic_id:
            return jsonify({"success": False, "message": "Missing user or clinic ID."})

        db = get_db_connection()
        cursor = db.cursor(pymysql.cursors.DictCursor)  # ✅ Fix here

        # ✅ Check appointment (only COMPLETED)
        cursor.execute("""
            SELECT id, status FROM appointment_table
            WHERE user_id = %s AND clinic_id = %s AND status = 'Completed'
            ORDER BY created_at DESC
            LIMIT 1
        """, (user_id, clinic_id))
        appointment = cursor.fetchone()

        print("🟢 Found appointment:", appointment)

        if not appointment:
            db.close()
            return jsonify({
                "success": False,
                "message": "You can only leave feedback after completing an appointment with this clinic."
            })

        appointment_id = appointment['id']

        # ✅ Prevent duplicate feedback
        cursor.execute("""
            SELECT id FROM feedback_table WHERE appointment_id = %s
        """, (appointment_id,))
        if cursor.fetchone():
            db.close()
            return jsonify({
                "success": False,
                "message": "You already submitted feedback for this appointment."
            })

        # ✅ Insert feedback
        cursor.execute("""
            INSERT INTO feedback_table (clinic_id, user_id, rating, comment, created_at, appointment_id)
            VALUES (%s, %s, %s, %s, NOW(), %s)
        """, (clinic_id, user_id, rating, comment, appointment_id))
        db.commit()
        db.close()

        return jsonify({"success": True, "message": "Feedback submitted successfully!"})

    except Exception as e:
        print("❌ Error saving feedback:", e)
        return jsonify({"success": False, "message": f"Failed to submit feedback: {e}"})

@app.route('/user/bookings')
def user_bookings():
    user_id = session.get('user_id')  # ✅ use user_id instead of email

    if not user_id:
        return jsonify({"success": False, "message": "You must be logged in."})

    db = get_db_connection()
    cursor = db.cursor(pymysql.cursors.DictCursor)

    cursor.execute("""
        SELECT 
            id,
            clinic_id,
            doctor_name,
            appointment_date,
            appointment_time,
            status
        FROM appointment_table
        WHERE user_id = %s
        ORDER BY appointment_date DESC
    """, (user_id,))  # ✅ filter by user_id instead of email

    bookings = cursor.fetchall()
    db.close()

    return jsonify({"success": True, "bookings": bookings})
@app.route("/appointments/cancel/<int:appointment_id>", methods=["POST"])
def cancel_appointment(appointment_id):
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({"success": False, "message": "You must be logged in."})

    db = get_db_connection()
    cursor = db.cursor()

    # Ensure the appointment belongs to the logged-in user
    cursor.execute("SELECT * FROM appointment_table WHERE id = %s AND user_id = %s", (appointment_id, user_id))
    appointment = cursor.fetchone()

    if not appointment:
        db.close()
        return jsonify({"success": False, "message": "Appointment not found or unauthorized."})

    # Delete the appointment
    cursor.execute("DELETE FROM appointment_table WHERE id = %s", (appointment_id,))
    db.commit()
    db.close()

    return jsonify({"success": True, "message": "Your appointment has been canceled successfully."})

@app.route("/notifications")
def get_notifications():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"success": False, "notifications": [], "message": "Not logged in"}), 401

    db = get_db_connection()
    cursor = db.cursor(pymysql.cursors.DictCursor)

    cursor.execute("""
        SELECT n.id AS notification_id, n.message, n.status, n.created_at,
               c.clinic_name,
               a.appointment_date, a.appointment_time
        FROM notifications n
        JOIN clinic_table c ON n.clinic_id = c.id
        JOIN appointment_table a ON n.appointment_id = a.id
        WHERE n.user_id = %s
        ORDER BY n.created_at DESC
    """, (user_id,))
    notifications = cursor.fetchall()
    db.close()

    return jsonify({"success": True, "notifications": notifications})




# ===== THIS MUST BE TOP LEVEL, NOT INSIDE THE ABOVE FUNCTION =====
@app.route("/notifications/read/<int:notification_id>", methods=["POST"])
def mark_notification_as_read(notification_id):
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"success": False, "message": "Not logged in"}), 401

    try:
        db = get_db_connection()
        cursor = db.cursor()

        cursor.execute("SELECT id FROM notifications WHERE id=%s AND user_id=%s", (notification_id, user_id))
        notif = cursor.fetchone()
        if not notif:
            db.close()
            return jsonify({"success": False, "message": "Notification not found"}), 404

        cursor.execute("UPDATE notifications SET status=%s WHERE id=%s", ("Read", notification_id))
        db.commit()
        db.close()
        return jsonify({"success": True, "message": "Notification marked as read"})
    except Exception as e:
        print("Error marking notification as read:", e)
        return jsonify({"success": False, "message": "Failed to update notification"})


# ===== THIS MUST BE TOP LEVEL, NOT INSIDE THE ABOVE FUNCTION =====
@app.route("/appointments/update_status", methods=["POST"])
def update_appointment_status():
    if "clinic_id" not in session:
        return jsonify({"success": False, "message": "Not logged in"}), 401

    data = request.get_json()
    appointment_id = data.get("appointment_id")
    new_status = data.get("status")

    if not appointment_id or new_status not in ["Accepted", "Declined"]:
        return jsonify({"success": False, "message": "Invalid request"}), 400

    db = get_db_connection()
    cursor = db.cursor(pymysql.cursors.DictCursor)

    # Get appointment info
    cursor.execute("SELECT user_id, clinic_id, patient_name, appointment_date, appointment_time FROM appointment_table WHERE id=%s", (appointment_id,))
    appointment = cursor.fetchone()
    if not appointment:
        db.close()
        return jsonify({"success": False, "message": "Appointment not found"}), 404

    user_id = appointment["user_id"]
    clinic_id = appointment["clinic_id"]
    patient_name = appointment["patient_name"]
    appointment_date = appointment["appointment_date"]
    appointment_time = appointment["appointment_time"]

    try:
        # Update appointment status
        cursor.execute(
            "UPDATE appointment_table SET status=%s, updated_at=NOW() WHERE id=%s",
            (new_status, appointment_id)
        )

        # Prepare notification message
        if new_status == "Declined":
            notification_message = (
                f"Dear {patient_name}, we regret to inform you that your appointment on "
                f"{appointment_date} at {appointment_time} has been declined as we are fully booked on that day. "
                f"Thank you for your understanding."
            )
        else:  # Accepted
            notification_message = f"Your appointment on {appointment_date} at {appointment_time} has been accepted by the clinic."

        # Insert notification
        cursor.execute("""
            INSERT INTO notifications (user_id, clinic_id, appointment_id, message, status, created_at)
            VALUES (%s, %s, %s, %s, %s, NOW())
        """, (user_id, clinic_id, appointment_id, notification_message, 'Unread'))

        db.commit()
        db.close()
        return jsonify({"success": True, "message": f"Appointment {new_status} successfully!"})
    except Exception as e:
        db.close()
        return jsonify({"success": False, "message": str(e)})

# ===== THIS MUST BE TOP LEVEL =====
@app.route("/appointments/mark_done", methods=["POST"])
def mark_appointment_done():
    if "clinic_id" not in session:
        return jsonify({"success": False, "message": "Not logged in"}), 401

    data = request.get_json()
    appointment_id = data.get("appointment_id")

    if not appointment_id:
        return jsonify({"success": False, "message": "No appointment ID provided"}), 400

    db = get_db_connection()
    cursor = db.cursor(pymysql.cursors.DictCursor)

    try:
        # 1️⃣ Fetch appointment info
        cursor.execute("""
            SELECT id, user_id, clinic_id, patient_name, patient_age
            FROM appointment_table
            WHERE id=%s
        """, (appointment_id,))
        appointment = cursor.fetchone()

        if not appointment:
            db.close()
            print(f"DEBUG: No appointment found with ID {appointment_id}")
            return jsonify({"success": False, "message": "Appointment not found"}), 404

        print("DEBUG: appointment fetched:", appointment)

        user_id = appointment.get("user_id")
        clinic_id = appointment.get("clinic_id")

        if not user_id or not clinic_id:
            db.close()
            print("DEBUG: appointment missing user_id or clinic_id")
            return jsonify({"success": False, "message": "Appointment data incomplete"}), 500

        # 2️⃣ Update appointment status
        cursor.execute("""
            UPDATE appointment_table
            SET status=%s, updated_at=NOW()
            WHERE id=%s
        """, ("Done", appointment_id))
        print("DEBUG: appointment status updated to Done")

        # 3️⃣ Insert notification
        notification_message = f"✅ Your appointment with {appointment['patient_name']} is now marked as Done. Thank you!"
        cursor.execute("""
            INSERT INTO notifications (user_id, clinic_id, appointment_id, message, status, created_at)
            VALUES (%s, %s, %s, %s, %s, NOW())
        """, (user_id, clinic_id, appointment_id, notification_message, 'Unread'))
        print("DEBUG: notification insert attempted")

        db.commit()
        db.close()

        print("DEBUG: database commit successful")
        return jsonify({
            "success": True,
            "message": "Appointment marked as Done and notification created!",
            "appointment": appointment,
            "notification": notification_message
        })

    except Exception as e:
        db.close()
        print("DEBUG: Exception occurred:", e)
        return jsonify({"success": False, "message": f"Error: {e}"})
@app.route("/appointments/delete", methods=["POST"])
def delete_appointment():
    if "clinic_id" not in session:
        return jsonify({"success": False, "message": "Not logged in"}), 401

    data = request.get_json()
    appointment_id = data.get("appointment_id")

    if not appointment_id:
        return jsonify({"success": False, "message": "Invalid request"}), 400

    db = get_db_connection()
    cursor = db.cursor()

    try:
        # Delete the appointment
        cursor.execute("DELETE FROM appointment_table WHERE id=%s AND clinic_id=%s", (appointment_id, session["clinic_id"]))
        db.commit()
        db.close()
        return jsonify({"success": True, "message": "Appointment deleted successfully."})
    except Exception as e:
        db.close()
        return jsonify({"success": False, "message": str(e)})


if __name__ == "__main__":
    import os
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
