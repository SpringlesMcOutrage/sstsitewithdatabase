from flask import Flask, render_template, request, redirect, url_for
import psycopg2
import os
from datetime import datetime

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'

conn = psycopg2.connect(
    dbname='audiosttdajind',
    user='postgres',
    password='2356',
    host='localhost',
    port='5432'
)
cur = conn.cursor()

@app.route('/')
def index():
    return redirect(url_for('upload_files'))

@app.route('/upload', methods=['GET', 'POST'])
def upload_files():
    if request.method == 'POST':
        files = request.files.getlist('files')

        if not files or files[0].filename == '':
            return "❌ Не вибрано жодного файлу"
        cur.execute(
            "INSERT INTO db (time, status) VALUES (%s, %s) RETURNING id_call",
            (datetime.now(), 'uploaded')
        )
        id_call = cur.fetchone()[0]
        conn.commit()
        for file in files:
            if not file.filename.endswith('.mp3'):
                continue

            filename = file.filename
            path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
            file.save(path)

            cur.execute(
                "INSERT INTO files (id_call, name, path, result) VALUES (%s, %s, %s, %s)",
                (id_call, filename, path, 'pending')
            )

        conn.commit()
        return redirect(url_for('records'))

    return render_template('upload.html')

@app.route('/records')
def records():
    cur.execute("""
        SELECT f.id, f.name, f.path, f.result, d.status, d.time
        FROM files f
        JOIN db d ON f.id_call = d.id_call
        ORDER BY f.id DESC
    """)
    rows = cur.fetchall()
    return render_template('records.html', records=rows)


if __name__ == '__main__':
    os.makedirs('uploads', exist_ok=True)
    app.run(debug=True)
