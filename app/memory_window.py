import threading
import customtkinter as ctk
from app import database as db
from app import memory

class MemoryWindow(ctk.CTkToplevel):
    def __init__(self, parent, current_session_id):
        super().__init__(parent)
        self.parent = parent
        self.selected_session_id = None
        self.search_after_id = None

        self.title("🧠 Luna's Memory")
        self.geometry("750x550")
        self.minsize(750, 550)
        self.configure(fg_color="#dbeafe")

        self._build_layout()
        self._load_summaries(initial_session_id=current_session_id)
        self.lift()

    def _build_layout(self):
        self.grid_columnconfigure(0, minsize=220)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(2, weight=1)

        header_frame = ctk.CTkFrame(self, fg_color="#dbeafe", corner_radius=0)
        header_frame.grid(row=0, column=0, columnspan=2, sticky="ew", padx=16, pady=(16, 8))
        header_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(header_frame, text="🧠 Luna's Memory",
                     font=ctk.CTkFont(size=18, weight="bold"),
                     text_color="#1e3a8a").grid(row=0, column=0, sticky="w")
        ctk.CTkButton(header_frame, text="Close", width=80,
                      command=self.destroy,
                      fg_color="#3b82f6", hover_color="#2563eb",
                      corner_radius=8).grid(row=0, column=1, sticky="e")

        self.search_var = ctk.StringVar()
        self.search_entry = ctk.CTkEntry(self, placeholder_text="🔍 Search memories...",
                                          textvariable=self.search_var,
                                          fg_color="#f0f9ff", border_color="#bfdbfe",
                                          corner_radius=14)
        self.search_entry.grid(row=1, column=0, columnspan=2, sticky="ew", padx=16, pady=(0, 12))
        self.search_entry.bind("<KeyRelease>", self._on_search_change)

        self.day_list_frame = ctk.CTkScrollableFrame(self, width=220, fg_color="#f0f9ff",
                                                     corner_radius=12)
        self.day_list_frame.grid(row=2, column=0, sticky="nsew", padx=(16, 8), pady=0)
        self.day_list_frame.grid_rowconfigure(0, weight=1)

        right_frame = ctk.CTkFrame(self, fg_color="#f0f9ff", corner_radius=12)
        right_frame.grid(row=2, column=1, sticky="nsew", padx=(8, 16), pady=0)
        right_frame.grid_rowconfigure(1, weight=1)
        right_frame.grid_columnconfigure(0, weight=1)

        self.summary_text = ctk.CTkTextbox(right_frame, fg_color="white", corner_radius=12,
                                          border_color="#bfdbfe", border_width=1)
        self.summary_text.grid(row=0, column=0, sticky="nsew", padx=12, pady=(12, 8))

        self.save_changes_btn = ctk.CTkButton(right_frame, text="Save Changes",
                                              command=self.save_changes,
                                              fg_color="#3b82f6", hover_color="#2563eb",
                                              corner_radius=8)
        self.save_changes_btn.grid(row=1, column=0, sticky="e", padx=12, pady=(0, 12))

        bottom_frame = ctk.CTkFrame(self, fg_color="#dbeafe", corner_radius=0)
        bottom_frame.grid(row=3, column=0, columnspan=2, sticky="ew", padx=16, pady=(8, 16))
        bottom_frame.grid_columnconfigure((0, 1, 2, 3, 4), weight=1)

        self.summarize_btn = ctk.CTkButton(bottom_frame, text="⚡ Summarize Today",
                                           command=self._summarize_today,
                                           fg_color="#3b82f6", hover_color="#2563eb",
                                           corner_radius=8)
        self.summarize_btn.grid(row=0, column=0, padx=8, pady=12, sticky="ew")

        self.compress_btn = ctk.CTkButton(bottom_frame, text="🗜 Compress Old",
                                          command=self._compress_old,
                                          fg_color="#bfdbfe", hover_color="#93c5fd",
                                          text_color="#1e3a8a", corner_radius=8)
        self.compress_btn.grid(row=0, column=1, padx=8, pady=12, sticky="ew")

        ctk.CTkLabel(bottom_frame, text="Context limit:",
                     text_color="#1e3a8a").grid(row=0, column=2, sticky="e", padx=(8, 4))
        self.limit_var = ctk.StringVar(value=db.get_setting("context_token_limit", "6500"))
        self.limit_entry = ctk.CTkEntry(bottom_frame, width=100, textvariable=self.limit_var,
                                        fg_color="white", border_color="#bfdbfe",
                                        corner_radius=8)
        self.limit_entry.grid(row=0, column=3, sticky="w", padx=(0, 8), pady=12)

        self.save_limit_btn = ctk.CTkButton(bottom_frame, text="Save Setting",
                                            command=self.save_context_limit,
                                            fg_color="#3b82f6", hover_color="#2563eb",
                                            corner_radius=8)
        self.save_limit_btn.grid(row=0, column=4, padx=8, pady=12, sticky="ew")

    def _on_search_change(self, event=None):
        if self.search_after_id:
            self.after_cancel(self.search_after_id)
        self.search_after_id = self.after(300, self._refresh_list)

    def _load_summaries(self, initial_session_id=None):
        self.summaries = db.get_all_sessions_with_summaries()
        self._render_day_list(initial_session_id)

    def _refresh_list(self):
        query = self.search_var.get().strip().lower()
        all_sessions = db.get_all_sessions_with_summaries()
        if query:
            self.summaries = [
                item for item in all_sessions
                if query in (item.get("title") or "").lower()
                or query in (item.get("summary") or "").lower()
                or query in (item.get("date") or "").lower()
            ]
        else:
            self.summaries = all_sessions
        self._render_day_list(self.selected_session_id)

    def _render_day_list(self, highlighted_session_id=None):
        for widget in self.day_list_frame.winfo_children():
            widget.destroy()

        for item in self.summaries:
            title = item.get("title") or "Untitled"
            if item.get("compression_level") is not None and item.get("compression_level", 0) > 0:
                title = f"{title} ◆"
            elif item.get("summary") is None:
                title = f"{title} ○"

            selected = item.get("session_id") == highlighted_session_id
            btn = ctk.CTkButton(self.day_list_frame,
                                text=title,
                                anchor="w",
                                fg_color="#bfdbfe" if selected else "transparent",
                                hover_color="#93c5fd",
                                text_color="#1e3a8a",
                                corner_radius=8,
                                command=lambda sid=item.get("session_id"): self._select_summary(sid))
            btn.pack(fill="x", pady=4, padx=8)

    def _select_summary(self, session_id):
        session = next((item for item in self.summaries if item.get("session_id") == session_id), None)
        self.selected_session_id = session_id
        self.summary_text.delete("1.0", "end")
        if session and session.get("summary") is not None:
            self.summary_text.insert("1.0", session.get("summary"))
            self.save_changes_btn.configure(state="normal")
        else:
            self.summary_text.insert(
                "1.0",
                "No summary yet. Click 'Summarize Today' or ask Luna to summarize it."
            )
            self.save_changes_btn.configure(state="disabled")
        self._render_day_list(self.selected_session_id)

    def save_changes(self):
        if not self.selected_session_id:
            return
        text = self.summary_text.get("1.0", "end").strip()
        db.update_summary_text(self.selected_session_id, text)

    def _summarize_today(self):
        # Prevent summarization while Luna is generating to avoid concurrent model calls
        if getattr(self.parent, 'is_generating', False):
            original_text = self.summarize_btn.cget("text")
            self.summarize_btn.configure(text="Wait for Luna to finish...", state="disabled")
            self.after(2000, lambda: self.summarize_btn.configure(text=original_text, state="normal"))
            return

        self.summarize_btn.configure(state="disabled", text="Summarizing...")
        def task():
            memory.generate_end_of_day_summary(self.parent.current_session_id)
            self.after(0, lambda: self.summarize_btn.configure(state="normal", text="⚡ Summarize Today"))
            self.after(0, self._refresh_list)
        threading.Thread(target=task, daemon=True).start()

    def _compress_old(self):
        # Prevent compression while Luna is generating to avoid concurrent model calls
        if getattr(self.parent, 'is_generating', False):
            original_text = self.compress_btn.cget("text")
            self.compress_btn.configure(text="Wait for Luna to finish...", state="disabled")
            self.after(2000, lambda: self.compress_btn.configure(text=original_text, state="normal"))
            return

        self.compress_btn.configure(state="disabled", text="Compressing...")
        def task():
            memory._recompress_summaries()
            self.after(0, lambda: self.compress_btn.configure(state="normal", text="🗜 Compress Old"))
            self.after(0, self._refresh_list)
        threading.Thread(target=task, daemon=True).start()

    def save_context_limit(self):
        value = self.limit_var.get().strip()
        if value:
            db.set_setting("context_token_limit", value)
