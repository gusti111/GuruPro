from google.cloud.firestore_v1.base_query import FieldFilter
from flask import Blueprint, request, jsonify
from controllers.auth import db, verify_id_token, AuthError, SERVER_TIMESTAMP
from controllers.authorization import assert_resource_owner

bp = Blueprint('remote', __name__, url_prefix='/api/remote')

@bp.route('/init', methods=['POST'])
def remote_init():
    try:
        authenticated_uid = verify_id_token(request)
        data = request.get_json()
        session_id = data.get('session_id')
        user_data = data.get('user_data', {})
        
        user_data['owner_uid'] = authenticated_uid
        user_data['created_at'] = SERVER_TIMESTAMP
        user_data['last_update'] = SERVER_TIMESTAMP
        
        db.collection('remote_sessions').document(session_id).set(user_data)
        return jsonify({"status": "success"}), 201
    except AuthError as e:
        return jsonify({"status": "error", "message": e.message}), e.status_code

@bp.route('/update', methods=['POST'])
def remote_update():
    try:
        authenticated_uid = verify_id_token(request)
        data = request.get_json()
        session_id = data.get('session_id')
        update_data = data.get('update_data', {})
        
        assert_resource_owner('remote_sessions', session_id, authenticated_uid)
        update_data['last_update'] = SERVER_TIMESTAMP
        
        db.collection('remote_sessions').document(session_id).update(update_data)
        return jsonify({"status": "success"}), 200
    except AuthError as e:
        return jsonify({"status": "error", "message": e.message}), e.status_code

@bp.route('/list', methods=['GET'])
def remote_list():
    authenticated_uid = verify_id_token(request)
    docs = db.collection('remote_sessions').where(filter=FieldFilter('owner_uid', '==', authenticated_uid)).stream()
    sessions = [doc.to_dict() for doc in docs]
    return jsonify({"status": "success", "data": sessions}), 200

@bp.route('/delete', methods=['DELETE'])
def remote_delete():
    authenticated_uid = verify_id_token(request)
    data = request.get_json()
    session_id = data.get('session_id')
    assert_resource_owner('remote_sessions', session_id, authenticated_uid)
    db.collection('remote_sessions').document(session_id).delete()
    return jsonify({"status": "success"}), 200
