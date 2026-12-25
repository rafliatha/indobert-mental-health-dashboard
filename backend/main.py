from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, List
import torch
import os
import re
import gc
import time
import random
import importlib
import psutil
from transformers import AutoConfig, AutoTokenizer, AutoModelForSequenceClassification
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="NLP Mental Health Classification API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class TextRequest(BaseModel):
    text: str

# Membaca path model
MODEL_BASE_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models", "IndoBERT_Base")
MODEL_TWEET_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models", "IndoBERTweet")

# Inisialisasi variabel penampung model
tokenizer_base = None
model_base = None
tokenizer_tweet = None
model_tweet = None

# Statistik memori statis per model (diisi saat model dimuat):
# - footprintMb   : selisih RSS proses sebelum model dimuat vs sesudah model dimuat DAN di-warm-up
#                   (pengukuran empiris; warm-up wajib karena bobot safetensors di-mmap secara lazy
#                   dan baru benar-benar masuk RAM saat forward pass pertama)
# - paramMemoryMb : ukuran bobot model = jumlah parameter x ukuran tipe data (deterministik, bebas noise)
model_memory_stats: Dict[str, Dict[str, float]] = {}

# Jumlah inferensi dummy per model saat startup agar latensi tidak terkena efek cold-start
WARMUP_RUNS = 3

# Menggunakan device yang tersedia (GPU jika ada, else CPU)
# Catatan: pengukuran RAM berbasis RSS hanya valid untuk CPU (memori GPU tidak tercatat di RSS).
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

def get_rss_mb() -> float:
    """RAM fisik (Resident Set Size / Working Set di Windows) proses saat ini, dalam MB."""
    return psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)

def get_param_memory_mb(model) -> float:
    """Ukuran teoritis bobot model (parameter + buffer) dalam MB."""
    total_bytes = sum(p.numel() * p.element_size() for p in model.parameters())
    total_bytes += sum(b.numel() * b.element_size() for b in model.buffers())
    return total_bytes / (1024 * 1024)

def preimport_model_modules(path: str):
    """
    Mengimpor modul arsitektur (mis. modeling_bert) SEBELUM pengukuran RAM.
    Transformers memuat modul ini secara lazy saat from_pretrained pertama kali dipanggil,
    sehingga tanpa langkah ini model yang dimuat pertama ikut 'menanggung' RAM modul Python tersebut.
    """
    try:
        model_type = AutoConfig.from_pretrained(path).model_type
        for mod in (f"modeling_{model_type}", f"tokenization_{model_type}", f"tokenization_{model_type}_fast"):
            try:
                importlib.import_module(f"transformers.models.{model_type}.{mod}")
            except ImportError:
                pass
    except Exception as e:
        print(f"WARNING: gagal pre-import modul untuk {path}: {e}")

def warmup_torch_runtime(path: str):
    """
    Memicu inisialisasi lazy runtime PyTorch (thread pool, kernel oneDNN/MKL) memakai model BERT mini
    berbobot acak, agar RAM runtime tersebut tidak ikut tercatat sebagai footprint model yang dimuat pertama.
    """
    try:
        cfg = AutoConfig.from_pretrained(path)
        cfg.hidden_size, cfg.num_hidden_layers, cfg.num_attention_heads = 64, 1, 2
        cfg.intermediate_size, cfg.vocab_size = 128, 1000
        tiny = AutoModelForSequenceClassification.from_config(cfg).to(device).eval()
        ids = torch.randint(0, 1000, (1, 32), device=device)
        with torch.inference_mode():
            for _ in range(WARMUP_RUNS):
                tiny(input_ids=ids, attention_mask=torch.ones_like(ids))
        del tiny
        gc.collect()
    except Exception as e:
        print(f"WARNING: gagal warm-up runtime PyTorch: {e}")

def load_single_model(path: str, key: str):
    """Memuat satu model + tokenizer, melakukan warm-up, lalu mengukur footprint RAM-nya."""
    gc.collect()
    rss_before = get_rss_mb()

    tokenizer = AutoTokenizer.from_pretrained(path)
    model = AutoModelForSequenceClassification.from_pretrained(path)
    model.to(device)
    model.eval()

    # Warm-up: (1) memaksa seluruh bobot ter-load ke RAM (mmap lazy), (2) menghindari cold-start latensi
    dummy_text = preprocess_text("ini adalah kalimat pemanasan untuk model sebelum pengukuran")
    for _ in range(WARMUP_RUNS):
        run_inference(model, tokenizer, dummy_text, key)

    gc.collect()
    rss_after = get_rss_mb()

    model_memory_stats[key] = {
        "footprintMb": round(max(0.0, rss_after - rss_before), 2),
        "paramMemoryMb": round(get_param_memory_mb(model), 2),
    }
    print(f"  -> RAM footprint: {model_memory_stats[key]['footprintMb']} MB | "
          f"Param memory: {model_memory_stats[key]['paramMemoryMb']} MB (warm-up {WARMUP_RUNS}x)")
    return tokenizer, model

def load_models():
    global tokenizer_base, model_base, tokenizer_tweet, model_tweet
    try:
        # Pre-import modul arsitektur + warm-up runtime PyTorch agar pengukuran RAM kedua model adil
        existing_paths = [p for p in (MODEL_BASE_PATH, MODEL_TWEET_PATH) if os.path.exists(p)]
        for path in existing_paths:
            preimport_model_modules(path)
        if existing_paths:
            warmup_torch_runtime(existing_paths[0])

        # Memuat IndoBERT-Base
        if os.path.exists(MODEL_BASE_PATH):
            print(f"Loading IndoBERT-Base from {MODEL_BASE_PATH}...")
            tokenizer_base, model_base = load_single_model(MODEL_BASE_PATH, "base")
        else:
            print(f"WARNING: IndoBERT-Base model not found at {MODEL_BASE_PATH}. Using fallback or pre-trained base.")
            
        # Memuat IndoBERTweet
        if os.path.exists(MODEL_TWEET_PATH):
            print(f"Loading IndoBERTweet from {MODEL_TWEET_PATH}...")
            tokenizer_tweet, model_tweet = load_single_model(MODEL_TWEET_PATH, "tweet")
        else:
            print(f"WARNING: IndoBERTweet model not found at {MODEL_TWEET_PATH}. Using fallback.")
            
    except Exception as e:
        print(f"Error loading models: {e}")

def check_first_person(text: str) -> bool:
    lower = text.lower()
    # Pencocokan kata utuh untuk kata ganti orang pertama (Bab 3.5 Skripsi: "saya", "aku", "gue", dll.)
    pattern = r'\b(aku|saya|gue|gw|gua|daku|aing|ku)\b'
    return bool(re.search(pattern, lower))

def check_lexicon(text: str) -> bool:
    lower = text.lower()
    # Leksikon indikator tekanan psikologis sesuai Tabel 2.2, Tabel 3.2, dan Tabel 3.5 Skripsi
    keywords = [
        'stres', 'stress', 'depresi', 'depression', 'cemas', 'anxiety', 'panik', 'khawatir',
        'capek mental', 'lelah mental', 'burnout', 'burn out', 'overthinking', 'overwhelm',
        'exhausted', 'hopeless', 'worthless', 'suicidal', 'self-harm', 'breakdown',
        'pengen nyerah', 'pengen ngilang', 'pengen nangis', 'pengen tidur selamanya',
        'udahan aja', 'mati rasa', 'ngerasa kosong', 'tekanan batin', 'hilang kendali',
        'tidak berdaya', 'tidak berguna', 'tak berguna', 'tidak berarti', 'tak berharga',
        'tidak mampu', 'tidak didengar', 'nggak kuat', 'gakuat', 'nggak fokus', 'kewalahan',
        'mumet', 'muak', 'hampa', 'putus asa', 'kesepian', 'terpuruk', 'tertekan',
        'terluka', 'terasing', 'terisolasi', 'tersisih', 'diabaikan', 'frustasi',
        'kecewa', 'menyerah', 'menyesal', 'pasrah', 'sendirian', 'gelisah', 'resah',
        'galau', 'sedih', 'takut', 'gagal', 'bersalah', 'paranoid', 'deadline', 'deadlines'
    ]
    return any(k in lower for k in keywords)

def preprocess_text(text: str) -> str:
    """Pembersihan teks. Dijalankan SEKALI per request agar input kedua model identik."""
    clean_text = text.lower()
    clean_text = re.sub(r'http\S+|www\S+|https\S+', '', clean_text, flags=re.MULTILINE)
    clean_text = re.sub(r'\@\w+|\#\w+', '', clean_text)
    # Hapus penanda retweet 'rt' hanya sebagai kata utuh
    # (pola lama r'rt[\s]+' ikut memotong akhiran kata, mis. "start " -> "sta")
    clean_text = re.sub(r'\brt\b', '', clean_text)
    clean_text = re.sub(r'[^a-z\s]', '', clean_text)
    clean_text = re.sub(r'\s+', ' ', clean_text).strip()
    return clean_text

def run_inference(model, tokenizer, clean_text: str, memory_key: str):
    rss_before = get_rss_mb()

    # Latensi = tokenisasi + forward pass + softmax, diukur dengan timer resolusi tinggi
    start_time = time.perf_counter()
    inputs = tokenizer(clean_text, return_tensors="pt", truncation=True, max_length=128, padding=True).to(device)
    with torch.inference_mode():
        logits = model(**inputs).logits
        probs = torch.nn.functional.softmax(logits, dim=-1).squeeze().tolist()
    if device.type == "cuda":
        torch.cuda.synchronize()
    latency_ms = (time.perf_counter() - start_time) * 1000

    rss_after = get_rss_mb()

    # RAM per model = footprint statis model (diukur saat load) + tambahan RAM selama inferensi.
    # (Sebelumnya memakai RSS seluruh proses, sehingga angka kedua model selalu identik.)
    mem = model_memory_stats.get(memory_key, {})
    footprint_mb = mem.get("footprintMb", 0.0)
    inference_delta_mb = max(0.0, rss_after - rss_before)
    ram_usage_mb = footprint_mb + inference_delta_mb

    if isinstance(probs, float):
        probs = [probs]
    
    # Jika hasil terbalik, silakan tukar index 0 dan 1 di bawah ini:
    prob_netral = probs[0] if len(probs) > 1 else 1.0 - probs[0]
    prob_positif = probs[1] if len(probs) > 1 else probs[0]
    
    label = 'Positif Terindikasi (1)' if prob_positif > prob_netral else 'Netral (0)'
    
    # Mendapatkan subwords untuk UI explainability
    tokens = tokenizer.convert_ids_to_tokens(inputs['input_ids'][0])
    
    # OOV sejati = token yang tidak dikenal vocabulary ([UNK]).
    # Subword '##' BUKAN OOV, melainkan fragmentasi kata -> dihitung terpisah.
    unk_token = tokenizer.unk_token or '[UNK]'
    special_tokens = set(tokenizer.all_special_tokens) - {unk_token}
    oov_count = sum(1 for t in tokens if t == unk_token)
    fragment_count = sum(1 for t in tokens if t.startswith('##'))
    content_token_count = sum(1 for t in tokens if t not in special_tokens)
    
    return {
        "label": label,
        "probabilities": {
            "Positif Terindikasi (1)": prob_positif,
            "Netral (0)": prob_netral
        },
        "latencyMs": round(latency_ms, 2),
        "ramUsageMb": round(ram_usage_mb, 2),
        "modelFootprintMb": round(footprint_mb, 2),
        "inferenceRamDeltaMb": round(inference_delta_mb, 2),
        "paramMemoryMb": mem.get("paramMemoryMb", 0.0),
        "subwords": tokens,
        "oovCount": oov_count,
        "subwordFragmentCount": fragment_count,
        "tokenCount": content_token_count
    }

# Memuat model (termasuk warm-up per model) saat startup
load_models()

@app.get("/api/health")
async def health_check():
    return {
        "status": "ok",
        "device": str(device),
        "modelsLoaded": bool(model_base and model_tweet),
        "modelMemory": model_memory_stats
    }

@app.post("/api/classify")
async def classify_text(req: TextRequest):
    if not model_base or not model_tweet:
        raise HTTPException(
            status_code=503, 
            detail="Model AI belum aktif atau tidak ditemukan. Pastikan folder models/ sudah berisi file model yang benar dan restart server backend."
        )
    
    # Preprocessing sekali, lalu jalankan kedua model dengan URUTAN ACAK
    # untuk menghilangkan bias urutan (efek cache CPU / model yang selalu jalan pertama).
    clean_text = preprocess_text(req.text)
    runners = [
        ("base", "IndoBERT-Base", model_base, tokenizer_base),
        ("tweet", "IndoBERTweet", model_tweet, tokenizer_tweet),
    ]
    random.shuffle(runners)
    results: Dict[str, Any] = {}
    for key, _, model, tokenizer in runners:
        results[key] = run_inference(model, tokenizer, clean_text, key)
    execution_order = [name for _, name, _, _ in runners]

    base_result = results["base"]
    tweet_result = results["tweet"]
    
    base_result["explanation"] = "Inferensi menggunakan IndoBERT-Base PyTorch"
    
    tweet_result["explanation"] = "Inferensi menggunakan IndoBERTweet PyTorch"
    
    is_first_person = check_first_person(req.text)
    has_lexicon = check_lexicon(req.text)
    
    # Logika rule-based dihapus karena model fine-tuning sudah mempelajari pola dari dataset.
    if is_first_person and tweet_result["label"] == 'Positif Terindikasi (1)':
        analysis_note = "Teks dianalisis murni berdasarkan pola semantik oleh algoritma Transformer (termasuk deteksi sudut pandang orang pertama)."
    elif not is_first_person and has_lexicon:
        analysis_note = "Teks dianalisis murni berdasarkan pola semantik oleh algoritma Transformer (Model mampu membedakan konteks tanpa aturan kaku)."
    else:
        analysis_note = "Teks dianalisis murni berdasarkan pola semantik oleh algoritma Transformer."

    # Penentuan model yang direkomendasikan pada panel simulasi per kalimat uji:
    # Sesuai Bab 4.5 Skripsi (hal. 94), indikator "Model Direkomendasikan" / "Terunggul"
    # pada panel simulasi menyoroti model yang menghasilkan skor probabilitas (confidence score)
    # tertinggi untuk sampel kalimat yang sedang diuji. Jika confidence identik, digunakan
    # latensi terendah (dan tie-breaker default IndoBERTweet).
    base_prob = max(base_result["probabilities"].values())
    tweet_prob = max(tweet_result["probabilities"].values())

    if base_prob > tweet_prob:
        recommended_model = "IndoBERT-Base"
    elif tweet_prob > base_prob:
        recommended_model = "IndoBERTweet"
    else:
        recommended_model = (
            "IndoBERT-Base"
            if base_result["latencyMs"] < tweet_result["latencyMs"]
            else "IndoBERTweet"
        )

    return {
        "inputText": req.text,
        "processedText": clean_text,
        "executionOrder": execution_order,
        "firstPersonValidated": is_first_person,
        "hasLexiconKeyword": has_lexicon,
        "indoBertBase": base_result,
        "indoBertweet": tweet_result,
        "recommendedModel": recommended_model,
        "analysisNote": analysis_note
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
