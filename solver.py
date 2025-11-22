# =============================================================================
# FILE: solver.py
# DESCRIPTION: The core OR-Tools logic.
# UPDATED: Added complex consecutive constraints:
#          - HARD RULE: Max 3 consecutive classes.
#          - SOFT RULE: Minimize isolated (1-slot) classes.
#          - SOFT RULE: Pack classes to the start of the day.
# =============================================================================

from ortools.sat.python import cp_model
import json

def solve_timetable(constraints):
    """
    Solves the timetable problem using Google's OR-Tools with complex
    consecutive constraints.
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

    # --- 3. Create the Core Variables ---
    timetable = {}
    for s in all_sections:
        for c in all_courses:
            for d in all_days:
                for sl in all_slots:
                    var_name = f"S{s}_C{c}_D{d}_Slot{sl}"
                    timetable[(s, c, d, sl)] = model.NewBoolVar(var_name)

    # --- 4. Create Helper Variables (NEW) ---
    # is_class_scheduled[s, d, sl] is true if section 's' has ANY class
    # on day 'd' at slot 'sl'. This makes consecutive constraints easier.
    is_class_scheduled = {}
    for s in all_sections:
        for d in all_days:
            for sl in all_slots:
                is_class_scheduled[s, d, sl] = model.NewBoolVar(f"is_class_s{s}_d{d}_sl{sl}")
                # Link this helper to the main timetable variables
                model.Add(
                    is_class_scheduled[s, d, sl] == sum(timetable[(s, c, d, sl)] for c in all_courses)
                )

    # is_isolated[s, d, sl] is true if a class is scheduled at this slot,
    # but not in the slots immediately before or after.
    is_isolated = {}
    for s in all_sections:
        for d in all_days:
            for sl in all_slots:
                is_isolated[s, d, sl] = model.NewBoolVar(f"is_isolated_s{s}_d{d}_sl{sl}")
                
                # Define the conditions for being "isolated"
                conditions = [is_class_scheduled[s, d, sl]]
                
                # Check slot before
                if sl > 0:
                    conditions.append(is_class_scheduled[s, d, sl - 1].Not())
                
                # Check slot after
                if sl < num_slots_per_day - 1:
                    conditions.append(is_class_scheduled[s, d, sl + 1].Not())
                
                # A class is isolated if all these conditions are true.
                # model.AddBoolAnd(conditions) implies is_isolated[s, d, sl]
                model.AddBoolAnd(conditions).OnlyEnforceIf(is_isolated[s, d, sl])
                
                # We also need the reverse: if isolated, all conditions must be true
                model.AddImplication(is_isolated[s, d, sl], is_class_scheduled[s, d, sl])
                if sl > 0:
                    model.AddImplication(is_isolated[s, d, sl], is_class_scheduled[s, d, sl - 1].Not())
                if sl < num_slots_per_day - 1:
                    model.AddImplication(is_isolated[s, d, sl], is_class_scheduled[s, d, sl + 1].Not())


    # --- 5. Define the Hard Constraints ---

    # C1: Each section must attend exactly 'slots_per_week' sessions for each course.
    for s in all_sections:
        for c_idx, c_data in enumerate(courses):
            required_slots = c_data['slots_per_week']
            model.Add(
                sum(timetable[(s, c_idx, d, sl)] for d in all_days for sl in all_slots) == required_slots
            )

    # C2: At any given time slot, a section can only be in one class.
    # (This is already guaranteed by our 'is_class_scheduled' helper, but we keep it for clarity)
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
    
    # C4: (NEW) Max 3 consecutive classes.
    # We do this by checking every "window" of 4 slots. The sum of
    # classes in any 4-slot window cannot be greater than 3.
    for s in all_sections:
        for d in all_days:
            # Iterate through all possible start-of-window slots
            for sl in range(num_slots_per_day - 3): # (e.g., if 8 slots, 0,1,2,3,4)
                window = [is_class_scheduled[s, d, sl + i] for i in range(4)]
                model.Add(sum(window) <= 3)


    # --- 6. Define the Objective (NEW) ---
    # This combines both soft constraints.
    # We assign a "cost" to each slot.
    
    # We want to MINIMIZE this total cost.
    objective_terms = []
    
    for s in all_sections:
        for d in all_days:
            for sl in all_slots:
                # 1. Low cost for packing:
                #    Cost 'sl' for any class in this slot.
                #    Pushes classes to earlier (lower 'sl') slots.
                objective_terms.append(is_class_scheduled[s, d, sl] * sl)
                
                # 2. High cost for isolation:
                #    Add a big penalty if this class is isolated.
                #    This makes the solver prioritize avoiding this.
                objective_terms.append(is_isolated[s, d, sl] * 1000) # High penalty
    
    model.Minimize(sum(objective_terms))


    # --- 7. Create the Solver and Solve ---
    solver = cp_model.CpSolver()
    # Give the solver a bit more time if needed, as this is complex
    solver.parameters.max_time_in_seconds = 30.0 
    status = solver.Solve(model) 

    # --- 8. Process the Results ---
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
                            found_class = c_data['code']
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