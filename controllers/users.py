from google.cloud.firestore_v1.base_query import FieldFilter
from flask import request, jsonify, Blueprint
from controllers.auth import db, verify_id_token, AuthError, firestore
from controllers.authorization import PermissionDeniedError, ResourceNotFoundError
try:
    from controllers.audit_logger import log_security_event
except ImportError:
    def log_security_event(*args, **kwargs): pass # No-op if logger not found

# [GROUP G] Imports for secure file handling
import base64
import io
import uuid
from PIL import Image, UnidentifiedImageError
from google.cloud import storage

# [GROUP G] Initialize Google Cloud Storage client
# Pastikan nama bucket sudah dibuat di project Firebase/GCP Anda.
storage_client = storage.Client()
# [FIX] Gunakan nama bucket Firebase Storage format baru (.firebasestorage.app);
# bucket '.appspot.com' tidak lagi dibuat otomatis pada project Firebase baru.
BUCKET_NAME = 'gurupro-app-bc6cc.firebasestorage.app'

bp = Blueprint('users', __name__, url_prefix='/api/users')

@bp.route('/registerProfile', methods=['POST'])
def register_user_profile():
    """
    Cloud Function to create a user profile in Firestore after Firebase Auth registration.
    Ensures NIP uniqueness and sets owner_uid.
    """
    try:
        authenticated_uid = verify_id_token(request) # Ensure user is authenticated
        payload = request.get_json()
        
        # Input Validation
        nip = payload.get('nip')
        nama_lengkap = payload.get('nama_lengkap')
        mapel = payload.get('mapel')
        jabatan = payload.get('jabatan')

        if not all([nip, nama_lengkap]):
            return jsonify({"status": "error", "message": "NIP and nama_lengkap are required."}), 400
        
        # Ensure authenticated_uid matches the UID from the token
        if authenticated_uid != payload.get('uid'):
            raise PermissionDeniedError("Authenticated UID does not match payload UID.")

        users_ref = db.collection('users')
        transaction = db.transaction()

        @firestore.transactional
        def create_profile_in_transaction(transaction, uid):
            # Check for NIP uniqueness within the transaction
            nip_query = users_ref.where(filter=FieldFilter('nip', '==', nip)).limit(1)
            docs = nip_query.stream(transaction=transaction)
            if next(docs, None) is not None:
                raise AuthError("NIP ini sudah terdaftar!", 409) # Conflict
            
            profile_data = {
                "nip": nip,
                "nama_lengkap": nama_lengkap,
                "mapel": mapel,
                "jabatan": jabatan,
                "role": "guru", # Default role, set by server
                "created_at": firestore.SERVER_TIMESTAMP, # Use server timestamp
                "owner_uid": uid # Explicitly set owner_uid
            }
            
            profile_ref = users_ref.document(uid)
            transaction.set(profile_ref, profile_data)

        create_profile_in_transaction(transaction, authenticated_uid)

        return jsonify({"status": "success", "message": "Profil pengguna berhasil dibuat."}), 201

    except AuthError as e:
        return jsonify({"status": "error", "message": e.message}), e.status_code
    except Exception as e:
        print(f"Error in register_user_profile: {e}")
        return jsonify({"status": "error", "message": "Terjadi kesalahan server."}), 500

@bp.route('/getProfile', methods=['GET'])
def get_user_profile():
    """
    Cloud Function to fetch a user's profile from Firestore.
    Ensures only the owner can fetch their own profile.
    """
    try:
        authenticated_uid = verify_id_token(request)
        
        # User can only fetch their own profile
        profile_data = db.collection('users').document(authenticated_uid).get()
        if not profile_data.exists:
            raise ResourceNotFoundError("Profil pengguna tidak ditemukan.")
        
        profile = profile_data.to_dict()
        profile['uid'] = profile_data.id
        return jsonify({"status": "success", "data": profile}), 200

    except AuthError as e:
        return jsonify({"status": "error", "message": e.message}), e.status_code
    except Exception as e:
        print(f"Error in get_user_profile: {e}")
        return jsonify({"status": "error", "message": "Terjadi kesalahan server."}), 500

@bp.route('/updateProfile', methods=['POST'])
def update_user_profile():
    """
    Cloud Function to update a user's profile in Firestore.
    Ensures only the owner can update their own profile.
    """
    try:
        authenticated_uid = verify_id_token(request)
        payload = request.get_json()
        
        # [GROUP G] Extract base64 data and remove it from the main payload
        foto_base64 = payload.pop('foto_base64', None)

        # [GROUP H & I] Prevent privilege escalation by checking for immutable field changes.
        immutable_fields = ['nip', 'role', 'owner_uid', 'created_at']
        attempted_changes = {field: payload[field] for field in immutable_fields if field in payload}

        if attempted_changes:
            # Log the security event
            log_security_event(
                event_type='IMMUTABLE_FIELD_MODIFICATION_ATTEMPT',
                details={
                    'uid': authenticated_uid,
                    'attempted_changes': attempted_changes
                },
                severity='CRITICAL' # This is a serious attempt
            )
            # Return a generic error to the user
            return jsonify({"status": "error", "message": "Operasi tidak diizinkan."}), 400

        # Whitelist of fields the client is allowed to change directly.
        # 'foto_path' (local client path) and 'foto_base64' are handled separately.
        allowed_fields = ['nama_lengkap', 'mapel', 'jabatan']
        update_data = {k: v for k, v in payload.items() if k in allowed_fields}

        # [GROUP G] Securely process and upload the image if it exists
        if foto_base64:
            try:
                # 1. Validate size (e.g., max 2MB base64 string)
                if len(foto_base64) > 2 * 1024 * 1024:
                    return jsonify({"status": "error", "message": "Ukuran file gambar terlalu besar."}), 413

                # 2. Decode base64 string
                header, encoded = foto_base64.split(",", 1)
                image_data = base64.b64decode(encoded)

                # 3. Validate with Pillow (magic bytes check) and get dimensions
                with Image.open(io.BytesIO(image_data)) as img:
                    if img.width > 4096 or img.height > 4096:
                        return jsonify({"status": "error", "message": "Dimensi gambar terlalu besar."}), 413

                    # 4. Sanitize/Re-encode to JPEG to strip metadata
                    output = io.BytesIO()
                    img.convert("RGB").save(output, format="JPEG", quality=85)
                    sanitized_image_data = output.getvalue()

                # 5. Upload to Cloud Storage with a secure, unique path
                bucket = storage_client.bucket(BUCKET_NAME)
                blob_name = f"profiles/{authenticated_uid}/{uuid.uuid4()}.jpg"
                blob = bucket.blob(blob_name)
                
                blob.upload_from_string(sanitized_image_data, content_type="image/jpeg")
                
                # 6. Store the public URL in Firestore
                update_data['foto_url'] = blob.public_url

            except (ValueError, UnidentifiedImageError):
                return jsonify({"status": "error", "message": "Format file gambar tidak valid."}), 400
            except Exception as e:
                print(f"Error during image upload: {e}")
                return jsonify({"status": "error", "message": "Gagal memproses unggahan gambar."}), 500

        if not update_data:
            return jsonify({"status": "error", "message": "No valid fields to update."}), 400

        db.collection('users').document(authenticated_uid).update(update_data)
        return jsonify({"status": "success", "message": "Profil berhasil diperbarui."}), 200

    except AuthError as e:
        return jsonify({"status": "error", "message": e.message}), e.status_code
    except Exception as e:
        print(f"Error in update_user_profile: {e}")
        return jsonify({"status": "error", "message": "Terjadi kesalahan server."}), 500
