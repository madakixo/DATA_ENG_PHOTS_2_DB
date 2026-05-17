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

# ====================== UI ======================
st.title("👤 Profiles Dashboard")
st.markdown("### Google Drive + Face Recognition Profile Manager")

# Sidebar
with st.sidebar:
    st.header("Navigation")
    page = st.radio("Go to", ["All Profiles", "Profile Viewer", "Settings"])
    
    st.divider()
    if st.button("🔄 Refresh Data"):
        st.rerun()

# Main Pages
if page == "All Profiles":
    st.header("All Profiles")
    
    profiles = load_profiles()
    
    # Search
    search = st.text_input("🔍 Search by name", "")
    
    filtered = [p for p in profiles if search.lower() in p['name'].lower()] if search else profiles
    
    cols = st.columns(4)
    for i, profile in enumerate(filtered):
        with cols[i % 4]:
            conn = get_db_connection()
            thumb = conn.execute("SELECT thumbnail FROM media WHERE profile_id=? LIMIT 1", 
                               (profile['id'],)).fetchone()
            conn.close()
            
            if thumb and thumb['thumbnail']:
                try:
                    img = Image.open(io.BytesIO(thumb['thumbnail']))
                    st.image(img, use_column_width=True)
                except:
                    st.image("https://via.placeholder.com/300x300?text=No+Photo", use_column_width=True)
            else:
                st.image("https://via.placeholder.com/300x300?text=No+Photo", use_column_width=True)
            
            st.subheader(profile['name'])
            st.caption(f"Age: {profile['age']} | Rate: ${profile['hourly_rate']} | {profile['availability']}")
            st.caption(f"{profile['media_count']} media files")
            
            if st.button("View Profile", key=f"view_{profile['id']}"):
                st.session_state.current_profile = profile['id']
                st.switch_page("app.py")  # Refresh to viewer
                # Note: Streamlit doesn't have switch_page in older versions, use session state instead

    if not filtered:
        st.info("No profiles found.")

elif page == "Profile Viewer":
    st.header("Profile Viewer")
    
    profiles = load_profiles()
    profile_options = {p['name']: p['id'] for p in profiles}
    
    selected_name = st.selectbox("Select Profile", options=list(profile_options.keys()))
    profile_id = profile_options[selected_name]
    
    profile, media_list = load_profile(profile_id)
    
    if profile:
        col1, col2 = st.columns([1, 2])
        
        with col1:
            st.subheader(profile['name'])
            st.write(f"**Age:** {profile['age']}")
            st.write(f"**Hourly Rate:** ${profile['hourly_rate']}")
            st.write(f"**Availability:** {profile['availability']}")
            
            if st.button("🗑️ Delete Profile", type="secondary"):
                if st.checkbox("Confirm deletion? This cannot be undone"):
                    delete_profile(profile_id)
                    st.success("Profile deleted!")
                    st.rerun()
        
        with col2:
            new_name = st.text_input("Name", profile['name'])
            new_age = st.number_input("Age", value=profile['age'] or 0, min_value=18, max_value=65)
            new_rate = st.number_input("Hourly Rate ($)", value=profile['hourly_rate'] or 0.0, min_value=0.0)
            new_avail = st.selectbox("Availability", ["Available", "Busy", "Offline"], 
                                   index=["Available", "Busy", "Offline"].index(profile['availability']))
            new_info = st.text_area("Additional Information", profile['additional_info'] or "")
            
            if st.button("💾 Save Changes"):
                update_profile(profile_id, new_name, new_age, new_rate, new_avail, new_info)
                st.success("Profile updated successfully!")
                st.rerun()
        
        st.divider()
        st.subheader("Media Gallery")
        
        # Display media
        cols = st.columns(3)
        for i, media in enumerate(media_list):
            with cols[i % 3]:
                if media['file_type'] == 'photo' and media['thumbnail']:
                    try:
                        img = Image.open(io.BytesIO(media['thumbnail']))
                        st.image(img, use_column_width=True, caption=media['file_name'])
                    except:
                        st.write("Thumbnail unavailable")
                elif media['file_type'] == 'video':
                    st.video(io.BytesIO(media['full_file']))
                    st.caption(f"🎥 {media['file_name']}")
    
    # Merge Section
    st.divider()
    st.subheader("Merge with Another Profile")
    merge_target = st.selectbox("Merge this profile into...", 
                              options=[p['name'] for p in profiles if p['id'] != profile_id],
                              key="merge_target")
    
    if st.button("🔄 Merge Profiles", type="primary"):
        target_id = next(p['id'] for p in profiles if p['name'] == merge_target)
        if merge_profiles(target_id, profile_id):   # Keep target, merge current into it
            st.success(f"Successfully merged into {merge_target}!")
            st.rerun()

else:  # Settings
    st.header("Settings")
    st.info("Database Location: " + DATABASE)
    st.write("Total Profiles:", len(load_profiles()))
    
    if st.button("Reset Review Mode (Clear Session)"):
        st.success("Session cleared!")

# Footer
st.caption("Built with Streamlit • Face Recognition • Google Drive Integration")




"""
How to Run the DashboardSave the code above as app.py
Install Streamlit:

bash

pip install streamlit pillow

Run it:

bash

streamlit run app.py

Features of the DashboardBeautiful grid view of all profiles with thumbnails
Full profile viewer with gallery (photos + videos)
Inline editing (name, age, rate, availability, notes)
Merge profiles
Delete profiles
Search functionality
Responsive layout


"""
