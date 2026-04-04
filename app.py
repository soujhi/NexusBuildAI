import json
import os
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, render_template

app = Flask(__name__)
# On Vercel, use /tmp for persistence (Note: this is transient and persists only during runtime)
DATA_FILE = "/tmp/projects.json" if os.environ.get("VERCEL") else "projects.json"

def load_data():
    if not os.path.exists(DATA_FILE):
        return {"projects": []}
    with open(DATA_FILE, "r") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return {"projects": []}

def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/projects", methods=["GET"])
def get_projects():
    data = load_data()
    return jsonify(data["projects"])

@app.route("/api/projects", methods=["POST"])
def create_project():
    data = load_data()
    new_project = request.json
    
    project_duration = int(new_project.get("duration", 30))
    floors = int(new_project.get("floors", 1))
    area = int(new_project.get("area", 100))
    
    total_floor_area = area * floors
    
    excavated_days = max(1, round(project_duration * 0.03))
    
    # 🏗️ AI Engine: Tasks config with work units and productivity
    tasks_config = [
        # Phase, Name, WorkUnits, UnitType, GangType, Productivity, FIXED_DURATION (Optional)
        (1, "Design & Approvals", 1, "Project", "Team", 0.05, None),
        
        (2, "Excavation", area * 1.5, "m3", "Gangs", 15, excavated_days), 
        (2, "Foundation concrete", area, "m2", "Gangs", 8, None),
    ]
    
    # Structural Slabs per floor
    for f in range(1, floors + 1):
        tasks_config.append((3, f"Floor {f} SLAB CASTING", area, "m2", "Carpenters", 10, None))
    
    tasks_config.extend([
        (4, "Internal Brickwork", total_floor_area * 0.4, "m3", "Masons", 1.25, None),
        (4, "Plastering Work", total_floor_area * 2, "m2", "Masons", 10, None),
        
        (5, "Electrical wiring", total_floor_area / 20, "rooms", "Electricians", 3, None),
        (5, "Plumbing & Drainage", total_floor_area / 20, "rooms", "Plumbers", 2, None),
        
        (6, "Flooring", total_floor_area, "m2", "Masons", 12, None),
        (6, "Painting", total_floor_area * 3, "m2", "Painters", 12, None)
    ])
    
    tasks = []
    task_id_counter = 1
    
    # Priority-based Phase Weight distribution
    phase_weights = {1:0.05, 2:0.1, 3:0.4, 4:0.2, 5:0.15, 6:0.1}
    
    start_date = datetime.now()
    current_phase_start = start_date
    current_phase = 1
    max_phase_end = current_phase_start
    
    total_gangs_sum = 0
    assigned_tasks = []
    
    for priority, name, units, unit_type, gang_name, prod, fixed_dur in tasks_config:
        phase_days = max(1, round(project_duration * phase_weights[priority]))
        
        # Calculate portion of phase days for this specific task
        tasks_in_phase = len([t for t in tasks_config if t[0] == priority])
        duration = fixed_dur if fixed_dur else max(1, round(phase_days / tasks_in_phase))
        
        # 🧠 AI Calculation: Labour Gangs per Day = Units / (Productivity * Duration)
        # This solves: Work = Units = Gangs * Prod * Days
        gangs_needed = round(units / (prod * duration), 2)
        total_gangs_sum += (gangs_needed * duration) 

        if priority > current_phase:
            current_phase_start = max_phase_end
            current_phase = priority
            
        task = {
            "id": task_id_counter,
            "name": name,
            "priority": priority,
            "duration": duration,
            "work_units": f"{round(units, 1)} {unit_type}",
            "gang_type": gang_name,
            "labour_assigned": f"{gangs_needed} {gang_name} Gangs (Team of 2)",
            "start_date": current_phase_start.strftime("%Y-%m-%d"),
            "status": "Pending",
            "progress": 0
        }
        
        end_date = current_phase_start + timedelta(days=duration)
        task["end_date"] = end_date.strftime("%Y-%m-%d")
        if end_date > max_phase_end: max_phase_end = end_date
        current_phase_start = end_date
        
        assigned_tasks.append(task)
        task_id_counter += 1
    
    new_project["tasks"] = assigned_tasks
    
    new_project["id"] = data["projects"][-1]["id"] + 1 if data["projects"] else 1
    # Use user provided name if exists, fallback to AI Project #
    new_project["name"] = new_project.get("name") or f"AI Project #{new_project['id']}"
    
    new_project["created_at"] = start_date.strftime("%Y-%m-%d %H:%M:%S")
    new_project["status"] = "Active"
    
    data["projects"].append(new_project)
    save_data(data)
    
    return jsonify(new_project), 201

@app.route("/api/projects/<int:project_id>/tasks/<int:task_id>", methods=["PUT"])
def update_task(project_id, task_id):
    data = load_data()
    project = next((p for p in data["projects"] if p["id"] == project_id), None)
    if not project:
        return jsonify({"error": "Project not found"}), 404
        
    task = next((t for t in project["tasks"] if t["id"] == task_id), None)
    if not task:
        return jsonify({"error": "Task not found"}), 404
        
    update_data = request.json
    progress = update_data.get("progress")
    delay_days = update_data.get("delay_days", 0)
    
    if progress is not None:
        task["progress"] = int(progress)
        if task["progress"] == 100:
            task["status"] = "Completed"
        elif task["progress"] > 0:
            task["status"] = "In Progress"
        else:
            task["status"] = "Pending"
    
    # 🔄 Smart Rescheduling: Absorbs delay by REDUCING the no of days in future tasks (Timeline Crashing)
    if delay_days > 0 and task["status"] != "Completed":
        task["status"] = "Delayed"
        task_index = project["tasks"].index(task)
        
        # Handle delay for current task (Extend end date & duration)
        current_end_date = datetime.strptime(task["end_date"], "%Y-%m-%d")
        new_end_date = current_end_date + timedelta(days=delay_days)
        task["end_date"] = new_end_date.strftime("%Y-%m-%d")
        task["duration"] = int(task["duration"]) + delay_days
        
        # Squeeze (Compress) the remaining timeline
        remaining_delay_to_absorb = delay_days
        current_ref_date = new_end_date
        
        for i in range(task_index + 1, len(project["tasks"])):
            next_t = project["tasks"][i]
            
            # Skip completed tasks
            if next_t.get("status") == "Completed":
                # If a task is completed, we can't compress it. Start of next task will be end of this one.
                # but we still need to continue tracking the timeline.
                current_ref_date = datetime.strptime(next_t["end_date"], "%Y-%m-%d")
                continue
            
            # Shift only the start date to the current end of previous task
            next_t["start_date"] = current_ref_date.strftime("%Y-%m-%d")
            
            # Reduce duration from future tasks to keep total timeline intact
            old_end_date = datetime.strptime(next_t["end_date"], "%Y-%m-%d")
            
            # Logic: We keep the original 'end_date' of the next task if possible to avoid shift.
            # However, if the current delay pushes us past the next task's end date, 
            # we squeeze that task to its minimum (1 day) and carry the rest of the squeeze to the task after that.
            
            new_duration_days = (old_end_date - current_ref_date).days
            
            if new_duration_days < 1:
                # Task is fully squeezed to 1 day. Further delay must be absorbed by future tasks.
                next_t["duration"] = 1
                next_end = current_ref_date + timedelta(days=1)
                next_t["end_date"] = next_end.strftime("%Y-%m-%d")
                current_ref_date = next_end
            else:
                # Task can absorb some or all of the delay
                next_t["duration"] = new_duration_days
                next_t["end_date"] = old_end_date.strftime("%Y-%m-%d")
                current_ref_date = old_end_date
            
    # Update overarching project status if all tasks completed
    all_completed = all(t["status"] == "Completed" for t in project["tasks"])
    if all_completed:
        project["status"] = "Completed"
        
    save_data(data)
    return jsonify(project)

if __name__ == "__main__":
    app.run(debug=True, port=5000)
