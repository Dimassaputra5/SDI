"""Build output/Laporan_Temuan_SDI.pdf dari temuan.md, grafik, & lampiran CSV via Stirling-PDF."""

import argparse
import base64
import html
import re
import subprocess
import tempfile
import time
import unicodedata
from pathlib import Path

import markdown
import pandas as pd

EMOJI_RE = re.compile(
    "[\U00010000-\U0010ffff\u2600-\u27bf\u2300-\u23ff\ufe0f\u200d]+",
    flags=re.UNICODE,
)


def clean_pdf_text(text: str) -> str:
    s = unicodedata.normalize("NFKD", str(text))
    s = EMOJI_RE.sub("", s)
    return re.sub(r"\s+", " ", s).strip()


def truncate_words(text: str, max_chars: int = 140) -> str:
    s = clean_pdf_text(text)
    if len(s) <= max_chars:
        return s
    cut = s[:max_chars].rsplit(" ", 1)[0].rstrip(" ,;:-.")
    return f"{cut}..."


def fmt_dec(val) -> str:
    return f"{float(val):.2f}".replace(".", ",")


def img_tag(path: Path, caption: str) -> str:
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return (
        f'<figure class="chart-fig">'
        f'<img src="data:image/png;base64,{b64}" alt="{html.escape(caption)}" />'
        f'<figcaption>{html.escape(caption)}</figcaption>'
        f'</figure>'
    )


def render_topics_table(csv_path: Path) -> str:
    df = pd.read_csv(csv_path)
    rows = []
    for _, r in df.iterrows():
        rep = html.escape(truncate_words(r.get("rep_comment_1", ""), 145))
        kws = html.escape(", ".join(str(r.get("top_keywords", "")).split(", ")[:6]))
        rows.append(
            f"<tr>"
            f"<td class='num'>T{int(r['topic_id'])}</td>"
            f"<td class='num'>{int(r['size'])} ({fmt_dec(r['pct_corpus'])}%)</td>"
            f"<td>{html.escape(str(r['dominant_stance']))}</td>"
            f"<td>{kws}</td>"
            f"<td>{rep}</td>"
            f"</tr>"
        )
    return (
        "<h2>Lampiran A — Daftar Lengkap 29 Klaster Topik</h2>"
        "<table class='long-table compact-table'>"
        "<thead><tr>"
        "<th style='width:7%'>ID</th>"
        "<th style='width:14%'>Jumlah</th>"
        "<th style='width:13%'>Sikap</th>"
        "<th style='width:26%'>Kata Kunci Utama</th>"
        "<th style='width:40%'>Contoh Komentar Representatif</th>"
        "</tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table>"
    )


def render_audit_table(csv_path: Path) -> str:
    df = pd.read_csv(csv_path)
    rows = []
    for i, (_, r) in enumerate(df.iterrows(), 1):
        txt = html.escape(truncate_words(r.get("comment_text", ""), 125))
        sarc = "Ya" if bool(r.get("has_sarcasm_cue", False)) else "-"
        man_lbl = str(r.get("label_manual_sikap", "") or "").strip()
        man_rel = str(r.get("label_manual_relevansi", "") or "").strip()
        koreksi = (
            f"{html.escape(man_lbl)} (Rel: {'Ya' if man_rel == 'Relevan' else 'Tidak'})"
            if man_lbl
            else ""
        )
        rows.append(
            f"<tr>"
            f"<td class='num'>{i}</td>"
            f"<td>{html.escape(str(r['platform']))}</td>"
            f"<td>{html.escape(str(r['label_sikap']))}</td>"
            f"<td class='num'>{fmt_dec(r['skor_sikap_top1'])}</td>"
            f"<td class='num'>{sarc}</td>"
            f"<td>{txt}</td>"
            f"<td>{koreksi}</td>"
            f"</tr>"
        )
    return (
        "<div class='page-break'></div>"
        "<h2>Lampiran B — Hasil Audit Manual 80 Sampel Berstrata</h2>"
        "<p>Tabel berikut menyajikan hasil verifikasi manual terhadap 80 sampel acak berstrata "
        "(20 data per kategori sikap otomatis). Kolom Koreksi Audit mencantumkan label sikap "
        "hasil pemeriksaan manusia beserta status relevansinya terhadap isu SDI (Rel: Ya/Tidak).</p>"
        "<table class='long-table compact-table'>"
        "<thead><tr>"
        "<th style='width:5%'>No</th>"
        "<th style='width:9%'>Platform</th>"
        "<th style='width:12%'>Otomatis</th>"
        "<th style='width:7%'>Skor</th>"
        "<th style='width:6%'>Sark.</th>"
        "<th style='width:41%'>Cuplikan Komentar</th>"
        "<th style='width:20%'>Koreksi Audit</th>"
        "</tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table>"
    )


def build_html(md_path: Path, topics_csv: Path, audit_csv: Path) -> str:
    md_body = EMOJI_RE.sub("", md_path.read_text(encoding="utf-8"))
    body_html = markdown.markdown(md_body, extensions=["tables", "fenced_code"])

    def _embed_img(m):
        alt, src = m.group(1), m.group(2)
        p = Path(src)
        return img_tag(p, alt) if p.exists() else m.group(0)

    body_html = re.sub(r'<p><img alt="([^"]+)" src="([^"]+)"\s*/?></p>', _embed_img, body_html)

    cover_html = """
<section class="cover">
  <div class="cover-top">TEMUAN HASIL ANALISIS</div>
  <div class="cover-title">ANALISIS SENTIMEN, SIKAP, DAN TOPIK PERCAKAPAN PUBLIK TERHADAP KEBIJAKAN SATU DATA INDONESIA (SDI)</div>
  <div class="cover-rule"></div>
  <div class="cover-meta">
    <p class="no-indent">Sumber Data: Media Sosial TikTok, YouTube, X (Twitter), dan Threads</p>
    <p class="no-indent">Data Teranalisis: 2.188 Data Relevan (dari 3.966 Data Mentah)</p>
    <p class="no-indent">Dilengkapi Audit Manual 80 Sampel Berstrata</p>
    <p class="no-indent">Tahun 2026</p>
  </div>
</section>
"""
    appendix_html = (
        "<h1>LAMPIRAN DATA DAN AUDIT PENDUKUNG</h1>"
        + (render_topics_table(topics_csv) if topics_csv.exists() else "")
        + (render_audit_table(audit_csv) if audit_csv.exists() else "")
    )

    return f"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8" />
<title>Temuan Hasil Analisis — Satu Data Indonesia (SDI)</title>
<style>
  @page {{ size: A4; margin: 3cm 3cm 3cm 4cm; }}
  body {{ font-family: "Times New Roman", "Liberation Serif", "DejaVu Serif", serif; font-size: 12pt; line-height: 1.5; color: #000; background: #fff; text-align: justify; margin: 0; }}
  p {{ text-indent: 1.25cm; margin: 0; }}
  p.no-indent {{ text-indent: 0; }}
  h1 {{ font-size: 14pt; font-weight: bold; text-align: center; text-transform: uppercase; page-break-before: always; margin: 0 0 18pt 0; }}
  h2 {{ font-size: 12pt; font-weight: bold; text-align: left; margin: 14pt 0 6pt 0; page-break-after: avoid; }}
  h3 {{ font-size: 12pt; font-weight: bold; text-align: left; margin: 10pt 0 4pt 0; page-break-after: avoid; }}
  ul, ol {{ margin: 4pt 0 8pt 0; padding-left: 1.25cm; }}
  li {{ margin-bottom: 3pt; }}
  code {{ font-family: "Times New Roman", "Liberation Serif", "DejaVu Serif", serif; font-style: italic; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 11pt; margin: 10pt 0 12pt 0; background: #fff; color: #000; }}
  img {{ max-width: 100%; height: auto; }}
  figure, table {{ break-inside: avoid; }}
  table.long-table {{ break-inside: auto; }}
  thead {{ display: table-header-group; }}
  tr {{ break-inside: avoid; }}
  th, td {{ border: 0.75pt solid #000; padding: 4pt 6pt; vertical-align: top; text-align: left; background: #fff; color: #000; }}
  th {{ font-weight: bold; border-top: 1.25pt solid #000; border-bottom: 1.25pt solid #000; }}
  .num {{ text-align: right; white-space: nowrap; }}
  .compact-table {{ font-size: 8.8pt; line-height: 1.3; }}
  .compact-table th, .compact-table td {{ padding: 3pt 4pt; }}
  .chart-fig {{ margin: 12pt 0 14pt 0; text-align: center; }}
  .chart-fig img {{ max-height: 128mm; }}
  .chart-fig figcaption {{ font-size: 10.5pt; text-align: center; margin-top: 5pt; color: #000; }}
  .page-break {{ page-break-before: always; }}
  .cover {{ text-align: center; padding-top: 4.5cm; }}
  .cover-top {{ font-size: 12pt; font-weight: bold; letter-spacing: 1pt; margin-bottom: 1.5cm; }}
  .cover-title {{ font-size: 16pt; font-weight: bold; line-height: 1.5; text-transform: uppercase; margin: 0 auto 1.2cm auto; }}
  .cover-rule {{ width: 6cm; border-top: 1.5pt solid #000; margin: 0 auto 2cm auto; }}
  .cover-meta {{ font-size: 12pt; line-height: 1.8; text-align: center; }}
</style>
</head>
<body>
{cover_html}
{body_html}
{appendix_html}
</body>
</html>
"""


def convert_via_stirling(html_content: str, out_pdf: Path, url: str) -> None:
    for _ in range(30):
        r = subprocess.run(["curl", "-sf", f"{url}/api/v1/info/status"], capture_output=True, text=True)
        if r.returncode == 0 and "UP" in r.stdout:
            break
        time.sleep(2)
    else:
        raise RuntimeError(f"Stirling-PDF tidak merespons di {url}")

    with tempfile.NamedTemporaryFile(suffix=".html", delete=False, mode="w", encoding="utf-8") as tmp:
        tmp.write(html_content)
        tmp_path = Path(tmp.name)

    try:
        out_pdf.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(
            [
                "curl", "-sS", "-f",
                "-X", "POST", f"{url}/api/v1/convert/html/pdf",
                "-F", f"fileInput=@{tmp_path};type=text/html",
                "-o", str(out_pdf),
            ],
            capture_output=True,
            text=True,
        )
        if r.returncode != 0:
            raise RuntimeError(f"Konversi gagal: {r.stderr.strip()}")
        if not out_pdf.read_bytes().startswith(b"%PDF-"):
            raise RuntimeError("Output bukan file PDF yang valid.")
    finally:
        tmp_path.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build PDF laporan SDI via Stirling-PDF.")
    parser.add_argument("--input", default="temuan.md", help="File Markdown sumber")
    parser.add_argument("--output", default="output/Laporan_Temuan_SDI.pdf", help="Path PDF tujuan")
    parser.add_argument("--url", default="http://localhost:8085", help="Base URL Stirling-PDF")
    parser.add_argument("--html-only", default=None, help="Simpan HTML saja tanpa konversi PDF")
    args = parser.parse_args()

    html_content = build_html(
        Path(args.input),
        Path("output/Topic_Summary_SDI.csv"),
        Path("output/Audit_Sampel_Manual.csv"),
    )
    if args.html_only:
        out_html = Path(args.html_only)
        out_html.write_text(html_content, encoding="utf-8")
        print(f"HTML disimpan ke {out_html} ({out_html.stat().st_size / 1024:.1f} KB)")
        return

    out_pdf = Path(args.output)
    convert_via_stirling(html_content, out_pdf, args.url.rstrip("/"))
    print(f"PDF berhasil dibuat: {out_pdf} ({out_pdf.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
