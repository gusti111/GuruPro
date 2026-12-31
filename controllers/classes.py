from google.cloud.firestore_v1.base_query import FieldFilter
from flask import request, jsonify, Blueprint
from datetime import datetime, timezone, timedelta
from controllers.auth import db, verify_id_token, AuthError
from controllers.authorization import assert_class_owner

# [GROUP C] Import the rate limiting utility
try:
    from controllers.rate_limiter import rate_limit_check
    from controllers.audit_logger import log_security_event
except ImportError:
    def rate_limit_check(uid, endpoint, limit, period): pass
    def log_security_event(*args, **kwargs): pass

bp = Blueprint('classes', __name__, url_prefix='/api/classes')
@bp.route('/create', methods=['POST'])
def create_class():
    """
    Cloud Function to create a new class.
    Sets the owner_uid to the authenticated user's UID.
    [GROUP C] Includes rate limiting to prevent abuse.
    """
    try:
        authenticated_uid = verify_id_token(request)
        payload = request.get_json()

        # [GROUP C] Apply rate limiting: 5 classes per 10 minutes
        rate_limit_check(uid=authenticated_uid, endpoint='create_class', limit=5, period=timedelta(minutes=10))

        # Input Validation
        nama_kelas = payload.get('nama_kelas')
        mata_pelajaran = payload.get('mata_pelajaran')
        semester = payload.get('semester')
        jadwal = payload.get('jadwal')
        nip_guru = payload.get('nip_guru') # From client, but not used for auth

        if not all([nama_kelas, mata_pelajaran, semester, jadwal, nip_guru]):
            return jsonify({"status": "error", "message": "Missing required class data."}), 400
        
        class_data = {
            "nama_kelas": nama_kelas,
            "mata_pelajaran": mata_pelajaran,
            "semester": semester,
            "jadwal": jadwal,
            "nip_guru": nip_guru, # Store for display/compatibility, not for auth
            "owner_uid": authenticated_uid, # Set owner_uid from verified token
            "created_at": datetime.now(timezone.utc)
        }
        
        doc_ref = db.collection('kelas').add(class_data)
        return jsonify({"status": "success", "message": f"Kelas '{nama_kelas}' berhasil dibuat.", "id": doc_ref[1].id}), 201

    except AuthError as e:
        # [GROUP H] Log authentication/authorization failures.
        # This captures invalid tokens, expired tokens, rate limits, etc.
        log_security_event(
            event_type='AUTH_FAILURE',
            details={
                'endpoint': 'create_class',
                'error': str(e)
            },
            severity='INFO' if e.status_code == 429 else 'WARNING'
        )
        # [GROUP C] Handle rate limit errors (429) and other auth errors
        response = jsonify({"status": "error", "message": e.message})
        response.status_code = e.status_code
        # If the AuthError has headers (like Retry-After), add them to the response
        if hasattr(e, 'headers') and e.headers:
            for key, value in e.headers.items():
                response.headers[key] = value
        return response
    except Exception as e:
        print(f"Error in create_class: {e}")
        return jsonify({"status": "error", "message": "Terjadi kesalahan server."}), 500

@bp.route('/list', methods=['GET'])
def list_classes():
    """
    Cloud Function to list classes owned by the authenticated user.
    """
    try:
        authenticated_uid = verify_id_token(request)
        
        classes_ref = db.collection('kelas').where(filter=FieldFilter('owner_uid', '==', authenticated_uid))
        docs = classes_ref.stream()
        
        result = []
        for doc in docs:
            data = doc.to_dict()
            data['id'] = doc.id
            result.append(data)
            
        return jsonify({"status": "success", "data": result}), 200

    except AuthError as e:
        return jsonify({"status": "error", "message": e.message}), e.status_code
    except Exception as e:
        print(f"Error in list_classes: {e}")
        return jsonify({"status": "error", "message": "Terjadi kesalahan server."}), 500

@bp.route('/delete', methods=['DELETE'])
def delete_class():
    """
    [GROUP B] Cloud Function to delete a class and all its related data (cascading delete).
    Ensures only the owner can delete their class. Also deletes subcollections.
    """
    try:
        authenticated_uid = verify_id_token(request)
        payload = request.get_json()
        class_id = payload.get('class_id')

        if not class_id:
            return jsonify({"status": "error", "message": "Class ID is required."}), 400
        
        # Assert ownership
        class_data = assert_class_owner(class_id, authenticated_uid)
        
        # [GROUP B] Use a batch to delete the class, its students, and all related attendance records.
        batch = db.batch()

        # 1. Find and mark for deletion all students in the subcollection
        students_ref = db.collection('kelas').document(class_id).collection('siswa')
        for doc in students_ref.stream():
            batch.delete(doc.reference)
            
        # 2. Find and mark for deletion all related attendance records
        attendance_ref = db.collection('absensi').where(filter=FieldFilter('id_kelas', '==', class_id))
        for doc in attendance_ref.stream():
            batch.delete(doc.reference)

        # 3. Mark the main class document for deletion
        class_doc_ref = db.collection('kelas').document(class_id)
        batch.delete(class_doc_ref)

        # 4. Commit the batch
        batch.commit()
        
        return jsonify({"status": "success", "message": f"Kelas '{class_data.get('nama_kelas')}', siswanya, dan semua rekap absensinya berhasil dihapus."}), 200

    except AuthError as e:
        return jsonify({"status": "error", "message": e.message}), e.status_code
    except Exception as e:
        print(f"Error in delete_class: {e}")
        return jsonify({"status": "error", "message": "Terjadi kesalahan server saat menghapus kelas."}), 500

@bp.route('/import_students', methods=['POST'])
def import_students():
    """
    [GROUP D] Cloud Function to import a list of students into a class.
    Validates that the user owns the target class before importing.
    """
    try:
        authenticated_uid = verify_id_token(request)
        payload = request.get_json()
        class_id = payload.get('class_id')
        students = payload.get('students')

        if not all([class_id, isinstance(students, list)]):
            return jsonify({"status": "error", "message": "class_id and a list of students are required."}), 400
        
        # [GROUP D] Cross-Boundary Validation: Ensure user owns the class.
        assert_class_owner(class_id, authenticated_uid)

        batch = db.batch()
        students_ref = db.collection('kelas').document(class_id).collection('siswa')
        
        for student_data in students:
            # Basic validation for each student record
            if student_data.get('nis') and student_data.get('nama'):
                # Use NIS as document ID for idempotency on student level
                doc_ref = students_ref.document(str(student_data['nis']))
                batch.set(doc_ref, student_data)

        batch.commit()
        return jsonify({"status": "success", "message": f"Successfully imported {len(students)} students."}), 200

    except AuthError as e:
        return jsonify({"status": "error", "message": e.message}), e.status_code
    except Exception as e:
        print(f"Error in import_students: {e}")
        return jsonify({"status": "error", "message": "Terjadi kesalahan server saat impor siswa."}), 500

@bp.route('/list_students', methods=['GET'])
def list_students():
    """
    [GROUP D] Cloud Function to list students from a specific class.
    Validates that the user owns the class before listing students.
    """
    try:
        authenticated_uid = verify_id_token(request)
        class_id = request.args.get('class_id')

        if not class_id:
            return jsonify({"status": "error", "message": "class_id is a required query parameter."}), 400

        # [GROUP D] Cross-Boundary Validation: Ensure user owns the class.
        assert_class_owner(class_id, authenticated_uid)

        students_ref = db.collection('kelas').document(class_id).collection('siswa')
        docs = students_ref.stream()
        
        result = []
        for doc in docs:
            data = doc.to_dict()
            data['id'] = doc.id
            result.append(data)
            
        return jsonify({"status": "success", "data": result}), 200

    except AuthError as e:
        return jsonify({"status": "error", "message": e.message}), e.status_code
    except Exception as e:
        print(f"Error in list_students: {e}")
        return jsonify({"status": "error", "message": "Terjadi kesalahan server saat mengambil data siswa."}), 500
