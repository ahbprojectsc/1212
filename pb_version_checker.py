# ╔══════════════════════════════════════════════════════════════════╗
# ║  Point Blank ID — Version Checker  │  BY ZuuXStudio             ║
# ║  Semua library BUILT-IN Python — tanpa pip install apapun       ║
# ╚══════════════════════════════════════════════════════════════════╝
import sys
import os
import re
import threading
import urllib.request
import urllib.error
import winreg
from datetime import datetime
from html.parser import HTMLParser

import tkinter as tk
from tkinter import ttk, messagebox, filedialog

# ── Konstanta Warna & Font ────────────────────────────────────────────────────
BG_DARK   = "#0a0e1a"
BG_CARD   = "#111827"
BG_ACCENT = "#1a2235"
CLR_RED   = "#cc0000"
CLR_RED2  = "#ff2222"
CLR_GOLD  = "#f5a623"
CLR_WHITE = "#ffffff"
CLR_GREY  = "#8892a4"
CLR_GREEN = "#22c55e"
CLR_TEAL  = "#0ea5e9"
CLR_BLUE  = "#3b82f6"

F_SMALL = ("Segoe UI", 9)
F_MAIN  = ("Segoe UI", 10)
F_BOLD  = ("Segoe UI", 10, "bold")
F_MED   = ("Segoe UI", 12, "bold")

URL      = "https://pointblank.id/game/download"
REG_KEY  = r"SOFTWARE\ZuuXStudio\PBVersionChecker"
REG_VAL  = "SavePath"

# ── Registry Helpers ──────────────────────────────────────────────────────────
def reg_get_path() -> str:
    """Baca save path dari Registry. Return string kosong jika belum ada."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_KEY) as k:
            val, _ = winreg.QueryValueEx(k, REG_VAL)
            return val
    except FileNotFoundError:
        return ""
    except Exception:
        return ""

def reg_set_path(path: str):
    """Simpan save path ke Registry."""
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG_KEY) as k:
            winreg.SetValueEx(k, REG_VAL, 0, winreg.REG_SZ, path)
    except Exception as e:
        messagebox.showwarning("Registry", f"Gagal simpan path ke registry:\n{e}")

# ── HTML Parser (ganti BeautifulSoup) ─────────────────────────────────────────
class LinkParser(HTMLParser):
    """Kumpulkan semua href dari tag <a>."""
    def __init__(self):
        super().__init__()
        self.links: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            for attr, val in attrs:
                if attr == "href" and val:
                    self.links.append(val)

# ── HTTP GET Helper ───────────────────────────────────────────────────────────
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "id-ID,id;q=0.9,en;q=0.8",
}

def http_get(url: str, timeout: int = 20) -> str:
    req  = urllib.request.Request(url, headers=_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    # Coba decode charset dari header, fallback utf-8
    ct = resp.headers.get_content_charset() or "utf-8"
    try:
        return raw.decode(ct)
    except Exception:
        return raw.decode("utf-8", errors="replace")

# ── Scraper ───────────────────────────────────────────────────────────────────
def fetch_pb_data() -> dict:
    html = http_get(URL)
    result = {
        "launcher":   {},
        "partial":    {},
        "patches":    [],
        "fetched_at": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
    }

    # Launcher date
    m = re.search(r'Install_POINTBLANK_(\d{4})(\d{2})(\d{2})\.exe', html)
    if m:
        y, mo, d = m.groups()
        result["launcher"]["version_date"] = f"{d}/{mo}/{y}"

    # Partial client
    m = re.search(r'CLIENT Version\s*(PBID[^\n<"]+)', html, re.DOTALL)
    if m:
        result["partial"]["version"] = m.group(1).strip()
    m = re.search(r'Install_Part/(\d{4})(\d{2})(\d{2})/', html)
    if m:
        y, mo, d = m.groups()
        result["partial"]["version_date"] = f"{d}/{mo}/{y}"

    # Manual patches — regex utama
    patch_re = re.compile(
        r'([\d.]+)\s+Manual Patch\s+([\d_]+(?:\s*\(?\w*\)?)?)\s*'
        r'\[LINK 1\]\(([^)]+)\)\s*\[LINK 2\]\(([^)]+)\)',
        re.IGNORECASE
    )
    popup_match = re.search(
        r'MANUAL PATCHS.*?close.*?\n(.*?)(?=##|\Z)',
        html, re.DOTALL | re.IGNORECASE
    )
    search_area = popup_match.group(1) if popup_match else html

    seen: set[str] = set()
    for m in patch_re.finditer(search_area):
        date, name, l1, l2 = m.group(1), m.group(2).strip(), m.group(3), m.group(4)
        if name in seen:
            continue
        seen.add(name)
        pos  = m.start()
        snip = html[max(0, pos-200):pos+200]
        sz_m = re.search(r'([\d,]+\s*MB)', snip)
        result["patches"].append({
            "name":  "Manual Patch " + name,
            "date":  date,
            "size":  sz_m.group(1) if sz_m else "—",
            "link1": l1.strip(),
            "link2": l2.strip(),
        })

    # Fallback: parse dari <a href>
    if not result["patches"]:
        parser = LinkParser()
        parser.feed(html)
        links = [l for l in parser.links if "LiveManualPatch" in l]
        seen2: set[str] = set()
        i = 0
        while i < len(links):
            l1 = links[i]
            l2 = links[i+1] if i+1 < len(links) else l1
            fname = re.search(r'Pointblank_(\d{4})(\d{2})(\d{2})_(\d+)\.zip', l1)
            if fname and l1 not in seen2:
                seen2.add(l1)
                y, mo, d, part = fname.groups()
                name = f"{y}_{mo}_{d}"
                if int(part) > 1:
                    name += f" (Part {part})"
                result["patches"].append({
                    "name":  "Manual Patch " + name,
                    "date":  f"{d}.{mo}.{y}",
                    "size":  "—",
                    "link1": l1,
                    "link2": l2,
                })
            i += 2

    return result

# ── Download dengan Progress ───────────────────────────────────────────────────
def download_file(url: str, dest_dir: str,
                  progress_cb,   # (downloaded_bytes, total_bytes)
                  done_cb,       # (filepath) on success
                  error_cb):     # (msg) on error
    """Download url → dest_dir, panggil callback di thread ini."""
    try:
        filename  = url.split("/")[-1].split("?")[0] or "download.zip"
        filepath  = os.path.join(dest_dir, filename)
        req       = urllib.request.Request(url, headers=_HEADERS)
        chunk     = 65536  # 64 KB
        downloaded = 0

        with urllib.request.urlopen(req, timeout=60) as resp:
            total_raw = resp.headers.get("Content-Length")
            total     = int(total_raw) if total_raw else -1
            with open(filepath, "wb") as f:
                while True:
                    buf = resp.read(chunk)
                    if not buf:
                        break
                    f.write(buf)
                    downloaded += len(buf)
                    progress_cb(downloaded, total)

        done_cb(filepath)
    except Exception as e:
        error_cb(str(e))

# ── Download Dialog ────────────────────────────────────────────────────────────
class DownloadDialog(tk.Toplevel):
    def __init__(self, parent, patch: dict, save_dir: str):
        super().__init__(parent)
        self.title("Download Patch")
        self.geometry("480x220")
        self.resizable(False, False)
        self.configure(bg=BG_DARK)
        self.grab_set()

        self._cancelled = False
        self._patch     = patch
        self._save_dir  = save_dir

        # ── UI ────────────────────────────────────────────────────────────────
        tk.Label(self, text="📥 Download Manual Patch", font=F_MED,
                 fg=CLR_GOLD, bg=BG_DARK).pack(pady=(18, 4))
        tk.Label(self, text=patch["name"], font=F_BOLD,
                 fg=CLR_WHITE, bg=BG_DARK).pack()
        tk.Label(self, text=f"Ukuran: {patch['size']}  |  Simpan ke: {save_dir}",
                 font=F_SMALL, fg=CLR_GREY, bg=BG_DARK,
                 wraplength=440).pack(pady=(2, 10))

        self._var_status = tk.StringVar(value="Memulai download…")
        tk.Label(self, textvariable=self._var_status, font=F_SMALL,
                 fg=CLR_TEAL, bg=BG_DARK).pack()

        pf = tk.Frame(self, bg=BG_DARK, padx=30)
        pf.pack(fill="x", pady=8)
        self._pbar = ttk.Progressbar(pf, mode="determinate", length=420)
        self._pbar.pack(fill="x")
        self._var_pct = tk.StringVar(value="0 %")
        tk.Label(self, textvariable=self._var_pct, font=F_SMALL,
                 fg=CLR_WHITE, bg=BG_DARK).pack()

        self._btn_cancel = tk.Button(
            self, text="Batalkan", command=self._cancel,
            font=F_SMALL, bg=BG_ACCENT, fg=CLR_GREY,
            relief="flat", padx=14, pady=6, cursor="hand2"
        )
        self._btn_cancel.pack(pady=(6, 0))

        # ── Pilih link ────────────────────────────────────────────────────────
        url = patch.get("link1") or patch.get("link2") or ""
        threading.Thread(
            target=download_file,
            args=(url, save_dir, self._on_progress, self._on_done, self._on_error),
            daemon=True
        ).start()

    def _on_progress(self, downloaded: int, total: int):
        if self._cancelled:
            raise InterruptedError("Download dibatalkan")
        def _upd():
            if total > 0:
                pct = min(100, downloaded * 100 // total)
                self._pbar["value"] = pct
                self._var_pct.set(f"{pct} %  ({_fmt_bytes(downloaded)} / {_fmt_bytes(total)})")
            else:
                self._pbar.configure(mode="indeterminate")
                self._pbar.start(10)
                self._var_pct.set(f"{_fmt_bytes(downloaded)} diunduh…")
            self._var_status.set("Mengunduh… harap tunggu")
        self.after(0, _upd)

    def _on_done(self, filepath: str):
        def _upd():
            self._pbar["value"] = 100
            self._var_pct.set("100 %")
            self._var_status.set(f"✅ Selesai! Disimpan: {filepath}")
            self._btn_cancel.config(text="Tutup", command=self.destroy,
                                    fg=CLR_GREEN)
        self.after(0, _upd)

    def _on_error(self, msg: str):
        def _upd():
            self._var_status.set(f"❌ Gagal: {msg}")
            self._btn_cancel.config(text="Tutup", command=self.destroy,
                                    fg=CLR_RED2)
            messagebox.showerror("Download Gagal",
                                 f"Tidak dapat mengunduh file.\n\nDetail:\n{msg}",
                                 parent=self)
        self.after(0, _upd)

    def _cancel(self):
        self._cancelled = True
        self.destroy()

def _fmt_bytes(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    elif n < 1024**2:
        return f"{n/1024:.1f} KB"
    elif n < 1024**3:
        return f"{n/1024**2:.1f} MB"
    return f"{n/1024**3:.2f} GB"

# ── Main App ───────────────────────────────────────────────────────────────────
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Point Blank ID — BY ZuuXStudio")
        self.geometry("900x720")
        self.minsize(760, 580)
        self.configure(bg=BG_DARK)
        self.resizable(True, True)

        # Coba set ikon jika ada (untuk .exe hasil compile)
        try:
            if getattr(sys, "frozen", False):
                base = sys._MEIPASS  # type: ignore
            else:
                base = os.path.dirname(os.path.abspath(__file__))
            ico = os.path.join(base, "pb_icon.ico")
            if os.path.exists(ico):
                self.iconbitmap(ico)
        except Exception:
            pass

        self._all_patches: list[dict] = []
        self._save_path = reg_get_path() or os.path.expanduser("~/Downloads")
        if not os.path.isdir(self._save_path):
            self._save_path = os.path.expanduser("~/Downloads")

        self._build_ui()
        self.after(300, self._auto_refresh)

    # ── Build UI ──────────────────────────────────────────────────────────────
    def _build_ui(self):
        # ── Header ────────────────────────────────────────────────────────────
        hdr    = tk.Frame(self, bg=CLR_RED)
        hdr.pack(fill="x")
        hdr_in = tk.Frame(hdr, bg=CLR_RED, padx=20, pady=14)
        hdr_in.pack(fill="x")
        tk.Label(hdr_in, text="● POINT BLANK ID", font=("Segoe UI", 18, "bold"),
                 fg=CLR_WHITE, bg=CLR_RED).pack(side="left")
        tk.Label(hdr_in, text="Version Checker", font=("Segoe UI", 11),
                 fg="#ffaaaa", bg=CLR_RED).pack(side="left", padx=(8, 0), pady=(4, 0))
        tk.Label(hdr_in, text="BY ZuuXStudio", font=("Segoe UI", 9, "bold"),
                 fg=CLR_GOLD, bg=CLR_RED).pack(side="left", padx=(10, 0), pady=(6, 0))

        # ── Status bar ────────────────────────────────────────────────────────
        self._var_status = tk.StringVar(value="Klik 'Cek Sekarang' untuk mengambil data…")
        self._var_time   = tk.StringVar(value="")
        sbar = tk.Frame(self, bg=BG_ACCENT, padx=16, pady=6)
        sbar.pack(fill="x")
        tk.Label(sbar, textvariable=self._var_status, font=F_SMALL,
                 fg=CLR_GREY, bg=BG_ACCENT, anchor="w").pack(side="left")
        tk.Label(sbar, textvariable=self._var_time, font=F_SMALL,
                 fg=CLR_GREY, bg=BG_ACCENT, anchor="e").pack(side="right")

        # ── Save Path Bar ─────────────────────────────────────────────────────
        pbar = tk.Frame(self, bg=BG_CARD, padx=16, pady=8)
        pbar.pack(fill="x")
        tk.Label(pbar, text="📁 Folder Simpan:", font=F_SMALL,
                 fg=CLR_GOLD, bg=BG_CARD).pack(side="left")
        self._var_path = tk.StringVar(value=self._save_path)
        path_entry = tk.Entry(
            pbar, textvariable=self._var_path, font=F_SMALL,
            bg=BG_ACCENT, fg=CLR_WHITE, insertbackground=CLR_WHITE,
            relief="flat", highlightthickness=1, highlightbackground=CLR_GREY,
            width=52
        )
        path_entry.pack(side="left", padx=8, ipady=4)
        self._var_path.trace_add("write", self._on_path_typed)

        tk.Button(
            pbar, text="Change Path", command=self._browse_path,
            font=F_SMALL, bg=CLR_BLUE, fg=CLR_WHITE,
            activebackground="#2563eb", activeforeground=CLR_WHITE,
            relief="flat", padx=10, pady=4, cursor="hand2", bd=0
        ).pack(side="left")

        # ── Main area ─────────────────────────────────────────────────────────
        main = tk.Frame(self, bg=BG_DARK, padx=16, pady=12)
        main.pack(fill="both", expand=True)

        # Info cards
        row = tk.Frame(main, bg=BG_DARK)
        row.pack(fill="x", pady=(0, 12))
        self._card_launcher = self._make_card(row, "LAUNCHER",       "—", "—", CLR_RED)
        self._card_launcher.pack(side="left", fill="both", expand=True, padx=(0, 6))
        self._card_partial  = self._make_card(row, "PARTIAL CLIENT", "—", "—", CLR_TEAL)
        self._card_partial.pack(side="left",  fill="both", expand=True, padx=(0, 6))
        self._card_patch    = self._make_card(row, "PATCH TERBARU",  "—", "—", CLR_GOLD)
        self._card_patch.pack(side="left",    fill="both", expand=True)

        # Patch list header
        lhdr = tk.Frame(main, bg=BG_DARK)
        lhdr.pack(fill="x", pady=(0, 4))
        tk.Label(lhdr, text="DAFTAR MANUAL PATCH", font=F_MED,
                 fg=CLR_GOLD, bg=BG_DARK).pack(side="left")
        self._lbl_count = tk.Label(lhdr, text="", font=F_SMALL, fg=CLR_GREY, bg=BG_DARK)
        self._lbl_count.pack(side="left", padx=8)

        # Search
        sf = tk.Frame(main, bg=BG_DARK)
        sf.pack(fill="x", pady=(0, 6))
        tk.Label(sf, text="🔍 Cari:", font=F_SMALL, fg=CLR_GREY, bg=BG_DARK).pack(side="left")
        self._var_search = tk.StringVar()
        self._var_search.trace_add("write", self._on_search)
        tk.Entry(sf, textvariable=self._var_search, font=F_SMALL,
                 bg=BG_CARD, fg=CLR_WHITE, insertbackground=CLR_WHITE,
                 relief="flat", highlightthickness=1,
                 highlightbackground=CLR_GREY, width=26
                 ).pack(side="left", padx=6, ipady=4)

        # Treeview
        tf = tk.Frame(main, bg=BG_DARK)
        tf.pack(fill="both", expand=True)

        cols = ("no", "patch", "tanggal", "ukuran", "link1", "link2")
        self._tree = ttk.Treeview(tf, columns=cols, show="headings", selectmode="browse")

        sty = ttk.Style(self)
        sty.theme_use("clam")
        sty.configure("Treeview",
                       background=BG_CARD, foreground=CLR_WHITE,
                       rowheight=28, fieldbackground=BG_CARD,
                       font=F_SMALL, borderwidth=0)
        sty.configure("Treeview.Heading",
                       background=BG_ACCENT, foreground=CLR_GOLD,
                       font=F_BOLD, relief="flat")
        sty.map("Treeview",         background=[("selected", CLR_RED)])
        sty.map("Treeview.Heading", background=[("active",   CLR_RED)])

        hdrs = [
            ("no",      "No",            40,  "center"),
            ("patch",   "Nama Patch",    220, "w"),
            ("tanggal", "Tanggal",       110, "center"),
            ("ukuran",  "Ukuran",        80,  "center"),
            ("link1",   "⬇ Download 1",  130, "center"),
            ("link2",   "⬇ Download 2",  130, "center"),
        ]
        for col, text, width, anchor in hdrs:
            self._tree.heading(col, text=text)
            self._tree.column(col, width=width, anchor=anchor,
                              stretch=(col == "patch"))

        sb = ttk.Scrollbar(tf, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self._tree.pack(fill="both", expand=True)

        self._tree.tag_configure("top",  background="#1a1200")
        self._tree.tag_configure("even", background=BG_CARD)
        self._tree.tag_configure("odd",  background="#0d1420")

        self._tree.bind("<Double-1>",       self._on_double_click)
        self._tree.bind("<ButtonRelease-1>", self._on_click)

        # ── Buttons ───────────────────────────────────────────────────────────
        br = tk.Frame(main, bg=BG_DARK, pady=10)
        br.pack(fill="x")

        self._btn_refresh = tk.Button(
            br, text="  ↻ CEK SEKARANG", command=self._start_refresh,
            font=F_BOLD, bg=CLR_RED, fg=CLR_WHITE,
            activebackground=CLR_RED2, activeforeground=CLR_WHITE,
            relief="flat", padx=18, pady=8, cursor="hand2", bd=0
        )
        self._btn_refresh.pack(side="left", padx=(0, 8))

        # Progress bar refresh (sembunyikan dulu)
        self._refresh_pbar = ttk.Progressbar(br, mode="indeterminate", length=120)

        self._btn_dl = tk.Button(
            br, text="  ⬇ Download Patch",
            command=self._download_selected,
            font=F_BOLD, bg=CLR_GREEN, fg=BG_DARK,
            activebackground="#16a34a", activeforeground=BG_DARK,
            relief="flat", padx=14, pady=8, cursor="hand2", bd=0,
            state="disabled"
        )
        self._btn_dl.pack(side="left", padx=(0, 8))

        tk.Label(br, text="Double-klik baris untuk download langsung",
                 font=("Segoe UI", 8), fg=CLR_GREY, bg=BG_DARK
                 ).pack(side="right", padx=4)

    # ── Card helper ───────────────────────────────────────────────────────────
    def _make_card(self, parent, title, value, sub, accent):
        card = tk.Frame(parent, bg=BG_CARD, highlightthickness=2,
                        highlightbackground=accent)
        tk.Frame(card, bg=accent, height=3).pack(fill="x")
        inner = tk.Frame(card, bg=BG_CARD, padx=14, pady=10)
        inner.pack(fill="both", expand=True)
        tk.Label(inner, text=title, font=("Segoe UI", 8, "bold"),
                 fg=accent, bg=BG_CARD).pack(anchor="w")
        card._val = tk.Label(inner, text=value,
                             font=("Segoe UI", 13, "bold"),
                             fg=CLR_WHITE, bg=BG_CARD,
                             wraplength=200, justify="left")
        card._val.pack(anchor="w", pady=(2, 0))
        card._sub = tk.Label(inner, text=sub, font=F_SMALL,
                             fg=CLR_GREY, bg=BG_CARD)
        card._sub.pack(anchor="w")
        return card

    def _update_card(self, card, value, sub):
        card._val.config(text=value)
        card._sub.config(text=sub)

    # ── Path management ───────────────────────────────────────────────────────
    def _browse_path(self):
        d = filedialog.askdirectory(
            title="Pilih folder untuk menyimpan file download",
            initialdir=self._save_path
        )
        if d:
            self._save_path = d
            self._var_path.set(d)
            reg_set_path(d)
            self._var_status.set(f"✅ Folder simpan diubah: {d}")

    def _on_path_typed(self, *_):
        """Simpan ke registry saat user mengetik langsung di entry."""
        val = self._var_path.get().strip()
        if os.path.isdir(val):
            self._save_path = val
            reg_set_path(val)

    # ── Data fetching ─────────────────────────────────────────────────────────
    def _auto_refresh(self):
        self._start_refresh()

    def _start_refresh(self):
        self._btn_refresh.config(state="disabled", text="  Mengambil data…")
        self._refresh_pbar.pack(side="left", padx=(0, 8))
        self._refresh_pbar.start(12)
        self._var_status.set("Menghubungi server pointblank.id …")
        threading.Thread(target=self._do_fetch, daemon=True).start()

    def _do_fetch(self):
        try:
            data = fetch_pb_data()
            self.after(0, lambda: self._on_success(data))
        except Exception as e:
            self.after(0, lambda: self._on_error(str(e)))

    def _on_success(self, data: dict):
        self._refresh_pbar.stop()
        self._refresh_pbar.pack_forget()
        self._btn_refresh.config(state="normal", text="  ↻ CEK SEKARANG")
        self._var_status.set("✅ Data berhasil diambil dari pointblank.id")
        self._var_time.set(f"Update: {data['fetched_at']}")

        ld = data["launcher"].get("version_date", "—")
        self._update_card(self._card_launcher, "Z-Launcher",
                          f"Update: {ld}" if ld != "—" else "—")

        pver  = data["partial"].get("version", "PBID Beyond Limit")
        pdate = data["partial"].get("version_date", "—")
        self._update_card(self._card_partial, pver,
                          f"Build: {pdate}" if pdate != "—" else "—")

        patches = data["patches"]
        if patches:
            top = patches[0]
            self._update_card(self._card_patch,
                              top["name"].replace("Manual Patch ", "Patch "),
                              f"Tanggal: {top['date']}  |  {top['size']}")

        self._all_patches = patches
        self._fill_tree(patches)

    def _on_error(self, err: str):
        self._refresh_pbar.stop()
        self._refresh_pbar.pack_forget()
        self._btn_refresh.config(state="normal", text="  ↻ CEK SEKARANG")
        self._var_status.set(f"❌ Gagal mengambil data: {err}")
        messagebox.showerror(
            "Gagal Terhubung",
            f"Tidak dapat mengambil data dari pointblank.id\n\n"
            f"Pastikan koneksi internet aktif.\n\nDetail:\n{err}"
        )

    # ── Tree helpers ──────────────────────────────────────────────────────────
    def _fill_tree(self, patches: list):
        for row in self._tree.get_children():
            self._tree.delete(row)
        self._lbl_count.config(text=f"({len(patches)} patch)")
        for i, p in enumerate(patches):
            tag = "top" if i == 0 else ("even" if i % 2 == 0 else "odd")
            self._tree.insert("", "end", iid=str(i), tags=(tag,), values=(
                i + 1,
                p["name"],
                p["date"],
                p["size"],
                "⬇ Download 1",
                "⬇ Download 2",
            ))
        if patches:
            self._tree.selection_set("0")
            self._btn_dl.config(state="normal")

    def _current_patches(self) -> list:
        q = self._var_search.get().lower().strip()
        if not q:
            return self._all_patches
        return [p for p in self._all_patches
                if q in p["name"].lower() or q in p["date"].lower()]

    def _on_search(self, *_):
        self._fill_tree(self._current_patches())

    def _on_click(self, _event):
        if self._tree.selection():
            self._btn_dl.config(state="normal")

    def _on_double_click(self, event):
        col  = self._tree.identify_column(event.x)
        item = self._tree.identify_row(event.y)
        if not item:
            return
        patches = self._current_patches()
        idx = int(item)
        if idx >= len(patches):
            return
        p = patches[idx]
        # Klik kolom link2 (#6) → link2, sisanya link1
        patch_copy = dict(p)
        if col == "#6":
            patch_copy["link1"] = p["link2"]
        self._do_download(patch_copy)

    def _download_selected(self):
        sel = self._tree.selection()
        if not sel:
            return
        patches = self._current_patches()
        idx = int(sel[0])
        if idx >= len(patches):
            return
        self._do_download(patches[idx])

    def _do_download(self, patch: dict):
        save_dir = self._save_path
        if not os.path.isdir(save_dir):
            try:
                os.makedirs(save_dir, exist_ok=True)
            except Exception as e:
                messagebox.showerror("Folder Tidak Valid",
                                     f"Folder tidak bisa dibuat:\n{save_dir}\n\n{e}")
                return
        DownloadDialog(self, patch, save_dir)

# ── Entry point ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = App()
    app.mainloop()
