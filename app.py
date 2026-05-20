import streamlit as st
import sqlite3
import io
from PIL import Image
import datetime

st.set_page_config(page_title="Profiles Dashboard", layout="wide", page_icon="👤")

# ========================= CONFIG =========================
DATABASE = "profiles.db"
# ========================================================

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def load_profiles():
    conn = get_db_connection()
    df = conn.execute("""
        SELECT p.id, p.name, p.age, p.hourly_rate, p.availability, 
               p.additional_info, COUNT(m.id) as media_count
        FROM profiles p
        LEFT JOIN media m ON m.profile_id = p.id
        GROUP BY p.id
        ORDER BY p.name
    """).fetchall()
    conn.close()
    return df

def load_profile(profile_id):
    conn = get_db_connection()
    profile = conn.execute("SELECT * FROM profiles WHERE id = ?", (profile_id,)).fetchone()
    
    media = conn.execute("""
        SELECT id, file_type, file_name, thumbnail, full_file, sort_order 
        FROM media 
        WHERE profile_id = ? 
        ORDER BY sort_order
    """, (profile_id,)).fetchall()
    
    conn.close()
    return dict(profile) if profile else None, media

def update_profile(profile_id, name, age, hourly_rate, availability, additional_info):
    conn = get_db_connection()
    conn.execute('''
        UPDATE profiles 
        SET name=?, age=?, hourly_rate=?, availability=?, additional_info=?, 
            created_at=?
        WHERE id=?
    ''', (name, age, hourly_rate, availability, additional_info, 
          datetime.datetime.now().isoformat(), profile_id))
    conn.commit()
    conn.close()

def delete_profile(profile_id):
    conn = get_db_connection()
    conn.execute("DELETE FROM profiles WHERE id=?", (profile_id,))
    conn.commit()
    conn.close()

def merge_profiles(keep_id, merge_id):
    if keep_id == merge_id:
        return False
    conn = get_db_connection()
    conn.execute("UPDATE media SET profile_id=? WHERE profile_id=?", (keep_id, merge_id))
    conn.execute("DELETE FROM profiles WHERE id=?", (merge_id,))
    conn.commit()
    conn.close()
    return True

# Initialize session state
if 'page' not in st.session_state:
    st.session_state.page = "All Profiles"

# ====================== UI ======================
st.title("👤 Profiles Dashboard")

# Sidebar
with st.sidebar:
    st.header("Navigation")
    page_options = ["All Profiles", "Profile Viewer", "Settings"]
    page = st.radio("Go to", page_options, index=page_options.index(st.session_state.page))
    st.session_state.page = page
    
    st.divider()
    if st.button("🔄 Refresh Data"):
        st.rerun()

# Main Pages
if st.session_state.page == "All Profiles":
    st.header("All Profiles")
    
    profiles = load_profiles()
    
    # Search
    search = st.text_input("🔍 Search by name", "")
    
    filtered = [p for p in profiles if search.lower() in p['name'].lower()] if search else profiles
    
    cols = st.columns(4)
    for i, profile in enumerate(filtered):
        with cols[i % 4]:
            conn = get_db_connection()
            thumb = conn.execute("SELECT thumbnail FROM media WHERE profile_id=? AND thumbnail IS NOT NULL LIMIT 1",
                               (profile['id'],)).fetchone()
            conn.close()
            
            if thumb and thumb['thumbnail']:
                try:
                    img = Image.open(io.BytesIO(thumb['thumbnail']))
                    st.image(img, use_container_width=True)
                except:
                    st.image("https://via.placeholder.com/300x300?text=No+Photo", use_container_width=True)
            else:
                st.image("https://via.placeholder.com/300x300?text=No+Photo", use_container_width=True)
            
            st.subheader(profile['name'])
            st.caption(f"Age: {profile['age'] or 'N/A'} | Rate: ${profile['hourly_rate'] or 'N/A'} | {profile['availability']}")
            st.caption(f"{profile['media_count']} media files")
            
            if st.button("View Profile", key=f"view_{profile['id']}"):
                st.session_state.current_profile_id = profile['id']
                st.session_state.page = "Profile Viewer"
                st.rerun()

    if not filtered:
        st.info("No profiles found.")

elif st.session_state.page == "Profile Viewer":
    st.header("Profile Viewer")
    
    profiles = load_profiles()
    if not profiles:
        st.warning("No profiles found in database. Run the ingestion script first.")
    else:
        profile_options = {p['name']: p['id'] for p in profiles}
        
        # Check session state for direct navigation from "All Profiles"
        default_index = 0
        if 'current_profile_id' in st.session_state:
            for i, (name, pid) in enumerate(profile_options.items()):
                if pid == st.session_state.current_profile_id:
                    default_index = i
                    break

        selected_name = st.selectbox("Select Profile", options=list(profile_options.keys()), index=default_index)
        profile_id = profile_options[selected_name]
        
        profile, media_list = load_profile(profile_id)

        if profile:
            col1, col2 = st.columns([1, 2])
            
            with col1:
                st.subheader(profile['name'])
                st.write(f"**Age:** {profile['age'] or 'N/A'}")
                st.write(f"**Hourly Rate:** ${profile['hourly_rate'] or 'N/A'}")
                st.write(f"**Availability:** {profile['availability']}")

                if st.button("🗑️ Delete Profile", type="secondary"):
                    if st.checkbox("Confirm deletion? This cannot be undone"):
                        delete_profile(profile_id)
                        st.success("Profile deleted!")
                        st.rerun()

            with col2:
                with st.expander("Edit Profile Details"):
                    new_name = st.text_input("Name", profile['name'])
                    new_age = st.number_input("Age", value=int(profile['age']) if profile['age'] else 0, min_value=0, max_value=100)
                    new_rate = st.number_input("Hourly Rate ($)", value=float(profile['hourly_rate']) if profile['hourly_rate'] else 0.0, min_value=0.0)

                    avail_options = ["Available", "Busy", "Offline"]
                    current_avail = profile['availability'] if profile['availability'] in avail_options else "Available"
                    new_avail = st.selectbox("Availability", avail_options, index=avail_options.index(current_avail))
                    new_info = st.text_area("Additional Information", profile['additional_info'] or "")

                    if st.button("💾 Save Changes"):
                        update_profile(profile_id, new_name, new_age, new_rate, new_avail, new_info)
                        st.success("Profile updated successfully!")
                        st.rerun()

            st.divider()
            st.subheader("Media Gallery")

            # Display media
            if media_list:
                cols = st.columns(3)
                for i, media in enumerate(media_list):
                    with cols[i % 3]:
                        if media['file_type'] == 'photo':
                            if media['full_file']:
                                try:
                                    img = Image.open(io.BytesIO(media['full_file']))
                                    st.image(img, use_container_width=True, caption=media['file_name'])
                                except:
                                    st.write(f"Error loading {media['file_name']}")
                        elif media['file_type'] == 'video':
                            st.video(media['full_file'])
                            st.caption(f"🎥 {media['file_name']}")
            else:
                st.info("No media files for this profile.")
        
        # Merge Section
        st.divider()
        st.subheader("Merge with Another Profile")
        other_profiles = [p for p in profiles if p['id'] != profile_id]
        if other_profiles:
            merge_target_name = st.selectbox("Merge THIS profile INTO...",
                                      options=[p['name'] for p in other_profiles],
                                      key="merge_target")

            if st.button("🔄 Merge Profiles", type="primary"):
                target_id = next(p['id'] for p in other_profiles if p['name'] == merge_target_name)
                if merge_profiles(target_id, profile_id):   # Keep target, merge current into it
                    st.success(f"Successfully merged into {merge_target_name}!")
                    # Update current profile id to the target
                    st.session_state.current_profile_id = target_id
                    st.rerun()
        else:
            st.info("No other profiles to merge with.")

else:  # Settings
    st.header("Settings")
    st.info(f"Database Location: {DATABASE}")

    profiles = load_profiles()
    st.write(f"Total Profiles: {len(profiles)}")
    
    st.markdown("""
    ### Setup Instructions
    1. **Install Requirements**:
       ```bash
       pip install -r requirements.txt
       ```
    2. **Prepare Data**:
       - Create a folder named `photos` and put your images/videos there.
       - (Optional) Create `metadata.csv` with columns: `name,age,hourly_rate,availability,additional_info`.
    3. **Google Drive (Optional)**:
       - Place `credentials.json` in the app directory.
       - Edit `drive_to_db.py` and set `FOLDER_ID`.
    4. **Run Ingestion**:
       ```bash
       python drive_to_db.py
       ```
    5. **Refresh Dashboard**:
       - Use the sidebar to navigate.
    """)

# Footer
st.caption("Built with Streamlit • Face Recognition • Local & Google Drive Support")
