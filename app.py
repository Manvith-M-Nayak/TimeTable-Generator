# =============================================================================
# FILE: app.py
# DESCRIPTION: The main Flask web server and API.
# UPDATED: Added print statements to the login route for debugging.
# =============================================================================

import json
from flask import (
    Flask, render_template, request, jsonify,
    session, redirect, url_for, flash
)
import mysql.connector
from mysql.connector import Error
from solver import solve_timetable
from functools import wraps

app = Flask(__name__)

# --- NEW: SECRET_KEY is required for sessions ---
app.secret_key = 'a_very_insecure_default_key'

DB_CONFIG = {
    'host': 'localhost',
    'database': 'timetable_db',
    'user': 'root',
    'password': 'root'  
}

def create_db_connection():
    """Creates and returns a database connection."""
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        return conn
    except Error as e:
        print(f"Error connecting to MySQL: {e}")
        return None

def db_query(query, args=None, fetch_all=True):
    """Helper function to run a query and fetch results."""
    conn = create_db_connection()
    if conn is None:
        return None
    
    cursor = conn.cursor(dictionary=True, buffered=True)  
    try:
        cursor.execute(query, args)
        
        is_select_query = query.strip().upper().startswith("SELECT")
        is_call_query = query.strip().upper().startswith("CALL")

        if is_select_query or (is_call_query and fetch_all):
             if fetch_all:
                 result = cursor.fetchall()
             else:
                 result = cursor.fetchone()
        else:
            result = None
            
        if not is_select_query:
             conn.commit()
             
        return result
    except Error as e:
        print(f"Query Error: {e}")
        conn.rollback()  
        return None
    finally:
        cursor.close()
        conn.close()

# =============================================================================
# --- NEW: AUTHENTICATION DECORATORS ---
# =============================================================================

def login_required(f):
    """
    Decorator to protect HTML page routes.
    Redirects to login page if user is not in session.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'logged_in' not in session:
            flash("You must be logged in to view this page.", "error")
            return redirect(url_for('login', next=request.url))
        return f(*args, **kwargs)
    return decorated_function

def api_login_required(f):
    """
    Decorator to protect API routes.
    Returns a 401 JSON error if user is not in session.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'logged_in' not in session:
            return jsonify({"success": False, "error": "Unauthorized. Please log in."}), 401
        return f(*args, **kwargs)
    return decorated_function

# =============================================================================
# --- AUTHENTICATION ROUTES (LOGIN/LOGOUT) ---
# =============================================================================

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Handles user login."""
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        # --- MODIFIED: Added print statements for debugging ---
        print(f"--- Login attempt ---")
        print(f"Username received: '{username}'")
        print(f"Password received: '{password}'")
        # ----------------------------------------------------

        # --- HARDCODED LOGIN CHECK ---
        if username == 'admin' and password == 'password':
            print("Login SUCCESSFUL. Redirecting...")
            session['logged_in'] = True
            session['username'] = username
            
            next_page = request.args.get('next')
            return redirect(next_page or url_for('index'))
        else:
            print("Login FAILED. Re-rendering login page.")
            flash('Invalid username or password')
            return render_template('login.html')

    # Show login page for GET request
    return render_template('login.html')


@app.route('/logout')
def logout():
    """Logs the user out by clearing the session."""
    session.clear()
    flash('You have been logged out.')
    return redirect(url_for('login'))

# =============================================================================
# HTML PAGE ROUTES (NOW PROTECTED)
# =============================================================================

@app.route('/')
@login_required
def index():
    """Serves the main page (index.html)."""
    # --- FIXED: Changed 'Department' to 'DEPT' to match your new SQL schema ---
    departments = db_query("SELECT * FROM DEPT ORDER BY dept_name")
    return render_template('index.html', departments=departments)

@app.route('/data-entry')
@login_required
def data_entry_page():
    """Serves the data entry page (data_entry.html)."""
    departments = db_query("SELECT * FROM Department")
    courses = db_query("SELECT c.*, d.dept_name FROM Course c JOIN Department d ON c.dept_id = d.dept_id")
    sections = db_query("SELECT s.*, d.dept_name FROM Section s JOIN Department d ON s.dept_id = d.dept_id")
    days = db_query("SELECT * FROM Day ORDER BY day_id")
    slots = db_query("SELECT * FROM TimeSlot ORDER BY slot_order")
    
    return render_template('data_entry.html', 
                           departments=departments,
                           courses=courses,
                           sections=sections,
                           days=days,
                           slots=slots)

# =============================================================================
# API ENDPOINTS (NOW PROTECTED)
# =============================================================================

@app.route('/api/generate-timetable', methods=['POST'])
@api_login_required
def generate_timetable_api():
    """
    The main API endpoint. Takes a department ID, fetches all data,
    builds the constraints, and runs the solver.
    """
    try:
        data = request.get_json()
        dept_id = data.get('department_id')
        if not dept_id:
            return jsonify({"error": "Department ID is required."}), 400

        print(f"--- Starting timetable generation for Dept ID: {dept_id} ---")

        # 1. Fetch all data
        sections_db = db_query("SELECT section_id, section_name FROM Section WHERE dept_id = %s", (dept_id,))
        courses_db = db_query("SELECT course_id, course_code, available_lecturers, slots_per_week FROM Course WHERE dept_id = %s", (dept_id,))
        days_db = db_query("SELECT day_name FROM Day ORDER BY day_id")
        slots_db = db_query("SELECT slot_name FROM TimeSlot ORDER BY slot_order")

        if not all([sections_db, courses_db, days_db, slots_db]):
             return jsonify({"error": "Incomplete data. Please add sections, courses, days, and slots."}), 400

        # 2. Build the 'constraints' dictionary
        constraints = {
            "num_sections": len(sections_db),
            "num_courses": len(courses_db),
            "num_days": len(days_db),
            "num_slots_per_day": len(slots_db),
            
            "num_lecturers_per_course": min(c['available_lecturers'] for c in courses_db) if courses_db else 1,
            
            "sections": [
                {"id": s['section_id'], "name": s['section_name']} for s in sections_db
            ],
            "courses": [
                {
                    "id": c['course_id'], 
                    "code": c['course_code'], 
                    "available_lecturers": c['available_lecturers'],
                    "slots_per_week": c['slots_per_week']
                } for c in courses_db
            ],
            "days": [d['day_name'] for d in days_db],
            "slots": [s['slot_name'] for s in slots_db]
        }
        
        print(f"--- Constraints built. Calling OR-Tools solver... ---")

        # 3. Run the solver
        solution, message = solve_timetable(constraints)

        if solution:
            print(f"--- Solution found! ---")
            return jsonify({"success": True, "message": message, "timetables": solution})
        else:
            print(f"--- Solver failed: {message} ---")
            return jsonify({"success": False, "error": message}), 500

    except Exception as e:
        print(f"An error occurred in /api/generate-timetable: {e}")
        return jsonify({"error": str(e)}), 500


# =============================================================================
# DATA MANAGEMENT API (CRUD - NOW PROTECTED)
# =============================================================================

# ---
# CREATE (Add)
# ---
@app.route('/api/add-data', methods=['POST'])
@api_login_required
def add_data_api():
    try:
        data = request.get_json()
        data_type = data.get('type')
        
        if data_type == 'department':
            db_query("INSERT INTO Department (dept_name) VALUES (%s)", (data['name'],), fetch_all=False)
        elif data_type == 'course':
            db_query("CALL sp_add_course(%s, %s, %s, %s, %s)", 
                     (data['code'], data['name'], data['dept_name'], data['lecturers'], data['slots_per_week']), 
                     fetch_all=False)
        elif data_type == 'section':
            db_query("INSERT INTO Section (section_name, dept_id) VALUES (%s, %s)", 
                     (data['name'], data['dept_id']), 
                     fetch_all=False)
        elif data_type == 'day':
            db_query("INSERT INTO Day (day_name) VALUES (%s)", (data['name'],), fetch_all=False)
        elif data_type == 'slot':
            db_query("INSERT INTO TimeSlot (slot_name, slot_order) VALUES (%s, %s)", 
                     (data['name'], data['order']), 
                     fetch_all=False)
        else:
            return jsonify({"success": False, "error": "Invalid data type"}), 400
            
        return jsonify({"success": True, "message": f"{data_type} added successfully."})

    except Error as e:
        return jsonify({"success": False, "error": f"Database error: {e.msg}"}), 500
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ---
# READ (Get specific item for editing)
# ---
@app.route('/api/get-data/<string:data_type>/<int:id>', methods=['GET'])
@api_login_required
def get_data_api(data_type, id):
    try:
        data = None
        if data_type == 'department':
            data = db_query("SELECT * FROM Department WHERE dept_id = %s", (id,), fetch_all=False)
        elif data_type == 'course':
            data = db_query("SELECT * FROM Course WHERE course_id = %s", (id,), fetch_all=False)
        elif data_type == 'section':
            data = db_query("SELECT * FROM Section WHERE section_id = %s", (id,), fetch_all=False)
        elif data_type == 'day':
            data = db_query("SELECT * FROM Day WHERE day_id = %s", (id,), fetch_all=False)
        elif data_type == 'slot':
            data = db_query("SELECT * FROM TimeSlot WHERE slot_id = %s", (id,), fetch_all=False)
        
        if data:
            return jsonify({"success": True, "data": data})
        else:
            return jsonify({"success": False, "error": "Item not found"}), 404

    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ---
# UPDATE
# ---
@app.route('/api/update-data', methods=['POST'])
@api_login_required
def update_data_api():
    try:
        data = request.get_json()
        data_type = data.get('type')
        item_id = data.get('id')

        if data_type == 'department':
            db_query("UPDATE Department SET dept_name = %s WHERE dept_id = %s", 
                     (data['name'], item_id), fetch_all=False)
        elif data_type == 'course':
            db_query("UPDATE Course SET course_code = %s, course_name = %s, available_lecturers = %s, dept_id = %s, slots_per_week = %s WHERE course_id = %s",
                     (data['code'], data['name'], data['lecturers'], data['dept_id'], data['slots_per_week'], item_id), fetch_all=False)
        elif data_type == 'section':
            db_query("UPDATE Section SET section_name = %s, dept_id = %s WHERE section_id = %s",
                     (data['name'], data['dept_id'], item_id), fetch_all=False)
        elif data_type == 'day':
            db_query("UPDATE Day SET day_name = %s WHERE day_id = %s",
                     (data['name'], item_id), fetch_all=False)
        elif data_type == 'slot':
            db_query("UPDATE TimeSlot SET slot_name = %s, slot_order = %s WHERE slot_id = %s",
                     (data['name'], data['order'], item_id), fetch_all=False)
        else:
            return jsonify({"success": False, "error": "Invalid data type"}), 400

        return jsonify({"success": True, "message": f"{data_type} updated successfully."})
    
    except Error as e:
        return jsonify({"success": False, "error": f"Database error: {e.msg}"}), 500
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ---
# DELETE
# ---
@app.route('/api/delete-data', methods=['POST'])
@api_login_required
def delete_data_api():
    try:
        data = request.get_json()
        data_type = data.get('type')
        item_id = data.get('id')

        table_name = data_type.capitalize()
        id_column = f"{data_type}_id"
        
        if data_type == 'slot':
            table_name = 'TimeSlot'
            id_column = 'slot_id'
        
        db_query(f"DELETE FROM {table_name} WHERE {id_column} = %s", (item_id,), fetch_all=False)
            
        return jsonify({"success": True, "message": f"{data_type} deleted successfully."})

    except Error as e:
        if '1451' in e.msg: # Foreign key constraint error
            return jsonify({"success": False, "error": f"Cannot delete: This {data_type} is still being used by another record (e.g., a course or timetable)."}), 400
        return jsonify({"success": False, "error": f"Database error: {e.msg}"}), 500
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


if __name__ == '__main__':
    app.run(debug=True, port="5001")