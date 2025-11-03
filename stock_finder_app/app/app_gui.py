from __future__ import annotations
import logging
from logging.handlers import RotatingFileHandler
import tkinter as tk
from tkinter import ttk
import ttkbootstrap as tb
import sys
from pathlib import Path

from .config import LOG_DIR, APP_NAME, CACHE_DIR
from .sheets_client import download_target_csv
from .parser import find_stock
from .store_contacts import CONTACTS, normalize_store_name
from .feedback import send_feedback


# -----------------------------
# LOGGING
# -----------------------------
def setup_logging():
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_path = LOG_DIR / "app.log"

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    fh = RotatingFileHandler(log_path, maxBytes=1_000_000, backupCount=5, encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    root.addHandler(fh)


# -----------------------------
# Resource path (PyInstaller safe)
# -----------------------------
def resource_path(rel: str) -> Path:
    if hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / rel
    return Path(rel).resolve()


# -----------------------------
# MAIN UI
# -----------------------------
def main():
    setup_logging()

    root = tb.Window(themename="darkly")
    root.title(APP_NAME)
    root.geometry("980x560")
    style = tb.Style()

    # ---------- ICON ----------
    try:
        root.iconbitmap(default=str(resource_path("app_icon_samsung_demo.ico")))
    except Exception:
        pass

    # --------------------------
    # Top controls
    # --------------------------
    top = ttk.Frame(root, padding=8)
    top.pack(fill="x")

    ttk.Label(top, text="Артикул:").grid(row=0, column=0, sticky="w")
    ent_article = ttk.Entry(top, width=36)
    ent_article.grid(row=0, column=1, sticky="we", padx=(6, 6))

    def paste_article():
        try:
            txt = root.clipboard_get()
            ent_article.delete(0, "end")
            ent_article.insert(0, txt.strip())
        except Exception:
            pass

    ttk.Button(top, text="Вставить из буфера", command=paste_article).grid(row=0, column=2, padx=(0, 6))

    ttk.Label(top, text="Город (необяз.):").grid(row=0, column=3, sticky="w")
    ent_city = ttk.Entry(top, width=24)
    ent_city.grid(row=0, column=4, sticky="we", padx=(6, 6))

    btn_search = ttk.Button(top, text="Проверить")
    btn_search.grid(row=0, column=5, padx=(0, 6))

    btn_copy_all = ttk.Button(top, text="Скопировать всё")
    btn_copy_all.grid(row=0, column=6, padx=(0, 6))

    btn_refresh = ttk.Button(top, text="Обновить данные")
    btn_refresh.grid(row=0, column=7, padx=(0, 6))


    # ---------- THEME BUTTON ----------
    theme_state = {"dark": True}

    def toggle_theme():
        theme_state["dark"] = not theme_state["dark"]
        style.theme_use("darkly" if theme_state["dark"] else "flatly")
        btn_theme.config(text="Тёмная" if theme_state["dark"] else "Светлая")

    btn_theme = ttk.Button(top, text="Тёмная", command=toggle_theme)
    btn_theme.grid(row=0, column=8)

    for col in (1, 4):
        top.columnconfigure(col, weight=1)

    # --------------------------
    # Results table
    # --------------------------
    cols = ("city", "store", "phone", "addr", "qty")
    tree = ttk.Treeview(root, columns=cols, show="headings", height=16)
    tree.pack(fill="both", expand=True, padx=8, pady=(0, 6))

    tree.heading("city", text="Город")
    tree.heading("store", text="Магазин")
    tree.heading("phone", text="Номер")
    tree.heading("addr", text="Адрес")
    tree.heading("qty", text="Есть (шт)")

    tree.column("city", width=130, anchor="w")
    tree.column("store", width=220, anchor="w")
    tree.column("phone", width=150, anchor="w")
    tree.column("addr", width=380, anchor="w")
    tree.column("qty", width=90, anchor="center")

    # Right click menu
    menu = tk.Menu(root, tearoff=0)

    def copy_selected(col_key: str):
        sel = tree.selection()
        if not sel:
            return
        values = tree.item(sel[0], "values")
        idx = cols.index(col_key)
        val = values[idx] if idx < len(values) else ""
        root.clipboard_clear()
        root.clipboard_append(val)

    menu.add_command(label="Скопировать номер", command=lambda: copy_selected("phone"))
    menu.add_command(label="Скопировать адрес", command=lambda: copy_selected("addr"))

    def popup(e):
        try:
            menu.tk_popup(e.x_root, e.y_root)
        finally:
            menu.grab_release()

    tree.bind("<Button-3>", popup)

    # --------------------------
    # Feedback (Telegram)
    # --------------------------
    fb_frame = ttk.Frame(root, padding=8)
    fb_visible = tk.BooleanVar(value=False)

    def toggle_feedback():
        if fb_visible.get():
            fb_frame.pack_forget()
            fb_visible.set(False)
            btn_fb.config(text="Обратная связь")
        else:
            fb_frame.pack(fill="x", padx=8, pady=(0, 8))
            fb_visible.set(True)
            btn_fb.config(text="Скрыть обратную связь")

    btn_fb = ttk.Button(root, text="Обратная связь", command=toggle_feedback)
    btn_fb.pack(anchor="e", padx=8, pady=(0, 6))

    ttk.Label(fb_frame, text="Напишите сообщение:").pack(anchor="w")
    txt_fb = tk.Text(fb_frame, height=4, wrap="word")
    txt_fb.pack(fill="x")
    lbl_fb = ttk.Label(fb_frame, text="")
    lbl_fb.pack(anchor="w", pady=(4, 0))

    BOT_TOKEN = "6614384979:AAE3e5rKUK6Ouhehgsj6NFEBYTa7xMHRPyM"
    CHAT_ID = "983649399"

    def send_fb():
        msg = txt_fb.get("1.0", "end").strip()
        if not msg:
            lbl_fb.config(text="Пустое сообщение.")
            return
        ok, err = send_feedback(BOT_TOKEN, CHAT_ID, msg)
        if ok:
            lbl_fb.config(text="Отправлено.")
            txt_fb.delete("1.0", "end")
        else:
            lbl_fb.config(text=f"Ошибка: {err}")

    ttk.Button(fb_frame, text="Отправить", command=send_fb).pack(anchor="e", pady=(6, 0))

    # --------------------------
    # Logic
    # --------------------------
    def render_rows(rows):
        tree.delete(*tree.get_children())
        for city, store, qty in rows:
            info = CONTACTS.get((city, normalize_store_name(store)), {})
            phone = info.get("phone", "")
            addr = info.get("address", "")
            tree.insert("", "end", values=(city, store, phone, addr, qty))

    def do_search(*_):
        article = ent_article.get().strip()
        city = ent_city.get().strip() or None
        tree.delete(*tree.get_children())
        if not article:
            return
        try:
            df = download_target_csv()
            rows = find_stock(df, article, city)
            render_rows(rows)
        except Exception as e:
            tree.insert("", "end", values=("Ошибка", str(e), "", "", ""))

    def copy_all():
        rows = []
        for iid in tree.get_children():
            v = tree.item(iid, "values")
            rows.append(f"{v[0]} {v[1]} — номер: {v[2] or '(нет данных)'}, адрес: {v[3] or '(нет данных)'}, есть: {v[4]}")
        txt = "\n".join(rows)
        root.clipboard_clear()
        root.clipboard_append(txt)

    def refresh_data():
        try:
            for p in CACHE_DIR.glob("sheet_*.csv"):
                p.unlink(missing_ok=True)
        except Exception:
            pass
        do_search()

    # Bind buttons
    btn_search.config(command=do_search)
    btn_copy_all.config(command=copy_all)
    btn_refresh.config(command=refresh_data)
    ent_article.bind("<Return>", do_search)
    ent_city.bind("<Return>", do_search)

    root.mainloop()


if __name__ == "__main__":
    main()
