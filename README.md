# Analisis Sentimen & Topik Publik — Satu Data Indonesia (SDI)

Pipeline *unsupervised* (`SEED = 42`) untuk menganalisis sikap dan topik percakapan masyarakat terhadap kebijakan **Satu Data Indonesia (SDI)** pada empat platform media sosial (**TikTok**, **YouTube**, **X/Twitter**, dan **Threads**), dilengkapi generator laporan PDF bergaya *Formal Academic* melalui Docker **Stirling-PDF**.

## Struktur Proyek

```text
sdi/
├── data/                   # Dataset mentah CSV (read-only)
├── output/                 # Hasil analisis, grafik PNG, & PDF (di-ignore Git)
├── keywords.json           # Aturan kata kunci relevansi & pengecualian SDI
├── pipeline_sdi.ipynb      # Notebook terpadu (Fase 1, Fase 2, Fase 3)
├── temuan.md               # Ringkasan temuan & analisis untuk laporan
├── build_pdf.py            # Script build PDF (HTML Formal Academic -> Stirling-PDF)
├── pyproject.toml          # Daftar dependensi Python (dikelola via uv)
└── uv.lock                 # Lockfile dependensi
```

## Prasyarat

- **Python >= 3.12** dan **[uv](https://docs.astral.sh/uv/)**
- **Docker** (untuk build PDF menggunakan `stirlingtools/stirling-pdf`)
- *(Opsional)* **Google Colab GPU T4** via `google-colab-cli` jika mesin lokal tidak memiliki GPU NVIDIA

## 1. Setup Environment

Install seluruh dependensi ke `.venv`:

```powershell
uv sync
```

Buat file `.env` di root proyek berisi kunci rahasia 256-bit untuk anonimisasi penulis (`HMAC-SHA256`):

```powershell
uv run python -c "import secrets; open('.env','w').write(f'SDI_ANON_SECRET_KEY={secrets.token_hex(32)}\n')"
```

> Jangan commit `.env` ke Git (sudah terdaftar di `.gitignore`).

## 2. Menjalankan Pipeline Analisis (`pipeline_sdi.ipynb`)

Notebook terpadu menjalankan tiga fase secara berurutan:
- **Fase 1:** Ingesti 3 sumber CSV, cleansing, anonimisasi, filtering relevansi (`keywords.json` + `mDeBERTa-v3-base-mnli-xnli`), dan normalisasi ringan (`basa`).
- **Fase 2:** Deduplikasi akhir & klasifikasi sikap *ensemble* (`mDeBERTa` + `w11wo/indonesian-roberta-base-sentiment-classifier` + deteksi berita & sarkasme).
- **Fase 3:** Topic clustering (`intfloat/multilingual-e5-small` + UMAP + HDBSCAN + c-TF-IDF), evaluasi per platform & sensitivitas video desil, 4 grafik PNG, dan ekspor 80 sampel audit berstrata.

### Opsi A — Lokal (VS Code / Terminal)

- **Interaktif (disarankan di lokal):** Buka `pipeline_sdi.ipynb` di VS Code, pilih kernel `.venv`, lalu klik **Run All**.
- **Headless via terminal:**
  ```powershell
  uv run --with nbconvert jupyter nbconvert --to notebook --execute --inplace pipeline_sdi.ipynb
  ```

### Opsi B — Google Colab GPU T4 (Direkomendasikan jika tanpa GPU lokal)

Jalankan lewat `google-colab-cli` (`uvx`):

```powershell
# 1. Buat sesi GPU T4
uvx --from google-colab-cli colab new -s sdi-t4 --gpu T4

# 2. Upload data/, keywords.json, .env, dan pipeline_sdi.ipynb lalu eksekusi di VM Colab
#    (setelah selesai, unduh folder output/ & pipeline_sdi.ipynb)

# 3. Hentikan sesi agar compute units tidak terpakai
uvx --from google-colab-cli colab stop -s sdi-t4
```

### Output Utama Pipeline (`output/`)

- `output/Dataset_SDI_Relevan.csv` & `output/Dataset_SDI_Final_Preprocessing.csv`
- `output/Dataset_SDI_Sentimen_ZeroShot.csv`
- `output/Topic_Clusters_SDI.csv`, `output/Topic_Summary_SDI.csv`, & `output/Topic_Evaluation_Summary.json`
- `output/Audit_Sampel_Manual.csv` (80 sampel acak berstrata)
- `output/charts/01_distribusi_sikap.png` s.d. `04_sensitivitas_video_desil.png`

## 3. Build Laporan PDF (`temuan.md` → `output/Laporan_Temuan_SDI.pdf`)

Pastikan `temuan.md` serta file di `output/` (`charts/*.png`, `Topic_Summary_SDI.csv`, `Audit_Sampel_Manual.csv`) sudah tersedia, lalu jalankan container Docker **Stirling-PDF** dan panggil `build_pdf.py`:

```powershell
# 1. Jalankan container Stirling-PDF (port lokal 8085)
docker run -d --rm --name stirling-pdf-sdi -p 8085:8080 -e DOCKER_ENABLE_SECURITY=false -e SECURITY_ENABLELOGIN=false stirlingtools/stirling-pdf:latest

# 2. Build PDF (otomatis menyematkan 4 grafik & Lampiran A/B)
uv run --with markdown python build_pdf.py

# 3. Hentikan container setelah selesai
docker stop stirling-pdf-sdi
```

Hasil akhir tersimpan di `output/Laporan_Temuan_SDI.pdf` (A4, margin `3cm 3cm 3cm 4cm`, gaya *Formal Academic* hitam putih).

### Opsi Tambahan `build_pdf.py`

```powershell
# Ubah path input/output atau port Stirling-PDF
uv run --with markdown python build_pdf.py --input temuan.md --output output/Laporan_Temuan_SDI.pdf --url http://localhost:8085

# Cek hasil HTML saja tanpa Docker
uv run --with markdown python build_pdf.py --html-only output/preview.html
```
