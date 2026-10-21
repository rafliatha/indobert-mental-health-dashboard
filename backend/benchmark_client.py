import requests
import time
import csv
import os
import sys

# Konfigurasi
API_URL = "http://127.0.0.1:8000/api/classify"
INPUT_CSV = "dataset_uji.csv"
OUTPUT_CSV = "hasil_hardware_benchmark.csv"

def main():
    print(f"Memulai Hardware Benchmarking (Komparasi IndoBERT-Base vs IndoBERTweet)...")
    print(f"Target API : {API_URL}")
    print("-" * 50)

    input_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), INPUT_CSV)
    
    if not os.path.exists(input_path):
        print(f"ERROR: File '{INPUT_CSV}' tidak ditemukan!")
        sys.exit(1)

    # Persiapkan list data untuk diuji dari CSV
    test_data = []
    try:
        with open(input_path, mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f, delimiter=';')
            for row in reader:
                test_data.append({
                    "id": row.get("id", ""),
                    "text": row.get("text", ""),
                    "groundTruth": row.get("groundTruth", "")
                })
    except Exception as e:
        print(f"Gagal membaca file {INPUT_CSV}: {e}")
        sys.exit(1)

    total_requests = len(test_data)
    if total_requests == 0:
        print("Data pengujian kosong. Pastikan CSV Anda terisi data.")
        sys.exit(1)

    print(f"Ditemukan {total_requests} data untuk diuji.")
    print("-" * 50)

    # 1. Cek apakah server backend sudah aktif sebelum menjalankan pengujian
    HEALTH_URL = "http://127.0.0.1:8000/api/health"
    print("Memeriksa koneksi ke server FastAPI backend...")
    try:
        health_resp = requests.get(HEALTH_URL, timeout=5)
        health_resp.raise_for_status()
        health_data = health_resp.json()
        print(f"✓ Backend terhubung! Device: {health_data.get('device')} | Model loaded: {health_data.get('modelsLoaded')}")
        print("-" * 50)
    except Exception as e:
        print("\n" + "!" * 60)
        print("❌ ERROR: Tidak dapat terhubung ke server backend di http://127.0.0.1:8000!")
        print("Server FastAPI belum berjalan atau port 8000 belum aktif.")
        print("\nSilakan buka terminal TERPISAH, masuk ke folder backend dan jalankan:")
        print("   cd d:\\CODING\\DASHBOARD\\backend")
        print("   python main.py")
        print("   (atau: python -m uvicorn main:app --port 8000)")
        print("\nSetelah server backend menampilkan 'Application startup complete',")
        print("jalankan kembali script benchmark_client.py ini.")
        print("!" * 60 + "\n")
        sys.exit(1)

    results = []

    for idx, item in enumerate(test_data, 1):
        payload = {"text": item["text"]}
        
        try:
            # Lakukan request ke server
            # Server FastAPI sudah melakukan inferensi untuk KEDUA model
            # dan mengembalikan metrik latensi serta RAM masing-masing model
            response = requests.post(API_URL, json=payload, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            base_data = data.get("indoBertBase", {})
            tweet_data = data.get("indoBertweet", {})
            urutan = " > ".join(data.get("executionOrder", []))
            
            label_base = base_data.get("label", "Unknown")
            latency_base = base_data.get("latencyMs", 0)
            ram_base = base_data.get("ramUsageMb", 0)

            label_tweet = tweet_data.get("label", "Unknown")
            latency_tweet = tweet_data.get("latencyMs", 0)
            ram_tweet = tweet_data.get("ramUsageMb", 0)

        except Exception as e:
            label_base = label_tweet = f"ERROR: {str(e)}"
            latency_base = latency_tweet = 0
            ram_base = ram_tweet = 0
            base_data = tweet_data = {}
            urutan = ""
            
        # Simpan hasil komparasi
        results.append({
            "id": item["id"],
            "teks_cuitan": item["text"],
            "label_aktual": item["groundTruth"],
            "urutan_eksekusi": urutan,
            "label_prediksi_base": label_base,
            "latensi_base_ms": latency_base,
            "ram_base_mb": ram_base,
            "footprint_base_mb": base_data.get("modelFootprintMb", 0),
            "param_memory_base_mb": base_data.get("paramMemoryMb", 0),
            "oov_unk_base": base_data.get("oovCount", 0),
            "fragmen_subword_base": base_data.get("subwordFragmentCount", 0),
            "jumlah_token_base": base_data.get("tokenCount", 0),
            "label_prediksi_tweet": label_tweet,
            "latensi_tweet_ms": latency_tweet,
            "ram_tweet_mb": ram_tweet,
            "footprint_tweet_mb": tweet_data.get("modelFootprintMb", 0),
            "param_memory_tweet_mb": tweet_data.get("paramMemoryMb", 0),
            "oov_unk_tweet": tweet_data.get("oovCount", 0),
            "fragmen_subword_tweet": tweet_data.get("subwordFragmentCount", 0),
            "jumlah_token_tweet": tweet_data.get("tokenCount", 0),
        })
        
        # Cetak progres ke terminal
        if "ERROR" in str(label_base):
            print(f"[{idx}/{total_requests}] GAGAL: {label_base}")
        else:
            print(f"[{idx}/{total_requests}] Base: {latency_base}ms, {ram_base}MB | Tweet: {latency_tweet}ms, {ram_tweet}MB")
        
        time.sleep(0.1)

    print("\n" + "=" * 50)
    print("REKAPITULASI SELESAI")
    print("=" * 50)

    # Ekspor ke CSV dengan kolom terpisah untuk kedua model
    csv_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), OUTPUT_CSV)
    try:
        with open(csv_path, mode='w', newline='', encoding='utf-8') as f:
            fieldnames = [
                "id", "teks_cuitan", "label_aktual", "urutan_eksekusi",
                "label_prediksi_base", "latensi_base_ms", "ram_base_mb",
                "footprint_base_mb", "param_memory_base_mb",
                "oov_unk_base", "fragmen_subword_base", "jumlah_token_base",
                "label_prediksi_tweet", "latensi_tweet_ms", "ram_tweet_mb",
                "footprint_tweet_mb", "param_memory_tweet_mb",
                "oov_unk_tweet", "fragmen_subword_tweet", "jumlah_token_tweet",
            ]
            writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=';')
            writer.writeheader()
            for row in results:
                writer.writerow(row)
        print(f"\nData komparasi berhasil diekspor ke: {csv_path}")
    except Exception as e:
        print(f"\nGagal mengekspor data ke CSV: {e}")

if __name__ == "__main__":
    main()
