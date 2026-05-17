# DATA_ENG_PHOTS_2_DB
SCRIPT TO CREATE DATABASE FROM GOOGLE FOLDER


Google Drive to Profiles DatabaseA powerful Python tool that automatically builds a SQLite database of profiles from photos and videos stored in Google Drive, with face recognition, metadata parsing, and manual review/merge capabilities.

Perfect for managing escort/agency profiles, talent databases, or any photo-based catalog. 
FeaturesGoogle Drive Integration — Automatically scans and downloads images/videos from a folder
Smart Filename Parsing — Extracts name, age, rate, availability from filenames
CSV Metadata Import — Bulk import detailed information
Face Detection & Recognition — Automatically groups photos of the same person using DeepFace
Multi-Media Support — Up to 5+ photos + videos per profile
Thumbnail Generation — Stores optimized thumbnails
Interactive Review & Merge — Manual deduplication and data cleaning
SQLite Database — Portable and easy to query

 RequirementsPython Packagesbash

pip install google-api-python-client google-auth-oauthlib google-auth-httplib2 \
            pillow deepface opencv-python numpy

Google SetupGo to Google Cloud Console
Create a new project
Enable Google Drive API
Create OAuth 2.0 Client ID (Desktop Application)
Download the credentials file as credentials.json

 Setup & Usage1. Clone / Create Project Folderbash

mkdir drive-profiles-db && cd drive-profiles-db

2. Add FilesPlace these files in the folder:drive_to_db.py (main script)
credentials.json (from Google Cloud)
metadata.csv (optional but recommended)

3. ConfigureEdit the top of drive_to_db.py:python

DATABASE = "profiles.db"
FOLDER_ID = "1aBcD3eFgHiJkLmNoPqRsTuVwXyZ"   # ← Replace with your Google Drive Folder ID

How to get Folder ID: Open the folder in browser → copy the long string in the URL.4. Create metadata.csv (Recommended)csv

name,age,hourly_rate,availability,additional_info
Ada,24,1500,Available,Speaks English & French, very friendly
Sophia,22,1200,Available,College student, weekends only
Bella,29,2000,Busy,Only evening appointments

5. Run the Scriptbash

python drive_to_db.py

First run will open a browser for Google authentication (one-time). Workflow SummaryAutomatic ProcessingDownloads all images & videos
Parses filenames
Detects faces and groups same persons
Imports data from metadata.csv

Review & Merge ModeShows all created profiles
Options:M → Merge two profiles
U → Update name, age, rate, availability
D → Delete profile
Q → Quit

 Project Structure

drive-profiles-db/
├── drive_to_db.py              # Main script
├── credentials.json            # Google API credentials
├── metadata.csv                # Optional metadata
├── profiles.db                 # Generated database
├── token.pickle                # Google auth token (auto-generated)
└── README.md

 Database Schemaprofiles tableid, name, age, hourly_rate, availability, additional_info
face_embedding (binary)

media tableprofile_id, file_type (photo/video)
full_file (BLOB), thumbnail (BLOB)
file_name, sort_order

 TipsUse consistent filename format: Name_Age_Rate_Availability.jpgExample: Ada_24_1500_Available.jpg

Put all photos of one person in the same Drive folder
Run the review mode after first import to clean up duplicates
You can re-run the script safely (it won't duplicate media)

 TroubleshootingIssue
Solution
credentials.json not found
Place it in the same folder
Authentication error
Delete token.pickle and re-run
Face detection fails
Ensure good lighting in photos
Slow processing
First run downloads models (~300MB)

Future Enhancements (Optional)Streamlit web dashboard
Auto age & gender detection
Export to JSON/Excel
Profile search by face


