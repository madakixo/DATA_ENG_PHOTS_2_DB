# Profile Manager with Face Recognition

This tool automatically builds a SQLite database of profiles from photos and videos stored locally or in Google Drive. It features face recognition, metadata parsing, and a Streamlit dashboard for management.

## Features

- **Multi-Source Ingestion**: Scan a local `photos` folder or a Google Drive folder.
- **Smart Filename Parsing**: Extracts name, age, rate, and availability from filenames (e.g., `Ada_24_1500_Available.jpg`).
- **Face Recognition**: Automatically groups photos of the same person using DeepFace (ArcFace).
- **Streamlit Dashboard**: Browse profiles, view media galleries, edit details, and merge/delete profiles.
- **CSV Metadata Import**: Bulk import detailed info via `metadata.csv`.
- **Portable**: Uses SQLite for data storage.

## Setup & Usage

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Prepare Your Data
- **Local**: Create a folder named `photos/` and put your images and videos there.
- **Google Drive (Optional)**:
  - Place `credentials.json` from Google Cloud in the root folder.
  - Edit `drive_to_db.py` and set `FOLDER_ID`.
- **Metadata (Optional)**: Create `metadata.csv` with columns: `name,age,hourly_rate,availability,additional_info`.

### 3. Run Ingestion
Process your files and build the database:
```bash
python drive_to_db.py
```
*Note: The first run might take a few minutes as it downloads face recognition models (~300MB).*

### 4. Launch Dashboard
Run the web-based manager:
```bash
streamlit run app.py
```

## Project Structure

- `drive_to_db.py`: The ingestion script (local & drive).
- `app.py`: The Streamlit dashboard.
- `requirements.txt`: Python dependencies.
- `profiles.db`: The generated SQLite database.
- `photos/`: (Create this) Local folder for media files.

## Filename Format
For best results, name your files using the following format:
`Name_Age_Rate_Availability.jpg`
Example: `Bella_25_1000_Available.jpg`

## Troubleshooting
- **Missing `credentials.json`**: Only required if using Google Drive.
- **Slow Face Detection**: Ensure images have clear lighting.
- **DeepFace Errors**: Ensure all dependencies from `requirements.txt` are installed.
