from google.cloud.firestore_v1.base_query import FieldFilter
from flask import request, jsonify, Blueprint
import re
from controllers.auth import db, verify_id_token, AuthError, firestore
from controllers.authorization import assert_class_owner

bp = Blueprint('attendance', __name__, url_prefix='/api/attendance')

def _sanitize_pertemuan_for_id(pertemuan_str: str) -> str:
    """Creates a URL-safe, deterministic ID from the pertemuan string."""
    if not pertemuan_str:
        return "pertemuan_unknown"
    # "Pertemuan Ke-1" -> "pertemuan-ke-1"
    sanitized = re.sub(r'[^a-z0-9]+', '-', pertemuan_str.lower()).strip('-')
    return sanitized if sanitized else "pertemuan_unknown"

@bp.route('/save', methods=['POST'])
def save_attendance():
    """
    [GROUP D & E] Creates or updates an attendance record.
    - Group D: Validates that the user owns the class (`id_kelas`).
    - Group E: Uses a transaction and a deterministic document ID to ensure
               idempotency and prevent race conditions.
    """
    try:
        authenticated_uid = verify_id_token(request)
        body = request.get_json()
        doc_id = body.get('doc_id') # Optional, for explicit updates
        payload = body.get('payload', {})

        # Extract required fields from payload
        class_id = payload.get('id_kelas')
        pertemuan = payload.get('pertemuan')

        if not all([class_id, pertemuan]):
            return jsonify({"status": "error", "message": "id_kelas and pertemuan are required in payload."}), 400

        # [GROUP D] Cross-Boundary Validation: Ensure user owns the target class.
        assert_class_owner(class_id, authenticated_uid)

        # [GROUP E] Generate a deterministic ID for idempotency.
        # e.g., "class123_pertemuan-ke-1"
        deterministic_id = f"{class_id}_{_sanitize_pertemuan_for_id(pertemuan)}"
        
        # If client sends a doc_id, it must match the one we generate.
        # This prevents updating the wrong document.
        if doc_id and doc_id != deterministic_id:
             return jsonify({
                 "status": "error", 
                 "message": f"Document ID mismatch. Expected {deterministic_id} but got {doc_id}."
             }), 409 # Conflict

        attendance_ref = db.collection('absensi').document(deterministic_id)
        
        # Add owner_uid and a server-controlled timestamp to the payload.
        # 'tanggal' MUST be a real Firestore Timestamp so that range queries
        # in the reports endpoint work correctly.
        payload['owner_uid'] = authenticated_uid
        payload['tanggal'] = firestore.SERVER_TIMESTAMP

        @firestore.transactional
        def _save_in_transaction(transaction):
            snapshot = attendance_ref.get(transaction=transaction)
            if snapshot.exists:
                # Document exists, perform an update.
                transaction.update(attendance_ref, payload)
                return "updated"
            else:
                # Document does not exist, create it.
                transaction.set(attendance_ref, payload)
                return "created"

        result_status = _save_in_transaction(db.transaction())

        message = f"Absensi untuk '{pertemuan}' berhasil disimpan."
        if result_status == "updated":
            message = f"Absensi untuk '{pertemuan}' berhasil diperbarui."

        return jsonify({"status": "success", "message": message, "id": deterministic_id}), 200

    except AuthError as e:
        return jsonify({"status": "error", "message": e.message}), e.status_code
    except Exception as e:
        print(f"Error in save_attendance: {e}")
        return jsonify({"status": "error", "message": "Terjadi kesalahan server saat menyimpan absensi."}), 500

@bp.route('/check', methods=['GET'])
def check_attendance():
    """
    [GROUP D] Checks if an attendance record exists for a given class and meeting.
    Validates that the user owns the class.
    """
    try:
        authenticated_uid = verify_id_token(request)
        class_id = request.args.get('class_id')
        pertemuan = request.args.get('pertemuan')

        if not all([class_id, pertemuan]):
            return jsonify({"status": "error", "message": "class_id and pertemuan are required query parameters."}), 400

        # [GROUP D] Cross-Boundary Validation
        assert_class_owner(class_id, authenticated_uid)

        # Query using the fields, not the deterministic ID, as a double-check.
        query = db.collection('absensi').where(filter=FieldFilter('owner_uid', '==', authenticated_uid)) \
                                        .where(filter=FieldFilter('id_kelas', '==', class_id)) \
                                        .where(filter=FieldFilter('pertemuan', '==', pertemuan)).limit(1)
        
        docs = list(query.stream())
        
        if not docs:
            return jsonify({"status": "success", "data": None}), 200 # 200 is fine, it's a valid "not found" state for a check
        
        doc = docs[0]
        data = doc.to_dict()
        data['id'] = doc.id
        return jsonify({"status": "success", "data": data}), 200

    except AuthError as e:
        return jsonify({"status": "error", "message": e.message}), e.status_code
    except Exception as e:
        print(f"Error in check_attendance: {e}")
        return jsonify({"status": "error", "message": "Terjadi kesalahan server."}), 500
