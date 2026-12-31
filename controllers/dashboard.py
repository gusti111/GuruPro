from google.cloud.firestore_v1.base_query import FieldFilter
from flask import jsonify, Blueprint, request
from datetime import datetime
from controllers.auth import db, verify_id_token, AuthError

bp = Blueprint('dashboard', __name__, url_prefix='/api/dashboard')
@bp.route('/summary', methods=['GET'])
def get_dashboard_summary():
    """
    [GROUP F] Aggregates all dashboard data in a single, efficient server-side call.
    - Fetches today's schedule.
    - Calculates statistics using bounded queries to prevent excessive reads.
    """
    try:
        authenticated_uid = verify_id_token(request)
        
        # --- 1. Schedule Aggregation ---
        hari_indo = {
            "Monday": "Senin", "Tuesday": "Selasa", "Wednesday": "Rabu",
            "Thursday": "Kamis", "Friday": "Jumat", "Saturday": "Sabtu", "Sunday": "Minggu"
        }
        hari_ini_eng = datetime.now().strftime("%A")
        hari_ini_id = hari_indo.get(hari_ini_eng, hari_ini_eng)

        all_classes = db.collection('kelas').where(filter=FieldFilter('owner_uid', '==', authenticated_uid)).stream()
        
        classes_today = []
        for c in all_classes:
            class_data = c.to_dict()
            # This filtering is not ideal with free-text 'jadwal', but acceptable for a small number of classes.
            if hari_ini_id.lower() in class_data.get('jadwal', '').lower():
                classes_today.append({
                    "id": c.id,
                    "nama_kelas": class_data.get('nama_kelas'),
                    "mata_pelajaran": class_data.get('mata_pelajaran')
                })

        schedule_summary = {
            "classes_today": classes_today,
            "count": len(classes_today),
            "day_name": hari_ini_id
        }

        # --- 2. Statistics Aggregation (with Bounded Queries) ---
        # NOTE: Calculating overall attendance is very expensive. A better long-term
        # solution is to use trigger-updated aggregate counters.
        # For now, we sample the last 500 attendance records to get a good estimate
        # without incurring massive costs. This is a key resource protection strategy.
        
        attendance_query = db.collection('absensi').where(filter=FieldFilter('owner_uid', '==', authenticated_uid)) \
                                                   .order_by('tanggal', direction='DESCENDING') \
                                                   .limit(500)
        
        attendance_docs = list(attendance_query.stream())
        
        total_hadir = 0
        total_students_in_sample = 0
        for doc in attendance_docs:
            records = doc.to_dict().get('data_siswa', [])
            for record in records:
                if record.get('status') == 'Hadir':
                    total_hadir += 1
            total_students_in_sample += len(records)

        overall_attendance_percent = (total_hadir / total_students_in_sample * 100) if total_students_in_sample > 0 else 0

        stats_summary = {
            "overall_attendance_percent": round(overall_attendance_percent, 1),
            "tasks_count": 0 # Placeholder for future feature
        }

        # --- 3. Combine and Return ---
        dashboard_data = {"schedule": schedule_summary, "stats": stats_summary}
        return jsonify({"status": "success", "data": dashboard_data}), 200

    except AuthError as e:
        return jsonify({"status": "error", "message": e.message}), e.status_code
    except Exception as e:
        print(f"Error in get_dashboard_summary: {e}")
        return jsonify({"status": "error", "message": "Terjadi kesalahan server saat mengambil ringkasan."}), 500
