from flask import Flask, render_template, request, redirect, session, flash, url_for
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import os
from werkzeug.utils import secure_filename
from flask_mail import Mail, Message
from itsdangerous import URLSafeTimedSerializer

# =========================================================
# APP CONFIGURATION
# =========================================================
app = Flask(__name__)
app.secret_key = "myverysecretkey"

UPLOAD_FOLDER = 'static/uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# ---------------- Mail Configuration ----------------
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'swarna030204@gmail.com'
app.config['MAIL_PASSWORD'] = 'plik iibt tlhr jagw'

mail = Mail(app)
serializer = URLSafeTimedSerializer(app.secret_key)

# =========================================================
# DATABASE CONNECTION
# =========================================================
def get_db_connection():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

# =========================================================
# DATABASE TABLES CREATION
# =========================================================
def init_db():
    with get_db_connection() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            email TEXT UNIQUE,
            password TEXT,
            profile_pic TEXT DEFAULT 'default.png',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            title TEXT,
            content TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        """)

init_db()

# =========================================================
# HELPER FUNCTIONS
# =========================================================

def allowed_file(filename):
    """Check file extension"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def login_required():
    """Check if user logged in"""
    if 'user_id' not in session:
        return False
    return True


# =========================================================
# HOME ROUTE
# =========================================================
@app.route('/')
def home():
    if 'user_id' in session:
        return redirect(url_for('viewall'))
    return redirect(url_for('login'))


# =========================================================
# STATIC PAGES
# =========================================================
@app.route('/about')
def about():
    return render_template('about.html')


@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        message = request.form.get('message')

        # Basic validation
        if not name or not email or not message:
            flash("All fields required", "danger")
            return redirect(url_for('contact'))

        flash("Message sent successfully!", "success")
        return redirect(url_for('contact'))

    return render_template('contact.html')


# =========================================================
# AUTHENTICATION
# =========================================================

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')

        if not username or not email or not password:
            flash("All fields required", "danger")
            return redirect(url_for('register'))

        hashed_pw = generate_password_hash(password)

        try:
            with get_db_connection() as conn:
                conn.execute(
                    "INSERT INTO users (username, email, password) VALUES (?, ?, ?)",
                    (username, email, hashed_pw)
                )
            flash("Registration successful", "success")
            return redirect(url_for('login'))
        except:
            flash("Username or Email already exists", "danger")

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        with get_db_connection() as conn:
            user = conn.execute(
                "SELECT * FROM users WHERE username=?",
                (username,)
            ).fetchone()

        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['email'] = user['email']

            flash("Login successful", "success")
            return redirect(url_for('viewall'))

        flash("Invalid credentials", "danger")

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash("Logged out", "info")
    return redirect(url_for('login'))


# =========================================================
# FORGOT PASSWORD
# =========================================================

@app.route('/forgot', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form.get('email')

        with get_db_connection() as conn:
            user = conn.execute(
                "SELECT * FROM users WHERE email=?",
                (email,)
            ).fetchone()

        if not user:
            flash("Email not found", "danger")
            return redirect(url_for('forgot_password'))

        token = serializer.dumps(email, salt='reset-password')
        link = url_for('reset_password', token=token, _external=True)

        msg = Message(
            "Password Reset",
            sender=app.config['MAIL_USERNAME'],
            recipients=[email]
        )
        msg.body = f"Click here to reset your password:\n{link}"

        mail.send(msg)

        flash("Reset link sent to email", "success")
        return redirect(url_for('login'))

    return render_template('forgot.html')


@app.route('/reset_password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    try:
        email = serializer.loads(token, salt='reset-password', max_age=300)
    except:
        flash("Invalid or expired link", "danger")
        return redirect(url_for('login'))

    if request.method == 'POST':
        password = generate_password_hash(request.form.get('password'))

        with get_db_connection() as conn:
            conn.execute(
                "UPDATE users SET password=? WHERE email=?",
                (password, email)
            )

        flash("Password updated", "success")
        return redirect(url_for('login'))

    return render_template('reset_password.html')


# =========================================================
# PROFILE
# =========================================================

@app.route('/profile', methods=['GET', 'POST'])
def profile():
    if not login_required():
        return redirect(url_for('login'))

    with get_db_connection() as conn:
        if request.method == 'POST':
            username = request.form.get('name')
            email = request.form.get('email')
            file = request.files.get('profile_pic')

            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

                conn.execute(
                    "UPDATE users SET username=?, email=?, profile_pic=? WHERE id=?",
                    (username, email, filename, session['user_id'])
                )
            else:
                conn.execute(
                    "UPDATE users SET username=?, email=? WHERE id=?",
                    (username, email, session['user_id'])
                )

            session['username'] = username
            session['email'] = email

            flash("Profile updated", "success")
            return redirect(url_for('profile'))

        user = conn.execute(
            "SELECT * FROM users WHERE id=?",
            (session['user_id'],)
        ).fetchone()

    return render_template('profile.html', user=user)


# =========================================================
# NOTES CRUD
# =========================================================

@app.route('/viewall')
def viewall():
    if not login_required():
        return redirect(url_for('login'))

    with get_db_connection() as conn:
        notes = conn.execute(
            "SELECT * FROM notes WHERE user_id=? ORDER BY created_at DESC",
            (session['user_id'],)
        ).fetchall()

    return render_template('viewnotes.html', notes=notes)


@app.route('/addnote', methods=['GET', 'POST'])
def addnote():
    if not login_required():
        return redirect(url_for('login'))

    if request.method == 'POST':
        title = request.form.get('title')
        content = request.form.get('content')

        if not title or not content:
            flash("All fields required", "danger")
            return redirect(url_for('addnote'))

        with get_db_connection() as conn:
            conn.execute(
                "INSERT INTO notes (title, content, user_id) VALUES (?, ?, ?)",
                (title, content, session['user_id'])
            )

        flash("Note added", "success")
        return redirect(url_for('viewall'))

    return render_template('addnote.html')


@app.route('/viewnotes/<int:note_id>')
def viewnotes(note_id):
    if not login_required():
        return redirect(url_for('login'))

    with get_db_connection() as conn:
        note = conn.execute(
            "SELECT * FROM notes WHERE id=? AND user_id=?",
            (note_id, session['user_id'])
        ).fetchone()

    if not note:
        flash("Note not found", "danger")
        return redirect(url_for('viewall'))

    return render_template('singlenote.html', note=note)


@app.route('/updatenote/<int:note_id>', methods=['GET', 'POST'])
def updatenote(note_id):
    if not login_required():
        return redirect(url_for('login'))

    with get_db_connection() as conn:
        note = conn.execute(
            "SELECT * FROM notes WHERE id=? AND user_id=?",
            (note_id, session['user_id'])
        ).fetchone()

        if not note:
            flash("Note not found", "danger")
            return redirect(url_for('viewall'))

        if request.method == 'POST':
            conn.execute(
                "UPDATE notes SET title=?, content=? WHERE id=? AND user_id=?",
                (request.form.get('title'), request.form.get('content'),
                 note_id, session['user_id'])
            )

            flash("Note updated", "success")
            return redirect(url_for('viewall'))

    return render_template('updatenote.html', note=note)


@app.route('/deletenote/<int:note_id>', methods=['POST'])
def deletenote(note_id):
    if not login_required():
        return redirect(url_for('login'))

    with get_db_connection() as conn:
        conn.execute(
            "DELETE FROM notes WHERE id=? AND user_id=?",
            (note_id, session['user_id'])
        )

    flash("Note deleted", "info")
    return redirect(url_for('viewall'))


# =========================================================
# RUN APPLICATION
# =========================================================
if __name__ == '__main__':
    app.run(debug=True)