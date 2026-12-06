from flask import Flask, render_template, request, jsonify, g, redirect, url_for
import sqlite3
import time
import os

# ---------- SECURITY & LOGIN ----------
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import (
    LoginManager, UserMixin,
    login_user, login_required,
    logout_user, current_user
)

# ======================================================
# FLASK APP SETUP (ORDER MATTERS)
# ======================================================
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_super_secret_key_here'

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, 'lost_and_found.db')

UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ======================================================
# LOGIN MANAGER
# ======================================================
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# ======================================================
# USER MODEL
# ======================================================
class User(UserMixin):
    def __init__(self, id, username):
        self.id = id
        self.username = username

@login_manager.user_loader
def load_user(user_id):
    db = get_db()
    row = db.execute(
        "SELECT id, username FROM users WHERE id = ?",
        (user_id,)
    ).fetchone()
    if row:
        return User(row['id'], row['username'])
    return None

# ======================================================
# DATABASE HANDLING
# ======================================================
def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db:
        db.close()

def init_db():
    with app.app_context():
        db = get_db()

        db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            contact_email TEXT
        )
        """)

        db.execute("""
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY,
            item_type TEXT NOT NULL,
            category TEXT NOT NULL,
            title TEXT,
            description TEXT,
            contact TEXT NOT NULL,
            location TEXT,
            item_date INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            image_path TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
        """)

        db.commit()

# ======================================================
# HELPERS
# ======================================================
def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def check_for_matches(new_item):
    db = get_db()
    target_type = 'Lost' if new_item['item_type'] == 'Found' else 'Found'

    rows = db.execute("""
        SELECT id, item_type, title, category, location, description, contact, item_date
        FROM items
        WHERE item_type = ?
          AND category = ?
          AND location = ?
        ORDER BY item_date DESC
        LIMIT 5
    """, (target_type, new_item['category'], new_item['location'])).fetchall()

    return [dict(r) for r in rows]

# ======================================================
# AUTH ROUTES
# ======================================================
@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        db = get_db()
        username = request.form['username']
        password = request.form['password']
        email = request.form.get('email')

        if db.execute(
            "SELECT id FROM users WHERE username = ?",
            (username,)
        ).fetchone():
            return render_template('signup.html', message='Username already exists.')

        db.execute(
            "INSERT INTO users (username, password_hash, contact_email) VALUES (?, ?, ?)",
            (username, generate_password_hash(password), email)
        )
        db.commit()
        return redirect(url_for('login'))

    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))

    if request.method == 'POST':
        db = get_db()
        row = db.execute(
            "SELECT * FROM users WHERE username = ?",
            (request.form['username'],)
        ).fetchone()

        if row and check_password_hash(row['password_hash'], request.form['password']):
            login_user(User(row['id'], row['username']))
            return redirect(url_for('index'))

        return render_template('login.html', message='Invalid credentials.')

    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# ======================================================
# API ROUTES
# ======================================================
@app.route('/api/post_item', methods=['POST'])
@login_required
def post_item():
    data = request.form.to_dict()

    required = ['type', 'category', 'title', 'location', 'description', 'contact']
    if not all(data.get(f) for f in required):
        return jsonify(success=False, message="Missing fields"), 400

    item_type = data['type'].capitalize()
    if item_type not in ('Lost', 'Found'):
        return jsonify(success=False, message="Invalid type"), 400

    image = request.files.get('image')
    image_path = None

    if image and image.filename and allowed_file(image.filename):
        filename = secure_filename(image.filename)
        unique_name = f"{int(time.time())}_{filename}"
        image.save(os.path.join(app.config['UPLOAD_FOLDER'], unique_name))
        image_path = f"static/uploads/{unique_name}"

    db = get_db()
    cursor = db.execute("""
        INSERT INTO items
        (item_type, category, title, description, contact, location, item_date, user_id, image_path)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        item_type,
        data['category'],
        data['title'],
        data['description'],
        data['contact'],
        data['location'],
        int(time.time()),
        current_user.id,
        image_path
    ))
    db.commit()

    matches = check_for_matches({
        'item_type': item_type,
        'category': data['category'],
        'location': data['location']
    })

    return jsonify(success=True, item_id=cursor.lastrowid, matches_found=matches)

@app.route('/api/items/<item_type>')
def get_items(item_type):
    item_type = item_type.capitalize()
    if item_type not in ('Lost', 'Found'):
        return jsonify(success=False), 400

    db = get_db()
    rows = db.execute("""
        SELECT id, item_type, title, category, location,
               description, contact, item_date, image_path
        FROM items
        WHERE item_type = ?
        ORDER BY item_date DESC
    """, (item_type,)).fetchall()

    return jsonify(success=True, items=[dict(r) for r in rows])

# ======================================================
# MAIN PAGE
# ======================================================
@app.route('/')
@login_required
def index():
    return render_template('index.html', username=current_user.username)

# ======================================================
# RUN
# ======================================================
if __name__ == '__main__':
    init_db()
    app.run(debug=True)