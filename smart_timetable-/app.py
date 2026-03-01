"""
Smart AI Timetable Assistant - Flask Backend
Production-ready hackathon-level application with intelligent scheduling.
"""

import json
import os
import re
import sqlite3
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, render_template, request, jsonify, redirect, url_for

# -----------------------------------------------------------------------------
# App & Config
# -----------------------------------------------------------------------------
_here = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__, template_folder=os.path.join(_here, 'templates'), static_folder=os.path.join(_here, 'static'))
app.config['SECRET_KEY'] = 'smart-timetable-secret-key-2024'
DATABASE = os.path.join(_here, 'database.db')

# Default user for single-user mode (extend to auth later)
DEFAULT_USER_ID = 1

# Sleep hours constraint (no scheduling 10 PM - 6 AM)
SLEEP_START_HOUR = 22
SLEEP_END_HOUR = 6


def get_db():
    """Get SQLite connection with row factory."""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def get_user_profile(user_id):
    """Return user row as dict or None."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def init_db():
    """Create all tables and relationships."""
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Migrate users table: add onboarding and profile columns if missing
    for col, typ in [
        ('user_type', 'TEXT'),
        ('education_level', 'TEXT'),
        ('study_preference', 'TEXT'),
        ('available_hours', 'REAL'),
        ('work_start', 'TEXT'),
        ('work_end', 'TEXT'),
        ('focus_time', 'TEXT'),
        ('onboarding_done', 'INTEGER DEFAULT 0'),
        ('existing_schedule', 'TEXT'),
        ('password', 'TEXT'),
        ('coins', 'INTEGER DEFAULT 0'),
        ('bananas', 'INTEGER DEFAULT 0'),
    ]:
        try:
            cur.execute(f'ALTER TABLE users ADD COLUMN {col} {typ}')
        except sqlite3.OperationalError:
            pass

    cur.execute("""
        CREATE TABLE IF NOT EXISTS tree_growth (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL UNIQUE,
            growth_points INTEGER DEFAULT 0,
            tree_level INTEGER DEFAULT 0,
            weekly_completion_rate REAL DEFAULT 0,
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            color TEXT DEFAULT '#6366f1',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS goals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            goal_type TEXT NOT NULL,
            deadline DATE NOT NULL,
            target_date DATE,
            priority INTEGER DEFAULT 2,
            progress_percent INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            subject_id INTEGER,
            title TEXT NOT NULL,
            description TEXT,
            scheduled_date DATE,
            scheduled_time TEXT,
            duration_minutes INTEGER DEFAULT 60,
            deadline DATE,
            priority INTEGER DEFAULT 2,
            completed INTEGER DEFAULT 0,
            completed_at TIMESTAMP,
            is_goal_task INTEGER DEFAULT 0,
            goal_id INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (subject_id) REFERENCES subjects(id),
            FOREIGN KEY (goal_id) REFERENCES goals(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS exams (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            subject_id INTEGER,
            name TEXT NOT NULL,
            exam_date DATE NOT NULL,
            difficulty TEXT DEFAULT 'Medium',
            importance INTEGER DEFAULT 3,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (subject_id) REFERENCES subjects(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS performance_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            log_date DATE NOT NULL,
            tasks_completed INTEGER DEFAULT 0,
            tasks_total INTEGER DEFAULT 0,
            study_minutes INTEGER DEFAULT 0,
            productivity_score REAL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    conn.commit()
    conn.close()


# -----------------------------------------------------------------------------
# Intelligent Logic (Rule-based; ready for AI integration later)
# -----------------------------------------------------------------------------

def generate_goal_plan(goal_type: str, deadline: str, available_hours: float, goal_id: int, title: str, priority: int = 2) -> list:
    """
    Break goals into daily/weekly tasks and return list of task dicts.
    - Long term: weekly study plans
    - Short term: daily tasks
    """
    conn = get_db()
    cur = conn.cursor()
    deadline_dt = datetime.strptime(deadline, '%Y-%m-%d').date()
    today = datetime.now().date()
    days_remaining = (deadline_dt - today).days
    if days_remaining <= 0:
        conn.close()
        return []

    # Get existing busy slots (tasks + exams) to avoid overlap
    cur.execute(
        "SELECT scheduled_date, scheduled_time, duration_minutes FROM tasks WHERE user_id = ? AND completed = 0 AND scheduled_date IS NOT NULL",
        (DEFAULT_USER_ID,)
    )
    busy = cur.fetchall()
    cur.execute("SELECT exam_date FROM exams WHERE user_id = ?", (DEFAULT_USER_ID,))
    exam_dates = {row[0] for row in cur.fetchall()}
    conn.close()

    # Available hours per day (cap by available_hours and days)
    total_hours_needed = min(available_hours * days_remaining, available_hours * 14)  # cap spread
    hours_per_day = total_hours_needed / days_remaining if days_remaining else 0
    priority_mult = {1: 1.2, 2: 1.0, 3: 0.8}.get(priority, 1.0)
    hours_per_day *= priority_mult

    tasks_to_insert = []
    if goal_type == 'short_term':
        # Daily chunks (e.g. 1–2 hour blocks per day)
        block_minutes = min(90, max(30, int(hours_per_day * 60)))
        current = today
        while current <= deadline_dt:
            if current in exam_dates:
                current += timedelta(days=1)
                continue
            for slot_hour in [9, 14, 19]:  # morning, afternoon, evening
                if slot_hour < SLEEP_END_HOUR or slot_hour >= SLEEP_START_HOUR:
                    continue
                tasks_to_insert.append({
                    'scheduled_date': current.isoformat(),
                    'scheduled_time': f'{slot_hour:02d}:00',
                    'duration_minutes': block_minutes,
                    'title': f'{title} (Day {(current - today).days + 1})',
                    'goal_id': goal_id,
                    'priority': priority,
                })
                if len(tasks_to_insert) >= days_remaining * 2:  # ~2 blocks per day max
                    break
            if len(tasks_to_insert) >= days_remaining * 2:
                break
            current += timedelta(days=1)
    else:
        # Long term: weekly milestones
        weeks = max(1, days_remaining // 7)
        hours_per_week = total_hours_needed / weeks
        current = today
        for w in range(weeks):
            week_start = current + timedelta(days=w * 7)
            if week_start > deadline_dt:
                break
            week_end = min(week_start + timedelta(days=6), deadline_dt)
            if week_start in exam_dates:
                continue
            block_min = min(120, max(45, int(hours_per_week * 60 / 4)))
            tasks_to_insert.append({
                'scheduled_date': week_start.isoformat(),
                'scheduled_time': '10:00',
                'duration_minutes': block_min,
                'title': f'{title} — Week {w + 1}',
                'goal_id': goal_id,
                'priority': priority,
            })

    return tasks_to_insert


def auto_reschedule(task_id: int) -> dict:
    """
    Find next available slot for a missed/incomplete task.
    Avoids exam days and sleep hours; may push lower priority tasks.
    """
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, priority, duration_minutes, title, subject_id FROM tasks WHERE id = ? AND user_id = ?",
        (task_id, DEFAULT_USER_ID)
    )
    row = cur.fetchone()
    if not row:
        conn.close()
        return {'success': False, 'error': 'Task not found'}

    duration = row['duration_minutes'] or 60
    priority = row['priority'] or 2

    # Get exam dates to avoid
    cur.execute("SELECT exam_date FROM exams WHERE user_id = ? AND exam_date >= date('now')", (DEFAULT_USER_ID,))
    exam_dates = {r[0] for r in cur.fetchall()}

    # Get existing tasks per day to find free slots
    cur.execute("""
        SELECT scheduled_date, scheduled_time, duration_minutes FROM tasks
        WHERE user_id = ? AND completed = 0 AND scheduled_date >= date('now')
        ORDER BY scheduled_date, scheduled_time
    """, (DEFAULT_USER_ID,))
    busy_slots = cur.fetchall()

    # Build busy intervals per day
    from collections import defaultdict
    busy_by_date = defaultdict(list)
    for r in busy_slots:
        d = r['scheduled_date']
        t = r['scheduled_time'] or '00:00'
        end_m = (int(t[:2]) * 60 + int(t[3:5]) + (r['duration_minutes'] or 60))
        busy_by_date[d].append((int(t[:2]) * 60 + int(t[3:5]), end_m))

    # Candidate slots: 8–21, step 30 min
    today = datetime.now().date()
    for day_delta in range(30):
        cand_date = (today + timedelta(days=day_delta)).isoformat()
        if cand_date in exam_dates:
            continue
        intervals = sorted(busy_by_date.get(cand_date, []))
        start_min = 8 * 60
        end_min = 21 * 60
        for s, e in intervals:
            if start_min + duration <= s:
                new_time = f'{start_min // 60:02d}:{start_min % 60:02d}'
                cur.execute(
                    "UPDATE tasks SET scheduled_date = ?, scheduled_time = ?, updated_at = ? WHERE id = ?",
                    (cand_date, new_time, datetime.utcnow().isoformat(), task_id)
                )
                conn.commit()
                conn.close()
                return {'success': True, 'scheduled_date': cand_date, 'scheduled_time': new_time}
            start_min = max(start_min, e)
        if start_min + duration <= end_min:
            new_time = f'{start_min // 60:02d}:{start_min % 60:02d}'
            cur.execute(
                "UPDATE tasks SET scheduled_date = ?, scheduled_time = ?, updated_at = ? WHERE id = ?",
                (cand_date, new_time, datetime.utcnow().isoformat(), task_id)
            )
            conn.commit()
            conn.close()
            return {'success': True, 'scheduled_date': cand_date, 'scheduled_time': new_time}

    conn.close()
    return {'success': False, 'error': 'No suitable slot found'}


def generate_exam_preparation_plan():
    """
    Priority score = importance * difficulty_weight / days_remaining.
    Auto-add revision slots for exams.
    """
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT e.id, e.name, e.exam_date, e.difficulty, e.importance, e.subject_id
        FROM exams e WHERE e.user_id = ? AND e.exam_date >= date('now')
        ORDER BY e.exam_date
    """, (DEFAULT_USER_ID,))
    exams = cur.fetchall()
    today = datetime.now().date()
    difficulty_map = {'Easy': 1, 'Medium': 2, 'Hard': 3}
    slots_to_add = []

    for e in exams:
        exam_date = datetime.strptime(e['exam_date'], '%Y-%m-%d').date()
        days_left = (exam_date - today).days
        if days_left <= 0:
            continue
        diff_val = difficulty_map.get(e['difficulty'] or 'Medium', 2)
        importance = e['importance'] or 3
        priority_score = (importance * diff_val) / max(1, days_left)
        # More time if hard + near
        minutes_per_day = min(180, max(30, int(priority_score * 25 + 30)))
        current = today
        added = 0
        max_slots = min(days_left * 2, 14)
        while current < exam_date and added < max_slots:
            cur.execute("""
                SELECT COUNT(*) as c FROM tasks
                WHERE user_id = ? AND scheduled_date = ? AND subject_id = ? AND completed = 0
            """, (DEFAULT_USER_ID, current.isoformat(), e['subject_id'] or 0))
            existing = cur.fetchone()['c']
            if existing < 2:
                slots_to_add.append({
                    'user_id': DEFAULT_USER_ID,
                    'subject_id': e['subject_id'],
                    'title': f"Revision: {e['name']}",
                    'scheduled_date': current.isoformat(),
                    'scheduled_time': '14:00',
                    'duration_minutes': minutes_per_day,
                    'priority': min(5, importance),
                })
                added += 1
            current += timedelta(days=1)

    for s in slots_to_add:
        cur.execute("""
            INSERT INTO tasks (user_id, subject_id, title, scheduled_date, scheduled_time, duration_minutes, priority)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (s['user_id'], s['subject_id'], s['title'], s['scheduled_date'], s['scheduled_time'],
              s['duration_minutes'], s['priority']))
    conn.commit()
    conn.close()
    return {'slots_added': len(slots_to_add)}


def calculate_productivity_score(user_id: int = DEFAULT_USER_ID, days: int = 7) -> float:
    """
    score = (completed_tasks / total_tasks) * consistency_factor
    consistency_factor = days_with_activity / days
    """
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT date(updated_at) as d, SUM(CASE WHEN completed = 1 THEN 1 ELSE 0 END) as done, COUNT(*) as total
        FROM tasks WHERE user_id = ? AND date(updated_at) >= date('now', ?)
        GROUP BY date(updated_at)
    """, (user_id, f'-{days} days'))
    rows = cur.fetchall()
    conn.close()
    if not rows:
        return 0.0
    total_done = sum(r['done'] for r in rows)
    total_all = sum(r['total'] for r in rows)
    if total_all == 0:
        return 0.0
    completion = total_done / total_all
    active_days = len(rows)
    consistency = active_days / min(days, (datetime.now().date() - (datetime.now().date() - timedelta(days=days))).days) if days else 1
    return round(completion * consistency * 100, 1)


# -----------------------------------------------------------------------------
# API Routes

# ---------------------- Signup API ----------------------
import re

@app.route('/api/signup', methods=['POST'])
def api_signup():
    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    email = (data.get('email') or '').strip()
    password = (data.get('password') or '').strip()
    if not name or not email or not password:
        return jsonify({'error': 'Please fill all required fields.'}), 400
    if len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters.'}), 400
    email_re = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
    if not email_re.match(email):
        return jsonify({'error': 'Invalid email format.'}), 400
    conn = get_db()
    cur = conn.cursor()
    cur.execute('SELECT id FROM users WHERE email = ?', (email,))
    if cur.fetchone():
        conn.close()
        return jsonify({'error': 'Email already registered.'}), 409
    cur.execute('INSERT INTO users (name, email, password) VALUES (?, ?, ?)', (name, email, password))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'redirect': '/onboarding'})
# -----------------------------------------------------------------------------

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/login')
def login_page():
    return render_template('index.html')


@app.route('/signup')
def signup_page():
    return render_template('signup.html')


@app.route('/onboarding')
def onboarding():
    return render_template('onboarding.html')


@app.route('/onboarding/next')
def onboarding_next():
    return render_template('onboarding_next.html')


@app.route('/api/login', methods=['POST'])
def api_login():
    """Validate email and password; return redirect or error. (tt2: single-user, no session.)"""
    data = request.get_json() or {}
    email = (data.get('email') or '').strip()
    password = (data.get('password') or '').strip()
    if not email:
        return jsonify({'error': 'Please fill all required fields.'}), 400
    if not password:
        return jsonify({'error': 'Please fill all required fields.'}), 400
    if len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters.'}), 400
    email_re = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
    if not email_re.match(email):
        return jsonify({'error': 'Invalid email format.'}), 400
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, password, onboarding_done FROM users WHERE email = ?", (email,))
    row = cur.fetchone()
    conn.close()
    if not row:
        return jsonify({'error': 'Invalid login credentials.'}), 401
    stored_password = row['password'] if row.get('password') else ''
    if not stored_password and email == 'demo@example.com' and password == 'demo123':
        pass
    elif stored_password != password:
        return jsonify({'error': 'Invalid login credentials.'}), 401
    redirect_to = url_for('dashboard') if row.get('onboarding_done') else url_for('onboarding')
    return jsonify({'redirect': redirect_to})


@app.route('/api/onboarding', methods=['POST'])
def api_onboarding():
    """Create/update user with onboarding data; return redirect to /onboarding/next."""
    data = request.get_json() or {}
    user_type = data.get('user_type')
    if not user_type or user_type not in ('student', 'working'):
        return jsonify({'error': 'user_type required (student or working)'}), 400
    name = (data.get('name', 'User') or 'User').strip() or 'User'
    existing_schedule = data.get('existing_schedule')
    existing_schedule_str = json.dumps(existing_schedule) if existing_schedule is not None else None
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id FROM users WHERE id = ?", (DEFAULT_USER_ID,))
    exists = cur.fetchone()
    if exists:
        cur.execute("""
            UPDATE users SET name = ?, user_type = ?, education_level = ?, study_preference = ?,
                available_hours = ?, work_start = ?, work_end = ?, focus_time = ?, existing_schedule = ?,
                onboarding_done = 0
            WHERE id = ?
        """, (
            name,
            user_type,
            data.get('education_level'),
            data.get('study_preference'),
            float(data.get('available_hours')) if data.get('available_hours') is not None else None,
            data.get('work_start'),
            data.get('work_end'),
            data.get('focus_time'),
            existing_schedule_str,
            DEFAULT_USER_ID,
        ))
    else:
        cur.execute("""
            INSERT INTO users (id, name, email, user_type, education_level, study_preference,
                available_hours, work_start, work_end, focus_time, existing_schedule, onboarding_done)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
        """, (
            DEFAULT_USER_ID,
            name,
            data.get('email') or 'user@example.com',
            user_type,
            data.get('education_level'),
            data.get('study_preference'),
            float(data.get('available_hours')) if data.get('available_hours') is not None else 2,
            data.get('work_start'),
            data.get('work_end'),
            data.get('focus_time'),
            existing_schedule_str,
        ))
    cur.execute("SELECT user_id FROM tree_growth WHERE user_id = ?", (DEFAULT_USER_ID,))
    if not cur.fetchone():
        cur.execute("INSERT INTO tree_growth (user_id) VALUES (?)", (DEFAULT_USER_ID,))
    conn.commit()
    conn.close()
    return jsonify({'redirect': url_for('onboarding_next')})


@app.route('/api/onboarding/complete', methods=['POST'])
def api_onboarding_complete():
    """Mark onboarding done for current user; return redirect to dashboard."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("UPDATE users SET onboarding_done = 1 WHERE id = ?", (DEFAULT_USER_ID,))
    conn.commit()
    conn.close()
    return jsonify({'redirect': url_for('dashboard')})


@app.route('/dashboard')
def dashboard():
    profile = get_user_profile(DEFAULT_USER_ID)
    return render_template('dashboard.html', profile=profile or {})


@app.route('/timetable')
def timetable():
    return render_template('timetable.html')


@app.route('/goals')
def goals_page():
    return render_template('goals.html')


@app.route('/exams')
def exams_page():
    return render_template('exams.html')


@app.route('/analytics')
def analytics():
    return render_template('analytics.html')


@app.route('/tree')
def tree_page():
    return render_template('tree.html')


@app.route('/shop')
def shop_page():
    return render_template('shop.html')


@app.route('/rooms')
def rooms_page():
    return render_template('study_room.html')


@app.route('/profile')
def profile_page():
    profile = get_user_profile(DEFAULT_USER_ID)
    return render_template('profile.html', profile=profile or {})


# ---------- Stub APIs for Tree, Shop, Rooms, Profile (tt2 minimal) ----------
@app.route('/api/tree-growth')
def api_tree_growth():
    return jsonify({'tree_level': 0, 'growth_points': 0, 'weekly_completion_rate': 0, 'stage_name': 'Seed', 'bananas': 0})


@app.route('/api/me')
def api_me():
    """Return current user profile for dashboard and schedule logic (includes coins, bananas)."""
    profile = get_user_profile(DEFAULT_USER_ID)
    if not profile:
        return jsonify({'error': 'Not found'}), 404
    return jsonify(dict(profile))


@app.route('/api/shop/buy-banana', methods=['POST'])
def api_shop_buy_banana():
    """Spend 2 coins to get 1 banana. Returns new coins and bananas."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT coins, bananas FROM users WHERE id = ?", (DEFAULT_USER_ID,))
    row = cur.fetchone()
    if not row:
        conn.close()
        return jsonify({'error': 'Not found'}), 404
    coins = row['coins'] or 0
    bananas = row['bananas'] or 0
    if coins < 2:
        conn.close()
        return jsonify({'error': 'Not enough coins. Complete tasks to earn more!', 'coins': coins, 'bananas': bananas}), 400
    cur.execute("UPDATE users SET coins = ?, bananas = ? WHERE id = ?", (coins - 2, bananas + 1, DEFAULT_USER_ID))
    conn.commit()
    conn.close()
    return jsonify({'coins': coins - 2, 'bananas': bananas + 1})


@app.route('/api/feed-monkey', methods=['POST'])
def api_feed_monkey():
    """Spend 1 banana to feed the monkey. Returns new bananas count."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT bananas FROM users WHERE id = ?", (DEFAULT_USER_ID,))
    row = cur.fetchone()
    if not row:
        conn.close()
        return jsonify({'error': 'Not found'}), 404
    bananas = row['bananas'] or 0
    if bananas < 1:
        conn.close()
        return jsonify({'error': 'No bananas. Buy some in the Shop!', 'bananas': 0}), 400
    cur.execute("UPDATE users SET bananas = ? WHERE id = ?", (bananas - 1, DEFAULT_USER_ID))
    conn.commit()
    conn.close()
    return jsonify({'bananas': bananas - 1})


@app.route('/api/rooms', methods=['GET'])
def api_rooms_list():
    return jsonify([])


@app.route('/api/rooms', methods=['POST'])
def api_rooms_create():
    return jsonify({'error': 'Not available in this version.'}), 400


@app.route('/api/rooms/join', methods=['POST'])
def api_rooms_join():
    return jsonify({'error': 'Not available in this version.'}), 400


@app.route('/api/rooms/<int:rid>')
def api_room_detail(rid):
    return jsonify({'error': 'Not found.'}), 404


@app.route('/api/activity', methods=['POST'])
def api_activity():
    return jsonify({'ok': True})


@app.route('/api/profile', methods=['PUT'])
def api_profile_update():
    """Update current user profile. Validate before saving."""
    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    email = (data.get('email') or '').strip()
    if not name:
        return jsonify({'error': 'Name is required.'}), 400
    if not email:
        return jsonify({'error': 'Email is required.'}), 400
    email_re = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
    if not email_re.match(email):
        return jsonify({'error': 'Invalid email format.'}), 400
    new_password = (data.get('password') or '').strip()
    if new_password and len(new_password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters.'}), 400
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id FROM users WHERE email = ? AND id != ?", (email, DEFAULT_USER_ID))
    if cur.fetchone():
        conn.close()
        return jsonify({'error': 'Email already in use.'}), 400
    cur.execute("SELECT existing_schedule FROM users WHERE id = ?", (DEFAULT_USER_ID,))
    row_existing = cur.fetchone()
    existing_schedule_val = (
        json.dumps(data['existing_schedule']) if data.get('existing_schedule') is not None
        else (row_existing['existing_schedule'] if row_existing else None)
    )
    av_hours = float(data['available_hours']) if data.get('available_hours') is not None else None
    if new_password:
        cur.execute("""
            UPDATE users SET name = ?, email = ?, user_type = ?, education_level = ?, study_preference = ?,
                work_start = ?, work_end = ?, focus_time = ?, available_hours = ?, password = ?, existing_schedule = ?
            WHERE id = ?
        """, (
            name, email, data.get('user_type'), data.get('education_level'), data.get('study_preference'),
            data.get('work_start'), data.get('work_end'), data.get('focus_time'), av_hours, new_password,
            existing_schedule_val, DEFAULT_USER_ID,
        ))
    else:
        cur.execute("""
            UPDATE users SET name = ?, email = ?, user_type = ?, education_level = ?, study_preference = ?,
                work_start = ?, work_end = ?, focus_time = ?, available_hours = ?, existing_schedule = ?
            WHERE id = ?
        """, (
            name, email, data.get('user_type'), data.get('education_level'), data.get('study_preference'),
            data.get('work_start'), data.get('work_end'), data.get('focus_time'), av_hours, existing_schedule_val,
            DEFAULT_USER_ID,
        ))
    conn.commit()
    cur.execute("SELECT * FROM users WHERE id = ?", (DEFAULT_USER_ID,))
    row = cur.fetchone()
    conn.close()
    return jsonify(dict(row)) if row else (jsonify({'error': 'Not found'}), 404)


@app.route('/api/profile/complete')
def api_profile_complete():
    """Return whether profile is complete for scheduling; used for dashboard popup."""
    profile = get_user_profile(DEFAULT_USER_ID)
    if not profile:
        return jsonify({'complete': False, 'missing': ['profile']})
    missing = []
    if not profile.get('onboarding_done'):
        missing.append('onboarding')
    if not profile.get('user_type'):
        missing.append('user_type')
    if (profile.get('user_type') or '').lower() == 'student' and not profile.get('study_preference'):
        missing.append('study_preference')
    if (profile.get('user_type') or '').lower() == 'working' and not profile.get('work_start'):
        missing.append('work_schedule')
    return jsonify({'complete': len(missing) == 0, 'missing': missing})


# ---------- Subjects ----------
@app.route('/api/subjects', methods=['GET'])
def get_subjects():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM subjects WHERE user_id = ? ORDER BY name", (DEFAULT_USER_ID,))
    rows = cur.fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/subjects', methods=['POST'])
def add_subject():
    data = request.get_json()
    name = data.get('name')
    color = data.get('color', '#6366f1')
    if not name:
        return jsonify({'error': 'Name required'}), 400
    conn = get_db()
    cur = conn.cursor()
    cur.execute("INSERT INTO subjects (user_id, name, color) VALUES (?, ?, ?)", (DEFAULT_USER_ID, name, color))
    conn.commit()
    sid = cur.lastrowid
    conn.close()
    return jsonify({'id': sid, 'name': name, 'color': color})


@app.route('/api/subjects/<int:sid>', methods=['PUT'])
def update_subject(sid):
    data = request.get_json()
    name = data.get('name')
    color = data.get('color')
    conn = get_db()
    cur = conn.cursor()
    if name is not None:
        cur.execute("UPDATE subjects SET name = ? WHERE id = ? AND user_id = ?", (name, sid, DEFAULT_USER_ID))
    if color is not None:
        cur.execute("UPDATE subjects SET color = ? WHERE id = ? AND user_id = ?", (color, sid, DEFAULT_USER_ID))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


@app.route('/api/subjects/<int:sid>', methods=['DELETE'])
def delete_subject(sid):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM subjects WHERE id = ? AND user_id = ?", (sid, DEFAULT_USER_ID))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


# ---------- Tasks ----------
@app.route('/api/tasks', methods=['GET'])
def get_tasks():
    view = request.args.get('view', 'all')
    start = request.args.get('start')
    end = request.args.get('end')
    conn = get_db()
    cur = conn.cursor()
    if view == 'range' and start and end:
        cur.execute("""
            SELECT t.*, s.name as subject_name, s.color as subject_color
            FROM tasks t LEFT JOIN subjects s ON t.subject_id = s.id
            WHERE t.user_id = ? AND t.scheduled_date >= ? AND t.scheduled_date <= ?
            ORDER BY t.scheduled_date, t.scheduled_time
        """, (DEFAULT_USER_ID, start, end))
    else:
        cur.execute("""
            SELECT t.*, s.name as subject_name, s.color as subject_color
            FROM tasks t LEFT JOIN subjects s ON t.subject_id = s.id
            WHERE t.user_id = ?
            ORDER BY t.scheduled_date, t.scheduled_time, t.id
        """, (DEFAULT_USER_ID,))
    rows = cur.fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/tasks', methods=['POST'])
def add_task():
    data = request.get_json()
    title = data.get('title')
    if not title:
        return jsonify({'error': 'Title required'}), 400
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO tasks (user_id, subject_id, title, description, scheduled_date, scheduled_time,
                          duration_minutes, deadline, priority, is_goal_task, goal_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        DEFAULT_USER_ID,
        data.get('subject_id'),
        title,
        data.get('description', ''),
        data.get('scheduled_date'),
        data.get('scheduled_time'),
        data.get('duration_minutes', 60),
        data.get('deadline'),
        data.get('priority', 2),
        data.get('is_goal_task', 0),
        data.get('goal_id'),
    ))
    conn.commit()
    tid = cur.lastrowid
    cur.execute("SELECT t.*, s.name as subject_name, s.color as subject_color FROM tasks t LEFT JOIN subjects s ON t.subject_id = s.id WHERE t.id = ?", (tid,))
    row = cur.fetchone()
    conn.close()
    return jsonify(dict(row))


@app.route('/api/tasks/<int:tid>', methods=['PUT'])
def update_task(tid):
    data = request.get_json()
    conn = get_db()
    cur = conn.cursor()
    fields = ['title', 'description', 'scheduled_date', 'scheduled_time', 'duration_minutes', 'deadline', 'priority', 'completed']
    for f in fields:
        if f in data:
            if f == 'completed':
                cur.execute("UPDATE tasks SET completed = ?, completed_at = ? WHERE id = ? AND user_id = ?",
                            (1 if data[f] else 0, datetime.utcnow().isoformat() if data.get(f) else None, tid, DEFAULT_USER_ID))
                if data.get(f):
                    cur.execute("UPDATE users SET coins = COALESCE(coins, 0) + 2 WHERE id = ?", (DEFAULT_USER_ID,))
            else:
                cur.execute(f"UPDATE tasks SET {f} = ?, updated_at = ? WHERE id = ? AND user_id = ?",
                            (data[f], datetime.utcnow().isoformat(), tid, DEFAULT_USER_ID))
    conn.commit()
    cur.execute("SELECT t.*, s.name as subject_name, s.color as subject_color FROM tasks t LEFT JOIN subjects s ON t.subject_id = s.id WHERE t.id = ?", (tid,))
    row = cur.fetchone()
    conn.close()
    return jsonify(dict(row)) if row else (jsonify({'error': 'Not found'}), 404)


@app.route('/api/tasks/<int:tid>/reschedule', methods=['POST'])
def reschedule_task(tid):
    result = auto_reschedule(tid)
    return jsonify(result)


@app.route('/api/tasks/<int:tid>', methods=['DELETE'])
def delete_task(tid):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM tasks WHERE id = ? AND user_id = ?", (tid, DEFAULT_USER_ID))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


# ---------- Goals ----------
@app.route('/api/goals', methods=['GET'])
def get_goals():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM goals WHERE user_id = ? ORDER BY deadline", (DEFAULT_USER_ID,))
    rows = cur.fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/goals', methods=['POST'])
def add_goal():
    data = request.get_json()
    title = data.get('title')
    goal_type = data.get('goal_type', 'short_term')
    deadline = data.get('deadline')
    if not title or not deadline:
        return jsonify({'error': 'Title and deadline required'}), 400
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO goals (user_id, title, description, goal_type, deadline, target_date, priority)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (DEFAULT_USER_ID, title, data.get('description', ''), goal_type, deadline,
          data.get('target_date'), data.get('priority', 2)))
    conn.commit()
    gid = cur.lastrowid
    # Generate and inject tasks
    available = float(data.get('available_hours', 2))
    plan = generate_goal_plan(goal_type, deadline, available, gid, title, data.get('priority', 2))
    for p in plan[:20]:  # cap injected tasks
        cur.execute("""
            INSERT INTO tasks (user_id, subject_id, title, scheduled_date, scheduled_time, duration_minutes, priority, is_goal_task, goal_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
        """, (DEFAULT_USER_ID, None, p['title'], p['scheduled_date'], p['scheduled_time'], p['duration_minutes'], p['priority'], p['goal_id']))
    conn.commit()
    cur.execute("SELECT * FROM goals WHERE id = ?", (gid,))
    row = cur.fetchone()
    conn.close()
    return jsonify(dict(row))


@app.route('/api/goals/<int:gid>', methods=['PUT'])
def update_goal(gid):
    data = request.get_json()
    conn = get_db()
    cur = conn.cursor()
    for f in ['title', 'description', 'deadline', 'target_date', 'priority', 'progress_percent']:
        if f in data:
            cur.execute(f"UPDATE goals SET {f} = ? WHERE id = ? AND user_id = ?", (data[f], gid, DEFAULT_USER_ID))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


@app.route('/api/goals/<int:gid>', methods=['DELETE'])
def delete_goal(gid):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM tasks WHERE goal_id = ?", (gid,))
    cur.execute("DELETE FROM goals WHERE id = ? AND user_id = ?", (gid, DEFAULT_USER_ID))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


# ---------- Exams ----------
@app.route('/api/exams', methods=['GET'])
def get_exams():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT e.*, s.name as subject_name, s.color as subject_color
        FROM exams e LEFT JOIN subjects s ON e.subject_id = s.id
        WHERE e.user_id = ? ORDER BY e.exam_date
    """, (DEFAULT_USER_ID,))
    rows = cur.fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/exams', methods=['POST'])
def add_exam():
    data = request.get_json()
    name = data.get('name')
    exam_date = data.get('exam_date')
    if not name or not exam_date:
        return jsonify({'error': 'Name and exam_date required'}), 400
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO exams (user_id, subject_id, name, exam_date, difficulty, importance)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (DEFAULT_USER_ID, data.get('subject_id'), name, exam_date,
          data.get('difficulty', 'Medium'), data.get('importance', 3)))
    conn.commit()
    eid = cur.lastrowid
    cur.execute("SELECT e.*, s.name as subject_name FROM exams e LEFT JOIN subjects s ON e.subject_id = s.id WHERE e.id = ?", (eid,))
    row = cur.fetchone()
    conn.close()
    return jsonify(dict(row))


@app.route('/api/exams/<int:eid>', methods=['PUT'])
def update_exam(eid):
    data = request.get_json()
    conn = get_db()
    cur = conn.cursor()
    for f in ['name', 'subject_id', 'exam_date', 'difficulty', 'importance']:
        if f in data:
            cur.execute(f"UPDATE exams SET {f} = ? WHERE id = ? AND user_id = ?", (data[f], eid, DEFAULT_USER_ID))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


@app.route('/api/exams/<int:eid>', methods=['DELETE'])
def delete_exam(eid):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM exams WHERE id = ? AND user_id = ?", (eid, DEFAULT_USER_ID))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


@app.route('/api/exams/generate-plan', methods=['POST'])
def generate_exam_plan():
    result = generate_exam_preparation_plan()
    return jsonify(result)


# ---------- Analytics ----------
@app.route('/api/analytics/productivity')
def api_productivity():
    days = request.args.get('days', 7, type=int)
    score = calculate_productivity_score(DEFAULT_USER_ID, days)
    return jsonify({'productivity_score': score, 'days': days})


@app.route('/api/analytics/completion')
def api_completion():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT date(updated_at) as d, SUM(CASE WHEN completed = 1 THEN 1 ELSE 0 END) as completed, COUNT(*) as total
        FROM tasks WHERE user_id = ? AND updated_at >= date('now', '-30 days')
        GROUP BY date(updated_at) ORDER BY d
    """, (DEFAULT_USER_ID,))
    rows = cur.fetchall()
    conn.close()
    return jsonify([{'date': r['d'], 'completed': r['completed'], 'total': r['total']} for r in rows])


@app.route('/api/analytics/subject-hours')
def api_subject_hours():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT s.name, s.color, SUM(CASE WHEN t.completed = 1 THEN t.duration_minutes ELSE 0 END) as minutes
        FROM tasks t LEFT JOIN subjects s ON t.subject_id = s.id
        WHERE t.user_id = ? AND t.updated_at >= date('now', '-30 days')
        GROUP BY t.subject_id, s.name, s.color
    """, (DEFAULT_USER_ID,))
    rows = cur.fetchall()
    conn.close()
    return jsonify([{'subject': r['name'] or 'Uncategorized', 'color': r['color'] or '#64748b', 'minutes': r['minutes'] or 0} for r in rows])


@app.route('/api/analytics/summary')
def api_analytics_summary():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) as total FROM tasks WHERE user_id = ? AND updated_at >= date('now', '-7 days')", (DEFAULT_USER_ID,))
    total_week = cur.fetchone()['total']
    cur.execute("SELECT COUNT(*) as c FROM tasks WHERE user_id = ? AND completed = 1 AND updated_at >= date('now', '-7 days')", (DEFAULT_USER_ID,))
    completed_week = cur.fetchone()['c']
    cur.execute("SELECT COUNT(*) as c FROM tasks WHERE user_id = ? AND completed = 0 AND scheduled_date < date('now') AND scheduled_date IS NOT NULL", (DEFAULT_USER_ID,))
    missed = cur.fetchone()['c']
    conn.close()
    completion = (completed_week / total_week * 100) if total_week else 0
    score = calculate_productivity_score(DEFAULT_USER_ID, 7)
    return jsonify({
        'completion_rate_week': round(completion, 1),
        'missed_tasks': missed,
        'productivity_score': score,
        'total_week': total_week,
        'completed_week': completed_week,
    })


# ---------- Seed demo data ----------
def seed_demo_data():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id FROM users WHERE id = ?", (DEFAULT_USER_ID,))
    if cur.fetchone():
        conn.close()
        return
    cur.execute("INSERT INTO users (id, name, email) VALUES (?, ?, ?)", (DEFAULT_USER_ID, 'Demo User', 'demo@example.com'))
    subjects = [('Mathematics', '#6366f1'), ('Physics', '#22c55e'), ('Chemistry', '#f59e0b')]
    for name, color in subjects:
        cur.execute("INSERT INTO subjects (user_id, name, color) VALUES (?, ?, ?)", (DEFAULT_USER_ID, name, color))
    sub_ids = [cur.lastrowid - 2, cur.lastrowid - 1, cur.lastrowid]
    today = datetime.now().date()
    for i in range(10):
        d = (today + timedelta(days=i % 5)).isoformat()
        cur.execute("""
            INSERT INTO tasks (user_id, subject_id, title, scheduled_date, scheduled_time, duration_minutes, priority, completed)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (DEFAULT_USER_ID, sub_ids[i % 3], f'Task {i+1} - Study', d, f'{9+i%6}:00', 60, 2, 1 if i % 3 == 0 else 0))
    cur.execute("INSERT INTO goals (user_id, title, goal_type, deadline, priority, progress_percent) VALUES (?, ?, ?, ?, ?, ?)",
                (DEFAULT_USER_ID, 'Finish Maths Chapter 3', 'short_term', (today + timedelta(days=7)).isoformat(), 2, 30))
    cur.execute("INSERT INTO goals (user_id, title, goal_type, deadline, target_date, priority, progress_percent) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (DEFAULT_USER_ID, 'Score 85% in Semester Exams', 'long_term', (today + timedelta(days=60)).isoformat(), (today + timedelta(days=60)).isoformat(), 1, 10))
    cur.execute("INSERT INTO exams (user_id, subject_id, name, exam_date, difficulty, importance) VALUES (?, ?, ?, ?, ?, ?)",
                (DEFAULT_USER_ID, sub_ids[0], 'Maths Midterm', (today + timedelta(days=14)).isoformat(), 'Hard', 5))
    cur.execute("INSERT INTO exams (user_id, subject_id, name, exam_date, difficulty, importance) VALUES (?, ?, ?, ?, ?, ?)",
                (DEFAULT_USER_ID, sub_ids[1], 'Physics Quiz', (today + timedelta(days=7)).isoformat(), 'Medium', 3))
    conn.commit()
    conn.close()


# -----------------------------------------------------------------------------
# Run
# -----------------------------------------------------------------------------
if __name__ == '__main__':
    init_db()
    seed_demo_data()
    app.run(debug=True, port=5000)
