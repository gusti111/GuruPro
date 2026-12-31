from google.cloud.firestore_v1.base_query import FieldFilter
from flask import request, jsonify, Blueprint
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from controllers.auth import db, verify_id_token, AuthError
from controllers.authorization import assert_class_owner

# [FIX TIMEZONE] Contratto dati utente = calendario locale WIB (Asia/Jakarta),
# come già documentato nel progetto per "hari ini" (DateTime.now(ZoneInfo("Asia/Jakarta"))).
# Lo storage di `tanggal` è un istante UTC; i confini del mese di REPORT devono
# quindi essere calcolati nel calendario locale e convertiti negli istanti UTC
# equivalenti per il range query Firestore (niente manipolazione stringhe).
APP_TZ = ZoneInfo("Asia/Jakarta")


def report_month_bounds_utc(year: int, month: int):
    """Confini del mese del calendario WIB convertiti in istanti UTC.

    Ad esempio, per il mese Ottobre 2026 (WIB):
        local_start = 2026-10-01 00:00 WIB = 2026-09-30 17:00 UTC
        local_end   = 2026-11-01 00:00 WIB = 2026-10-31 17:00 UTC

    Ritorna (start_utc, end_utc) con end EXCLUSIVO.
    """
    local_start = datetime(year, month, 1, tzinfo=APP_TZ)
    next_month = month + 1 if month < 12 else 1
    next_year = year if month < 12 else year + 1
    local_end = datetime(next_year, next_month, 1, tzinfo=APP_TZ)
    return local_start.astimezone(timezone.utc), local_end.astimezone(timezone.utc)


bp = Blueprint('reports', __name__, url_prefix='/api/reports')
@bp.route('/attendance', methods=['GET'])
def get_attendance_report():
    """
    [GROUP F] Generates an aggregated attendance report efficiently on the server.
    - Prevents unbounded queries by enforcing a date range.
    - Performs all calculations on the server to reduce client-side load.
    """
    try:
        authenticated_uid = verify_id_token(request)
        class_id = request.args.get('class_id')
        month_str = request.args.get('month') # e.g., "1" for January

        if not class_id:
            return jsonify({"status": "error", "message": "class_id is required."}), 400

        # Authorization: Ensure the user owns the class
        assert_class_owner(class_id, authenticated_uid)

        # --- Date Range Calculation (Bounded Query) ---
        now = datetime.now(APP_TZ)  # default anno/periodo nel calendario WIB
        year_str = request.args.get('year') or ''
        if year_str.isdigit():
            year_num = int(year_str)
        else:
            year_num = now.year
        if month_str and month_str.isdigit():
            month = int(month_str)
            year = year_num
            start_date, end_date = report_month_bounds_utc(year, month)
        else:
            # Default to the last 30 days if no valid month is provided
            end_date = now.astimezone(timezone.utc)
            start_date = end_date - timedelta(days=30)

        # --- Data Fetching ---
        # 1. Get all students (bounded by class size, typically small)
        students_ref = db.collection('kelas').document(class_id).collection('siswa')
        students_docs = list(students_ref.stream())
        
        # 2. Get all relevant attendance records (bounded by date range)
        attendance_query = db.collection('absensi').where(filter=FieldFilter('id_kelas', '==', class_id)) \
                                                   .where(filter=FieldFilter('tanggal', '>=', start_date)) \
                                                   .where(filter=FieldFilter('tanggal', '<', end_date))
        attendance_docs = list(attendance_query.stream())

        # --- Server-Side Aggregation ---
        student_stats = {doc.id: {'nis': doc.to_dict().get('nis'), 'nama': doc.to_dict().get('nama'), 'H': 0, 'S': 0, 'I': 0, 'A': 0, 'total_nilai': 0, 'jumlah_nilai': 0} for doc in students_docs}
        total_pertemuan = len(attendance_docs)

        for attendance in attendance_docs:
            for student_record in attendance.to_dict().get('data_siswa', []):
                nis = student_record.get('nis')
                if nis in student_stats:
                    status = student_record.get('status', 'A')[:1].upper() # H, S, I, A
                    if status in student_stats[nis]:
                        student_stats[nis][status] += 1
                    
                    if status == 'H':
                        student_stats[nis]['total_nilai'] += student_record.get('nilai', 0)
                        student_stats[nis]['jumlah_nilai'] += 1

        # --- Final Report Assembly ---
        final_report = []
        total_class_attendance_percent = 0
        alpa_tertinggi = {'nama': '-', 'jumlah': 0}

        for nis, stats in student_stats.items():
            stats['persen_hadir'] = (stats['H'] / total_pertemuan * 100) if total_pertemuan > 0 else 0
            stats['rata_nilai'] = (stats['total_nilai'] / stats['jumlah_nilai']) if stats['jumlah_nilai'] > 0 else 0
            final_report.append(stats)
            total_class_attendance_percent += stats['persen_hadir']
            if stats['A'] > alpa_tertinggi['jumlah']:
                alpa_tertinggi = {'nama': stats['nama'], 'jumlah': stats['A']}

        summary = {
            "total_pertemuan": total_pertemuan,
            "rata_kehadiran_kelas": (total_class_attendance_percent / len(student_stats)) if student_stats else 0,
            "alpa_tertinggi": alpa_tertinggi
        }

        return jsonify({"status": "success", "data": {"report": final_report, "summary": summary}}), 200

    except AuthError as e:
        return jsonify({"status": "error", "message": e.message}), e.status_code
    except Exception as e:
        print(f"Error in get_attendance_report: {e}")
        return jsonify({"status": "error", "message": "Terjadi kesalahan server saat membuat laporan."}), 500
