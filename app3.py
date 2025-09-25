# app.py — fixed add_memory (capture button moved outside form) + maps, calendar locations, favorites, analytics, export, dark mode
import streamlit as st
import bcrypt
from datetime import datetime, timedelta, time as dtime
import time as pytime                # used for sleep (to keep message visible)
import os
from dotenv import load_dotenv
from database import Database
import base64
import streamlit.components.v1 as components
import json
import pandas as pd
import calendar
import plotly.express as px

# Load environment variables (optional)
load_dotenv()

def load_css(file_name):
    if os.path.exists(file_name):
        with open(file_name) as f:
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

st.set_page_config(page_title="🧐 Personal Memory Assistant", layout="wide")
load_css("styles.css")

db = Database()
conn = db.connect()
if not conn:
    st.error("🚨 Could not connect to MySQL. Check credentials.")
    st.stop()

# Session states
if 'user_id' not in st.session_state:
    st.session_state['user_id'] = None
if 'username' not in st.session_state:
    st.session_state['username'] = None
if 'page' not in st.session_state:
    st.session_state['page'] = 'login'
if 'reminder_shown' not in st.session_state:
    st.session_state['reminder_shown'] = set()
if 'memory_type' not in st.session_state:
    st.session_state['memory_type'] = None
# a session key to hold the outside checkbox state (reactive)
if 'mem_set_reminder' not in st.session_state:
    st.session_state['mem_set_reminder'] = False
# dark mode
if 'dark_mode' not in st.session_state:
    st.session_state['dark_mode'] = False

def set_page(name):
    st.session_state['page'] = name

def logout():
    st.session_state['user_id'] = None
    st.session_state['username'] = None
    set_page('login')

def go_to(page):
    st.session_state["page"] = page
    st.rerun()

# ---------------- PAGES ---------------- #
def login_page():
    with st.container():
        st.markdown('<div class="form-container">', unsafe_allow_html=True)
        st.title("🔐 Login")
        username = st.text_input("Username", key="login_username")
        password = st.text_input("Password", type="password", key="login_password")

        if st.button("Login", key="btn_login"):
            user = db.get_user(username)
            if user and bcrypt.checkpw(password.encode(), user["password_hash"].encode()):
                st.session_state["user_id"] = user["id"]
                st.session_state["username"] = user["username"]
                st.success("✅ Login successful")
                go_to("home")
            else:
                st.error("❌ Invalid username or password")

        st.info("Don't have an account?")
        if st.button("➡️ Go to Register", key="btn_go_register"):
            go_to("register")

        st.markdown('</div>', unsafe_allow_html=True)

def register_page():
    st.title("📝 Register")
    name = st.text_input("Username", key="register_username")
    email = st.text_input("Email", key="register_email")
    password = st.text_input("Password", type="password", key="register_password")

    if st.button("Create Account", key="btn_register"):
        if not name or not email or not password:
            st.error("⚠️ Please fill all fields")
            return
        import re
        regex = r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%*?&]).{8,}$"
        if not re.match(regex, password):
            st.error("⚠️ Password must have 8+ chars, uppercase, lowercase, digit, special char")
            return

        if db.create_user_with_email(name, email, password):
            st.success("✅ Account created successfully! You can now login.")
            # keep a tiny pause so user sees the message, then go to login
            pytime.sleep(1)
            go_to("login")
        else:
            st.error("❌ Username or Email already exists")

    st.info("Already have an account?")
    if st.button("⬅️ Back to Login", key="btn_back_login"):
        go_to("login")

def home_page():
    st.sidebar.success(f"👋 Hi, {st.session_state['username']}")
    if st.sidebar.button("🏠 Home", key="btn_home_sidebar"): set_page("home")
    if st.sidebar.button("🧠 Add Memory", key="btn_add_memory_sidebar"): set_page("add_memory")
    if st.sidebar.button("🔎 Search", key="btn_search_sidebar"): set_page("search_memory")
    if st.sidebar.button("👪 Add Family Member", key="btn_add_family_sidebar"): set_page("add_family")
    if st.sidebar.button("📍 My Location", key="btn_location_sidebar"): set_page("location")
    if st.sidebar.button("📅 Calendar", key="btn_calendar_sidebar"): set_page("calendar")
    if st.sidebar.button("📊 Analytics", key="btn_analytics_sidebar"): set_page("analytics")
    if st.sidebar.button("⭐ Favorites", key="btn_fav_sidebar"): set_page("favorites")
    if st.sidebar.button("📤 Export", key="btn_export_sidebar"): set_page("export")

    if st.sidebar.button("🗑️ Clear All Memories", key="btn_clear_sidebar"):
        if db.delete_all_user_data(st.session_state['user_id']):
            st.sidebar.success("✅ All memories deleted")
        else:
            st.sidebar.error("❌ Failed to delete memories")
    if st.sidebar.button("🚪 Logout", key="btn_logout_sidebar"):
        logout()
        st.rerun()

    st.sidebar.markdown("---")
    # dark mode toggle (simple)
    dark = st.sidebar.checkbox("🌙 Dark Mode", value=st.session_state['dark_mode'])
    st.session_state['dark_mode'] = dark
    if dark:
        st.markdown("<style>body { background-color: #0b0c0d; color: #e6eef3; }</style>", unsafe_allow_html=True)

    # Inner navigation
    if st.session_state['page'] == "home":
        show_dashboard()
    elif st.session_state['page'] == "add_memory":
        add_memory()
    elif st.session_state['page'] == "search_memory":
        search_memory()
    elif st.session_state['page'] == "add_family":
        add_family()
    elif st.session_state['page'] == "location":
        show_my_location()
    elif st.session_state['page'] == "calendar":
        show_calendar()
    elif st.session_state['page'] == "analytics":
        show_analytics()
    elif st.session_state['page'] == "favorites":
        show_favorites()
    elif st.session_state['page'] == "export":
        export_data()

def add_family():
    st.title("👪 Add Family Member")
    fam_username = st.text_input("Enter existing username of your family member", key="fam_username")
    if st.button("Add Family Member", key="btn_add_family"):
        if db.link_family_member(st.session_state['user_id'], fam_username):
            st.success(f"✅ Linked to {fam_username} successfully")
        else:
            st.warning(f"⚠️ Could not link to {fam_username}. Maybe already linked or user does not exist.")

    # Show linked family members with their location
    linked_users = db.get_family_members_with_location(st.session_state['user_id'])
    if linked_users:
        st.subheader("🔗 Linked Family Members & Location")
        for user in linked_users:
            st.markdown(f"**{user['username']}**")
            if user.get('last_latitude') and user.get('last_longitude'):
                lat = user['last_latitude']
                lon = user['last_longitude']
                components.html(f"""
                    <div id="map_{user['id']}" style="height:200px;"></div>
                    <link rel="stylesheet" href="https://unpkg.com/leaflet/dist/leaflet.css" />
                    <script src="https://unpkg.com/leaflet/dist/leaflet.js"></script>
                    <script>
                      var lat = {lat};
                      var lon = {lon};
                      var map = L.map('map_{user['id']}').setView([lat, lon], 15);
                      L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png').addTo(map);
                      L.marker([lat, lon]).addTo(map).bindPopup("{user['username']}").openPopup();
                    </script>
                """, height=220)
            else:
                st.info("Location not available.")



def parse_time(val):
    if not val:
        return None
    if isinstance(val, dtime):
        return val
    if isinstance(val, timedelta):
        return (datetime.min + val).time()
    if isinstance(val, (int, float)):
        try:
            secs = int(val)
            hrs = secs // 3600
            mins = (secs % 3600) // 60
            secs_rem = secs % 60
            return dtime(hrs % 24, mins, secs_rem)
        except Exception:
            return None
    if isinstance(val, str):
        for fmt in ("%H:%M:%S", "%H:%M", "%I:%M %p"):
            try:
                return datetime.strptime(val, fmt).time()
            except ValueError:
                continue
        try:
            return datetime.fromisoformat(val).time()
        except Exception:
            return None
    return None

def parse_date(val):
    if not val:
        return None
    if isinstance(val, datetime):
        return val.date()
    if hasattr(val, "year") and hasattr(val, "month") and hasattr(val, "day"):
        try:
            return val
        except Exception:
            pass
    if isinstance(val, str):
        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
            try:
                return datetime.strptime(val, fmt).date()
            except ValueError:
                continue
        try:
            return datetime.fromisoformat(val).date()
        except Exception:
            return None
    return None

def show_dashboard():
    st.title("📊 Dashboard")
    now = datetime.now()
    all_data = db.get_user_data(st.session_state['user_id']) or []

    st.subheader("🔔 Reminders")
    for r in all_data:
        date_obj = parse_date(r.get('date'))
        time_obj = parse_time(r.get('time'))
        if date_obj and time_obj:
            try:
                reminder_dt = datetime.combine(date_obj, time_obj)
            except Exception:
                continue
            time_diff = (now - reminder_dt).total_seconds()
            if 0 <= time_diff <= 60 and r['id'] not in st.session_state['reminder_shown']:
                st.warning(f"🔔 Alert: {r.get('title','(no title)')} - {r.get('data_type','')} - Due now!")
                st.session_state['reminder_shown'].add(r['id'])
                try: 
                    st.toast(f"🔔 Reminder: {r.get('title','(no title)')} is due now!", icon="🔔") 
                except Exception: 
                    pass 
                title_js = json.dumps(str(r.get('title', 'Reminder'))) 
                components.html(f""" <script> var msg = new SpeechSynthesisUtterance({title_js} + " is due now."); window.speechSynthesis.speak(msg); </script> """, height=0)
    st.subheader("🕒 Recent Memories")

    for item in all_data[:5]:
        with st.container():
            st.markdown(
                f"""
                <div style="border:1px solid #ccc; border-radius:12px; padding:16px; margin-bottom:15px; background-color:#eef3f8;">
                    <h4>{item.get('title','(no title)')}</h4>
                    <p><b>Type:</b> {item.get('data_type','')}</p>
                    <p><b>Date:</b> {item.get('date') or 'No date'}</p>
                    <p>{item.get('content') or ''}</p>
                </div>
                """,
                unsafe_allow_html=True
            )

            if item.get('voice_note'):
                try:
                    st.audio(base64.b64decode(item['voice_note']), format='audio/wav')
                except Exception:
                    pass

            if item.get('file_data'):
                try:
                    st.download_button(
                        "📥 Download File",
                        data=base64.b64decode(item['file_data']),
                        file_name=item.get('file_name'),
                        key=f"dl_{item['id']}"
                    )
                except Exception:
                    pass

            fav_key = f"fav_toggle_{item['id']}"
            if st.button("⭐ Favorite" if not item.get('favorite') else "⭐ Unfavorite", key=fav_key):
                db.mark_favorite(item['id'], st.session_state['user_id'], not item.get('favorite'))
                st.rerun()


def add_memory():
    st.title("📝 Add Memory")
    st.subheader("Select Type")

    # memory type buttons
    cols = st.columns(4)
    types = ['othernote', 'document', 'asset', 'insurance', 'medication', 'address', 'key_date']
    for i, t in enumerate(types):
        if cols[i % 4].button(t.capitalize(), key=f"type_{t}"):
            st.session_state['memory_type'] = t

    dtype = st.session_state.get('memory_type')
    if not dtype:
        st.info("👉 Select a type to proceed.")
        return

    # Checkbox for reminder (reactive)
    set_reminder = st.checkbox("Set reminder?", key="mem_set_reminder", help="Enable to schedule a reminder")

    # ---- Use st.query_params (QueryParamsProxy) correctly ----
    params = st.query_params  # DO NOT call it; it's not callable
    captured_lat = None
    captured_lon = None
    lat_vals = params.get("lat")
    lon_vals = params.get("lon")
    if lat_vals and lon_vals:
        try:
            captured_lat = float(lat_vals[0])
            captured_lon = float(lon_vals[0])
        except Exception:
            captured_lat = None
            captured_lon = None

    # If coordinates present, show preview map
    if captured_lat is not None and captured_lon is not None:
        st.success(f"📍 Location captured: {captured_lat:.6f}, {captured_lon:.6f}")
        components.html(f"""
            <div id="map_preview" style="height:220px;"></div>
            <link rel="stylesheet" href="https://unpkg.com/leaflet/dist/leaflet.css" />
            <script src="https://unpkg.com/leaflet/dist/leaflet.js"></script>
            <script>
              var lat = {captured_lat};
              var lon = {captured_lon};
              var map = L.map('map_preview').setView([lat, lon], 15);
              L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png').addTo(map);
              L.marker([lat, lon]).addTo(map).bindPopup("Captured location").openPopup();
            </script>
        """, height=240)

    # Location capture button (must be OUTSIDE the st.form)
    # st.markdown("#### Capture Location (no API key)")
    # st.markdown("Click the button below — your browser will request location permission and then redirect back to this page with coordinates.")
    # if st.button("Capture my current location"):
        # JS captures geolocation and updates the PARENT window's URL (so Streamlit can read params)
        # we use window.parent to ensure we change the top app URL (iframe -> parent)
        redirect_html = """
        <script>
        (function(){
          if (!navigator.geolocation) {
            alert('Geolocation not supported by your browser.');
            return;
          }
          navigator.geolocation.getCurrentPosition(function(pos){
            var lat = pos.coords.latitude.toFixed(6);
            var lon = pos.coords.longitude.toFixed(6);
            try {
              // base is parent URL without query params
              var base = window.parent.location.href.split('?')[0];
              window.parent.location.href = base + '?lat=' + lat + '&lon=' + lon;
            } catch(e) {
              // fallback to top or same window
              try { window.top.location.href = window.top.location.pathname + '?lat=' + lat + '&lon=' + lon; }
              catch(e2) { window.location.href = window.location.pathname + '?lat=' + lat + '&lon=' + lon; }
            }
          }, function(err){
            alert('Could not get location: ' + err.message);
          }, { timeout: 10000 });
        })();
        </script>
        """
        components.html(redirect_html, height=120)

    # --- Form for memory entry (no st.button inside) ---
    with st.form("add_memory_form", clear_on_submit=True):
        st.markdown(f"### Adding: **{dtype.capitalize()}**")
        title = st.text_input("Title", key="mem_title")
        content = st.text_area("Content", key="mem_content")

        date = None
        time_val = None
        if set_reminder:
            date = st.date_input("Reminder Date", value=datetime.now().date(), key="mem_date")
            default_time = st.session_state.get("mem_time_default", datetime.now().time())
            time_val = st.time_input(
                "Reminder Time",
                value=default_time,
                step=timedelta(minutes=1),
                key="mem_time"
            )
            st.session_state["mem_time_default"] = time_val

        file = st.file_uploader("Upload file (optional)", key="mem_file")
        voice_note = st.file_uploader("Upload voice note (optional)", type=["mp3", "wav"], key="mem_voice")

        # Special fields for some types
        extra_info = ""
        if dtype == 'insurance':
            col1, col2 = st.columns(2)
            with col1:
                monthly_due = st.date_input("Monthly Due Date", value=datetime.now().date(), key="mem_monthly_due")
            with col2:
                maturity = st.date_input("Maturity Date", value=datetime.now().date(), key="mem_maturity")
            extra_info += f"\nMonthly Due: {monthly_due}, Maturity: {maturity}"

        elif dtype == 'medication':
            col1, col2 = st.columns(2)
            with col1:
                med_name = st.text_input("Medication Name", key="mem_med_name")
            with col2:
                dosage = st.text_input("Dosage", key="mem_dosage")
            extra_info += f"\nMedication: {med_name}, Dosage: {dosage}"

        saved = st.form_submit_button("💾 Save")
        if saved:
            if not title or not content:
                st.warning("⚠️ Please fill Title and Content.")
            else:
                final_content = content + extra_info
                voice_data = base64.b64encode(voice_note.read()).decode() if voice_note else None
                file_data = base64.b64encode(file.read()).decode() if file else None
                file_name = file.name if file else None
                time_str = time_val.strftime("%H:%M") if time_val else None

                # use captured coords if present, else None
                lat = captured_lat
                lon = captured_lon

                if not db.memory_exists(st.session_state['user_id'], dtype, title, final_content, date, time_str):
                    db.add_data(
                        st.session_state['user_id'],
                        dtype, title, final_content,
                        date, time_str,
                        voice_data, file_data, file_name,
                        latitude=lat, longitude=lon
                    )
                    st.success("✅ Memory added successfully!")
                    if set_reminder and date and time_val:
                        st.info(f"⏰ Reminder set for {date} at {time_val.strftime('%H:%M')}")

                    # show success message for 6s
                    pytime.sleep(6)
                    # reset memory type → back to selection
                    st.session_state['memory_type'] = None
                    # clear query params after successful save so future adds don't reuse coords
                    try:
                        st.experimental_set_query_params()
                    except Exception:
                        # newer versions: use st.query_params assignment if needed (but experimental_set still works on most)
                        pass
                    st.rerun()
                else:
                    st.warning("⚠️ Duplicate memory detected")

def update_my_location():
    if st.session_state.get('user_id'):
        components.html(f"""
        <script>
        if (navigator.geolocation) {{
            navigator.geolocation.getCurrentPosition(function(pos){{
                var lat = pos.coords.latitude.toFixed(6);
                var lon = pos.coords.longitude.toFixed(6);
                fetch('/update_location', {{
                    method: 'POST',
                    body: JSON.stringify({{lat: lat, lon: lon}}),
                    headers: {{'Content-Type': 'application/json'}}
                }});
            }});
        }}
        </script>
        """, height=0)


def search_memory():
    st.title("🔍 Search & Manage Memories")
    query = st.text_input("Search by keyword or date", key="search_query")
    all_data = db.get_user_data(st.session_state['user_id'])

    if query:
        q = query.lower()
        results = [
            r for r in all_data
            if (r.get('title') and q in r['title'].lower())
            or (r.get('content') and q in r['content'].lower())
            or (r.get('date') and q in str(r['date']))
        ]
    else:
        results = all_data

    if results:
        for r in results:
            with st.container():
                st.markdown(
                    f"""
                    <div style="border:1px solid #aaa; border-radius:12px; padding:16px; margin-bottom:15px; background-color:#eef3f8;">
                        <h4>{r.get('title')}</h4>
                        <p><b>Type:</b> {r.get('data_type')}</p>
                        <p><b>Date:</b> {r.get('date') or 'No date'}</p>
                        <p>{r.get('content') or ''}</p>
                    </div>
                    """,
                    unsafe_allow_html=True
                )

                if r.get('voice_note'):
                    try:
                        st.audio(base64.b64decode(r['voice_note']), format='audio/wav')
                    except Exception:
                        pass

                if r.get('file_data'):
                    try:
                        st.download_button(
                            "📥 Download File",
                            data=base64.b64decode(r['file_data']),
                            file_name=r.get('file_name'),
                            key=f"dl_search_{r['id']}"
                        )
                    except Exception:
                        pass

                if st.button(f"❌ Delete {r.get('title')}", key=f"del_{r['id']}"):
                    if db.delete_memory(r['id'], st.session_state['user_id']):
                        st.success("✅ Deleted successfully")
                        st.rerun()
                    else:
                        st.error("❌ Failed to delete")
    else:
        st.info("🔍 No matching memories found.")


def show_my_location():
    st.title("📍 My Location")
    user_id = st.session_state['user_id']
    permanent = db.get_permanent_address(user_id)

    perm_lat = permanent.get("permanent_latitude") if permanent else None
    perm_lon = permanent.get("permanent_longitude") if permanent else None

    # ask for permanent address if not saved
    if not perm_lat or not perm_lon:
        st.info("Is your current location your permanent address?")
        if st.button("Yes, Save Current Location as Permanent"):
            components.html(f"""
            <script>
            if (navigator.geolocation) {{
                navigator.geolocation.getCurrentPosition(function(pos){{
                    var lat = pos.coords.latitude.toFixed(6);
                    var lon = pos.coords.longitude.toFixed(6);
                    fetch('/save_perm_addr', {{
                        method: 'POST',
                        body: JSON.stringify({{lat: lat, lon: lon, user_id: {user_id}}}),
                        headers: {{'Content-Type': 'application/json'}}
                    }});
                    alert("Permanent address saved! Refresh page.");
                }});
            }}
            </script>
            """, height=0)
    else:
        st.success(f"✅ Permanent address saved at ({perm_lat}, {perm_lon})")

    # --- JS parts ---
    marker_code = ""
    route_code = ""
    if perm_lat and perm_lon:
        marker_code = f"""
        // marker for permanent location
        L.marker([{perm_lat},{perm_lon}], {{
            icon: L.icon({{iconUrl: 'https://cdn-icons-png.flaticon.com/512/684/684908.png', iconSize:[32,32]}})
        }}).addTo(map).bindPopup('🏠 Permanent Address');
        """
        route_code = f"""
        // add routing
        L.Routing.control({{waypoints:[L.latLng(lat, lon), L.latLng({perm_lat},{perm_lon})]}}).addTo(map);
        """

    # Show current + permanent location map
    components.html(f"""
    <div id="map" style="height:450px;"></div>
    <link rel="stylesheet" href="https://unpkg.com/leaflet/dist/leaflet.css" />
    <script src="https://unpkg.com/leaflet/dist/leaflet.js"></script>
    <script src="https://unpkg.com/leaflet-routing-machine/dist/leaflet-routing-machine.min.js"></script>
    <link rel="stylesheet" href="https://unpkg.com/leaflet-routing-machine/dist/leaflet-routing-machine.css" />

    <script>
    function init(){{
      if(navigator.geolocation){{
        navigator.geolocation.getCurrentPosition(pos=>{{
          var lat = pos.coords.latitude, lon = pos.coords.longitude;
          var map = L.map('map').setView([lat, lon], 14);
          L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png').addTo(map);

          // marker for current location
          L.marker([lat, lon]).addTo(map).bindPopup("📍 You are here").openPopup();

          {marker_code}
          {route_code}
        }});
      }}
    }}
    init();
    </script>
    """, height=500)

def render_memory_card(item, allow_delete=False):
    col_style = "border:1px solid #ccc; border-radius:12px; padding:12px; margin:5px; background-color:#f9f9f9; height:100%;"
    st.markdown(
        f"""
        <div style="{col_style}">
            <h5 style="margin:0; color:#2c3e50;">{item.get('title','(No title)')}</h5>
            <p style="margin:2px 0;"><b>Type:</b> {item.get('data_type','')}</p>
            <p style="margin:2px 0;"><b>Date:</b> {item.get('date') or 'No date'}</p>
            <p style="font-size:13px; color:#555;">{item.get('content') or ''}</p>
        </div>
        """,
        unsafe_allow_html=True
    )

    if item.get('voice_note'):
        try:
            st.audio(base64.b64decode(item['voice_note']), format='audio/wav')
        except:
            pass

    if item.get('file_data'):
        try:
            st.download_button(
                "📥 Download",
                data=base64.b64decode(item['file_data']),
                file_name=item.get('file_name') or "file.bin",
                key=f"dl_{item['id']}"
            )
        except:
            pass

    if allow_delete:
        if st.button("❌ Delete", key=f"del_{item['id']}"):
            if db.delete_memory(item['id'], st.session_state['user_id']):
                st.success("✅ Deleted successfully")
                st.rerun()
            else:
                st.error("❌ Failed to delete")
    else:
        fav_label = "⭐ Favorite" if not item.get('favorite') else "⭐ Unfavorite"
        if st.button(fav_label, key=f"fav_{item['id']}"):
            db.mark_favorite(item['id'], st.session_state['user_id'], not item.get('favorite'))
            st.rerun()

def show_calendar():
    st.title("📅 Reminder Calendar")
    all_data = db.get_user_data(st.session_state['user_id']) or []
    # show calendar for current month
    today = datetime.now().date()
    year, month = today.year, today.month
    cal = calendar.monthcalendar(year, month)
    st.write(f"### {calendar.month_name[month]} {year}")
    # show calendar grid in a small table
    df = pd.DataFrame(cal, columns=[d[:3] for d in calendar.day_name])
    st.table(df)

    # below calendar: show list of dates with memories and their locations
    st.subheader("📍 Dates with saved locations")
    # group memories by date
    date_map = {}
    for m in all_data:
        date_val = m.get('date')
        if date_val:
            date_map.setdefault(str(date_val), []).append(m)

    if not date_map:
        st.info("No dated memories saved.")
    else:
        for d, items in sorted(date_map.items()):
            st.markdown(f"**{d}** — {len(items)} memories")
            for it in items:
                t = it.get('title') or '(no title)'
                lat = it.get('latitude')
                lon = it.get('longitude')
                st.markdown(f"- {t} ({it.get('data_type')})")
                if lat and lon:
                    components.html(f"""
                        <div id="m_{it['id']}" style="height:180px;"></div>
                        <link rel="stylesheet" href="https://unpkg.com/leaflet/dist/leaflet.css" />
                        <script src="https://unpkg.com/leaflet/dist/leaflet.js"></script>
                        <script>
                          var lat = {lat};
                          var lon = {lon};
                          var map = L.map('m_{it['id']}').setView([lat, lon], 14);
                          L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png').addTo(map);
                          L.marker([lat, lon]).addTo(map).bindPopup("{t}").openPopup();
                        </script>
                    """, height=200)

def show_analytics():
    st.title("📊 Memory Analytics")
    all_data = db.get_user_data(st.session_state['user_id']) or []
    if not all_data:
        st.info("No data to analyze.")
        return
    df = pd.DataFrame(all_data)
    # memory type distribution
    if 'data_type' in df.columns:
        fig = px.pie(
            df,
            names='data_type',
            title="Memories by Type",
            width=800,   # make chart bigger
            height=600
        )
        fig.update_traces(textfont_size=18)  # larger slice labels
        fig.update_layout(
            title_font=dict(size=28),
            legend=dict(font=dict(size=16))
        )
        st.plotly_chart(fig, use_container_width=True)

    # reminders per month (if date exists)
    if 'date' in df.columns:
        df_dates = df.dropna(subset=['date']).copy()
        if not df_dates.empty:
            df_dates['month'] = pd.to_datetime(df_dates['date']).dt.to_period('M').astype(str)
            monthly = df_dates.groupby('month').size().reset_index(name='count')
            fig2 = px.bar(
                monthly,
                x='month',
                y='count',
                title='Reminders per Month',
                width=800,
                height=500
            )
            fig2.update_layout(
                title_font=dict(size=24),
                xaxis=dict(title_font=dict(size=18), tickfont=dict(size=16)),
                yaxis=dict(title_font=dict(size=18), tickfont=dict(size=16)),
                legend=dict(font=dict(size=16))
            )
            st.plotly_chart(fig2, use_container_width=True)


def show_favorites():
    st.title("⭐ Favorites")
    favs = db.get_favorites(st.session_state['user_id']) or []
    if not favs:
        st.info("No favorites yet.")
        return
    for f in favs:
        st.markdown(f"**{f.get('title')}** - {f.get('data_type')} - {f.get('date') or 'No date'}")
        st.caption(f.get('content') or "")
        if f.get('latitude') and f.get('longitude'):
            lat = f.get('latitude')
            lon = f.get('longitude')
            components.html(f"""
                <div id="favmap_{f['id']}" style="height:180px;"></div>
                <link rel="stylesheet" href="https://unpkg.com/leaflet/dist/leaflet.css" />
                <script src="https://unpkg.com/leaflet/dist/leaflet.js"></script>
                <script>
                  var lat = {lat};
                  var lon = {lon};
                  var map = L.map('favmap_{f['id']}').setView([lat, lon], 14);
                  L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png').addTo(map);
                  L.marker([lat, lon]).addTo(map).bindPopup("Favorite").openPopup();
                </script>
            """, height=200)

def export_data():
    st.title("📤 Export Memories")
    all_data = db.get_user_data(st.session_state['user_id']) or []
    if not all_data:
        st.info("No memories to export.")
        return
    json_data = json.dumps(all_data, indent=2, default=str)
    csv_data = pd.DataFrame(all_data).to_csv(index=False)
    st.download_button("Download JSON", json_data, "memories.json")
    st.download_button("Download CSV", csv_data, "memories.csv")

# ---------------- ROUTER ---------------- #
if st.session_state["page"] == "login":
    login_page()
elif st.session_state["page"] == "register":
    register_page()
elif st.session_state["user_id"]:
    home_page()
else:
    # show basic landing
    st.title("Welcome to Personal Memory Assistant")
    st.info("Please login or register to continue.")
