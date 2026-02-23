# 🤖 Janitor AI → Puter.js Proxy

Proxy server OpenAI-compatible yang mem-forward request dari **Janitor AI Custom API** ke **Puter.js** (LLM gratis: DeepSeek R1, GPT-4o, Llama, dll).

```
Janitor AI ──► Proxy Server (FastAPI) ──► Puter.js ──► LLM Gratis
```

---

## 🚀 Deploy Gratis

### Option A: Railway

1. Fork repo ini ke GitHub kamu
2. Buka [railway.app](https://railway.app) → **New Project** → **Deploy from GitHub Repo**
3. Pilih repo ini
4. Di tab **Variables**, tambahkan:
   ```
   API_KEYS=api-key-rahasia-kamu
   DEFAULT_MODEL=gpt-4o-mini
   ```
5. Tunggu deploy selesai → salin URL public-nya

### Option B: Render

1. Fork repo ini ke GitHub kamu
2. Buka [render.com](https://render.com) → **New** → **Web Service**
3. Connect repo ini
4. Render akan otomatis detect `render.yaml`
5. Di **Environment Variables**, tambahkan `API_KEYS`
6. Deploy dan salin URL-nya

---

## ⚙️ Setup di Janitor AI

1. Buka **Janitor AI** → Settings → **API Settings**
2. Pilih **Custom (OpenAI Compatible)**
3. Isi:
   - **API Endpoint / Base URL**: `https://URL-DEPLOY-KAMU.railway.app/v1`
   - **API Key**: api key yang kamu set di `API_KEYS`
   - **Model**: pilih salah satu dari daftar di bawah

---

## 🎯 Model yang Tersedia

| Alias (untuk Janitor AI) | Model Asli (Puter.js) | Gratis? |
|---|---|---|
| `deepseek-r1` | deepseek/deepseek-r1-0528:free | ✅ |
| `gpt-4o-mini` | gpt-4o-mini | ✅ |
| `gpt-4o` | gpt-4o | ✅ |
| `llama-3.1-8b` | meta-llama/llama-3.1-8b-instruct:free | ✅ |
| `llama-3.3-70b` | meta-llama/llama-3.3-70b-instruct:free | ✅ |
| `gemini-flash` | google/gemini-2.0-flash-exp:free | ✅ |
| `claude-3-haiku` | claude-3-haiku-20240307 | ✅ |
| `gpt-4-turbo` | gpt-4-turbo | ✅ |

> Semua model diakses melalui Puter.js dengan sistem User-Pays. Model bertanda ✅ tersedia gratis dengan kuota harian.

---

## 🔐 Auth API Key

Proxy ini menggunakan Bearer Token auth yang kompatibel dengan format OpenAI.

- Set `API_KEYS` di environment variable dengan satu atau lebih key dipisah koma:
  ```
  API_KEYS=key-rahasia-1,key-rahasia-2
  ```
- Jika `API_KEYS` **kosong**, proxy berjalan tanpa auth (tidak disarankan untuk production)
- Di Janitor AI, masukkan key tersebut di field **API Key**

---

## 🧪 Test Lokal

```bash
# Clone & setup
git clone https://github.com/USERNAME/janitor-puter-proxy
cd janitor-puter-proxy
pip install -r requirements.txt

# Buat file .env
cp .env.example .env
# Edit .env sesuai kebutuhan

# Jalankan
uvicorn main:app --reload --port 8000
```

Test dengan curl:
```bash
curl http://localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer api-key-rahasia-kamu" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "deepseek-r1",
    "messages": [{"role": "user", "content": "Halo!"}]
  }'
```

List model:
```bash
curl http://localhost:8000/v1/models \
  -H "Authorization: Bearer api-key-rahasia-kamu"
```

---

## 📁 Struktur Project

```
janitor-puter-proxy/
├── main.py           # FastAPI app utama
├── requirements.txt  # Dependencies Python
├── Procfile          # Untuk Railway/Heroku
├── railway.toml      # Config Railway
├── render.yaml       # Config Render
├── .env.example      # Contoh environment variables
├── .gitignore
└── README.md
```

---

## ⚠️ Catatan Penting

- Proxy ini bergantung pada **Puter.js API** yang bersifat gratis namun tidak resmi/publik — dapat berubah sewaktu-waktu
- Jangan commit file `.env` ke GitHub
- Untuk production, selalu set `API_KEYS` agar proxy tidak bisa diakses sembarang orang
