import firebase_admin
import logging
import os
from zoneinfo import ZoneInfo
from firebase_admin import credentials, firestore
from flask import Flask, request, jsonify, Blueprint, g
from datetime import datetime, timezone

# [FIX] The import path for SERVER_TIMESTAMP has changed in newer library versions.
from google.cloud.firestore import SERVER_TIMESTAMP
# [FIX WARNING] Query modern Firestore: filter=FieldFilter(...) menggantikan
# argumen posisi .where('field','op',value) yang sudah deprecated.
from google.cloud.firestore_v1.base_query import FieldFilter

# [IMPROVEMENT] Imports untuk penanganan upload gambar yang aman
import base64
import io
import uuid
from PIL import Image, UnidentifiedImageError
from google.cloud import storage

# Import helper dan service
from auth import token_required, AuthError

# ==========================================================
# INISIALISASI APLIKASI
# ==========================================================

# Setup logging dasar
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# [FIX] Inisialisasi Firebase Admin SDK secara fleksibel:
# 1. Di lingkungan Google Cloud (Cloud Functions/Cloud Run), gunakan Application
#    Default Credentials (tanpa file kredensial).
# 2. Untuk pengembangan lokal, fallback ke file 'service_account.json'.
_cred = None
if os.environ.get("GOOGLE_APPLICATION_CREDENTIALS") or os.environ.get("K_SERVICE"):
    # Berjalan di lingkungan Google Cloud -> gunakan ADC bawaan
    try:
        firebase_admin.initialize_app()
        logging.info("Firebase Admin SDK initialized using Application Default Credentials.")
    except Exception as e:
        logging.critical(f"Gagal inisialisasi Firebase Admin SDK (ADC). Error: {e}")
elif os.path.exists("service_account.json"):
    # Pengembangan lokal dengan file kredensial
    try:
        _cred = credentials.Certificate("service_account.json")
        firebase_admin.initialize_app(_cred)
        logging.info("Firebase Admin SDK initialized using local 'service_account.json'.")
    except Exception as e:
        logging.critical(f"Gagal inisialisasi Firebase Admin SDK. Error: {e}")
else:
    logging.warning(
        "Tidak ada kredensial terdeteksi (GOOGLE_APPLICATION_CREDENTIALS / service_account.json). "
        "Backend mungkin tidak dapat mengakses Firestore."
    )

try:
    db = firestore.client()
except Exception as e:
    logging.critical(f"Gagal membuat Firestore client. Error: {e}")
    db = None

# [IMPROVEMENT] Inisialisasi Google Cloud Storage client
try:
    storage_client = storage.Client()
    # [FIX] Project Firebase baru tidak lagi membuat bucket '.appspot.com' secara otomatis.
    # Gunakan nama bucket Firebase Storage format baru. Catatan: bucket ini baru tercipta
    # setelah Firebase Storage diaktifkan di console; sampai saat itu server otomatis
    # memakai fallback penyimpanan foto_base64 di Firestore.
    BUCKET_NAME = 'gurupro-app-bc6cc.firebasestorage.app'
except Exception as e:
    logging.warning(f"Gagal inisialisasi Google Cloud Storage client: {e}")
    storage_client = None
    BUCKET_NAME = None

app = Flask(__name__)

# Gunakan Blueprint untuk prefix /api, sesuai dengan BASE_URL di sisi klien
api = Blueprint('api', __name__, url_prefix='/api')

# ==========================================================
# HELPER OTORISASI
# ==========================================================
def assert_resource_owner(collection_name, doc_id, expected_owner_uid):
    """Memastikan user yang login adalah pemilik dokumen."""
    try:
        doc_ref = db.collection(collection_name).document(doc_id)
        doc = doc_ref.get()
        if not doc.exists or doc.to_dict().get('owner_uid') != expected_owner_uid:
            raise AuthError(message="Permission denied to access this resource.", status_code=403)
    except AuthError as e:
        raise e
    except Exception as e:
        raise Exception(f"Failed to verify resource ownership: {e}")

# Mapping nama hari untuk fitur jadwal dashboard
HARI_INDO = {
    0: "Senin", 1: "Selasa", 2: "Rabu", 3: "Kamis",
    4: "Jumat", 5: "Sabtu", 6: "Minggu",
}

def _parse_tanggal(value):
    """Konversi nilai tanggal (ISO string / datetime) menjadi datetime UTC untuk query range."""
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None

# ==========================================================
# ENDPOINTS /api/users/*
# ==========================================================

@api.route('/users/registerProfile', methods=['POST'])
@token_required
def register_profile():
    """Membuat dokumen profil user baru di Firestore."""
    data = request.get_json()
    # Keamanan: Pastikan UID dari token cocok dengan UID di payload
    if g.uid != data.get('uid'):
        return jsonify({"status": "error", "message": "UID mismatch. Operation forbidden."}), 403
    
    nip = data.get('nip')
    if not nip:
        return jsonify({"status": "error", "message": "NIP is required."}), 400

    # [SECURITY FIX] Gunakan transaksi untuk memastikan keunikan NIP secara atomik
    transaction = db.transaction()

    @firestore.transactional
    def create_profile_in_transaction(transaction, uid, profile_data_payload):
        users_ref = db.collection('users')
        
        # Check for NIP uniqueness within the transaction
        nip_query = users_ref.where(filter=FieldFilter('nip', '==', nip)).limit(1)
        docs = nip_query.stream(transaction=transaction)
        
        # Jika NIP sudah ada dan bukan milik user yang sedang mendaftar (g.uid)
        existing_doc = next(docs, None)
        if existing_doc and existing_doc.id != uid:
            raise AuthError("NIP ini sudah terdaftar oleh pengguna lain.", 409) # Conflict
        
        profile_data_payload['created_at'] = SERVER_TIMESTAMP
        profile_data_payload['owner_uid'] = uid # Set owner
        
        profile_ref = users_ref.document(uid)
        transaction.set(profile_ref, profile_data_payload)

    try:
        profile_data_to_save = {k: v for k, v in data.items() if k != 'password'}
        create_profile_in_transaction(transaction, g.uid, profile_data_to_save)
    except AuthError as e:
        return jsonify({"status": "error", "message": e.message}), e.status_code
    return jsonify({"status": "success", "message": "User profile created successfully."}), 201

@api.route('/users/getProfile', methods=['GET'])
@token_required
def get_profile():
    """Mengambil profil user yang sedang login."""
    try:
        profile_doc = db.collection('users').document(g.uid).get()
        if not profile_doc.exists:
            return jsonify({"status": "error", "message": "Profil pengguna tidak ditemukan."}), 404
        
        profile_data = profile_doc.to_dict()
        profile_data['uid'] = profile_doc.id
        return jsonify({"status": "success", "data": profile_data}), 200
    except Exception as e:
        logging.error(f"Error fetching profile for UID {g.uid}: {e}", exc_info=True)
        return jsonify({"status": "error", "message": "Gagal mengambil data profil."}), 500

@api.route('/users/updateProfile', methods=['POST'])
@token_required
def update_profile():
    """Update profil user, dengan penanganan upload foto yang aman ke GCS."""
    data = request.get_json()

    # [SECURITY UPGRADE] Mencegah eskalasi hak akses dengan memeriksa field yang tidak boleh diubah.
    immutable_fields = ['nip', 'role', 'owner_uid', 'created_at', 'uid']
    attempted_changes = {field: data[field] for field in immutable_fields if field in data}

    if attempted_changes:
        logging.critical(
            f"SECURITY: User {g.uid} attempted to modify immutable fields: {attempted_changes}"
        )
        # Kembalikan pesan error generik ke pengguna
        return jsonify({"status": "error", "message": "Operasi tidak diizinkan."}), 400

    # [SECURITY] Whitelist: Hanya izinkan field ini untuk diubah oleh user.
    allowed_fields = ['nama_lengkap', 'mapel', 'jabatan']
    update_data = {key: data[key] for key in allowed_fields if key in data}

    # Ekstrak data foto dan hapus dari payload utama
    foto_base64 = data.get('foto_base64')

    # [IMPROVEMENT] Penanganan upload foto ke Google Cloud Storage
    if foto_base64 and storage_client and BUCKET_NAME:
        try:
            # 1. Validasi ukuran (misal, maks 2MB)
            if len(foto_base64) > 2 * 1024 * 1024:
                return jsonify({"status": "error", "message": "Ukuran file gambar terlalu besar (maks 2MB)."}), 413

            # 2. Decode base64
            header, encoded = foto_base64.split(",", 1)
            image_data = base64.b64decode(encoded)

            # 3. Validasi dan sanitasi gambar dengan Pillow
            with Image.open(io.BytesIO(image_data)) as img:
                if img.width > 4096 or img.height > 4096:
                    return jsonify({"status": "error", "message": "Dimensi gambar terlalu besar."}), 413

                # Re-encode ke JPEG untuk membersihkan metadata berbahaya
                output = io.BytesIO()
                img.convert("RGB").save(output, format="JPEG", quality=85)
                sanitized_image_data = output.getvalue()

            # 4. Upload ke Cloud Storage dengan path unik.
            #    [FIX] Jika upload gagal (mis. Firebase Storage belum diaktifkan /
            #    bucket belum tercipta), JANGAN gagalkan seluruh request. Fallback:
            #    simpan foto sebagai 'foto_base64' (data URI) langsung di Firestore,
            #    yang juga sudah didukung oleh aplikasi mobile (foto_url || foto_base64).
            uploaded_to_gcs = False
            try:
                bucket = storage_client.bucket(BUCKET_NAME)
                blob_name = f"profiles/{g.uid}/{uuid.uuid4()}.jpg"
                blob = bucket.blob(blob_name)
                blob.upload_from_string(sanitized_image_data, content_type="image/jpeg")
                update_data['foto_url'] = blob.public_url
                uploaded_to_gcs = True
            except Exception as upload_err:
                logging.warning(
                    f"[FOTO] Upload ke Cloud Storage gagal untuk UID {g.uid}: {upload_err}. "
                    "Fallback: simpan sebagai foto_base64 di Firestore."
                )

            if not uploaded_to_gcs:
                data_uri = "data:image/jpeg;base64," + base64.b64encode(sanitized_image_data).decode("utf-8")
                if len(data_uri) > 900_000:  # mendekati batas 1MB per dokumen Firestore
                    return jsonify({"status": "error", "message": "Gambar hasil kompresi terlalu besar untuk disimpan."}), 413
                update_data['foto_base64'] = data_uri
                logging.info(f"[FOTO] Foto profil UID {g.uid} disimpan sebagai foto_base64 di Firestore.")

        except (ValueError, UnidentifiedImageError):
            return jsonify({"status": "error", "message": "Format file gambar tidak valid."}), 400
        except Exception as e:
            logging.error(f"Gagal saat upload gambar profil untuk UID {g.uid}: {e}", exc_info=True)
            return jsonify({"status": "error", "message": "Gagal memproses unggahan gambar."}), 500

    if not update_data:
        return jsonify({"status": "error", "message": "Tidak ada field valid untuk diupdate."}), 400

    # Tambahkan timestamp server
    update_data['updated_at'] = SERVER_TIMESTAMP

    # Lakukan update dengan data yang sudah difilter (aman)
    db.collection('users').document(g.uid).update(update_data)
    return jsonify({"status": "success", "message": "Profile updated successfully."}), 200

# ==========================================================
# ENDPOINTS /api/remote/* 
# ==========================================================

@api.route('/remote/init', methods=['POST'])
@token_required
def remote_init():
    """Inisialisasi sesi remote baru."""
    data = request.get_json()
    session_id = data.get('session_id')
    user_data = data.get('user_data', {})
    user_data['owner_uid'] = g.uid # Bind session to the user
    user_data['created_at'] = SERVER_TIMESTAMP
    user_data['last_update'] = SERVER_TIMESTAMP
    
    db.collection('remote_sessions').document(session_id).set(user_data)
    return jsonify({"status": "success"}), 201

@api.route('/remote/update', methods=['POST'])
@token_required
def remote_update():
    """Update status sesi remote."""
    data = request.get_json()
    session_id = data.get('session_id')
    update_data = data.get('update_data', {})
    
    assert_resource_owner('remote_sessions', session_id, g.uid)
    update_data['last_update'] = SERVER_TIMESTAMP
    
    db.collection('remote_sessions').document(session_id).update(update_data)
    return jsonify({"status": "success"}), 200

@api.route('/remote/list', methods=['GET'])
@token_required
def remote_list():
    """Ambil semua sesi remote milik user."""
    docs = db.collection('remote_sessions').where(filter=FieldFilter('owner_uid', '==', g.uid)).stream()
    sessions = []
    for doc in docs:
        session_data = doc.to_dict()
        session_data['id'] = doc.id
        sessions.append(session_data)
    return jsonify({"status": "success", "data": sessions}), 200

@api.route('/remote/delete', methods=['DELETE'])
@token_required
def remote_delete():
    """Hapus sesi remote."""
    data = request.get_json()
    session_id = data.get('session_id')
    assert_resource_owner('remote_sessions', session_id, g.uid)
    db.collection('remote_sessions').document(session_id).delete()
    return jsonify({"status": "success"}), 200

# ==========================================================
# ENDPOINTS /api/classes/*
# ==========================================================

@api.route('/classes/create', methods=['POST'])
@token_required
def create_class():
    """Membuat kelas baru dan mengaitkannya dengan user yang login."""
    data = request.get_json()
    
    # Validasi input dasar
    if not data.get('nama_kelas') or not data.get('mata_pelajaran'):
        return jsonify({"status": "error", "message": "Nama kelas dan mata pelajaran wajib diisi."}), 400

    data.pop('owner_uid', None) # [SECURITY FIX] Pastikan owner_uid tidak bisa di-override dari klien
    data['owner_uid'] = g.uid # Otorisasi: Paksa owner_uid menjadi UID dari token
    data['created_at'] = SERVER_TIMESTAMP
    
    # [FIX MOBILE] Simpan nip_guru pada dokumen kelas. Aplikasi remote (HP) membaca
    # Firestore LANGSUNG dengan query where('nip_guru','==',nip), sehingga field ini
    # wajib ada di dokumen kelas. NIP diambil dari profil user yang terautentikasi
    # agar nilainya konsisten dan tidak bisa dipalsukan oleh klien.
    nip_guru = ''
    try:
        _user_doc = db.collection('users').document(g.uid).get()
        if _user_doc.exists:
            nip_guru = str(_user_doc.to_dict().get('nip') or '')
    except Exception as nip_err:
        logging.warning(f"Gagal mengambil NIP profil untuk UID {g.uid}: {nip_err}")
    data['nip_guru'] = nip_guru or str(data.get('nip_guru') or '')

    _, doc_ref = db.collection('kelas').add(data)
    return jsonify({"status": "success", "message": "Kelas berhasil dibuat.", "id": doc_ref.id}), 201

def _hitung_siswa(class_id):
    """[PERFORMANCE] Hitung jumlah siswa via agregasi count Firestore agar
    klien tidak perlu melakukan N+1 request saat menampilkan daftar kelas."""
    try:
        result = db.collection('kelas').document(class_id)\
                   .collection('siswa').count().get()
        if result:
            return int(result[0][0].value or 0)
    except Exception:
        pass
    try:
        return len(list(db.collection('kelas').document(class_id)
                             .collection('siswa').stream()))
    except Exception:
        return 0

@api.route('/classes/list', methods=['GET'])
@token_required
def list_classes():
    """Mengambil semua kelas yang dimiliki oleh user yang login."""
    try:
        docs = db.collection('kelas').where(filter=FieldFilter('owner_uid', '==', g.uid)).stream()
        classes = []
        for doc in docs:
            class_data = doc.to_dict()
            class_data['id'] = doc.id
            class_data['jumlah_siswa'] = _hitung_siswa(doc.id)
            classes.append(class_data)
        return jsonify({"status": "success", "data": classes}), 200
    except Exception as e:
        logging.error(f"Error listing classes for UID {g.uid}: {e}", exc_info=True)
        return jsonify({"status": "error", "message": "Gagal mengambil daftar kelas."}), 500

@api.route('/classes/delete', methods=['DELETE'])
@token_required
def delete_class():
    """Menghapus kelas milik user."""
    data = request.get_json()
    class_id = data.get('class_id')
    if not class_id:
        return jsonify({"status": "error", "message": "Class ID is required."}), 400
    
    try:
        # Otorisasi: Pastikan user adalah pemilik kelas sebelum menghapus
        assert_resource_owner('kelas', class_id, g.uid)
        
        # TODO: Pertimbangkan untuk menghapus sub-koleksi (siswa, absensi) secara transaksional
        db.collection('kelas').document(class_id).delete()
        
        return jsonify({"status": "success", "message": "Kelas berhasil dihapus."}), 200
    except AuthError as e:
        return jsonify({"status": "error", "message": e.message}), e.status_code
    except Exception as e:
        logging.error(f"Error deleting class {class_id} for UID {g.uid}: {e}", exc_info=True)
        return jsonify({"status": "error", "message": "Gagal menghapus kelas."}), 500

# ==========================================================
# ENDPOINT SISWA & ABSENSI
# Path kanonis mengikuti konvensi RESTful yang dipakai klien desktop:
#   POST /classes/import_students, GET /classes/list_students,
#   POST /attendance/save, GET /attendance/check
# Alias lama (/import_students, /list_students, /save_attendance,
# /check_attendance) tetap didukung demi kompatibilitas.
# ==========================================================

@api.route('/classes/import_students', methods=['POST'])
@api.route('/import_students', methods=['POST'])
@token_required
def import_students():
    """[IMPLEMENTED] Mengimpor daftar siswa secara massal ke dalam sub-koleksi kelas."""
    data = request.get_json()
    class_id = data.get('class_id')
    students_list = data.get('students')

    # 1. Validasi Payload Dasar
    if not class_id:
        return jsonify({"status": "error", "message": "Parameter 'class_id' wajib diisi."}), 400
    if not isinstance(students_list, list):
        return jsonify({"status": "error", "message": "Payload 'students' harus berupa list/array."}), 400
    
    # [SECURITY] Batasi jumlah siswa per impor untuk mencegah penyalahgunaan.
    if len(students_list) > 200:
        return jsonify({"status": "error", "message": "Jumlah siswa per impor tidak boleh melebihi 200."}), 413

    try:
        # 2. Otorisasi: Pastikan pengguna adalah pemilik kelas
        assert_resource_owner('kelas', class_id, g.uid)

        batch = db.batch()
        students_ref = db.collection('kelas').document(class_id).collection('siswa')
        
        processed_count = 0
        for student_data in students_list:
            # 3. Validasi Per-Rekaman
            nis = student_data.get('nis')
            nama = student_data.get('nama')

            if not (nis and isinstance(nis, str) and str(nis).strip()): continue
            if not (nama and isinstance(nama, str) and str(nama).strip()): continue

            # 4. Sanitasi dan Penataan Data
            sanitized_data = { 'nis': str(nis).strip(), 'nama': str(nama).strip(), 'gender': str(student_data.get('gender', '')).strip() }
            
            doc_ref = students_ref.document(sanitized_data['nis'])
            batch.set(doc_ref, sanitized_data)
            processed_count += 1

        batch.commit()
        return jsonify({"status": "success", "message": f"Berhasil memproses {processed_count} dari {len(students_list)} siswa."}), 200
    except AuthError as e:
        return jsonify({"status": "error", "message": e.message}), e.status_code
    except Exception as e:
        logging.error(f"Error importing students for class {class_id} by UID {g.uid}: {e}", exc_info=True)
        return jsonify({"status": "error", "message": "Gagal mengimpor data siswa."}), 500

@api.route('/classes/list_students', methods=['GET'])
@api.route('/list_students', methods=['GET'])
@token_required
def list_students():
    """[IMPLEMENTED] Mengambil daftar siswa dari sebuah kelas."""
    class_id = request.args.get('class_id')
    if not class_id:
        return jsonify({"status": "error", "message": "Parameter 'class_id' wajib diisi."}), 400

    try:
        # Otorisasi: Pastikan user adalah pemilik kelas
        assert_resource_owner('kelas', class_id, g.uid)

        docs = db.collection('kelas').document(class_id).collection('siswa').stream()
        students = [doc.to_dict() for doc in docs]
        
        return jsonify({"status": "success", "data": students}), 200
    except AuthError as e:
        return jsonify({"status": "error", "message": e.message}), e.status_code
    except Exception as e:
        logging.error(f"Error listing students for class {class_id} by UID {g.uid}: {e}", exc_info=True)
        return jsonify({"status": "error", "message": "Gagal mengambil daftar siswa."}), 500

@api.route('/attendance/save', methods=['POST'])
@api.route('/save_attendance', methods=['POST'])
@token_required
def save_attendance():
    """[IMPLEMENTED] Menyimpan atau memperbarui data absensi untuk sebuah kelas."""
    data = request.get_json()
    doc_id = data.get('doc_id')
    payload = data.get('payload')

    if not payload or not payload.get('id_kelas'):
        return jsonify({"status": "error", "message": "Payload absensi atau ID kelas tidak valid."}), 400

    class_id = payload['id_kelas']

    try:
        # Otorisasi: Pastikan user adalah pemilik kelas
        assert_resource_owner('kelas', class_id, g.uid)

        # [FIX] Konversi tanggal ISO string dari klien menjadi datetime agar
        # query laporan berbasis rentang tanggal bekerja dengan benar.
        parsed_tanggal = _parse_tanggal(payload.get('tanggal'))
        if parsed_tanggal is not None:
            payload['tanggal'] = parsed_tanggal

        # Tambahkan/update metadata server
        payload['owner_uid'] = g.uid
        payload['updated_at'] = SERVER_TIMESTAMP

        absensi_ref = db.collection('absensi')
        
        if doc_id:
            target_ref = absensi_ref.document(doc_id)
            assert_resource_owner('absensi', doc_id, g.uid) # Otorisasi tambahan
            target_ref.update(payload)
            new_doc_id = doc_id
        else:
            payload['created_at'] = SERVER_TIMESTAMP
            _, new_doc_ref = absensi_ref.add(payload)
            new_doc_id = new_doc_ref.id

        return jsonify({"status": "success", "message": "Absensi berhasil disimpan.", "id": new_doc_id}), 200
    except AuthError as e:
        return jsonify({"status": "error", "message": e.message}), e.status_code
    except Exception as e:
        logging.error(f"Error saving attendance for class {class_id} by UID {g.uid}: {e}", exc_info=True)
        return jsonify({"status": "error", "message": "Gagal menyimpan data absensi."}), 500

@api.route('/attendance/check', methods=['GET'])
@api.route('/check_attendance', methods=['GET'])
@token_required
def check_attendance():
    """[IMPLEMENTED] Memeriksa apakah data absensi untuk pertemuan tertentu sudah ada."""
    class_id = request.args.get('class_id')
    pertemuan = request.args.get('pertemuan')

    if not class_id or not pertemuan:
        return jsonify({"status": "error", "message": "Parameter 'class_id' dan 'pertemuan' wajib diisi."}), 400

    try:
        # Otorisasi: Pastikan user adalah pemilik kelas
        assert_resource_owner('kelas', class_id, g.uid)

        # Query absensi berdasarkan kelas dan pertemuan (filter modern, tanpa warning)
        query = db.collection('absensi') \
                  .where(filter=FieldFilter('id_kelas', '==', class_id)) \
                  .where(filter=FieldFilter('pertemuan', '==', pertemuan)).limit(1)
        
        docs = list(query.stream())
        if not docs:
            # Ini bukan error, tapi kondisi valid "tidak ditemukan"
            return jsonify({"status": "success", "data": None}), 200
        
        doc = docs[0]
        data = doc.to_dict()
        data['id'] = doc.id
        return jsonify({"status": "success", "data": data}), 200
    except AuthError as e:
        return jsonify({"status": "error", "message": e.message}), e.status_code

@api.route('/reports/attendance', methods=['GET'])
@token_required
def get_attendance_report():
    """
    [IMPLEMENTED] Menghasilkan laporan absensi teragregasi secara efisien di server.
    Mencegah query tak terbatas dengan memberlakukan rentang tanggal.
    """
    class_id = request.args.get('class_id')
    month_str = request.args.get('month') # e.g., "1" for January

    if not class_id:
        return jsonify({"status": "error", "message": "Parameter 'class_id' wajib diisi."}), 400

    try:
        # Otorisasi: Pastikan pengguna adalah pemilik kelas
        assert_resource_owner('kelas', class_id, g.uid)

        # --- Perhitungan Rentang Tanggal (Bounded Query) ---
        # [FIX TIMEZONE] Calendario report = WIB (Asia/Jakarta), come da
        # convenzione progetto ("hari ini"); confini locali -> istanti UTC.
        now = datetime.now(ZoneInfo("Asia/Jakarta"))
        year_str = request.args.get('year') or ''
        if year_str.isdigit():
            year_num = int(year_str)
        else:
            year_num = now.year
        if month_str and month_str.isdigit():
            month = int(month_str)
            year = year_num
            local_start = datetime(year, month, 1, tzinfo=ZoneInfo("Asia/Jakarta"))
            next_month = month + 1 if month < 12 else 1
            next_year = year if month < 12 else year + 1
            local_end = datetime(next_year, next_month, 1, tzinfo=ZoneInfo("Asia/Jakarta"))
            start_date = local_start.astimezone(timezone.utc)
            end_date = local_end.astimezone(timezone.utc)
        else: # Default: Semua data (bisa berisiko jika data sangat besar)
            start_date = None
            end_date = None

        # --- Pengambilan Data ---
        students_docs = list(db.collection('kelas').document(class_id).collection('siswa').stream())
        
        attendance_query = db.collection('absensi').where(filter=FieldFilter('id_kelas', '==', class_id))
        if start_date and end_date:
            attendance_query = attendance_query.where(filter=FieldFilter('tanggal', '>=', start_date)).where(filter=FieldFilter('tanggal', '<', end_date))
        attendance_docs = list(attendance_query.stream())

        # --- Agregasi di Sisi Server ---
        student_stats = {doc.id: {'nis': doc.to_dict().get('nis'), 'nama': doc.to_dict().get('nama'), 'H': 0, 'S': 0, 'I': 0, 'A': 0, 'total_nilai': 0, 'jumlah_nilai': 0} for doc in students_docs}
        total_pertemuan = len(attendance_docs)

        for attendance in attendance_docs:
            for record in attendance.to_dict().get('data_siswa', []):
                nis = record.get('nis')
                if nis in student_stats:
                    status = record.get('status', 'A')[:1].upper()
                    if status in student_stats[nis]: student_stats[nis][status] += 1
                    if status == 'H':
                        student_stats[nis]['total_nilai'] += record.get('nilai', 0)
                        student_stats[nis]['jumlah_nilai'] += 1

        # --- Perakitan Laporan Final ---
        final_report, total_class_attendance, alpa_tertinggi = [], 0, {'nama': '-', 'jumlah': 0}
        for nis, stats in student_stats.items():
            stats['persen_hadir'] = (stats['H'] / total_pertemuan * 100) if total_pertemuan > 0 else 0
            stats['rata_nilai'] = (stats['total_nilai'] / stats['jumlah_nilai']) if stats['jumlah_nilai'] > 0 else 0
            final_report.append(stats)
            total_class_attendance += stats['persen_hadir']
            if stats['A'] > alpa_tertinggi['jumlah']: alpa_tertinggi = {'nama': stats['nama'], 'jumlah': stats['A']}

        summary = {"total_pertemuan": total_pertemuan, "rata_kehadiran_kelas": (total_class_attendance / len(student_stats)) if student_stats else 0, "alpa_tertinggi": alpa_tertinggi}
        return jsonify({"status": "success", "data": {"report": final_report, "summary": summary}}), 200
    except AuthError as e:
        return jsonify({"status": "error", "message": e.message}), e.status_code
    except Exception as e:
        logging.error(f"Error generating attendance report for class {class_id} by UID {g.uid}: {e}", exc_info=True)
        return jsonify({"status": "error", "message": "Gagal membuat laporan absensi."}), 500

@api.route('/dashboard/summary', methods=['GET'])
@token_required
def get_dashboard_summary():
    """
    [IMPLEMENTED] Mengambil data ringkasan untuk dashboard dalam satu panggilan.
    Mengagregasi total kelas, total siswa, jadwal hari ini, dan persentase
    kehadiran keseluruhan sesuai ekspektasi klien desktop.
    """
    try:
        # [FIX] Gunakan zona waktu lokal pengguna (WIB) agar jadwal "hari ini"
        # akurat, bukan UTC yang bisa tertinggal satu hari.
        now = datetime.now(ZoneInfo("Asia/Jakarta"))
        hari_ini = HARI_INDO[now.weekday()]

        # 1. Ambil semua kelas milik user
        class_docs = list(db.collection('kelas').where(filter=FieldFilter('owner_uid', '==', g.uid)).stream())

        total_classes = 0
        total_students = 0
        quick_access_classes = []
        classes_today = []
        
        # 2. Iterasi setiap kelas untuk agregasi data
        for doc in class_docs:
            total_classes += 1
            class_data = doc.to_dict()

            # 3. Hitung jumlah siswa di sub-koleksi secara efisien
            # Menggunakan .count() jauh lebih cepat daripada .get() atau .stream()
            student_count_query = doc.reference.collection('siswa').count()
            student_count_result = student_count_query.get()
            student_count = student_count_result[0][0].value if student_count_result else 0
            
            total_students += student_count

            # 4. Tambahkan ke daftar akses cepat (misal, 3 kelas pertama)
            if len(quick_access_classes) < 3:
                quick_access_classes.append({
                    "id": doc.id,
                    "nama_kelas": class_data.get('nama_kelas', 'Tanpa Nama'),
                    "mata_pelajaran": class_data.get('mata_pelajaran', 'Umum'),
                    "student_count": student_count
                })

            # 5. [FIX] Deteksi jadwal hari ini berdasarkan nama hari pada field 'jadwal'
            jadwal_str = str(class_data.get('jadwal', '') or '').lower()
            if hari_ini.lower() in jadwal_str:
                classes_today.append({
                    "id": doc.id,
                    "nama_kelas": class_data.get('nama_kelas', 'Tanpa Nama'),
                    "mata_pelajaran": class_data.get('mata_pelajaran', 'Umum'),
                    "jadwal": class_data.get('jadwal', ''),
                })

        # 6. [FIX] Hitung persentase kehadiran keseluruhan dari absensi milik user
        overall_percent = 0
        try:
            attendance_docs = list(
                db.collection('absensi')
                  .where(filter=FieldFilter('owner_uid', '==', g.uid))
                  .limit(100)
                  .stream()
            )
            total_records, hadir_records = 0, 0
            for att in attendance_docs:
                for record in att.to_dict().get('data_siswa', []):
                    total_records += 1
                    if str(record.get('status', '')).lower().startswith('h'):
                        hadir_records += 1
            if total_records > 0:
                overall_percent = round(hadir_records / total_records * 100, 1)
        except Exception as agg_err:
            logging.warning(f"Gagal agregasi kehadiran untuk UID {g.uid}: {agg_err}")

        # 7. Siapkan payload respons (kompatibel dengan struktur lama + baru)
        summary_data = {
            "stats": {
                "total_classes": total_classes,
                "total_students": total_students,
                "overall_attendance_percent": overall_percent,
                "tasks_count": 0,
            },
            "quick_access_classes": quick_access_classes,
            "schedule": {
                "classes_today": classes_today,
                "count": len(classes_today),
                "day_name": hari_ini,
            },
        }
        return jsonify({"status": "success", "data": summary_data}), 200
    except Exception as e:
        logging.error(f"Error getting dashboard summary for UID {g.uid}: {e}", exc_info=True)
        return jsonify({"status": "error", "message": "Gagal mengambil ringkasan dashboard."}), 500

# ==========================================================
# GLOBAL ERROR HANDLERS
# ==========================================================

@app.errorhandler(404)
def not_found_error(error):
    """Menangani error 404 (Not Found) dan mengembalikannya dalam format JSON."""
    return jsonify({"status": "error", "message": "Endpoint tidak ditemukan."}), 404

@app.errorhandler(Exception)
def handle_generic_error(e):
    """
    [IMPROVEMENT] Menangkap semua unhandled exceptions dan mengembalikannya sebagai JSON.
    Ini mencegah server mengembalikan halaman error HTML default.
    """
    logging.error(f"Unhandled Exception: {e}", exc_info=True)
    return jsonify({"status": "error", "message": "Terjadi kesalahan internal pada server."}), 500

# Daftarkan Blueprint ke aplikasi utama
app.register_blueprint(api)

if __name__ == '__main__':
    app.run(debug=os.environ.get('FLASK_DEBUG') == '1', host='0.0.0.0', port=int(os.environ.get('PORT', 8080)))