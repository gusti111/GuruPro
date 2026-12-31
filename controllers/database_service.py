from controllers.auth_service import FirebaseClientAuthService # Import the new Auth Service
from backend.api_client import api_client, APIError # Import the new API Client

# ==============================================================================
# Custom Exception
# ==============================================================================
class SecureBackendError(Exception):
    """Custom exception for secure backend API not implemented."""
    pass

# ==============================================================================
# NEW: Firebase Authentication Service Instance
# ==============================================================================
auth_service = FirebaseClientAuthService()

def secure_login(nip, password):
    # Map NIP to email for Firebase Auth
    email = f"{nip}@guruprouser.com" # TODO: Adjust email domain as per project standard
    success, auth_result = auth_service.login(email, password)
    if success:
        return True, auth_result # auth_result contains uid, id_token, and profile data
    return False, auth_result # auth_result is error message on failure

def secure_register_user(data_guru):
    # Map NIP to email for Firebase Auth
    nip = data_guru.get("nip")
    password = data_guru.get("password")
    if not nip or not password:
        return False, "NIP dan password wajib diisi."
    email = f"{nip}@guruprouser.com" # TODO: Adjust email domain as per project standard

    # Langkah 1: Buat user di Firebase Authentication
    success_auth, auth_result = auth_service.register(email, password)
    if success_auth:
        # Langkah 2: Jika auth berhasil, buat profil di Firestore via Cloud Function
        uid = auth_result['uid']
        id_token = auth_result['id_token']

        profile_data = {k: v for k, v in data_guru.items() if k != 'password'} # Exclude password
        profile_data['uid'] = uid # Kirim UID ke Cloud Function untuk verifikasi

        try:
            # Panggil create profile dengan token user yang baru dibuat
            success_profile, message_profile = secure_create_user_profile(profile_data, id_token)
            if success_profile:
                return True, "Pendaftaran Berhasil. Silakan login."
            else:
                # [GROUP A] Gagal membuat profil. Lakukan kompensasi: Hapus user dari Firebase Auth.
                print(f"❌ CRITICAL: Profile creation failed: {message_profile}. Attempting to delete orphan auth user (UID: {uid}).")
                success_delete, message_delete = auth_service.delete_user_by_token(id_token)
                if success_delete:
                    print(f"✅ SUCCESS: Orphan auth user (UID: {uid}) deleted successfully.")
                else:
                    # Skenario terburuk: Gagal membuat profil DAN gagal menghapus auth user.
                    # Memerlukan intervensi manual dari admin.
                    print(f"❌ SUPER CRITICAL: FAILED to delete orphan auth user (UID: {uid}). Reason: {message_delete}. MANUAL CLEANUP REQUIRED.")
                
                # Kembalikan pesan error asli dari kegagalan pembuatan profil ke user.
                return False, f"Pendaftaran gagal saat menyimpan profil: {message_profile}. Silakan coba lagi."
        except Exception as e:
            # [GROUP A] Terjadi exception. Lakukan kompensasi: Hapus user dari Firebase Auth.
            print(f"❌ CRITICAL: Exception during profile creation for UID {uid}: {e}. Attempting to delete orphan auth user.")
            success_delete, message_delete = auth_service.delete_user_by_token(id_token)
            if success_delete:
                print(f"✅ SUCCESS: Orphan auth user (UID: {uid}) deleted successfully.")
            else:
                print(f"❌ SUPER CRITICAL: FAILED to delete orphan auth user (UID: {uid}). Reason: {message_delete}. MANUAL CLEANUP REQUIRED.")
            return False, "Pendaftaran gagal karena terjadi kesalahan internal. Silakan coba lagi."

    # Gagal membuat user di Firebase Authentication
    return False, auth_result

def secure_update_user_profile(data_baru):
    """Memanggil Cloud Function untuk update profil user."""
    try:
        response = api_client.post("users/updateProfile", data=data_baru)
        return True, response.get("message", "Profil berhasil diperbarui.")
    except APIError as e:
        return False, str(e)

def secure_create_user_profile(profile_data, id_token):
    """Memanggil Cloud Function 'registerProfile' untuk membuat dokumen user."""
    try:
        # Endpoint disesuaikan dengan struktur di test_cloud_functions.py
        response = api_client.post("users/registerProfile", data=profile_data, override_token=id_token)
        return True, response.get("message", "Profil berhasil dibuat.")
    except APIError as e:
        return False, str(e)
# ==============================================================================
# SECURE ABSTRACTIONS FOR FIRESTORE OPERATIONS
# ==============================================================================
def secure_tambah_kelas(data_kelas):
    """Memanggil Cloud Function 'create_class'."""
    try:
        response = api_client.post("api/classes/create", data=data_kelas)
        return True, response.get("message", "Kelas berhasil dibuat.")
    except APIError as e:
        return False, str(e)

def secure_ambil_daftar_kelas():
    """Memanggil Cloud Function 'list_classes'."""
    try:
        response = api_client.get("api/classes/list")
        return response.get("data", [])
    except APIError as e:
        print(f"❌ Gagal mengambil daftar kelas: {e}")
        return []

def secure_hapus_kelas(class_id):
    """Memanggil Cloud Function 'delete_class'."""
    try:
        response = api_client.delete("api/classes/delete", data={"class_id": class_id})
        return True, response.get("message", "Kelas berhasil dihapus.")
    except APIError as e:
        print(f"❌ Gagal menghapus kelas: {e}")
        return False, str(e)

def secure_simpan_daftar_siswa_massal(class_id, list_siswa):
    """Memanggil Cloud Function 'import_students'."""
    try:
        payload = {"class_id": class_id, "students": list_siswa}
        response = api_client.post("api/classes/import_students", data=payload)
        return True, response.get("message", "Impor berhasil.")
    except APIError as e:
        print(f"❌ Gagal impor siswa: {e}")
        return False, str(e)

def secure_ambil_siswa_per_kelas(class_id):
    """Memanggil Cloud Function 'list_students'."""
    try:
        response = api_client.get("api/classes/list_students", params={"class_id": class_id})
        return response.get("data", [])
    except APIError as e:
        print(f"❌ Gagal mengambil siswa per kelas: {e}")
        return []

def secure_ambil_jumlah_siswa(class_id):
    """Menghitung jumlah siswa dari data yang diambil."""
    # Ini lebih efisien daripada membuat API call terpisah hanya untuk count
    return len(secure_ambil_siswa_per_kelas(class_id))

def secure_simpan_absensi_ke_db(data_absensi, doc_id=None):
    """Memanggil Cloud Function 'save_attendance'."""
    try:
        response = api_client.post("api/attendance/save", data={"doc_id": doc_id, "payload": data_absensi})
        return response.get("id") # Return new/updated doc_id
    except APIError as e:
        print(f"❌ Gagal simpan absensi: {e}")
        raise e # Re-raise agar bisa ditangkap di controller

def secure_cek_absensi_pertemuan(class_id, pertemuan):
    """Memanggil Cloud Function 'check_attendance'."""
    try:
        response = api_client.get("api/attendance/check", params={"class_id": class_id, "pertemuan": pertemuan})
        return response.get("data") # Returns attendance data or None
    except APIError as e:
        if e.status_code == 404: # Not Found adalah kondisi valid (data belum ada)
            return None
        print(f"❌ Gagal cek absensi pertemuan: {e}")
        return None

def secure_inisialisasi_sesi_remote(session_id, user_data):
    """Memanggil Cloud Function 'remote/init'."""
    try:
        payload = {"session_id": session_id, "user_data": user_data}
        api_client.post("api/remote/init", data=payload)
        return True
    except APIError as e:
        print(f"❌ Gagal inisialisasi sesi remote: {e}")
        return False

def secure_update_status_remote(session_id, status_baru):
    """Memanggil Cloud Function 'remote/update'."""
    try:
        payload = {"session_id": session_id, "update_data": status_baru}
        api_client.post("api/remote/update", data=payload)
        return True
    except APIError as e:
        print(f"❌ Gagal update status remote: {e}")
        return False

def secure_pantau_sesi_remote():
    """Memanggil Cloud Function 'remote/list' untuk mendapatkan semua sesi milik user."""
    try:
        response = api_client.get("api/remote/list")
        return response.get("data", [])
    except APIError as e:
        print(f"❌ Gagal memantau sesi remote: {e}")
        return []

def secure_delete_remote_session(session_id):
    """Memanggil Cloud Function 'remote/delete'."""
    try:
        api_client.delete("api/remote/delete", data={"session_id": session_id})
        return True
    except APIError as e:
        print(f"❌ Gagal menghapus sesi remote: {e}")
        return False

def secure_get_attendance_report(class_id, month=None):
    """
    [NEW & EFFICIENT] Memanggil Cloud Function 'reports/attendance' untuk mendapatkan
    rekap yang sudah diagregasi di server. Ini jauh lebih cepat dan skalabel.
    """
    try:
        params = {"class_id": class_id}
        if month:
            params["month"] = month
        response = api_client.get("api/reports/attendance", params=params)
        return response.get("data") # Returns { "report": [...], "summary": {...} } or None
    except APIError as e:
        print(f"❌ Gagal mengambil laporan absensi teragregasi: {e}")
        return None

def secure_get_dashboard_summary():
    """
    [NEW & EFFICIENT] Memanggil Cloud Function 'dashboard/summary' untuk mendapatkan
    semua data yang dibutuhkan dashboard dalam satu panggilan API.
    """
    try:
        response = api_client.get("api/dashboard/summary")
        return response.get("data") # Returns {"schedule": {...}, "stats": {...}}
    except APIError as e:
        print(f"❌ Gagal mengambil ringkasan dashboard: {e}")
        return None