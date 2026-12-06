import os
import sqlite3
from flask import Flask, render_template, request, redirect, url_for
from werkzeug.utils import secure_filename

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'videos')
DB_PATH = os.path.join(BASE_DIR, 'sontube.db')

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS videos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT,
                filename TEXT NOT NULL,
                views INTEGER DEFAULT 0,
                likes INTEGER DEFAULT 0
            )
        ''')
        conn.execute('''
            CREATE TABLE IF NOT EXISTS comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                video_id INTEGER NOT NULL,
                author TEXT NOT NULL,
                body TEXT NOT NULL,
                FOREIGN KEY (video_id) REFERENCES videos (id)
            )
        ''')


init_db()


@app.route('/')
def home():
    search_query = request.args.get('q', '').strip()
    video_id = request.args.get('v', type=int)

    with get_db() as conn:
        if search_query:
            videos = conn.execute(
                'SELECT * FROM videos WHERE title LIKE ? OR description LIKE ? ORDER BY id DESC',
                (f'%{search_query}%', f'%{search_query}%')
            ).fetchall()
        else:
            videos = conn.execute('SELECT * FROM videos ORDER BY id DESC').fetchall()

        current_video = None
        comments = []

        # Only open the video player if a specific video ID (?v=...) was clicked
        if video_id:
            current_video = conn.execute('SELECT * FROM videos WHERE id = ?', (video_id,)).fetchone()
            if current_video:
                comments = conn.execute(
                    'SELECT * FROM comments WHERE video_id = ? ORDER BY id DESC',
                    (current_video['id'],)
                ).fetchall()

    return render_template(
        'index.html',
        videos=videos,
        current_video=current_video,
        comments=comments,
        search_query=search_query
    )


@app.route('/upload', methods=['POST'])
def upload():
    file = request.files.get('video')
    title = request.form.get('title', '').strip()
    description = request.form.get('description', '').strip()

    if file and file.filename.lower().endswith('.mp4') and title:
        filename = secure_filename(file.filename)
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        with get_db() as conn:
            cursor = conn.execute(
                'INSERT INTO videos (title, description, filename) VALUES (?, ?, ?)',
                (title, description, filename)
            )
            new_id = cursor.lastrowid
        return redirect(url_for('home', v=new_id))

    return redirect(url_for('home'))


@app.route('/view/<int:video_id>', methods=['POST'])
def add_view(video_id):
    with get_db() as conn:
        conn.execute('UPDATE videos SET views = views + 1 WHERE id = ?', (video_id,))
    return '', 204


@app.route('/like/<int:video_id>', methods=['POST'])
def like(video_id):
    with get_db() as conn:
        conn.execute('UPDATE videos SET likes = likes + 1 WHERE id = ?', (video_id,))
    return redirect(url_for('home', v=video_id))


@app.route('/comment/<int:video_id>', methods=['POST'])
def comment(video_id):
    author = request.form.get('author', 'Guest').strip() or 'Guest'
    body = request.form.get('body', '').strip()
    if body:
        with get_db() as conn:
            conn.execute(
                'INSERT INTO comments (video_id, author, body) VALUES (?, ?, ?)',
                (video_id, author, body)
            )
    return redirect(url_for('home', v=video_id))


@app.route('/delete/<int:video_id>', methods=['POST'])
def delete(video_id):
    with get_db() as conn:
        video = conn.execute('SELECT filename FROM videos WHERE id = ?', (video_id,)).fetchone()
        if video:
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], video['filename'])
            if os.path.exists(file_path):
                os.remove(file_path)
            conn.execute('DELETE FROM comments WHERE video_id = ?', (video_id,))
            conn.execute('DELETE FROM videos WHERE id = ?', (video_id,))
    return redirect(url_for('home'))


if __name__ == '__main__':
    app.run(debug=True)
