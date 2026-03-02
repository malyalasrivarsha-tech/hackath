from flask import request, jsonify
from . import app, get_db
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
