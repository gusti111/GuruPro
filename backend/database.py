from typing import Any, Dict, List, Optional, Tuple, Union

from backend.api_client import APIError, api_client
from controllers.auth_service import FirebaseClientAuthService


class SecureBackendError(Exception):
    """Custom exception untuk menangani kegagalan sistem level backend."""
    pass


# Inisialisasi Auth Service Client
auth_service = FirebaseClientAuthService()


# init_db() telah dihapus total: seluruh akses data kini melalui api_client.


# ==============================================================================
# 1. FITUR AUTENTIKASI & AKUN
# ==============================================================================
def _nip_to_email(nip: str) -> str:
    """Format NIP menjadi format email sintetis untuk Firebase Auth."""
    clean_nip = nip.strip().replace(" ", "")
    if "@" in clean_nip:
        return clean_nip
    return f"{clean_nip}@guruprouser.com"


def secure_login(nip: str, password: str) -> Tuple[bool, Union[Dict[str, Any], str]]:
    """Autentikasi login guru."""
    email = _nip_to_email(nip)
    success, auth_result = auth_service.login(email, password)
    if success:
        return True, auth_result
    return False, str(auth_result)


def secure_register_user(data_guru: Dict[str, Any]) -> Tuple[bool, str]:
    """Pendaftaran akun baru dengan transaksi kompensasi (rollback orphan user)."""
    nip = data_guru.get("nip", "").strip()
    password = data_guru.get("password", "").strip()

    if not nip or not password:
        return False, "NIP dan password wajib diisi."

    email = _nip_to_email(nip)

    # 1. Buat user di Firebase Auth
    success_auth, auth_result = auth_service.register(email, password)
    if not success_auth:
        return False, str(auth_result)

    uid = auth_result.get("uid")
    id_token = auth_result.get("id_token")

    # 2. Buat profil di Firestore via API
    profile_data = {k: v for k, v in data_guru.items() if k != "password"}
    profile_data["uid"] = uid

    try:
        success_profile, message_profile = secure_create_user_profile(
            profile_data, id_token)
        if success_profile:
            return True, "Pendaftaran Berhasil. Silakan login."

        # Kompensasi rollback jika pembuatan profil gagal
        print(
            f"[-] Profile creation failed: {message_profile}. Deleting orphan auth user: {uid}")
        cleanup_ok, cleanup_msg = auth_service.delete_user_by_token(id_token)
        if not cleanup_ok:
            print("SUPER CRITICAL: Gagal menghapus orphan auth user "
                  f"'{uid}' ({cleanup_msg}). MANUAL CLEANUP REQUIRED di Firebase Auth!")
        return False, f"Pendaftaran gagal saat menyimpan profil: {message_profile}. Silakan coba lagi."

    except Exception as e:
        print(
            f"[-] Exception during profile creation for UID {uid}: {e}. Rolling back...")
        cleanup_ok, cleanup_msg = auth_service.delete_user_by_token(id_token)
        if not cleanup_ok:
            print("SUPER CRITICAL: Gagal menghapus orphan auth user "
                  f"'{uid}' ({cleanup_msg}). MANUAL CLEANUP REQUIRED di Firebase Auth!")
        return False, "Pendaftaran gagal karena terjadi kesalahan internal. Silakan coba lagi."


def secure_update_user_profile(data_baru: Dict[str, Any]) -> Tuple[bool, str]:
    """Update metadata profil pengguna."""
    try:
        response = api_client.post("users/updateProfile", data=data_baru)
        return True, response.get("message", "Profil berhasil diperbarui.")
    except APIError as e:
        return False, str(e)


def secure_create_user_profile(profile_data: Dict[str, Any], id_token: str) -> Tuple[bool, str]:
    """Inisialisasi dokumen profile baru via Cloud Function."""
    try:
        response = api_client.post(
            "users/registerProfile", data=profile_data, override_token=id_token)
        return True, response.get("message", "Profil berhasil dibuat.")
    except APIError as e:
        return False, str(e)


# ==============================================================================
# 2. FITUR KELAS & SISWA
# ==============================================================================
def secure_tambah_kelas(data_kelas: Dict[str, Any]) -> Tuple[bool, str]:
    try:
        response = api_client.post("classes/create", data=data_kelas)
        return True, response.get("message", "Kelas berhasil dibuat.")
    except APIError as e:
        return False, str(e)


def secure_ambil_daftar_kelas() -> List[Dict[str, Any]]:
    try:
        response = api_client.get("classes/list")
        return response.get("data", [])
    except APIError as e:
        print(f"[-] Gagal mengambil daftar kelas: {e}")
        return []


def secure_hapus_kelas(class_id: str) -> Tuple[bool, str]:
    try:
        response = api_client.delete(
            "classes/delete", data={"class_id": class_id})
        return True, response.get("message", "Kelas berhasil dihapus.")
    except APIError as e:
        print(f"[-] Gagal menghapus kelas: {e}")
        return False, str(e)


def secure_simpan_daftar_siswa_massal(class_id: str, list_siswa: List[Dict[str, Any]]) -> Tuple[bool, str]:
    try:
        payload = {"class_id": class_id, "students": list_siswa}
        response = api_client.post("classes/import_students", data=payload)
        return True, response.get("message", "Impor berhasil.")
    except APIError as e:
        print(f"[-] Gagal impor siswa: {e}")
        return False, str(e)


def secure_ambil_siswa_per_kelas(class_id: str) -> List[Dict[str, Any]]:
    try:
        response = api_client.get(
            "classes/list_students", params={"class_id": class_id})
        return response.get("data", [])
    except APIError as e:
        print(f"[-] Gagal mengambil siswa per kelas: {e}")
        return []


def secure_ambil_jumlah_siswa(class_id: str) -> int:
    return len(secure_ambil_siswa_per_kelas(class_id))


# ==============================================================================
# 3. FITUR ABSENSI & LAPORAN
# ==============================================================================
def secure_simpan_absensi_ke_db(data_absensi: Dict[str, Any], doc_id: Optional[str] = None) -> Optional[str]:
    try:
        response = api_client.post(
            "attendance/save", data={"doc_id": doc_id, "payload": data_absensi})
        return response.get("id")
    except APIError as e:
        print(f"[-] Gagal simpan absensi: {e}")
        raise e


def secure_cek_absensi_pertemuan(class_id: str, pertemuan: int) -> Optional[Dict[str, Any]]:
    try:
        response = api_client.get(
            "attendance/check", params={"class_id": class_id, "pertemuan": pertemuan})
        return response.get("data")
    except APIError as e:
        if getattr(e, "status_code", None) == 404:
            return None
        print(f"[-] Gagal cek absensi pertemuan: {e}")
        return None


def secure_ambil_rekap_absensi(class_id: str) -> List[Dict[str, Any]]:
    try:
        response = api_client.get(
            "reports/attendance", params={"class_id": class_id})
        return response.get("data", [])
    except APIError as e:
        print(f"[-] Gagal mengambil rekap absensi: {e}")
        return []


def secure_get_attendance_report(class_id: str, month: Optional[str] = None,
                                 year: Optional[str] = None) -> Optional[Dict[str, Any]]:
    try:
        params = {"class_id": class_id}
        if month:
            params["month"] = month
        if year:
            params["year"] = year
        response = api_client.get("reports/attendance", params=params)
        return response.get("data")
    except APIError as e:
        print(f"[-] Gagal mengambil laporan absensi teragregasi: {e}")
        return None


# ==============================================================================
# 4. FITUR REMOTE & DASHBOARD SUMMARY
# ==============================================================================
def secure_inisialisasi_sesi_remote(session_id: str, user_data: Dict[str, Any]) -> bool:
    try:
        payload = {"session_id": session_id, "user_data": user_data}
        api_client.post("remote/init", data=payload)
        return True
    except APIError as e:
        print(f"[-] Gagal inisialisasi sesi remote: {e}")
        return False


def secure_update_status_remote(session_id: str, status_baru: Dict[str, Any]) -> bool:
    try:
        payload = {"session_id": session_id, "update_data": status_baru}
        api_client.post("remote/update", data=payload)
        return True
    except APIError as e:
        print(f"[-] Gagal update status remote: {e}")
        return False


def secure_pantau_sesi_remote() -> List[Dict[str, Any]]:
    try:
        response = api_client.get("remote/list")
        return response.get("data", [])
    except APIError as e:
        print(f"[-] Gagal memantau sesi remote: {e}")
        return []


def secure_delete_remote_session(session_id: str) -> bool:
    try:
        api_client.delete("remote/delete", data={"session_id": session_id})
        return True
    except APIError as e:
        print(f"[-] Gagal menghapus sesi remote: {e}")
        return False


def secure_get_dashboard_summary() -> Optional[Dict[str, Any]]:
    try:
        response = api_client.get("dashboard/summary")
        return response.get("data")
    except APIError as e:
        print(f"[-] Gagal mengambil ringkasan dashboard: {e}")
        return None


# ==============================================================================
# 5. FUNGSI LEGACY (DIBLOKIR TOTAL)
# ==============================================================================
def tambah_kelas(*_args, **_kwargs):
    """[LEGACY] Dinonaktifkan. Semua akses DB wajib melalui api_client."""
    raise SecureBackendError(
        "Fungsi legacy dinonaktifkan. Gunakan secure_tambah_kelas().")


def ambil_daftar_kelas(*_args, **_kwargs):
    """[LEGACY] Dinonaktifkan. Semua akses DB wajib melalui api_client."""
    raise SecureBackendError(
        "Fungsi legacy dinonaktifkan. Gunakan secure_ambil_daftar_kelas().")


def simpan_absensi_ke_db(*_args, **_kwargs):
    """[LEGACY] Dinonaktifkan. Semua akses DB wajib melalui api_client."""
    raise SecureBackendError(
        "Fungsi legacy dinonaktifkan. Gunakan secure_simpan_absensi_ke_db().")
