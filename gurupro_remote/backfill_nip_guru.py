"""
BACKFILL ONE-TIME: Menambahkan field 'nip_guru' ke semua dokumen 'kelas' yang belum memilikinya.

Latar belakang:
    Server versi lama menghapus field nip_guru saat membuat kelas (data.pop('nip_guru')).
    Akibatnya aplikasi remote/HP yang membaca Firestore langsung dengan query
        db.collection("kelas").where("nip_guru", "==", nip)
    tidak pernah menemukan kelas apapun (daftar kelas & siswa kosong di HP).

Cara pakai (jalankan SEKALI dari folder gurupro_remote):
    python backfill_nip_guru.py

Script ini aman dijalankan berulang: dokumen yang sudah punya nip_guru akan dilewati.
"""

import os
import sys

import firebase_admin
from firebase_admin import credentials, firestore


def init_db():
    """Inisialisasi Firebase Admin SDK (ADC di cloud, service_account.json di lokal)."""
    cred_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "service_account.json")
    if os.environ.get("GOOGLE_APPLICATION_CREDENTIALS") or os.environ.get("K_SERVICE"):
        firebase_admin.initialize_app()
    elif os.path.exists(cred_path):
        firebase_admin.initialize_app(credentials.Certificate(cred_path))
    else:
        sys.exit("ERROR: Kredensial tidak ditemukan (service_account.json / ADC).")
    return firestore.client()


def main():
    db = init_db()

    # 1. Peta uid -> nip dari koleksi users
    nip_map = {}
    for user_doc in db.collection("users").stream():
        data = user_doc.to_dict() or {}
        nip = str(data.get("nip") or "").strip()
        if nip:
            nip_map[user_doc.id] = nip
    print(f"Profil user dimuat: {len(nip_map)} user dengan NIP.")

    # 2. Perbaiki dokumen kelas yang belum memiliki nip_guru
    updated, skipped, orphan = 0, 0, 0
    batch = db.batch()
    pending = 0

    for kelas_doc in db.collection("kelas").stream():
        data = kelas_doc.to_dict() or {}
        if str(data.get("nip_guru") or "").strip():
            skipped += 1
            continue

        owner_uid = data.get("owner_uid", "")
        nip = nip_map.get(owner_uid, "")
        if not nip:
            orphan += 1
            print(f"  ⚠️  Lewati kelas '{data.get('nama_kelas', kelas_doc.id)}' "
                  f"(owner_uid {owner_uid or '-'}) tidak punya profil/NIP.")
            continue

        batch.update(kelas_doc.reference, {"nip_guru": nip})
        updated += 1
        pending += 1
        if pending >= 400:  # batas batch Firestore = 500 operasi
            batch.commit()
            batch = db.batch()
            pending = 0
            print(f"  ... {updated} kelas diperbarui")

    if pending:
        batch.commit()

    print("-" * 50)
    print(f"SELESAI. Diperbarui: {updated} | Sudah lengkap: {skipped} | Tanpa NIP: {orphan}")


if __name__ == "__main__":
    main()
