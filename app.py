from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
import pymysql
import re
import os
import math
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

app = Flask(__name__)

# Pinagsama ang dalawang secret_key sa isa na lang para mawala ang yellow line
app.secret_key = "secret123" 

# Halimbawa ng Upload Folder configuration (siguraduhing mayroon ka nito kung gagamit ng file upload)
UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def get_db_connection():
    try:
        return pymysql.connect(
            host="localhost",          
            user="root",               
            password="",               
            database="clinic_database",
            port=3306,                
            cursorclass=pymysql.cursors.DictCursor
        )
    except Exception as e:
        print("Database connection failed:", e)
        return None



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
# Siguraduhin na ang function name ay 'user_register'
import re
from datetime import datetime
from flask import render_template, request, redirect, url_for, flash
from werkzeug.security import generate_password_hash

@app.route("/user/register", methods=["GET", "POST"])
def user_register():
    if request.method == "POST":
        db = None
        try:
            # 1. Kunin ang data mula sa form
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip()
            phone = request.form.get("phone", "").strip()
            municipality = request.form.get("municipality")
            barangay = request.form.get("barangay")
            latitude = request.form.get("latitude")
            longitude = request.form.get("longitude")
            
            # Pagsamahin para sa complete address string
            full_address = f"{barangay}, {municipality}, Catanduanes"
            
            password = request.form.get("password")
            confirm_password = request.form.get("confirm_password")

            # 2. VALIDATIONS
            if not all([name, email, phone, municipality, barangay, password]):
                flash('Please fill out all required fields!', 'danger')
                return redirect(url_for('user_register'))

            if password != confirm_password:
                flash('Passwords do not match!', 'danger')
                return redirect(url_for('user_register'))
            
            if not re.fullmatch(r"09\d{9}", phone):
                flash('Invalid phone number! Must be 11 digits starting with 09.', 'danger')
                return redirect(url_for('user_register'))

            # 3. DATABASE CONNECTION
            db = get_db_connection()
            if not db:
                flash('Database connection failed!', 'danger')
                return redirect(url_for('user_register'))

            cursor = db.cursor()
            
            # Check kung existing na ang email
            cursor.execute("SELECT id FROM users_table WHERE email=%s", (email,))
            if cursor.fetchone():
                flash('Email address already registered!', 'warning')
                return redirect(url_for('user_register'))

            # 4. PASSWORD HASHING
            hashed_password = generate_password_hash(password)

            # 5. INSERT DATA (Tugma sa bagong columns)
            sql = """
                INSERT INTO users_table 
                (name, email, phone_number, municipality, password, latitude, longitude, barangay, address) 
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            
            cursor.execute(sql, (
                name, email, phone, municipality, hashed_password, 
                latitude, longitude, barangay, full_address
            ))
            
            db.commit()
            
            # SUCCESS
            flash('Account registered successfully! You can now login.', 'success')
            return redirect(url_for('user_login')) 
            
        except Exception as e:
            if db: db.rollback()
            print(f"Registration Error: {e}")
            flash(f'An unexpected error occurred: {str(e)}', 'danger')
            return redirect(url_for('user_register'))
        
        finally:
            if db:
                db.close()

    return render_template("user_register.html")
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

from datetime import datetime, time

# Generate all 24-hour times in 12-hour AM/PM format
def generate_hardcoded_times():
    times = {}
    for h in range(24):
        for m in range(60):
            hh = f"{h:02d}"
            mm = f"{m:02d}"
            key = f"{hh}:{mm}:00"
            period = "AM" if h < 12 else "PM"
            hour12 = h % 12
            if hour12 == 0:
                hour12 = 12
            times[key] = f"{hour12}:{mm} {period}"
    return times

HARD_CODED_TIMES = generate_hardcoded_times()

def convert_time_hardcoded(value):
    """
    Convert a time object or HH:MM:SS string to hardcoded 12-hour format.
    """
    if isinstance(value, time):
        key = value.strftime("%H:%M:%S")
    else:
        key = str(value)
    # Direct lookup; returns original if not found
    return HARD_CODED_TIMES.get(key, key)
import math # Siguraduhin na may import math sa itaas ng app.py

@app.route("/user/dashboard")
def user_dashboard():
    user_id = session.get("user_id")
    if not user_id:
        return redirect("/user/login")

    # Kunin ang search query mula sa URL parameters
    search_query = request.args.get('search', '').strip()

    db = get_db_connection()
    cursor = db.cursor(pymysql.cursors.DictCursor)

    try:
        # 1. FETCH LOGGED-IN USER INFO (Kasama ang coordinates)
        cursor.execute("SELECT id, name, email, latitude, longitude FROM users_table WHERE id = %s", (user_id,))
        user = cursor.fetchone()

        if not user:
            session.clear()
            return redirect("/user/login")

        # I-set ang user coordinates mula sa profile
        user_lat = user.get('latitude')
        user_lng = user.get('longitude')

        # 2. FETCH CLINICS (May Search Filter)
        sql = """
            SELECT 
                id, clinic_name, doctor_name, profile_image, address, 
                specialization, phone_number, email, start_time, end_time,
                latitude, longitude, created_at
            FROM clinic_table
        """
        params = []
        
        if search_query:
            sql += " WHERE (specialization LIKE %s OR clinic_name LIKE %s OR address LIKE %s)"
            like_val = f"%{search_query}%"
            params.extend([like_val, like_val, like_val])
        else:
            sql += " ORDER BY created_at DESC"

        cursor.execute(sql, params)
        # I-convert sa list para gumana ang clinics.sort() mamaya
        clinics = list(cursor.fetchall())

        # 3. PROCESS CLINICS (Time, Ratings, and Distance)
        for clinic in clinics:
            # Convert operating hours (AM/PM) - Siguraduhing may function ka na convert_time_hardcoded
            clinic["start_time"] = convert_time_hardcoded(clinic["start_time"])
            clinic["end_time"] = convert_time_hardcoded(clinic["end_time"])

            # Calculate Distance (Haversine Formula)
            # Ito ang nagpapatakbo sa "Pinakamalapit" sorting
            if user_lat is not None and user_lng is not None and clinic.get('latitude') and clinic.get('longitude'):
                try:
                    R = 6371  # Radius ng mundo sa KM
                    c_lat = float(clinic['latitude'])
                    c_lng = float(clinic['longitude'])
                    u_lat = float(user_lat)
                    u_lng = float(user_lng)

                    dLat = math.radians(c_lat - u_lat)
                    dLon = math.radians(c_lng - u_lng)
                    
                    a = (math.sin(dLat/2)**2 + 
                         math.cos(math.radians(u_lat)) * math.cos(math.radians(c_lat)) * math.sin(dLon/2)**2)
                    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
                    clinic["distance"] = round(R * c, 2)
                except (ValueError, TypeError):
                    clinic["distance"] = float('inf')
            else:
                # Kung walang coordinates ang clinic o user, ilagay sa dulo ng listahan
                clinic["distance"] = float('inf')

            # Fetch Feedback & Average Rating para sa bawat clinic
            cursor.execute("""
                SELECT f.rating, f.comment, u.name AS user_name, f.created_at
                FROM feedback_table f
                JOIN users_table u ON f.user_id = u.id
                WHERE f.clinic_id = %s
                ORDER BY f.created_at DESC
            """, (clinic["id"],))
            feedback_list = cursor.fetchall()
            clinic["feedback_list"] = feedback_list
            
            if feedback_list:
                total_rating = sum(f["rating"] for f in feedback_list)
                clinic["avg_rating"] = round(total_rating / len(feedback_list), 1)
            else:
                clinic["avg_rating"] = 0

        # I-sort ang clinics base sa distansya (Pinakamalapit muna)
        clinics.sort(key=lambda x: x['distance'])

        # 4. FETCH USER APPOINTMENTS (Para sa Appointment Section ng Dashboard)
        cursor.execute("""
            SELECT 
                a.id, a.appointment_date, a.appointment_time, a.patient_name, 
                a.patient_age, a.guardian, a.contact_number, a.status, 
                c.clinic_name, c.address, c.profile_image, c.id AS clinic_id
            FROM appointment_table a
            JOIN clinic_table c ON a.clinic_id = c.id
            WHERE a.user_id = %s
            ORDER BY a.appointment_date DESC, a.appointment_time DESC
        """, (user_id,))
        appointments = cursor.fetchall()

        for a in appointments:
            a["appointment_time"] = convert_time_hardcoded(a["appointment_time"])

    except Exception as e:
        print(f"Error sa Dashboard: {e}")
        flash("May problemang naganap sa pag-load ng dashboard.", "danger")
        clinics = []
        appointments = []
    finally:
        db.close()

    return render_template(
        "user_dashboard.html",
        clinics=clinics,
        user=user,
        appointments=appointments,
        search_query=search_query,
        user_lat=user_lat,
        user_lng=user_lng
    )
@app.template_filter('datetimeformat')
def datetimeformat(value):
    """
    Template filter: convert to 12-hour AM/PM using hardcoded mapping.
    """
    return convert_time_hardcoded(value)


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

@app.route("/clinic/register", methods=["GET", "POST"])
def clinic_register():
    if request.method == "POST":
        # Kunin ang lahat ng data mula sa form
        clinic_name = request.form.get("clinic_name").strip()
        email = request.form.get("email").strip()
        phone = request.form.get("phone").strip()
        address = request.form.get("address").strip() # Bago
        latitude = request.form.get("latitude")        # Bago
        longitude = request.form.get("longitude")      # Bago
        password = request.form.get("password")
        confirm_password = request.form.get("confirm_password")

        # 1. VALIDATIONS
        if password != confirm_password:
            return "<script>alert('Passwords do not match!');window.history.back();</script>"
        
        if not re.fullmatch(r"09\d{9}", phone):
            return "<script>alert('Invalid phone number! Must be 11 digits starting with 09.');window.history.back();</script>"
        
        # Siguraduhin na may address (Optional: pati coordinates kung required mo talaga)
        if not address:
            return "<script>alert('Please provide a clinic address.');window.history.back();</script>"

        # 2. PASSWORD HASHING & TIMESTAMP
        hashed_password = generate_password_hash(password)
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 3. DATABASE CONNECTION
        db = get_db_connection()
        if not db:
            return "<script>alert('Database connection failed!');window.history.back();</script>"
        
        try:
            cursor = db.cursor()
            
            # Check kung existing na ang email
            cursor.execute("SELECT id FROM clinic_table WHERE email=%s", (email,))
            if cursor.fetchone():
                db.close()
                return "<script>alert('Email already exists!');window.history.back();</script>"

            # 4. INSERT DATA (Kasama ang Address at Coordinates)
            sql = """
                INSERT INTO clinic_table 
                (clinic_name, email, password, address, latitude, longitude, phone_number, created_at, updated_at) 
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            cursor.execute(sql, (
                clinic_name, 
                email, 
                hashed_password, 
                address, 
                latitude if latitude else None, 
                longitude if longitude else None, 
                phone, 
                now, 
                now
            ))
            
            db.commit()
            db.close()
            return "<script>alert('Clinic registered successfully! You can now login.');window.location.href='/clinic/login';</script>"
            
        except Exception as e:
            if db:
                db.close()
            return f"<script>alert('Error: {e}');window.history.back();</script>"

    # Kung GET request, i-load ang registration page
    return render_template("clinic_register.html")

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

@app.route("/clinic/dashboard")
def clinic_dashboard():
    if "clinic_id" not in session:
        return redirect("/clinic/login")

    db = get_db_connection()
    cursor = db.cursor(pymysql.cursors.DictCursor)

    cursor.execute("SELECT * FROM clinic_table WHERE id=%s", (session["clinic_id"],))
    clinic = cursor.fetchone()
    if not clinic:
        db.close()
        return "<script>alert('Clinic not found!');window.location.href='/clinic/login';</script>"

    
    profile_image = clinic.get("profile_image") or "/static/img/no-image.png"


    clinic['start_time'] = clinic.get('start_time') or '09:00'
    clinic['end_time'] = clinic.get('end_time') or '17:00'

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

    cursor.execute("""
        SELECT id, patient_name, patient_age, guardian, contact_number,
               appointment_date, appointment_time, status, created_at
        FROM appointment_table
        WHERE clinic_id=%s AND status=%s
        ORDER BY appointment_date, appointment_time
    """, (session["clinic_id"], "pending"))
    pending_appointments = cursor.fetchall()

    cursor.execute("""
        SELECT id, patient_name, patient_age, guardian, contact_number,
               appointment_date, appointment_time, status, created_at
        FROM appointment_table
        WHERE clinic_id=%s AND status=%s
        ORDER BY appointment_date, appointment_time
    """, (session["clinic_id"], "accepted"))
    accepted_appointments = cursor.fetchall()

    cursor.execute("""
        SELECT id, patient_name, patient_age, guardian, contact_number,
               appointment_date, appointment_time, status, created_at
        FROM appointment_table
        WHERE clinic_id=%s AND status=%s
        ORDER BY appointment_date, appointment_time
    """, (session["clinic_id"], "declined"))
    declined_appointments = cursor.fetchall()

    cursor.execute("""
        SELECT id, patient_name, patient_age, guardian, contact_number,
               appointment_date, appointment_time, status, created_at
        FROM appointment_table
        WHERE clinic_id=%s AND status=%s
        ORDER BY appointment_date DESC, appointment_time DESC
    """, (session["clinic_id"], "Done"))
    done_appointments = cursor.fetchall()

    cursor.execute("""
        SELECT fb.id, u.name AS patient_name, fb.rating, fb.comment AS feedback_text, fb.created_at AS date_submitted
        FROM feedback_table fb
        JOIN users_table u ON fb.user_id = u.id
        WHERE fb.clinic_id = %s
        ORDER BY fb.created_at DESC
    """, (session["clinic_id"],))
    feedback_list = cursor.fetchall()

    if feedback_list:
        total_rating = sum(fb['rating'] for fb in feedback_list)
        feedback_count = len(feedback_list)
        average_rating = round(total_rating / feedback_count, 1)
    else:
        average_rating = None
        feedback_count = 0

    db.close()

    return render_template("clinic_dashboard.html",
        clinic=clinic,  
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
        average_rating=average_rating,  
        feedback_count=feedback_count  
    )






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
    start_time = request.form.get("start_time", "08:00").strip()
    end_time = request.form.get("end_time", "17:00").strip()

  
    email_pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    if not re.match(email_pattern, clinic_email):
        return jsonify({"success": False, "message": "Invalid email address"}), 400

    if not re.fullmatch(r"09\d{9}", phone):
        return jsonify({"success": False, "message": "Phone number must be 11 digits starting with 09"}), 400

    if start_time >= end_time:
        return jsonify({"success": False, "message": "Start time must be before end time"}), 400

    db = get_db_connection()
    cursor = db.cursor()
    cursor.execute("SELECT id FROM clinic_table WHERE email=%s AND id!=%s", (clinic_email, clinic_id))
    if cursor.fetchone():
        db.close()
        return jsonify({"success": False, "message": "Email already exists"}), 400

    profile_image_file = request.files.get("profile_image")
    profile_image_path = session.get("profile_image","/static/img/no-image.png")
    if profile_image_file:
        filename = secure_filename(profile_image_file.filename)
        save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        profile_image_file.save(save_path)
        profile_image_path = "/" + save_path.replace("\\","/")  

    try:
        sql = """
        UPDATE clinic_table
        SET clinic_name=%s, email=%s, phone_number=%s,
            address=%s, doctor_name=%s, specialization=%s,
            profile_image=%s, start_time=%s, end_time=%s,
            updated_at=NOW()
        WHERE id=%s
        """
        cursor.execute(sql, (
            clinic_name, clinic_email, phone,
            address, doctor_name, specialization,
            profile_image_path, start_time, end_time, clinic_id
        ))
        db.commit()
        db.close()

       
        session.update({
            "clinic_name": clinic_name,
            "clinic_email": clinic_email,
            "clinic_phone": phone,
            "address": address,
            "doctor_name": doctor_name,
            "specialization": specialization,
            "profile_image": profile_image_path,
            "start_time": start_time,
            "end_time": end_time
        })
        return jsonify({"success": True, "profile_image": profile_image_path})

    except Exception as e:
        db.close()
        return jsonify({"success": False, "message": str(e)})
@app.route('/book_appointment', methods=['POST'])
def book_appointment():
    db = None
    try:
        # Kunin ang data mula sa form (Dapat match sa "name" attributes ng HTML)
        user_id = request.form.get('user_id')
        clinic_id = request.form.get('clinic_id')
        date = request.form.get('appointment_date') # Match sa HTML name="appointment_date"
        time = request.form.get('appointment_time') # Match sa HTML name="appointment_time"
        patient_name = request.form.get('patient_name')
        age = request.form.get('patient_age')       # Match sa HTML name="patient_age"
        guardian = request.form.get('guardian', '')
        contact = request.form.get('contact_number') # Match sa HTML name="contact_number"

        # Validation: Siguraduhing hindi empty ang required fields
        if not all([user_id, clinic_id, date, time, patient_name, age, contact]):
            return jsonify({"success": False, "message": "Please fill in all required fields."})

        db = get_db_connection()
        cursor = db.cursor(pymysql.cursors.DictCursor)

        # 1. Insert sa appointment_table
        sql = """
            INSERT INTO appointment_table 
            (user_id, clinic_id, appointment_date, appointment_time, status, 
             patient_name, patient_age, guardian, contact_number, created_at, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW())
        """
        cursor.execute(sql, (user_id, clinic_id, date, time, 'Pending', 
                             patient_name, age, guardian, contact))
        
        appointment_id = cursor.lastrowid

        # 2. Kunin ang pangalan ng clinic para sa notification
        cursor.execute("SELECT clinic_name FROM clinic_table WHERE id=%s", (clinic_id,))
        clinic = cursor.fetchone()
        clinic_name = clinic['clinic_name'] if clinic else "the clinic"

        # 3. Insert Notification para sa user
        notification_msg = f"Your appointment with {clinic_name} is pending. Please wait for confirmation."
        cursor.execute("""
            INSERT INTO notifications (user_id, clinic_id, appointment_id, message, status, created_at)
            VALUES (%s, %s, %s, %s, %s, NOW())
        """, (user_id, clinic_id, appointment_id, notification_msg, 'Unread'))

        db.commit()
        return jsonify({"success": True, "message": "Appointment booked successfully!"})

    except Exception as e:
        if db: db.rollback()
        print(f"❌ Database Error: {e}")
        return jsonify({"success": False, "message": f"Server Error: {str(e)}"})
    finally:
        if db: db.close()

# --- 2. SUBMIT FEEDBACK ROUTE ---
@app.route('/submit_feedback', methods=['POST'])
def submit_feedback():
    db = None
    try:
        user_id = session.get('user_id') or request.form.get('user_id')
        clinic_id = request.form.get('clinic_id')
        rating = request.form.get('rating') or 5 # Default 5 kung walang rating input
        comment = request.form.get('comment', '').strip()

        print("🟢 FEEDBACK SUBMIT DEBUG:", user_id, clinic_id, rating, comment)

        if not user_id or not clinic_id:
            return jsonify({"success": False, "message": "Missing user or clinic ID."})

        # Siguraduhing may rating dahil required ito sa SQL CHECK constraint (1-5)
        if not rating:
            return jsonify({"success": False, "message": "Please provide a rating (1-5)."})

        db = get_db_connection()
        cursor = db.cursor(pymysql.cursors.DictCursor) 

        # 1. Check kung may 'Done' na appointment ang user sa clinic na ito
        # Kailangan ito para payagan lang ang feedback kung natapos na ang check-up
        cursor.execute("""
            SELECT id FROM appointment_table
            WHERE user_id = %s AND clinic_id = %s AND status = 'Done'
            ORDER BY created_at DESC
            LIMIT 1
        """, (user_id, clinic_id))
        appointment = cursor.fetchone()

        if not appointment:
            return jsonify({
                "success": False,
                "message": "You can only leave feedback after completing an appointment (Status: Done) with this clinic."
            })

        appointment_id = appointment['id']

        # 2. Check kung nakapag-submit na ng feedback para sa appointment na ito (iwas spam)
        cursor.execute("""
            SELECT id FROM feedback_table WHERE appointment_id = %s
        """, (appointment_id,))
        if cursor.fetchone():
            return jsonify({
                "success": False,
                "message": "You already submitted feedback for this specific appointment."
            })

        # 3. Insert sa feedback_table
        cursor.execute("""
            INSERT INTO feedback_table (clinic_id, user_id, rating, comment, created_at, appointment_id)
            VALUES (%s, %s, %s, %s, NOW(), %s)
        """, (clinic_id, user_id, rating, comment, appointment_id))
        
        db.commit()
        return jsonify({"success": True, "message": "Feedback submitted successfully!"})

    except Exception as e:
        if db: db.rollback()
        print(f"❌ Error saving feedback: {e}")
        return jsonify({"success": False, "message": f"Failed to submit feedback: {str(e)}"})
    finally:
        if db: db.close()
@app.route('/user/bookings')
def user_bookings():
    user_id = session.get('user_id')  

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
    """, (user_id,)) 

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

    
    cursor.execute("SELECT * FROM appointment_table WHERE id = %s AND user_id = %s", (appointment_id, user_id))
    appointment = cursor.fetchone()

    if not appointment:
        db.close()
        return jsonify({"success": False, "message": "Appointment not found or unauthorized."})

   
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

 
    from datetime import datetime, timedelta
    for n in notifications:
        for key, value in n.items():
            if isinstance(value, (datetime, timedelta)):
                n[key] = str(value)

    return jsonify({"success": True, "notifications": notifications})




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

   
    cursor.execute("""
        SELECT id, user_id, clinic_id, patient_name, patient_age, guardian, contact_number,
               appointment_date, appointment_time
        FROM appointment_table
        WHERE id=%s
    """, (appointment_id,))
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
        
        cursor.execute(
            "UPDATE appointment_table SET status=%s, updated_at=NOW() WHERE id=%s",
            (new_status, appointment_id)
        )

       
        if new_status == "Declined":
            notification_message = (
                f"Dear {patient_name}, we regret to inform you that your appointment on "
                f"{appointment_date} at {appointment_time} has been declined as we are fully booked. "
                f"Thank you for your understanding."
            )
        else:
            notification_message = f"Your appointment on {appointment_date} at {appointment_time} has been accepted."

      
        cursor.execute("""
            INSERT INTO notifications (user_id, clinic_id, appointment_id, message, status, created_at)
            VALUES (%s, %s, %s, %s, %s, NOW())
        """, (user_id, clinic_id, appointment_id, notification_message, 'Unread'))

        db.commit()
        db.close()

        
        return jsonify({
            "success": True,
            "message": f"Appointment {new_status} successfully!",
            "appointment": {
                "id": appointment["id"],
                "patient_name": appointment["patient_name"],
                "patient_age": appointment.get("patient_age") or "",
                "guardian": appointment.get("guardian") or "",
                "contact_number": appointment.get("contact_number") or "",
                "appointment_date": str(appointment["appointment_date"]),
                "appointment_time": str(appointment["appointment_time"])
            }
        })

    except Exception as e:
        db.close()
        return jsonify({"success": False, "message": str(e)})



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
        
        cursor.execute("""
            SELECT id, user_id, clinic_id, patient_name, patient_age,
                   guardian, contact_number, appointment_date, appointment_time
            FROM appointment_table
            WHERE id = %s
        """, (appointment_id,))
        appointment = cursor.fetchone()

        if not appointment:
            db.close()
            return jsonify({"success": False, "message": "Appointment not found"}), 404

        user_id = appointment.get("user_id")
        clinic_id = appointment.get("clinic_id")

        if not user_id or not clinic_id:
            db.close()
            return jsonify({"success": False, "message": "Appointment data incomplete"}), 500

    
        clinic_name = "Unknown Clinic"
        cursor.execute("SELECT clinic_name FROM clinic_table WHERE id = %s", (clinic_id,))
        clinic_row = cursor.fetchone()
        if clinic_row and "clinic_name" in clinic_row:
            clinic_name = clinic_row["clinic_name"]

        
        cursor.execute("""
            UPDATE appointment_table
            SET status = %s, updated_at = NOW()
            WHERE id = %s
        """, ("Done", appointment_id))

        
        notification_message = f"✅ Your appointment with {clinic_name} is now marked as Done. Thank you!"
        cursor.execute("""
            INSERT INTO notifications (user_id, clinic_id, appointment_id, message, status, created_at)
            VALUES (%s, %s, %s, %s, %s, NOW())
        """, (user_id, clinic_id, appointment_id, notification_message, 'Unread'))

        db.commit()
        db.close()

        return jsonify({
            "success": True,
            "message": "Appointment marked as Done and notification created!",
            "appointment": {
                "id": appointment["id"],
                "patient_name": appointment["patient_name"],
                "patient_age": appointment["patient_age"],
                "guardian": appointment.get("guardian") or "",
                "contact_number": appointment.get("contact_number") or "",
                "appointment_date": str(appointment["appointment_date"]),
                "appointment_time": str(appointment["appointment_time"])
            },
            "notification": notification_message
        })

    except Exception as e:
        db.close()
        return jsonify({"success": False, "message": str(e)})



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
    
        cursor.execute("DELETE FROM appointment_table WHERE id=%s AND clinic_id=%s", (appointment_id, session["clinic_id"]))
        db.commit()
        db.close()
        return jsonify({"success": True, "message": "Appointment deleted successfully."})
    except Exception as e:
        db.close()
        return jsonify({"success": False, "message": str(e)})

@app.route("/user/cancel_booking/<int:booking_id>", methods=["DELETE"])
def cancel_booking(booking_id):
  
    if "user_id" not in session:
        return jsonify({"success": False, "message": "Not logged in"}), 401

    user_id = session["user_id"]

    db = get_db_connection()
    cursor = db.cursor(pymysql.cursors.DictCursor)

    try:
       
        cursor.execute("""
            SELECT id, clinic_id, status
            FROM appointment_table
            WHERE id = %s AND user_id = %s
        """, (booking_id, user_id))
        appointment = cursor.fetchone()

        if not appointment:
            db.close()
            return jsonify({"success": False, "message": "Appointment not found or not yours."}), 404

    
        if appointment["status"] in ["Done"]:
            db.close()
            return jsonify({"success": False, "message": "Cannot delete a completed appointment."}), 400

       
        cursor.execute("DELETE FROM appointment_table WHERE id = %s AND user_id = %s", (booking_id, user_id))

       
        cursor.execute("""
            INSERT INTO notifications (user_id, clinic_id, appointment_id, message, status, created_at)
            VALUES (%s, %s, %s, %s, %s, NOW())
        """, (user_id, appointment["clinic_id"], booking_id, "The user has cancelled their appointment.", "Unread"))

        db.commit()
        db.close()

        return jsonify({"success": True, "message": "Appointment deleted successfully."})

    except Exception as e:
        db.close()
        print("❌ Error deleting appointment:", e)
        return jsonify({"success": False, "message": f"Error: {e}"})

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "123qwe"

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
   
    if session.get('admin_logged_in'):
        return redirect(url_for('admin_dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '')
        password = request.form.get('password', '')
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session['admin_logged_in'] = True
         
            session['admin_username'] = ADMIN_USERNAME
            return redirect(url_for('admin_dashboard'))
        else:
            return render_template('admin_login.html', error="Invalid credentials")
    return render_template('admin_login.html')

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    session.pop('admin_username', None)
    return redirect(url_for('index'))
@app.route('/admin/dashboard')
def admin_dashboard():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))

    db = get_db_connection()
    if not db:
        return "<h3>Database connection failed. Check settings.</h3>", 500

    try:
        cursor = db.cursor(pymysql.cursors.DictCursor)  # <--- important

        # Users
        cursor.execute("SELECT id, name, email FROM users_table ORDER BY id DESC")
        users = cursor.fetchall()

        # Clinics
        cursor.execute("SELECT id, clinic_name, email, address, phone_number FROM clinic_table ORDER BY id DESC")
        clinics = cursor.fetchall()

        # Appointments for Reports
        cursor.execute("""
            SELECT a.id, u.name AS patient_name, c.clinic_name, a.appointment_date, a.status
            FROM appointment_table a
            JOIN users_table u ON a.user_id = u.id
            JOIN clinic_table c ON a.clinic_id = c.id
            ORDER BY a.appointment_date DESC
        """)
        appointments = cursor.fetchall()

        # Count by status
        cursor.execute("SELECT status, COUNT(*) AS count FROM appointment_table GROUP BY status")
        status_counts = {row['status']: row['count'] for row in cursor.fetchall()}

    finally:
        db.close()

    return render_template(
        'admin_dashboard.html',
        users=users,
        clinics=clinics,
        appointments=appointments,
        status_counts=status_counts
    )


@app.route('/admin/delete_user/<int:user_id>', methods=['POST'])
def admin_delete_user(user_id):
    if not session.get('admin_logged_in'):
        return jsonify({"success": False, "message": "Not authorized"}), 401

    db = get_db_connection()
    if not db:
        return jsonify({"success": False, "message": "DB connection failed"}), 500
    try:
        cursor = db.cursor()
        
        cursor.execute("SELECT id FROM users_table WHERE id=%s", (user_id,))
        if not cursor.fetchone():
            db.close()
            return jsonify({"success": False, "message": "User not found"}), 404

        cursor.execute("DELETE FROM users_table WHERE id=%s", (user_id,))
        db.commit()
        db.close()
        return jsonify({"success": True, "message": "User deleted"})
    except Exception as e:
        db.close()
        return jsonify({"success": False, "message": str(e)}), 500


@app.route('/admin/delete_clinic/<int:clinic_id>', methods=['POST'])
def admin_delete_clinic(clinic_id):
    if not session.get('admin_logged_in'):
        return jsonify({"success": False, "message": "Not authorized"}), 401

    db = get_db_connection()
    if not db:
        return jsonify({"success": False, "message": "DB connection failed"}), 500
    try:
        cursor = db.cursor()
        cursor.execute("SELECT id FROM clinic_table WHERE id=%s", (clinic_id,))
        if not cursor.fetchone():
            db.close()
            return jsonify({"success": False, "message": "Clinic not found"}), 404

        cursor.execute("DELETE FROM clinic_table WHERE id=%s", (clinic_id,))
        db.commit()
        db.close()
        return jsonify({"success": True, "message": "Clinic deleted"})
    except Exception as e:
        db.close()
        return jsonify({"success": False, "message": str(e)}), 500



if __name__ == "__main__":
    import os

    port = int(os.environ.get("PORT", 5000))


    import socket
    hostname = socket.gethostname()
    local_ip = socket.gethostbyname(hostname)
    print(f"Your app will be accessible at http://{local_ip}:{port}")

    
    



    app.run(host="0.0.0.0", port=port, debug=True)
