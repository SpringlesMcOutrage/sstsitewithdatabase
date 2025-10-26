

import os
import subprocess
import time
from pydub import AudioSegment
import psycopg2
import openai
from datetime import datetime

openai.api_key = "API"
transcription_folder = os.path.join(os.getcwd(), "audio_transcription")
os.makedirs(transcription_folder, exist_ok=True)

conn = psycopg2.connect(
    dbname='audiosttdajind',
    user='postgres',
    password='2356',
    host='localhost',
    port='5432'
)
cur = conn.cursor()

def convert_mp3_to_wav(mp3_path, wav_path):
    try:
        print(f"[INFO] Конвертація {mp3_path} → {wav_path}")
        sound = AudioSegment.from_mp3(mp3_path)
        sound.export(wav_path, format="wav")
        return True
    except Exception as e:
        print(f"[ERROR] Помилка конвертації: {e}")
        return False

def transcribe_with_whisper(wav_path):
    try:
        base_name = os.path.splitext(os.path.basename(wav_path))[0]
        result = subprocess.run([
            "whisper", wav_path,
            "--model", "large-v3",
            "--output_dir", transcription_folder,
            "--output_format", "txt",
            "--language", "Ukrainian"
        ], check=True, capture_output=True, text=True)

        txt_file = os.path.join(transcription_folder, base_name + ".txt")
        if os.path.exists(txt_file):
            with open(txt_file, "r", encoding="utf-8") as f:
                return f.read()
        return result.stdout or "Не вдалося отримати транскрипцію"
    except Exception as e:
        print(f"[ERROR] Whisper: {e}")
        return f"Помилка транскрибації: {e}"

def evaluate_text(text):
    if not text or "помилка" in text.lower():
        return f"❌ Проблема з транскрибацією: {text}"

    prompt = f"""
promt
{text}
"""

    try:
        response = openai.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"[ERROR] OpenAI: {e}")
        return f"❌ Помилка оцінки тексту: {e}"

def process_files():
    print("🚀 Обробка файлів запущена...")

    while True:
        cur.execute("""
            SELECT f.id, f.name, f.path, d.id_call
            FROM files f
            JOIN db d ON f.id_call = d.id_call
            WHERE d.status = 'uploaded'
            ORDER BY f.id ASC
            LIMIT 1;
        """)
        row = cur.fetchone()

        if not row:
            time.sleep(60)
            continue

        file_id, name, path, id_call = row
        print(f"[INFO] Починаємо обробку файлу: {name}")

        cur.execute("UPDATE db SET status = %s WHERE id_call = %s", ('in_progress', id_call))
        conn.commit()

        wav_path = os.path.splitext(path)[0] + ".wav"
        if not convert_mp3_to_wav(path, wav_path):
            cur.execute("UPDATE db SET status = %s WHERE id_call = %s", ('error', id_call))
            conn.commit()
            continue
        text = transcribe_with_whisper(wav_path)
        result = evaluate_text(text)
        cur.execute("UPDATE files SET result = %s WHERE id = %s", (result, file_id))
        cur.execute("UPDATE db SET status = %s WHERE id_call = %s", ('completed', id_call))
        conn.commit()

        print(f"[✅] Файл {name} оброблено успішно.\n")
        time.sleep(5)


if __name__ == "__main__":
    process_files()
