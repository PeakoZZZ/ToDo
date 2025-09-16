from datetime import datetime, datetime
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
import enum
import os
from dotenv import load_dotenv

load_dotenv()

#Flask app setup
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///todo.db'#Configures db URI. Includes SQLite file in working directory
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret") #Secret key for signing session, in production set SECRET_KEY env variable in your env

# Initialize the SQLAlchemy object with the Flask app. allows developers to work with databases using Python objects
db = SQLAlchemy(app)

#---Domain model / schema---

# Enum for task priority levels
class Priority(enum.Enum):
    low = "Low"
    medium = "Medium"
    high = "High"

#The Task table model
class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=True)
    due_date = db.Column(db.Date, nullable=True)
    priority = db.Column(db.Enum(Priority), default=Priority.medium, nullable=False)
    completed = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    #Checks if tasks are overdue
    def is_overdue(self):
        return (self.due_date is not None) and (not self.completed) and (self.due_date < date.today())


#---Routes---

# Home page route with filtering and sorting
@app.route("/", methods=["GET"])
def index():
    # Read filter + sort options from the query string. Provide sensible defaults.
    show = request.args.get("show", "all")
    sort = request.args.get("sort", "created_desc")

    # Start with a base query for Task
    query = Task.query

    # Apply filter based on "show" parameter
    if show == "active":
        query = query.filter_by(completed=False)
    elif show == "completed":
        query = query.filter_by(completed=True)
    elif show == "overdue":
        today = date.today()
        query = query.filter(Task.due_date != None, Task.due_date < today, Task.completed == False)

    # Apply sorting based on "sort" parameter
    if sort == "created_asc":
        query = query.order_by(Task.created_at.asc())
    elif sort == "created_desc":
        query = query.order_by(Task.created_at.desc())
    elif sort == "due_asc":
        query = query.order_by(Task.due_date.asc().nulls_last())
    elif sort == "due_desc":
        query = query.order_by(Task.due_date.desc().nulls_last())
    elif sort == "priority_desc":
        query = query.order_by(Task.priority.desc(), Task.created_at.desc())
    elif sort == "priority_asc":
        query = query.order_by(Task.priority.asc(), Task.created_at.desc())

    # Execute the query to get the list of tasks
    tasks = query.all()

    return render_template("index.html", tasks=tasks, show=show, sort=sort, Priority=Priority)

#Create a new task (form submission from home page)
@app.route("/add", methods=["POST"])
def add():
    # Pulls fields from the POST form
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip() or None
    due_date_raw = request.form.get("due_date") or None
    priority_raw = request.form.get("priority", "medium")

    #Validate: title is required
    if not title:
        flash("Title is required.", "danger")
        return redirect(url_for("index"))

    #Parse due date if provided
    due_date = None
    if due_date_raw:
        try:
            due_date = datetime.strptime(due_date_raw, "%Y-%m-%d").date()
        except ValueError:
            flash("Invalid date format.", "danger")

    # Convert the string into a Priority enum; fallback to Medium on bad input
    try:
        priority = Priority[priority_raw]
    except KeyError:
        priority = Priority.medium

    # Create and save the new task
    task = Task(title=title, description=description, due_date=due_date, priority=priority)
    db.session.add(task)
    db.session.commit()
    flash("Task added!", "success")
    return redirect(url_for("index"))

#Toggle task completion status
@app.route("/toggle/<int:task_id>", methods=["POST"])
def toggle(task_id):
    task = Task.query.get_or_404(task_id)
    task.completed = not task.completed
    db.session.commit()
    return redirect(url_for("index", **request.args))

#delete a task
@app.route("/delete/<int:task_id>", methods=["POST"])
def delete(task_id):
    task = Task.query.get_or_404(task_id)
    db.session.delete(task)
    db.session.commit()
    flash("Task deleted.", "info")
    return redirect(url_for("index", **request.args))

#Edit a task (GET shows form, POST processes it)
@app.route("/edit/<int:task_id>", methods=["GET", "POST"])
def edit(task_id):
    task = Task.query.get_or_404(task_id)
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        if not title:
            flash("Title is required.", "danger")
            return redirect(url_for("edit", task_id=task_id))

        # Update fields
        task.title = title
        task.description = request.form.get("description", "").strip() or None

        # Parse or clear due date 
        due_date_raw = request.form.get("due_date") or None
        if due_date_raw:
            try:
                task.due_date = datetime.strptime(due_date_raw, "%Y-%m-%d").date()
            except ValueError:
                flash("Invalid date format.", "danger")
        else:
            task.due_date = None

        # Update priority with validation
        priority_raw = request.form.get("priority", "medium")
        try:
            task.priority = Priority[priority_raw]
        except KeyError:
            task.priority = Priority.medium

        # Links checkbox to completed status
        task.completed = bool(request.form.get("completed"))

        # Save changes
        db.session.commit()
        flash("Task updated.", "success")
        return redirect(url_for("index"))
    
    # GET request - show the edit form
    return render_template("edit.html", task=task, Priority=Priority)

# add this near the bottom, before app.run():
def init_db():
    with app.app_context():
        db.create_all()

if __name__ == "__main__":
    init_db()
    app.run(debug=True, host="127.0.0.1", port=5000)