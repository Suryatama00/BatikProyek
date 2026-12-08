import io, json
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Penilai Proyek Batik", page_icon="🧵", layout="wide")

ASPEK = ["Konstruksi Goresan Dasar", "Penerapan Refleksi", "Penerapan Dilatasi",
         "Penerapan Rotasi", "Penerapan Translasi", "Kelengkapan Output & Verifikasi Rumus",
         "Orisinalitas, Harmoni Warna & Kerapian (MANUAL)", "Ketepatan Waktu Pengumpulan (MANUAL)"]
BOBOT = [10, 15, 15, 15, 15, 10, 10, 10]

PROMPT = """Kamu membaca lembar kerja proyek batik transformasi geometri (bahasa Indonesia). Ekstrak data SAJA, jangan menilai.
Balas hanya JSON valid:
{"nama":string,"kelas":string,"kurangJelas":boolean,"catatan":string,
"layers":[{"awal":[x,y],"jejak":"lengkung|lurus|titik|translasi|rotasi|lainnya","ujung":[x,y]|null,
"refleksi":{"garis":"sumbu-x|sumbu-y|y=x|y=-x|lain","hasil":[x,y]}|null,
"dilatasi":{"pusat":[x,y],"k":angka,"hasil":[x,y]}|null,
"rotasi":{"pusat":[x,y],"sudut":derajat,"hasil":[x,y]}|null,
"translasi":{"vektor":[tx,ty],"hasil":[x,y]}|null}]}
Aturan: satu objek per layer/goresan. Salin angka persis seperti tertulis siswa (jangan dikoreksi).
Sudut rotasi: positif = berlawanan arah jarum jam, negatif = searah jarum jam (90 derajat searah jarum jam = -90).
Isi null bila bagian itu tidak ada atau dinyatakan tidak diaktifkan. Jika tulisan buram/tidak terbaca,
isi kurangJelas true dan jelaskan di catatan."""

# ---------------- Penghitungan ulang rumus ----------------
def close(a, b):
    try:
        return abs(a[0] - b[0]) <= .06 and abs(a[1] - b[1]) <= .06
    except Exception:
        return False

def f_refleksi(t, p):
    x, y = p
    return {"sumbu-x": [x, -y], "sumbu-y": [-x, y], "y=x": [y, x], "y=-x": [-y, -x]}.get(t.get("garis"))

def f_dilatasi(t, p):
    (cx, cy), k = t["pusat"], t["k"]
    return [cx + k * (p[0] - cx), cy + k * (p[1] - cy)]

def f_rotasi(t, p):
    import math
    (cx, cy), a = t["pusat"], math.radians(t["sudut"])
    dx, dy = p[0] - cx, p[1] - cy
    return [cx + dx * math.cos(a) - dy * math.sin(a), cy + dx * math.sin(a) + dy * math.cos(a)]

def f_translasi(t, p):
    return [p[0] + t["vektor"][0], p[1] + t["vektor"][1]]

STAGE = {  # nama: (no aspek, label, fungsi, apakah aktif)
    "refleksi": (2, "Refleksi", f_refleksi, lambda t: bool(t.get("hasil"))),
    "dilatasi": (3, "Dilatasi", f_dilatasi, lambda t: bool(t.get("hasil")) and t.get("k") != 1),
    "rotasi": (4, "Rotasi", f_rotasi, lambda t: bool(t.get("hasil")) and (t.get("sudut") or 0) % 360 != 0),
    "translasi": (5, "Translasi", f_translasi, lambda t: bool(t.get("hasil")) and any(t.get("vektor") or [0, 0])),
}

def norm(s):
    return "".join(c for c in str(s or "").lower() if c.isalnum())

def evaluasi(d, nama, kelas):
    L = d.get("layers") or []
    n = len(L)
    sk, al, rg = {}, {}, {}
    cnt = {k: dict(a=0, ok=0, bad=[], unk=0) for k in STAGE}
    for i, l in enumerate(L):
        pts = [p for p in (l.get("awal"), l.get("ujung")) if p]
        for k, (_, _, fn, aktif) in STAGE.items():
            t = l.get(k)
            if not t or not aktif(t):
                continue
            c = cnt[k]; c["a"] += 1
            hs = []
            for p in pts:
                try: hs.append(fn(t, p))
                except Exception: hs.append(None)
            if all(h is None for h in hs):
                c["ok"] += 1; c["unk"] += 1
            elif any(close(h, t["hasil"]) for h in hs if h):
                c["ok"] += 1
            else:
                h = next(h for h in hs if h)
                c["bad"].append(f"Layer {i+1} (siswa {t['hasil']}, hitung ulang {[round(v, 2) for v in h]})")
            pts.append(t["hasil"])
    sk[1] = 4 if n >= 3 else 3 if n == 2 else 2 if n == 1 else 1
    al[1] = f"{n} layer terbaca; jejak: {', '.join(str(l.get('jejak') or '?') for l in L)}. {d.get('catatan') or ''}"
    rg[1] = n == 0 or bool(d.get("kurangJelas"))
    for k, (no, lb, _, _) in STAGE.items():
        c = cnt[k]
        sk[no] = 1 if c["a"] == 0 else 2 if c["ok"] == 0 else 4 if (c["ok"] == n and c["a"] == n) else 3
        al[no] = (f"{lb} tidak diterapkan (atau tidak aktif) di layer mana pun." if c["a"] == 0 else
                  f"{lb} aktif di {c['a']} dari {n} layer, benar di {c['ok']}."
                  + (" Salah: " + "; ".join(c["bad"]) + "." if c["bad"] else "")
                  + (f" {c['unk']} tidak bisa diverifikasi otomatis." if c["unk"] else ""))
        rg[no] = c["unk"] > 0 or n < 2
    a, b = norm(d.get("nama")), norm(nama)
    id_ok = bool(a) and (a == b or a in b or b in a) and norm(d.get("kelas")) == norm(kelas)
    lengkap = n > 0 and all((l.get(k) or {}).get("hasil") for l in L for k in STAGE)
    sk[6] = 4 if id_ok and lengkap else 3 if (id_ok or lengkap) else 2 if n > 0 else 1
    al[6] = (f"Identitas di lembar: {d.get('nama') or '?'} / {d.get('kelas') or '?'} "
             + ("(cocok). " if id_ok else "(TIDAK cocok dengan daftar). ")
             + ("Tabel koordinat memuat seluruh layer." if lengkap else "Tabel koordinat belum lengkap di semua layer."))
    rg[6] = not id_ok
    return sk, al, rg

# ---------------- Data & state ----------------
@st.cache_data
def muat_siswa():
    df = pd.read_csv("students.csv", dtype=str)
    return df.to_dict("records")

SISWA = muat_siswa()
sid_of = lambda s: f"{s['kelas']}|{s['nama']}"
if "db" not in st.session_state:
    st.session_state.db = {}
db = st.session_state.db

def rec(sid):
    return db.setdefault(sid, {"sk": {}, "al": {}, "rg": {}, "m": {}, "c": {}, "v": 0})

def total(r, upto):
    return round(sum(r["sk"].get(str(i), 0) / 4 * BOBOT[i - 1] for i in range(1, upto + 1)), 2)

def status(sid):
    r = db.get(sid)
    if not r or not all(r["sk"].get(str(i)) for i in range(1, 7)):
        return "Belum dinilai"
    return "Selesai" if r["sk"].get("7") and r["sk"].get("8") else "Tinggal aspek 7-8"

def secret(k, default=None):
    try:
        return st.secrets[k]
    except Exception:
        return default

# ---------------- Akses (opsional) ----------------
if secret("APP_PASSWORD"):
    if st.text_input("Password", type="password") != secret("APP_PASSWORD"):
        st.stop()

# ---------------- Sidebar ----------------
st.sidebar.title("🧵 Penilai Batik")
kelas_list = sorted({s["kelas"] for s in SISWA})
kelas = st.sidebar.selectbox("Kelas", kelas_list)
daftar = [s for s in SISWA if s["kelas"] == kelas]
ikon = {"Selesai": "✅", "Tinggal aspek 7-8": "🟡", "Belum dinilai": "⚪"}
pilih = st.sidebar.radio("Siswa", daftar, format_func=lambda s: f"{ikon[status(sid_of(s))]} {s['nama']}")
selesai = sum(status(sid_of(s)) == "Selesai" for s in SISWA)
st.sidebar.caption(f"{selesai}/{len(SISWA)} siswa selesai")
st.sidebar.divider()
st.sidebar.download_button("💾 Cadangan nilai (JSON)", json.dumps(db, ensure_ascii=False),
                           "cadangan_nilai_batik.json", "application/json")
up = st.sidebar.file_uploader("Muat cadangan", type="json")
if up and st.sidebar.button("Pulihkan cadangan"):
    db.update(json.load(up))
    for r in db.values(): r["v"] = r.get("v", 0) + 1
    st.rerun()

# ---------------- Halaman utama ----------------
sid = sid_of(pilih); r = rec(sid)
st.header(f"{pilih['nama']} · Kelas {pilih['kelas']}")
files = st.file_uploader("Upload Lembar Kerja (gambar/PDF, boleh beberapa halaman)",
                         type=["png", "jpg", "jpeg", "webp", "pdf"], accept_multiple_files=True, key=f"up_{sid}")
if st.button("▶ Nilai otomatis (Gemini)", type="primary", disabled=not files):
    try:
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=secret("GEMINI_API_KEY"))
        parts = [types.Part.from_bytes(data=f.getvalue(), mime_type=f.type or "image/png") for f in files]
        with st.spinner("Gemini membaca lembar kerja..."):
            resp = client.models.generate_content(
                model=secret("GEMINI_MODEL", "gemini-2.5-flash"), contents=parts + [PROMPT],
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0))
        d = json.loads(resp.text)
        d = d[0] if isinstance(d, list) else d
        sk, al, rg = evaluasi(d, pilih["nama"], pilih["kelas"])
        r["sk"].update({str(k): v for k, v in sk.items()})
        r["al"] = {str(k): v for k, v in al.items()}
        r["rg"] = {str(k): v for k, v in rg.items()}
        r["v"] += 1
        st.rerun()
    except Exception as e:
        st.error(f"Gagal menilai: {e}")

st.markdown("**Aspek 1-6: otomatis (bisa kamu ubah) · Aspek 7-8: isi manual**")
for i in range(1, 9):
    manual = i > 6
    c1, c2, c3 = st.columns([3, 2, 5])
    flag = " ⚠️ perlu dicek" if (not manual and r["rg"].get(str(i)) and r["sk"].get(str(i))) else ""
    c1.markdown(f"**{i}. {ASPEK[i-1]}** ({BOBOT[i-1]}%){flag}")
    cur = r["sk"].get(str(i))
    val = c2.radio(f"skor{i}", [1, 2, 3, 4], index=cur - 1 if cur else None, horizontal=True,
                   label_visibility="collapsed", key=f"w{sid}_{i}_{r['v']}")
    if val:
        r["sk"][str(i)] = val
    if manual:
        r["c"][str(i)] = c3.text_input("Catatan", r["c"].get(str(i), ""), key=f"c{sid}_{i}", label_visibility="collapsed",
                                        placeholder="Catatan (opsional)")
    else:
        c3.caption(r["al"].get(str(i), "Belum dinilai"))

k1, k2 = st.columns(2)
k1.metric("Nilai sementara (aspek 1-6)", f"{total(r, 6)} / 80")
k2.metric("Nilai akhir", f"{total(r, 8)} / 100" if status(sid) == "Selesai" else "- / 100")

# ---------------- Ekspor Excel per kelas ----------------
st.divider(); st.subheader("Ekspor Excel per kelas")
def excel_kelas(k):
    rows = []
    for no, s in enumerate(sorted([s for s in SISWA if s["kelas"] == k], key=lambda s: s["nama"]), 1):
        x = db.get(sid_of(s)) or {"sk": {}, "c": {}}
        ok6 = all(x["sk"].get(str(i)) for i in range(1, 7))
        row = {"No": no, "Nama": s["nama"], "Kelas": k}
        for i in range(1, 9):
            row[f"A{i} {ASPEK[i-1].replace(' (MANUAL)', '')} ({BOBOT[i-1]}%)"] = x["sk"].get(str(i), "")
        row["Nilai Aspek 1-6 (maks 80)"] = total(x, 6) if ok6 else ""
        row["Nilai Akhir (maks 100)"] = total(x, 8) if status(sid_of(s)) == "Selesai" else ""
        row["Status"] = status(sid_of(s))
        row["Catatan 7"] = x["c"].get("7", ""); row["Catatan 8"] = x["c"].get("8", "")
        rows.append(row)
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        pd.DataFrame(rows).to_excel(w, index=False, sheet_name=f"Kelas {k}")
    return buf.getvalue()

cols = st.columns(len(kelas_list))
for col, k in zip(cols, kelas_list):
    col.download_button(f"📥 Kelas {k}", excel_kelas(k), f"Nilai_Batik_Kelas_{k}.xlsx",
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key=f"x{k}")
