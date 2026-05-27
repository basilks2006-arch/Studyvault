from flask import Flask, render_template, request, redirect, session, url_for
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import sqlite3
import os

app = Flask(__name__)
app.secret_key = "studyvault_secret_key"

UPLOAD_FOLDER = "uploads"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

def init_db():
    conn = sqlite3.connect("studyvault.db")
    c = conn.cursor()

    c.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        role TEXT DEFAULT 'user'
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS notes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        content TEXT,
        filename TEXT,
        user_id INTEGER
    )
    """)

    admin_password = generate_password_hash("admin123")
    c.execute("INSERT OR IGNORE INTO users (username, password, role) VALUES (?, ?, ?)",
              ("admin", admin_password, "admin"))

    conn.commit()
    conn.close()

init_db()

@app.route("/")
def home():
    return redirect("/login")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = generate_password_hash(request.form["password"])

        conn = sqlite3.connect("studyvault.db")
        c = conn.cursor()
        try:
            c.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, password))
            conn.commit()
        except:
            conn.close()
            return "Username already exists"
        conn.close()
        return redirect("/login")

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = sqlite3.connect("studyvault.db")
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE username=?", (username,))
        user = c.fetchone()
        conn.close()

        if user and check_password_hash(user[2], password):
            session["user_id"] = user[0]
            session["username"] = user[1]
            session["role"] = user[3]

            if user[3] == "admin":
                return redirect("/admin")
            return redirect("/dashboard")

        return "Invalid username or password"

    return render_template("login.html")

@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect("/login")

    conn = sqlite3.connect("studyvault.db")
    c = conn.cursor()
    c.execute("SELECT * FROM notes WHERE user_id=?", (session["user_id"],))
    notes = c.fetchall()
    conn.close()

    return render_template("dashboard.html", notes=notes)

@app.route("/add", methods=["GET", "POST"])
def add_note():
    if "user_id" not in session:
        return redirect("/login")

    if request.method == "POST":
        title = request.form["title"]
        content = request.form["content"]
        file = request.files["file"]

        filename = ""
        if file and file.filename:
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))

        conn = sqlite3.connect("studyvault.db")
        c = conn.cursor()
        c.execute("INSERT INTO notes (title, content, filename, user_id) VALUES (?, ?, ?, ?)",
                  (title, content, filename, session["user_id"]))
        conn.commit()
        conn.close()

        return redirect("/dashboard")

    return render_template("add_note.html")
@app.route("/edit/<int:id>", methods=["GET", "POST"])
def edit_note(id):
    if "user_id" not in session:
        return redirect("/login")

    conn = sqlite3.connect("studyvault.db")
    c = conn.cursor()

    if request.method == "POST":
        title = request.form["title"]
        content = request.form["content"]

        c.execute("""
            UPDATE notes 
            SET title=?, content=? 
            WHERE id=? AND user_id=?
        """, (title, content, id, session["user_id"]))

        conn.commit()
        conn.close()
        return redirect("/dashboard")

    c.execute("SELECT * FROM notes WHERE id=? AND user_id=?", (id, session["user_id"]))
    note = c.fetchone()
    conn.close()

    return render_template("edit_note.html", note=note)
@app.route("/delete/<int:id>")
def delete_note(id):
    if "user_id" not in session:
        return redirect("/login")

    conn = sqlite3.connect("studyvault.db")
    c = conn.cursor()

    if session["role"] == "admin":
        c.execute("DELETE FROM notes WHERE id=?", (id,))
        conn.commit()
        conn.close()
        return redirect("/admin")

    c.execute("DELETE FROM notes WHERE id=? AND user_id=?", (id, session["user_id"]))
    conn.commit()
    conn.close()

    return redirect("/dashboard")

@app.route("/admin")
def admin():
    if "user_id" not in session or session["role"] != "admin":
        return redirect("/login")

    conn = sqlite3.connect("studyvault.db")
    c = conn.cursor()

    c.execute("SELECT COUNT(*) FROM users")
    total_users = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM notes")
    total_notes = c.fetchone()[0]

    c.execute("""
        SELECT notes.id, notes.title, notes.content, notes.filename, users.username
        FROM notes
        JOIN users ON notes.user_id = users.id
    """)
    notes = c.fetchall()

    conn.close()

    return render_template("admin.html", total_users=total_users, total_notes=total_notes, notes=notes)

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

if __name__ == "__main__":
    app.run(debug=True)