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
    
    # 🏗️ AI Engine: Tasks config with work units and productivity
    # Productivity values as per user requirement (Gangs: 1 skilled + 1 helper)
    tasks_config = [
        # Phase, Name, WorkUnits, UnitType, GangType, Productivity(Units/Day/Gang)
        (1, "Design & Approvals", 1, "Project", "Team", 0.05),
        
        (2, "Excavation", area * 1.5, "m3", "Gangs", 15), 
        (2, "Foundation concrete", area, "m2", "Gangs", 8),
    ]
    
    # Structural Slabs per floor
    for f in range(1, floors + 1):
        tasks_config.append((3, f"Floor {f} Slab Shuttering", area, "m2", "Carpenters", 10))
    
    tasks_config.extend([
        (4, "Internal Brickwork", total_floor_area * 0.4, "m3", "Masons", 1.25),
        (4, "Plastering Work", total_floor_area * 2, "m2", "Masons", 10),
        
        (5, "Electrical wiring", total_floor_area / 20, "rooms", "Electricians", 3),
        (5, "Plumbing & Drainage", total_floor_area / 20, "rooms", "Plumbers", 2),
        
        (6, "Flooring", total_floor_area, "m2", "Masons", 12),
        (6, "Painting", total_floor_area * 3, "m2", "Painters", 12)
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
    
    for priority, name, units, unit_type, gang_name, prod in tasks_config:
        phase_days = max(1, round(project_duration * phase_weights[priority]))
        
        # Calculate portion of phase days for this specific task
        tasks_in_phase = len([t for t in tasks_config if t[0] == priority])
        duration = max(1, round(phase_days / tasks_in_phase))
        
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
    new_project["name"] = new_project.get("name", f"AI Project #{new_project['id']}")
    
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
    
    # 🔄 Smart Rescheduling: shifts ONLY future unfinished tasks if delayed
    if delay_days > 0 and task["status"] != "Completed":
        task["status"] = "Delayed"
        task_index = project["tasks"].index(task)
        
        # Extend current task end date
        current_end = datetime.strptime(task["end_date"], "%Y-%m-%d")
        new_end = current_end + timedelta(days=delay_days)
        task["end_date"] = new_end.strftime("%Y-%m-%d")
        task["duration"] = int(task["duration"]) + delay_days
        
        # Shift all dependent unfinished future tasks forward
        shift_date = new_end
        for i in range(task_index + 1, len(project["tasks"])):
            next_task = project["tasks"][i]
            
            # Do NOT shift completed tasks
            if next_task.get("status") == "Completed" or next_task.get("progress") == 100:
                continue
                
            next_task["start_date"] = shift_date.strftime("%Y-%m-%d")
            next_duration = int(next_task["duration"])
            shift_date += timedelta(days=next_duration)
            next_task["end_date"] = shift_date.strftime("%Y-%m-%d")
            
    # Update overarching project status if all tasks completed
    all_completed = all(t["status"] == "Completed" for t in project["tasks"])
    if all_completed:
        project["status"] = "Completed"
        
    save_data(data)
    return jsonify(project)

if __name__ == "__main__":
    app.run(debug=True, port=5000)
