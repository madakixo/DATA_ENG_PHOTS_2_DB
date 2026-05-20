import os
import sqlite3
import pickle
import io
import csv
import re
import datetime
import numpy as np
from PIL import Image, ImageOps
from googleapiclient.discovery import build
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.http import MediaIoBaseDownload
from deepface import DeepFace

# ========================= CONFIG =========================
DATABASE = "profiles.db"
FOLDER_ID = "YOUR_GOOGLE_DRIVE_FOLDER_ID_HERE"  # Change this!
LOCAL_FOLDER = "photos" # Added for local folder support

# Constants
THUMBNAIL_SIZE = (300, 300)
SIMILARITY_THRESHOLD = 0.4  # Lower is stricter (for ArcFace, distance)
# Note: In the code I saw, it was using similarity. I'll stick to what was there.
# sim > (1 - SIMILARITY_THRESHOLD) means high similarity.

SCOPES = ['https://www.googleapis.com/auth/drive.readonly']
# ========================================================

def get_drive_service():
    if not os.path.exists('credentials.json'):
        return None
    creds = None
    if os.path.exists('token.pickle'):
        with open('token.pickle', 'rb') as token:
            creds = pickle.load(token)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
        with open('token.pickle', 'wb') as token:
            pickle.dump(creds, token)
    return build('drive', 'v3', credentials=creds)

def init_db():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            age INTEGER,
            hourly_rate REAL,
            availability TEXT DEFAULT 'Available',
            additional_info TEXT,
            face_embedding BLOB,
            created_at TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS media (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            profile_id INTEGER,
            file_type TEXT,
            file_name TEXT,
            full_file BLOB,
            thumbnail BLOB,
            drive_file_id TEXT UNIQUE,
            sort_order INTEGER,
            FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE CASCADE
        )
    ''')
    conn.commit()
    conn.close()

def parse_filename(filename: str):
    name = os.path.splitext(filename)[0]
    parts = re.split(r'[_-]+', name)
    parsed = {'name': parts[0].replace("-", " ").title(), 'age': None, 'hourly_rate': None, 'availability': 'Available'}
    for part in parts[1:]:
        if part.isdigit() and 18 <= int(part) <= 65:
            parsed['age'] = int(part)
        elif part.replace('.', '', 1).isdigit() and len(part) > 3:
            parsed['hourly_rate'] = float(part)
        elif part.lower() in ['available', 'avail', 'busy', 'offline']:
            parsed['availability'] = part.title()
    return parsed

def generate_thumbnail(image_bytes):
    try:
        img = Image.open(io.BytesIO(image_bytes))
        img = ImageOps.exif_transpose(img)
        img.thumbnail(THUMBNAIL_SIZE, Image.Resampling.LANCZOS)
        thumb_io = io.BytesIO()
        img.save(thumb_io, format='JPEG', quality=85)
        return thumb_io.getvalue()
    except:
        return None

def get_face_embedding(image_bytes):
    try:
        # Use DeepFace to get embedding
        # We save to a temp file because DeepFace might prefer it, though it supports bytes
        temp_filename = "temp_face.jpg"
        with open(temp_filename, "wb") as f:
            f.write(image_bytes)

        results = DeepFace.represent(img_path=temp_filename, model_name="ArcFace",
                                   detector_backend="retinaface", enforce_detection=True)
        os.remove(temp_filename)

        if results:
            emb = results[0]["embedding"]
            return np.array(emb, dtype=np.float32)
    except Exception as e:
        if os.path.exists("temp_face.jpg"):
            os.remove("temp_face.jpg")
        return None
    return None

def find_matching_profile(cursor, new_embedding):
    if new_embedding is None:
        return None
    cursor.execute("SELECT id, face_embedding FROM profiles WHERE face_embedding IS NOT NULL")
    for pid, emb_blob in cursor.fetchall():
        if emb_blob:
            known = np.frombuffer(emb_blob, dtype=np.float32)
            # Cosine similarity
            sim = np.dot(new_embedding, known) / (np.linalg.norm(new_embedding) * np.linalg.norm(known))
            if sim > (1 - SIMILARITY_THRESHOLD):
                return pid
    return None

def download_from_drive(service, file_id):
    request = service.files().get_media(fileId=file_id)
    fh = io.BytesIO()
    downloader = MediaIoBaseDownload(fh, request)
    done = False
    while not done:
        _, done = downloader.next_chunk()
    fh.seek(0)
    return fh.read()

def review_and_merge():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    while True:
        print("\n" + "="*60)
        print("                 PROFILE REVIEW & MERGE")
        print("="*60)
        cursor.execute('''
            SELECT p.id, p.name, p.age, p.hourly_rate, p.availability,
                   COUNT(m.id) as photo_count
            FROM profiles p
            LEFT JOIN media m ON m.profile_id = p.id
            GROUP BY p.id
            ORDER BY p.name
        ''')
        profiles = cursor.fetchall()
        if not profiles:
            print("No profiles found.")
            break
        print(f"{'ID':<4} {'Name':<20} {'Age':<4} {'Rate':<8} {'Avail':<10} {'Photos'}")
        print("-" * 70)
        for p in profiles:
            print(f"{p[0]:<4} {p[1]:<20} {str(p[2]):<4} {str(p[3]):<8} {p[4]:<10} {p[5]}")
        print("\nOptions: [M] Merge, [U] Update, [D] Delete, [Q] Quit")
        choice = input("\nEnter choice: ").strip().upper()
        if choice == 'Q': break
        elif choice == 'M':
            try:
                id1 = int(input("Enter ID of profile to KEEP: "))
                id2 = int(input("Enter ID of profile to MERGE (will be deleted): "))
                if id1 == id2: continue
                cursor.execute("UPDATE media SET profile_id = ? WHERE profile_id = ?", (id1, id2))
                cursor.execute("DELETE FROM profiles WHERE id = ?", (id2,))
                conn.commit()
                print(f"✅ Merged profile {id2} into {id1}")
            except: print("Error in merge")
        elif choice == 'U':
            try:
                pid = int(input("Enter Profile ID to update: "))
                name = input("New name: ").strip()
                if name:
                    cursor.execute("UPDATE profiles SET name=? WHERE id=?", (name, pid))
                    conn.commit()
                    print("✅ Updated")
            except: print("Error in update")
        elif choice == 'D':
            try:
                pid = int(input("Enter Profile ID to delete: "))
                cursor.execute("DELETE FROM profiles WHERE id = ?", (pid,))
                conn.commit()
                print("✅ Deleted")
            except: print("Error in delete")
    conn.close()

def main():
    init_db()
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    # 1. CSV Import
    if os.path.exists("metadata.csv"):
        print("📋 Importing metadata from CSV...")
        with open("metadata.csv", 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                cursor.execute('''
                    INSERT OR IGNORE INTO profiles
                    (name, age, hourly_rate, availability, additional_info, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (
                    row.get('name'),
                    int(row.get('age')) if row.get('age') else None,
                    float(row.get('hourly_rate')) if row.get('hourly_rate') else None,
                    row.get('availability', 'Available'),
                    row.get('additional_info', ''),
                    datetime.datetime.now().isoformat()
                ))
        conn.commit()

    # 2. Local Folder Processing
    if os.path.exists(LOCAL_FOLDER):
        print(f"📁 Processing local folder: {LOCAL_FOLDER}")
        for filename in os.listdir(LOCAL_FOLDER):
            if filename.lower().endswith(('.png', '.jpg', '.jpeg', '.mp4', '.avi', '.mov')):
                file_path = os.path.join(LOCAL_FOLDER, filename)
                is_video = filename.lower().endswith(('.mp4', '.avi', '.mov'))
                print(f"Processing: {filename}")

                # Check if already in DB
                cursor.execute("SELECT id FROM media WHERE file_name = ?", (filename,))
                if cursor.fetchone():
                    print(f"Skipping {filename}, already in database.")
                    continue

                parsed = parse_filename(filename)
                with open(file_path, "rb") as f:
                    file_data = f.read()

                process_file(cursor, filename, file_data, is_video, parsed, None)
                conn.commit()

    # 3. Google Drive Processing
    service = get_drive_service()
    if service and FOLDER_ID != "YOUR_GOOGLE_DRIVE_FOLDER_ID_HERE":
        print(f"☁️ Processing Google Drive folder: {FOLDER_ID}")
        query = f"'{FOLDER_ID}' in parents and (mimeType contains 'image/' or mimeType contains 'video/')"
        results = service.files().list(q=query, fields="files(id, name, mimeType)", orderBy="name").execute()
        files = results.get('files', [])
        for file in files:
            file_id = file['id']
            file_name = file['name']
            is_video = file['mimeType'].startswith('video')

            cursor.execute("SELECT id FROM media WHERE drive_file_id = ?", (file_id,))
            if cursor.fetchone():
                continue

            print(f"Processing Drive file: {file_name}")
            parsed = parse_filename(file_name)
            file_data = download_from_drive(service, file_id)
            process_file(cursor, file_name, file_data, is_video, parsed, file_id)
            conn.commit()

    conn.close()
    print("\n🎉 Initial processing completed!")

    review_choice = input("\nDo you want to review and merge profiles now? (y/n): ").lower()
    if review_choice == 'y':
        review_and_merge()

def process_file(cursor, file_name, file_data, is_video, parsed, drive_file_id):
    embedding = None
    profile_id = None
    if not is_video:
        embedding = get_face_embedding(file_data)
        if embedding is not None:
            profile_id = find_matching_profile(cursor, embedding)

    if profile_id is None:
        cursor.execute('''
            INSERT INTO profiles (name, age, hourly_rate, availability, additional_info,
                                face_embedding, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (parsed['name'], parsed['age'], parsed['hourly_rate'],
              parsed['availability'], "",
              embedding.tobytes() if embedding is not None else None,
              datetime.datetime.now().isoformat()))
        profile_id = cursor.lastrowid

    thumbnail = generate_thumbnail(file_data) if not is_video else None
    cursor.execute("SELECT COUNT(*) FROM media WHERE profile_id = ?", (profile_id,))
    count = cursor.fetchone()[0]
    cursor.execute('''
        INSERT INTO media
        (profile_id, file_type, file_name, full_file, thumbnail, drive_file_id, sort_order)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (profile_id, 'video' if is_video else 'photo', file_name,
          file_data, thumbnail, drive_file_id, count + 1))

if __name__ == "__main__":
    main()
