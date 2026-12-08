# Penilai Proyek Batik Transformasi (Streamlit + Gemini)

1. Buat API key gratis di https://aistudio.google.com/apikey
2. Lokal: `pip install -r requirements.txt`, salin `.streamlit/secrets.toml.example` menjadi `.streamlit/secrets.toml`, isi key, lalu `streamlit run app.py`
3. Deploy: push ke GitHub (disarankan repo PRIVATE karena memuat nama siswa) -> share.streamlit.io -> New app -> pilih repo, file `app.py` -> Advanced settings -> Secrets, tempel isi secrets.toml.example yang sudah diisi.
4. Data nilai hanya tersimpan selama sesi browser. Unduh "Cadangan nilai (JSON)" dan Excel per kelas secara berkala.
