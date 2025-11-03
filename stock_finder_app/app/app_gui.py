from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
import threading
import tkinter as tk
from tkinter import ttk, messagebox
import ttkbootstrap as tb
import sys
from pathlib import Path

from .config import (
    LOG_DIR,
    APP_NAME,
    CACHE_DIR,
    APP_VERSION,
    UPDATE_INFO_URL,
    UPDATES_DIR,
)
from .sheets_client import download_target_csv
from .parser import find_stock
from .store_contacts import CONTACTS, normalize_store_name
from .feedback import send_feedback, get_feedback_replies
from .update import check_for_update, download_update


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

    update_frame = ttk.Frame(root, padding=(8, 0, 8, 6))
    update_frame.pack(fill="x")
    ttk.Label(update_frame, text=f"Версия: {APP_VERSION}").grid(row=0, column=0, sticky="w")
    update_status_var = tk.StringVar(value="")
    ttk.Label(update_frame, textvariable=update_status_var).grid(row=0, column=1, sticky="w", padx=(12, 0))
    btn_update = ttk.Button(update_frame, text="Проверить обновления")
    btn_update.grid(row=0, column=2, sticky="e")
    update_frame.columnconfigure(1, weight=1)

    update_state = {"running": False}

    def finish_update_status(message: str) -> None:
        def _finish():
            update_status_var.set(message)
            btn_update.config(state="normal")
            update_state["running"] = False

        root.after(0, _finish)

    def run_update_check() -> None:
        if update_state["running"]:
            return

        update_state["running"] = True
        btn_update.config(state="disabled")
        update_status_var.set("Проверка обновлений...")

        def worker() -> None:
            result = check_for_update(APP_VERSION, UPDATE_INFO_URL)
            status = result.get("status")
            message = result.get("message", "")

            if status == "error":
                finish_update_status(f"Ошибка: {message}")
                return

            if status == "up_to_date":
                finish_update_status(message or "Обновления не найдены.")
                return

            info = result.get("info") or {}
            version = info.get("version", "")
            notes = info.get("notes") or ""
            download_url = info.get("download_url")
            filename = info.get("filename")

            if not download_url:
                finish_update_status("Ошибка: отсутствует ссылка на обновление.")
                return

            def prompt_download() -> None:
                lines = [message or f"Доступна новая версия {version}."]
                if notes:
                    lines.append(notes)
                lines.append("Скачать обновление?")

                if not messagebox.askyesno("Обновление", "\n\n".join(filter(None, lines))):
                    finish_update_status(f"Доступна версия {version}")
                    return

                update_status_var.set("Скачивание обновления...")

                def download_worker() -> None:
                    download_result = download_update(download_url, UPDATES_DIR, filename)
                    status_dl = download_result.get("status")
                    message_dl = download_result.get("message", "")
                    path_dl = download_result.get("path")

                    if status_dl == "success":
                        display = message_dl
                        if path_dl:
                            display = f"{message_dl}: {path_dl}"
                        finish_update_status(display)
                    else:
                        finish_update_status(f"Ошибка: {message_dl}")

                threading.Thread(target=download_worker, daemon=True).start()

            root.after(0, prompt_download)

        threading.Thread(target=worker, daemon=True).start()

    btn_update.config(command=run_update_check)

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
    ttk.Label(fb_frame, text="Ответ разработчика:").pack(anchor="w", pady=(6, 0))
    txt_reply = tk.Text(fb_frame, height=4, wrap="word", state="disabled")
    txt_reply.pack(fill="x")

    BOT_TOKEN = "6614384979:AAE3e5rKUK6Ouhehgsj6NFEBYTa7xMHRPyM"
    CHAT_ID = "983649399"

    feedback_state: dict[str, int | None] = {"last_message_id": None}

    def set_reply_text(lines: list[str]) -> None:
        txt_reply.config(state="normal")
        txt_reply.delete("1.0", "end")
        if lines:
            txt_reply.insert("1.0", "\n\n".join(lines))
        txt_reply.config(state="disabled")

    btn_send_fb: ttk.Button | None = None
    btn_check_reply: ttk.Button | None = None

    def send_fb():
        msg = txt_fb.get("1.0", "end").strip()
        if not msg:
            lbl_fb.config(text="Пустое сообщение.")
            return

        lbl_fb.config(text="Отправка...")
        if btn_send_fb:
            btn_send_fb.config(state="disabled")
        if btn_check_reply:
            btn_check_reply.config(state="disabled")

        def worker():
            ok, err, message_id = send_feedback(BOT_TOKEN, CHAT_ID, msg)

            def finish():
                if ok:
                    feedback_state["last_message_id"] = message_id
                    txt_fb.delete("1.0", "end")
                    if message_id is None:
                        lbl_fb.config(text="Отправлено, но не удалось получить идентификатор сообщения.")
                    else:
                        lbl_fb.config(text="Отправлено. Ожидайте ответ.")
                    set_reply_text([])
                else:
                    lbl_fb.config(text=f"Ошибка: {err}")

                if btn_send_fb:
                    btn_send_fb.config(state="normal")
                if btn_check_reply:
                    state = "normal" if feedback_state.get("last_message_id") else "disabled"
                    btn_check_reply.config(state=state)

            root.after(0, finish)

        threading.Thread(target=worker, daemon=True).start()

    def check_fb_reply():
        message_id = feedback_state.get("last_message_id")
        if not message_id:
            lbl_fb.config(text="Сначала отправьте сообщение.")
            return

        lbl_fb.config(text="Поиск ответа...")
        if btn_check_reply:
            btn_check_reply.config(state="disabled")

        def worker():
            result = get_feedback_replies(BOT_TOKEN, CHAT_ID, message_id)

            def finish():
                status = result.get("status")
                if status == "error":
                    lbl_fb.config(text=f"Ошибка: {result.get('message', 'Неизвестная ошибка')}")
                else:
                    lbl_fb.config(text=result.get("message", ""))
                    set_reply_text(result.get("replies", []))

                if btn_check_reply:
                    btn_check_reply.config(state="normal")

            root.after(0, finish)

        threading.Thread(target=worker, daemon=True).start()

    btns_fb = ttk.Frame(fb_frame)
    btns_fb.pack(fill="x", pady=(6, 0))
    btn_check_reply = ttk.Button(btns_fb, text="Проверить ответ", command=check_fb_reply, state="disabled")
    btn_check_reply.pack(side="right")
    btn_send_fb = ttk.Button(btns_fb, text="Отправить", command=send_fb)
    btn_send_fb.pack(side="right", padx=(0, 6))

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
