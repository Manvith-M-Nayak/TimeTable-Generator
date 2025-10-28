# =============================================================================
# FILE: solver.py
# DESCRIPTION: The core OR-Tools logic.
# UPDATED: Added an objective function to "pack" classes to the
#          start of the day and leave free slots at the end.
# =============================================================================

from ortools.sat.python import cp_model
import json

def solve_timetable(constraints):
    """
    Solves the timetable problem using Google's OR-Tools.
    MODIFIED: This function now uses per-course slot requirements
    AND minimizes gaps by packing classes to the start of the day.
    """
    
    # --- 1. Unpack Data from Constraints ---
    try:
        num_sections = constraints['num_sections']
        num_courses = constraints['num_courses']
        num_days = constraints['num_days']
        num_slots_per_day = constraints['num_slots_per_day']
        
        all_sections = range(num_sections)
        all_courses = range(num_courses)
        all_days = range(num_days)
        all_slots = range(num_slots_per_day)
        
        # Get the real names and data for mapping
        days = constraints['days']
        slots = constraints['slots']
        courses = constraints['courses'] 
        sections = constraints['sections']
        
        print(f"Solver Inputs: {num_sections} sections, {num_courses} courses, {num_days} days, {num_slots_per_day} slots.")
        for c_data in courses:
            print(f"  - Course {c_data['code']} needs {c_data['slots_per_week']} slots/week.")

    except KeyError as e:
        error_msg = f"Error: Missing constraint key from app.py: {e}"
        print(error_msg)
        return None, error_msg
    except Exception as e:
        error_msg = f"An error occurred setting up constraints: {e}"
        print(error_msg)
        return None, error_msg

    # --- 2. Create the Model ---
    model = cp_model.CpModel()

    # --- 3. Create the Variables ---
    timetable = {}
    for s in all_sections:
        for c in all_courses:
            for d in all_days:
                for sl in all_slots:
                    var_name = f"S{s}_C{c}_D{d}_Slot{sl}"
                    timetable[(s, c, d, sl)] = model.NewBoolVar(var_name)

    # --- 4. Define the Hard Constraints ---

    # C1: Each section must attend exactly 'slots_per_week'
    #     sessions for each specific course.
    for s in all_sections:
        for c_idx, c_data in enumerate(courses):
            required_slots = c_data['slots_per_week']
            model.Add(
                sum(timetable[(s, c_idx, d, sl)] for d in all_days for sl in all_slots) == required_slots
            )

    # C2: At any given time slot, a section can only be in one class.
    for s in all_sections:
        for d in all_days:
            for sl in all_slots:
                model.Add(
                    sum(timetable[(s, c, d, sl)] for c in all_courses) <= 1
                )

    # C3: At any given time slot, a course (lecturer) can only be taught to
    #     'available_lecturers' sections.
    for c_idx, c_data in enumerate(courses):
        lecturer_count = c_data['available_lecturers']
        for d in all_days:
            for sl in all_slots:
                model.Add(
                    sum(timetable[(s, c_idx, d, sl)] for s in all_sections) <= lecturer_count
                )

    # --- 5. Define the Objective (NEW) ---
    # This is the "soft constraint" to push classes to the start of the day.
    # We assign a "cost" to each slot (slot 0 costs 0, slot 1 costs 1, etc.)
    # The solver will try to find a valid solution with the minimum total cost.
    # This naturally "packs" all classes to the earliest possible slots.
    
    objective_terms = []
    for s in all_sections:
        for c in all_courses:
            for d in all_days:
                for sl in all_slots:
                    # Add (variable * cost) to the terms
                    # The cost is 'sl' (the slot index)
                    objective_terms.append(timetable[(s, c, d, sl)] * sl)
    
    # We're minimizing the sum of all slot indices where a class is scheduled.
    model.Minimize(sum(objective_terms))


    # --- 6. Create the Solver and Solve ---
    solver = cp_model.CpSolver()
    # We are no longer just finding *a* solution, we're finding the *optimal* one.
    status = solver.Solve(model) 

    # --- 7. Process the Results ---
    if status == cp_model.OPTIMAL or status == cp_model.FEASIBLE:
        print("OR-Tools Solution Found (and optimized)!")
        
        results = {}
        for s_idx, s_data in enumerate(sections):
            s_name = s_data['name']
            section_timetable = [] 
            
            for sl_idx, sl_name in enumerate(slots):
                day_row = []
                for d_idx, d_name in enumerate(days):
                    found_class = "---"
                    for c_idx, c_data in enumerate(courses):
                        if solver.Value(timetable[(s_idx, c_idx, d_idx, sl_idx)]) == 1:
                            found_class = c_data['code'] # Use course code
                            break
                    day_row.append(found_class)
                section_timetable.append(day_row)
            
            results[s_name] = {
                "days": days,
                "slots": slots,
                "grid": section_timetable
            }

        return results, "Solution found."
    else:
        print("OR-Tools found no solution.")
        return None, "No solution found for these constraints."