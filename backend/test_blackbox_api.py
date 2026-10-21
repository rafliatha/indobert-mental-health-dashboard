"""
Script Pengujian Otomatis Black Box untuk Backend API Dashboard Klasifikasi Teks Kesehatan Mental
Memvalidasi fungsionalitas endpoint, penanganan input batas, dan integritas respon model.
"""

import urllib.request
import urllib.error
import json
import time
import sys
from typing import Dict, Any, List

# Memastikan output terminal aman di Windows (mendukung UTF-8)
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

BASE_URL = "http://127.0.0.1:8000"

# Daftar kasus uji otomatis
TEST_CASES = [
    {
        "id": "TC-API-01",
        "name": "Health Check Endpoint (/api/health)",
        "endpoint": "/api/health",
        "method": "GET",
        "payload": None,
        "expected_status": 200,
        "validator": lambda res: res.get("status") == "ok" and res.get("modelsLoaded") is True
    },
    {
        "id": "TC-API-02",
        "name": "Klasifikasi Teks Positif (Indikator Stres / Depresi)",
        "endpoint": "/api/classify",
        "method": "POST",
        "payload": {"text": "jujur aku ngerasa capek mental banget akhir akhir ini pengen nyerah rasanya"},
        "expected_status": 200,
        "validator": lambda res: (
            "indoBertBase" in res and "indoBertweet" in res and
            res["firstPersonValidated"] is True and
            res["recommendedModel"] in ["IndoBERT-Base", "IndoBERTweet"]
        )
    },
    {
        "id": "TC-API-03",
        "name": "Klasifikasi Teks Netral (Pikiran Positif / Informasi Umum)",
        "endpoint": "/api/classify",
        "method": "POST",
        "payload": {"text": "hari ini cuaca cerah sekali dan saya merasa sangat bersemangat untuk belajar"},
        "expected_status": 200,
        "validator": lambda res: (
            res["indoBertBase"]["label"] in ['Positif Terindikasi (1)', 'Netral (0)'] and
            res["indoBertweet"]["label"] in ['Positif Terindikasi (1)', 'Netral (0)'] and
            res["indoBertBase"]["latencyMs"] > 0
        )
    },
    {
        "id": "TC-API-04",
        "name": "Klasifikasi Teks Slang Twitter & Code-Mixing (Bahasa Gaul/Campuran)",
        "endpoint": "/api/classify",
        "method": "POST",
        "payload": {"text": "gw beneran burnout parah sm tugas kuliah, overthinking bgt tiap malem ga bs tdr"},
        "expected_status": 200,
        "validator": lambda res: (
            len(res["indoBertBase"]["subwords"]) > 0 and
            len(res["indoBertweet"]["subwords"]) > 0 and
            "probabilities" in res["indoBertweet"]
        )
    },
    {
        "id": "TC-API-05",
        "name": "Pembersihan Teks (URL, Mention, Hashtag, Retweet)",
        "endpoint": "/api/classify",
        "method": "POST",
        "payload": {"text": "RT @temankampus: cemas banget ujian besok https://t.co/xyz123 #kuliah"},
        "expected_status": 200,
        "validator": lambda res: (
            "http" not in res["processedText"] and
            "@" not in res["processedText"] and
            "#" not in res["processedText"]
        )
    },
    {
        "id": "TC-API-06",
        "name": "Penanganan Teks Karakter Khusus & Tanda Baca Berlebih",
        "endpoint": "/api/classify",
        "method": "POST",
        "payload": {"text": "kenapa yaa.... aku capek bgt???!!! ;(( #stress"},
        "expected_status": 200,
        "validator": lambda res: (
            res["indoBertBase"]["ramUsageMb"] > 0 and
            res["indoBertweet"]["ramUsageMb"] > 0
        )
    },
    {
        "id": "TC-API-07",
        "name": "Uji Ketahanan Batas Teks Panjang (> 128 Token Truncation)",
        "endpoint": "/api/classify",
        "method": "POST",
        "payload": {"text": "saya merasa sangat tertekan dan sedih " * 40},
        "expected_status": 200,
        "validator": lambda res: (
            len(res["indoBertBase"]["subwords"]) <= 128 and
            len(res["indoBertweet"]["subwords"]) <= 128
        )
    },
    {
        "id": "TC-API-08",
        "name": "Konsistensi Probabilitas (Jumlah Probabilitas Mendekati 1.0)",
        "endpoint": "/api/classify",
        "method": "POST",
        "payload": {"text": "apakah ada yang bisa membantu saya yang sedang putus asa"},
        "expected_status": 200,
        "validator": lambda res: (
            abs(sum(res["indoBertBase"]["probabilities"].values()) - 1.0) < 0.01 and
            abs(sum(res["indoBertweet"]["probabilities"].values()) - 1.0) < 0.01
        )
    }
]

def run_tests():
    print("=" * 70)
    print("[*] MEMULAI PENGUJIAN OTOMATIS BLACK BOX (API DASHBOARD INFERENSI)")
    print(f"Target Server : {BASE_URL}")
    print("=" * 70)

    passed_count = 0
    total_count = len(TEST_CASES)

    for case in TEST_CASES:
        url = f"{BASE_URL}{case['endpoint']}"
        print(f"\n[>] [{case['id']}] {case['name']}")
        start_time = time.perf_counter()

        try:
            req_data = None
            headers = {}
            if case['method'] == 'POST' and case['payload'] is not None:
                req_data = json.dumps(case['payload']).encode('utf-8')
                headers['Content-Type'] = 'application/json'

            req = urllib.request.Request(url, data=req_data, headers=headers, method=case['method'])
            with urllib.request.urlopen(req, timeout=10) as response:
                status_code = response.getcode()
                response_body = json.loads(response.read().decode('utf-8'))
                elapsed_ms = (time.perf_counter() - start_time) * 1000

                status_ok = (status_code == case['expected_status'])
                validation_ok = case['validator'](response_body)

                if status_ok and validation_ok:
                    print(f"   Status : [PASS] LULUS (HTTP {status_code} | {elapsed_ms:.1f}ms)")
                    passed_count += 1
                else:
                    print(f"   Status : [FAIL] GAGAL (Validasi konten tidak sesuai)")
                    print(f"   Respon : {response_body}")

        except urllib.error.HTTPError as e:
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            if e.code == case['expected_status']:
                print(f"   Status : [PASS] LULUS (HTTP Error sesuai ekspektasi {e.code} | {elapsed_ms:.1f}ms)")
                passed_count += 1
            else:
                print(f"   Status : [FAIL] GAGAL (HTTP Error {e.code})")
        except Exception as e:
            print(f"   Status : [ERROR] KONEKSI/SISTEM: {e}")

    print("\n" + "=" * 70)
    print(f"HASIL AKHIR PENGUJIAN BLACK BOX API:")
    print(f"   Total Kasus Uji : {total_count}")
    print(f"   Berhasil (Pass) : {passed_count}")
    print(f"   Gagal (Fail)    : {total_count - passed_count}")
    success_rate = (passed_count / total_count) * 100
    print(f"   Tingkat Kelulusan : {success_rate:.1f}%")
    if passed_count == total_count:
        print("   Kesimpulan      : SEMUA SKENARIO UJI BLACK BOX API DINYATAKAN VALID [PASS]")
    else:
        print("   Kesimpulan      : TERDAPAT SKENARIO UJI YANG PERLU DIEVALUASI [WARN]")
    print("=" * 70)

if __name__ == "__main__":
    run_tests()
