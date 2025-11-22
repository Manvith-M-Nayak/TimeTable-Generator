# Automatic University Timetable Generator

A full-stack web application that automates the complex task of university scheduling. It uses **Google OR-Tools** (Constraint Programming) to generate conflict-free, optimized timetables for student sections and faculty.

## Features

* **Constraint-Based Solving:** Ensures no faculty member or student group has overlapping classes.
* **Smart Optimization:** Minimizes gaps between classes to create compact schedules starting from 8:00 AM.
* **Data Management:**
    * Manage Departments, Faculty, Courses, and Sections.
    * Define course loads (Slots per week).
* **Visual Timetable:** View generated schedules in a clean, color-coded grid format (Monday-Friday).
* **Dual Modes:**
    1.  **Database Mode:** Generate schedules based on specific real-world data entered into the system.
    2.  **Generic Solver:** A playground to test the logic with abstract numbers (e.g., "8 sections, 5 courses") without entering database records.
* **Custom Schedule Structure:** 45-minute slots running from 08:00 to 16:00 with predefined breaks.

## Tech Stack

* **Backend:** Python, Flask
* **Algorithm:** Google OR-Tools (CP-SAT Solver)
* **Database:** MySQL
* **Frontend:** HTML5, CSS3, Bootstrap 5

## Prerequisites

Before running the project, ensure you have the following installed:

1.  **Python 3.x**
2.  **MySQL Server** (and a client like MySQL Workbench)

## Installation & Setup

### 1. Clone the Repository
Download the project files to your local machine.

### 2. Set Up the Database
1.  Open **MySQL Workbench** (or your preferred SQL client).
2.  Create a new database named `timetable_db`.
3.  Open the `schema.sql` file provided in this project.
4.  Run the entire script to create the required tables, triggers, and procedures.

### 3. Configure the Application
Open `app.py` and update the database configuration dictionary with your MySQL credentials:

```python
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',           # <--- Change to your MySQL username
    'password': 'your_password', # <--- Change to your MySQL password
    'database': 'timetable_db'
}
```

### 4\. Install Python Dependencies

Open your terminal/command prompt in the project folder and run:

```bash
pip install -r requirements.txt
```

*(Note: If you don't have a `requirements.txt`, install manually: `pip install Flask mysql-connector-python ortools`)*

### 5\. Run the Application

Start the Flask server:

```bash
python app.py
```

Open your browser and navigate to:
`http://127.0.0.1:5001`

## How to Use

### Workflow 1: Database Generation (Recommended)

1.  **Data Entry:** Go to the "Data Entry" tab.
      * Add **Departments** (e.g., CS, MATH).
      * Add **Faculty** members and assign them to departments.
      * Add **Courses** and specify the **Slots per week** (each slot is 45 mins).
      * Add **Sections**. A "Section" represents a specific class (e.g., Group S1-A taking CS101 with Prof. Smith).
2.  **Generate:** Go to the "Generator" tab (Open DB Generator).
      * Select the **Semester** you want to schedule.
      * Click **Generate Timetables**.
3.  **View:** You will be redirected to the view page where you can see the schedule for every section in that semester.

### Workflow 2: Generic Solver

1.  Click **Open Generic Solver** on the home page.
2.  Enter abstract constraints (e.g., "10 sections", "5 courses", "5 days").
3.  The system will print a text-based schedule demonstrating how the logic distributes the slots.

## Project Structure

```
timetable-generator/
├── templates/              # HTML files
│   ├── base.html           # Main layout
│   ├── index.html          # Homepage
│   ├── data_entry.html     # Input forms
│   ├── generator.html      # Solver trigger page
│   ├── view_timetable.html # Results grid
│   └── generic_solver.html # Abstract solver page
├── app.py                  # Main Flask application & Solver Logic
├── schema.sql              # Database structure & Procedures
├── README.md               # Documentation
└── requirements.txt        # Dependencies
```

## Slot Timing Configuration

The system uses a fixed time slot structure (45 minutes per slot):

  * **08:00 - 08:45**
  * **08:45 - 09:30**
  * **09:30 - 10:15**
  * *10:15 - 10:45 (Break)*
  * **10:45 - 11:30**
  * **11:30 - 12:15**
  * **12:15 - 13:00**
  * *13:00 - 13:45 (Lunch)*
  * **13:45 - 14:30**
  * **14:30 - 15:15**
  * **15:15 - 16:00**

## Troubleshooting

  * **"Socket Forbidden" Error:** Change the port number at the bottom of `app.py` (e.g., `port=5002`).
  * **"No Solution Found":** This usually means your constraints are mathematically impossible (e.g., a Faculty member is assigned to teach 3 different classes that require 40 slots each, exceeding the total available slots in a week). Try reducing the "Slots per week" for courses or adding more faculty.
