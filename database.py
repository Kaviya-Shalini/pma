# database.py — database helper (favorites, location fields, sharing with family)
import mysql.connector
from mysql.connector import Error
import bcrypt

class Database:
    def __init__(self):
        pass  # no persistent connection

    def connect(self):
        """Return a fresh MySQL connection each time."""
        try:
            conn = mysql.connector.connect(
                host="localhost",
                port=3307,
                user="root",
                password="5218kaviya",
                database="memory_assistant1"
            )
            return conn
        except Error as e:
            print("❌ Database connection failed:", e)
            return None

    def get_user(self, username):
        conn = self.connect()
        try:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
            return cursor.fetchone()
        finally:
            if conn:
                conn.close()

    def update_user_location(self, user_id, latitude, longitude):
        conn = self.connect()
        if not conn:
            return False
        try:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE users
                SET last_latitude = %s, last_longitude = %s, last_location_updated = NOW()
                WHERE id = %s
            """, (latitude, longitude, user_id))
            conn.commit()
            return cursor.rowcount > 0
        except Exception as e:
            print("❌ update_user_location failed:", e)
            return False
        finally:
            conn.close()

    def create_user_with_email(self, username, email, password):
        conn = self.connect()
        if not conn:
            return False
        try:
            cursor = conn.cursor()
            hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
            cursor.execute("""
                INSERT INTO users (username, email, password_hash) 
                VALUES (%s, %s, %s)
            """, (username, email, hashed))
            conn.commit()
            return True
        except mysql.connector.IntegrityError:
            return False
        except Exception as e:
            print("❌ create_user error:", e)
            return False
        finally:
            conn.close()

    def link_family_member(self, user_id, fam_username):
        """Link a user to a family member (owner -> family member)."""
        conn = self.connect()
        if not conn:
            return False
        try:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT id FROM users WHERE username = %s", (fam_username,))
            fam_id_row = cursor.fetchone()
            if not fam_id_row:
                return False
            fam_id = fam_id_row['id']

            c2 = conn.cursor()
            c2.execute("SELECT COUNT(*) FROM family_links WHERE user_id = %s AND family_id = %s", (user_id, fam_id))
            if c2.fetchone()[0] > 0:
                return False

            cursor = conn.cursor()
            cursor.execute("INSERT INTO family_links (user_id, family_id) VALUES (%s, %s)", (user_id, fam_id))
            conn.commit()
            return True
        except Exception as e:
            print("❌ link_family_member failed:", e)
            return False
        finally:
            conn.close()

    def get_family_members(self, user_id):
        """Return family members that 'user_id' linked (owner -> family)."""
        conn = self.connect()
        try:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("""
                SELECT u.id, u.username 
                FROM users u 
                JOIN family_links f ON u.id = f.family_id 
                WHERE f.user_id = %s
            """, (user_id,))
            return cursor.fetchall()
        finally:
            conn.close()

    def get_family_members_with_location(self, user_id):
        """Return family members linked by this user, with their latest location."""
        conn = self.connect()
        try:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("""
                SELECT u.id, u.username, u.last_latitude, u.last_longitude 
                FROM users u
                JOIN family_links f ON u.id = f.family_id
                WHERE f.user_id = %s
            """, (user_id,))
            rows = cursor.fetchall()
            for r in rows:
                if 'last_latitude' in r and r['last_latitude'] is not None:
                    try:
                        r['last_latitude'] = float(r['last_latitude'])
                    except Exception:
                        r['last_latitude'] = None
                if 'last_longitude' in r and r['last_longitude'] is not None:
                    try:
                        r['last_longitude'] = float(r['last_longitude'])
                    except Exception:
                        r['last_longitude'] = None
            return rows
        finally:
            conn.close()

    def get_linked_to_user(self, user_id):
        """Return users who linked this user as family (reverse link)."""
        conn = self.connect()
        try:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("""
                SELECT u.id, u.username 
                FROM users u 
                JOIN family_links f ON u.id = f.user_id 
                WHERE f.family_id = %s
            """, (user_id,))
            return cursor.fetchall()
        finally:
            conn.close()

    def add_data(self, user_id, data_type, title, content, date=None, time=None,
                 voice_note=None, file_data=None, file_name=None, latitude=None, longitude=None):
        """Insert memory and share with linked family members."""
        conn = self.connect()
        if not conn:
            return False
        try:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO user_data 
                (user_id, data_type, title, content, date, time, voice_note, file_data, file_name, latitude, longitude, favorite)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (user_id, data_type, title, content, date, time, voice_note, file_data, file_name, latitude, longitude, 0))
            conn.commit()

            family_members = self.get_family_members(user_id)
            for fam in family_members:
                cursor.execute("""
                    INSERT INTO user_data 
                    (user_id, data_type, title, content, date, time, voice_note, file_data, file_name, latitude, longitude, favorite)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (fam['id'], data_type, title + " (Shared from family)", content,
                      date, time, voice_note, file_data, file_name, latitude, longitude, 0))
            conn.commit()
            return True
        except Exception as e:
            print("❌ add_data failed:", e)
            return False
        finally:
            conn.close()

    def get_user_data(self, user_id, data_type=None):
        conn = self.connect()
        try:
            cursor = conn.cursor(dictionary=True)
            if data_type:
                cursor.execute("SELECT * FROM user_data WHERE user_id = %s AND data_type = %s ORDER BY id DESC", (user_id, data_type))
            else:
                cursor.execute("SELECT * FROM user_data WHERE user_id = %s ORDER BY id DESC", (user_id,))
            rows = cursor.fetchall()
            for r in rows:
                if 'latitude' in r and r['latitude'] is not None:
                    try:
                        r['latitude'] = float(r['latitude'])
                    except Exception:
                        r['latitude'] = None
                if 'longitude' in r and r['longitude'] is not None:
                    try:
                        r['longitude'] = float(r['longitude'])
                    except Exception:
                        r['longitude'] = None
                if 'favorite' in r:
                    try:
                        r['favorite'] = int(r['favorite'])
                    except Exception:
                        r['favorite'] = 0
            return rows
        finally:
            conn.close()

    def memory_exists(self, user_id, data_type, title, content, date, time):
        conn = self.connect()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT COUNT(*) FROM user_data 
                WHERE user_id = %s AND data_type = %s AND title = %s AND content = %s 
                AND date = %s AND time = %s
            """, (user_id, data_type, title, content, date, time))
            return cursor.fetchone()[0] > 0
        finally:
            conn.close()

    def delete_all_user_data(self, user_id):
        conn = self.connect()
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM user_data WHERE user_id = %s", (user_id,))
            conn.commit()
            return True
        finally:
            conn.close()

    def delete_memory(self, memory_id, user_id):
        conn = self.connect()
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM user_data WHERE id = %s AND user_id = %s", (memory_id, user_id))
            conn.commit()
            return cursor.rowcount > 0
        except Exception as e:
            print("❌ Delete failed:", e)
            return False
        finally:
            conn.close()

    def get_all_memories_for_user(self, user_id):
        conn = self.connect()
        try:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM user_data WHERE user_id = %s ORDER BY id DESC", (user_id,))
            rows = cursor.fetchall()
            for r in rows:
                if 'latitude' in r and r['latitude'] is not None:
                    try:
                        r['latitude'] = float(r['latitude'])
                    except Exception:
                        r['latitude'] = None
                if 'longitude' in r and r['longitude'] is not None:
                    try:
                        r['longitude'] = float(r['longitude'])
                    except Exception:
                        r['longitude'] = None
                if 'favorite' in r:
                    try:
                        r['favorite'] = int(r['favorite'])
                    except Exception:
                        r['favorite'] = 0
            return rows
        finally:
            conn.close()

    def add_permanent_address(self, user_id, lat, lon):
        conn = self.connect()
        if not conn:
            return False
        try:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE users SET permanent_latitude = %s, permanent_longitude = %s WHERE id = %s",
                (lat, lon, user_id),
            )
            conn.commit()
            return cursor.rowcount > 0
        except Exception as e:
            print("❌ add_permanent_address failed:", e)
            return False
        finally:
            conn.close()

    def get_permanent_address(self, user_id):
        conn = self.connect()
        if not conn:
            return None
        try:
            cursor = conn.cursor(dictionary=True)
            cursor.execute(
                "SELECT permanent_latitude, permanent_longitude FROM users WHERE id = %s",
                (user_id,),
            )
            return cursor.fetchone()
        except Exception as e:
            print("❌ get_permanent_address failed:", e)
            return None
        finally:
            conn.close()

    # Favorites handling
    def mark_favorite(self, memory_id, user_id, fav=True):
        conn = self.connect()
        try:
            cursor = conn.cursor()
            val = 1 if fav else 0
            cursor.execute("UPDATE user_data SET favorite = %s WHERE id = %s AND user_id = %s", (val, memory_id, user_id))
            conn.commit()
            return cursor.rowcount > 0
        finally:
            conn.close()

    def get_favorites(self, user_id):
        conn = self.connect()
        try:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM user_data WHERE user_id = %s AND favorite = 1 ORDER BY id DESC", (user_id,))
            rows = cursor.fetchall()
            for r in rows:
                if 'latitude' in r and r['latitude'] is not None:
                    try:
                        r['latitude'] = float(r['latitude'])
                    except Exception:
                        r['latitude'] = None
                if 'longitude' in r and r['longitude'] is not None:
                    try:
                        r['longitude'] = float(r['longitude'])
                    except Exception:
                        r['longitude'] = None
                if 'favorite' in r:
                    try:
                        r['favorite'] = int(r['favorite'])
                    except Exception:
                        r['favorite'] = 0
            return rows
        finally:
            conn.close()
