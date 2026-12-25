# 🧠 Mental Health Text Classification Dashboard
**Analisis Komparatif Kinerja Model IndoBERT-Base dan IndoBERTweet untuk Klasifikasi Teks Terkait Kesehatan Mental Melalui Postingan Media Sosial X/Twitter**

Sebuah *dashboard* antarmuka interaktif yang dibangun untuk memvisualisasikan, menguji, dan membandingkan performa model klasifikasi *Natural Language Processing* (NLP) berbahasa Indonesia. Aplikasi ini secara spesifik membandingkan metrik evaluasi model (Akurasi, F1-Score, Confusion Matrix) dan efisiensi komputasi riil (*latency* & RAM) antara dua arsitektur *pre-trained language model*: **IndoBERT-Base** (korpus formal berita/Wikipedia) dan **IndoBERTweet** (korpus adaptif Twitter).

---

## ✨ Fitur Utama

- 📊 **Overview Dashboard**: Menampilkan ringkasan metrik evaluasi model hasil 10-Fold Cross Validation (Akurasi, Presisi, Recall, F1-Score) dan Confusion Matrix secara interaktif dengan grafik Recharts.
- 🧪 **Inference Lab**: Fasilitas pengujian teks cuitan secara langsung (*side-by-side*). Dilengkapi visualisasi probabilitas kelas, ekstraksi subwords, pemisahan OOV sejati (`[UNK]`) vs fragmentasi (`##`), penggunaan RAM, dan latensi komputasi (ms).
- 🚀 **Batch Processing & Evaluasi Real-Time**: Unggah berkas `.csv` / `.txt` untuk mengklasifikasi banyak cuitan secara massal dengan pengalihan otomatis ke rekap visualisasi agregat.
- ⚙️ **Fair Benchmarking Engine**: Backend dilengkapi mekanisme *warm-up PyTorch*, eliminasi bias urutan eksekusi (*randomized order*), serta isolasi alokasi RAM statis vs dinamis.

---

## 🛠️ Stack Teknologi

**Frontend (Client)**
- **React 18** (TypeScript)
- **Vite** (Build Tool & Dev Server)
- **Tailwind CSS** (Styling & Dark Mode)
- **Recharts** (Visualisasi Data & Grafik Interaktif)
- **Lucide React** (Ikonografi Antarmuka)

**Backend (API & Inference Engine)**
- **Python 3.10+**
- **FastAPI** (REST API Framework)
- **PyTorch** (Deep Learning Backend)
- **Hugging Face Transformers** (Manajemen Tokenizer & Bobot Model IndoBERT)
- **psutil** (Pemantauan Penggunaan Memori Fisik/RSS)
- **Uvicorn** (ASGI Web Server)

---

## 💻 Spesifikasi Lingkungan Pengujian (Testbed)

Pengujian komputasi (*latency* dan alokasi memori) dijalankan secara empiris pada perangkat:
- **Perangkat**: Advan Workplus Laptop (Consumer Grade)
- **Prosesor (CPU)**: AMD Ryzen™ 5 6600H (6 Cores, 12 Threads, Up to 4.5 GHz)
- **Memori (RAM)**: 16 GB LPDDR5 6400MHz Dual Channel
- **Penyimpanan**: 512 GB NVMe PCIe 3.0 SSD
- **Sistem Operasi**: Windows 11 Home (64-bit)

---

## 📂 Struktur Direktori Proyek

```text
DASHBOARD/
├── backend/
│   ├── main.py                     # Server FastAPI & logika inferensi model
│   ├── test_blackbox_api.py        # Skrip otomatisasi pengujian Black Box API
│   ├── benchmark_client.py         # Klien hardware benchmark 100 sampel
│   ├── dataset_uji.csv             # Dataset sampel untuk pengujian massal
│   ├── hasil_hardware_benchmark.csv# Hasil komparasi latensi & memori riil
│   ├── log_pengujian_api.txt       # Log hasil uji Black Box API (100% Pass)
│   └── requirements.txt            # Dependensi Python backend
├── models/
│   ├── IndoBERT_Base/              # Model fine-tuned IndoBERT-Base
│   └── IndoBERTweet/               # Model fine-tuned IndoBERTweet
├── src/
│   ├── components/                 # Komponen UI (Overview, InferenceLab, Modal, dll)
│   ├── data/                       # Data metrik 10-Fold CV & Leksikon
│   ├── App.tsx                     # Entry point komponen React
│   └── types.ts                    # Definisi tipe data TypeScript
├── tabel_pengujian_blackbox.xlsx   # Tabel pengujian fungsionalitas (Bab IV Skripsi)
├── tabel_pengujian_blackbox.csv    # Format CSV tabel pengujian Black Box
├── export_test_tables.py           # Skrip pembuat laporan pengujian
├── package.json                    # Dependensi frontend Node.js
└── README.md                       # Dokumentasi repositori
```

---

## ⚙️ Prasyarat & Instalasi

Sebelum menjalankan aplikasi, pastikan sistem Anda sudah terinstal:
- **Node.js** (v16 atau lebih baru)
- **Python** (v3.9 atau lebih baru)
- **Git**

### 1. Kloning Repositori
```bash
git clone https://github.com/rafliatha/indobert-mental-health-dashboard.git
cd indobert-mental-health-dashboard
```

### 2. Penyiapan Model (Wajib)
Aplikasi ini membutuhkan file model PyTorch hasil *fine-tuning*. Repositori hanya menyertakan file konfigurasi dan tokenizer. File bobot model (`model.safetensors` / `pytorch_model.bin`, ±500 MB per model) **tidak ikut tersimpan di GitHub** karena dikecualikan oleh `.gitignore`.

Salin file bobot model ke folder `models/` dengan struktur berikut:
```text
models/
├── IndoBERT_Base/
│   ├── config.json              # (sudah ada di repositori)
│   ├── tokenizer.json           # (sudah ada di repositori)
│   ├── tokenizer_config.json    # (sudah ada di repositori)
│   └── model.safetensors        # ← WAJIB disalin manual
└── IndoBERTweet/
    ├── config.json              # (sudah ada di repositori)
    ├── tokenizer.json           # (sudah ada di repositori)
    ├── tokenizer_config.json    # (sudah ada di repositori)
    └── model.safetensors        # ← WAJIB disalin manual
```
> Jika file bobot model tidak ditemukan, backend tetap berjalan tetapi endpoint `/api/classify` akan mengembalikan error **503** (model belum aktif).

### 3. Instalasi Dependensi Backend (Python)
Dari folder utama proyek:
```bash
pip install -r backend/requirements.txt
```
> Disarankan menggunakan *virtual environment* agar dependensi tidak bentrok dengan proyek lain:
> ```bash
> python -m venv venv
> venv\Scripts\activate        # Windows
> source venv/bin/activate     # Linux / macOS
> pip install -r backend/requirements.txt
> ```

### 4. Instalasi Dependensi Frontend (Node.js)
Dari folder utama proyek:
```bash
npm install
```

---

## ▶️ Menjalankan Aplikasi

### 1. Menjalankan Backend (FastAPI)
Buka terminal di folder utama proyek:
```bash
python -m uvicorn backend.main:app --reload --port 8000
```
Backend akan aktif di `http://127.0.0.1:8000` (dokumentasi Swagger UI dapat diakses di `/docs`). Tunggu hingga log menampilkan kedua model selesai dimuat.

### 2. Menjalankan Frontend (React + Vite)
Buka terminal kedua di folder utama proyek:
```bash
npm run dev
```
Akses antarmuka dashboard melalui peramban di `http://localhost:5173` (atau port lain yang ditampilkan Vite).

> **Tips demo di jaringan lokal**: jalankan `npm run dev -- --host` agar dashboard dapat dibuka dari perangkat lain yang terhubung ke Wi-Fi/hotspot yang sama.

---

## 🧪 Menjalankan Pengujian (Testing & Benchmarking)

> Pastikan server backend sudah berjalan sebelum menjalankan skrip A dan B. Skrip pengujian membutuhkan beberapa library tambahan:
> ```bash
> pip install requests pandas openpyxl
> ```

### A. Pengujian Fungsionalitas API (Black Box Testing)
Untuk memverifikasi kesiapan seluruh endpoint, penanganan input batas, dan sanitasi teks:
```bash
python backend/test_blackbox_api.py
```

### B. Hardware Benchmarking (Latensi & Konsumsi RAM)
Untuk menjalankan pengujian inferensi berulang pada 100 data uji dan menghasilkan rekap CSV:
```bash
python backend/benchmark_client.py
```

### C. Ekspor Ulang Tabel Pengujian Black Box (Excel/CSV)
Untuk meregenerasi berkas tabel pengujian skripsi:
```bash
python export_test_tables.py
```

---

## ⚠️ Disclaimer (Batasan Etis & Klinis)
*Sistem ini dikembangkan khusus dalam ranah penelitian akademis Natural Language Processing (NLP) untuk menganalisis indikator linguistik terkait tekanan psikologis pada media sosial. Dashboard ini bukan merupakan perangkat diagnosis medis klinis (medical device) dan tidak ditujukan untuk menggantikan konsultasi profesional psikolog atau psikiater.*
