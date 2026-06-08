import customtkinter as ctk
from tkinter import filedialog
import threading
import uuid
from app import database as db
from app import model as ai

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

class LunaApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Luna")
        self.geometry("900x650")
        self.minsize(700, 500)

        db.init_db()

        self.current_session_id = None
        self.chat_history = []
        self.is_generating = False

        self._build_layout()
        self._load_sessions()
        self._new_chat()

    def _build_layout(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # --- Sidebar ---
        self.sidebar = ctk.CTkFrame(self, width=220, fg_color="#dbeafe", corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)
        self.sidebar.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(self.sidebar, text="✦ Luna", font=ctk.CTkFont(size=22, weight="bold"),
                     text_color="#1d4ed8").grid(row=0, column=0, pady=(20, 10), padx=16, sticky="w")

        self.new_chat_btn = ctk.CTkButton(self.sidebar, text="+ New Chat",
                                          command=self._new_chat,
                                          fg_color="#3b82f6", hover_color="#2563eb",
                                          corner_radius=8)
        self.new_chat_btn.grid(row=1, column=0, padx=12, pady=(0, 8), sticky="ew")

        self.session_frame = ctk.CTkScrollableFrame(self.sidebar, fg_color="#dbeafe", label_text="")
        self.session_frame.grid(row=2, column=0, padx=8, pady=4, sticky="nsew")

        self.model_label = ctk.CTkLabel(self.sidebar, text="No model loaded",
                                        font=ctk.CTkFont(size=11), text_color="#64748b",
                                        wraplength=180)
        self.model_label.grid(row=3, column=0, padx=12, pady=(4, 4))

        self.load_model_btn = ctk.CTkButton(self.sidebar, text="⚙ Load Model",
                                             command=self._load_model,
                                             fg_color="#93c5fd", hover_color="#60a5fa",
                                             text_color="#1e3a8a", corner_radius=8)
        self.load_model_btn.grid(row=4, column=0, padx=12, pady=(0, 16), sticky="ew")

        # --- Main Chat Area ---
        self.main = ctk.CTkFrame(self, fg_color="#f0f9ff", corner_radius=0)
        self.main.grid(row=0, column=1, sticky="nsew")
        self.main.grid_rowconfigure(0, weight=1)
        self.main.grid_columnconfigure(0, weight=1)

        self.chat_scroll = ctk.CTkScrollableFrame(self.main, fg_color="#f0f9ff", label_text="")
        self.chat_scroll.grid(row=0, column=0, sticky="nsew", padx=0, pady=0)
        self.chat_scroll.grid_columnconfigure(0, weight=1)

        # Input bar
        input_bar = ctk.CTkFrame(self.main, fg_color="#e0f2fe", corner_radius=0, height=70)
        input_bar.grid(row=1, column=0, sticky="ew", padx=0, pady=0)
        input_bar.grid_columnconfigure(0, weight=1)
        input_bar.grid_propagate(False)

        self.input_box = ctk.CTkEntry(input_bar, placeholder_text="Type a message...",
                                      font=ctk.CTkFont(size=14), corner_radius=20,
                                      border_width=1, border_color="#93c5fd",
                                      fg_color="white")
        self.input_box.grid(row=0, column=0, padx=(16, 8), pady=16, sticky="ew")
        self.input_box.bind("<Return>", lambda e: self._send_message())

        self.send_btn = ctk.CTkButton(input_bar, text="Send", width=80,
                                      command=self._send_message,
                                      fg_color="#3b82f6", hover_color="#2563eb",
                                      corner_radius=20)
        self.send_btn.grid(row=0, column=1, padx=(0, 16), pady=16)

    def _load_model(self):
        path = filedialog.askopenfilename(
            title="Select a .gguf model file",
            filetypes=[("GGUF Model", "*.gguf")]
        )
        if path:
            self.model_label.configure(text="Loading model...")
            self.update()
            def do_load():
                ai.load_model(path)
                name = path.split("/")[-1].split("\\")[-1]
                self.model_label.configure(text=f"✓ {name}")
            threading.Thread(target=do_load, daemon=True).start()

    def _new_chat(self):
        session_id = str(uuid.uuid4())
        db.create_session(session_id, "New Chat")
        self.current_session_id = session_id
        self.chat_history = []
        self._clear_chat()
        self._load_sessions()
        self._add_bubble("Luna", "hey Tan 👋 what's up?", is_luna=True)

    def _load_sessions(self):
        for widget in self.session_frame.winfo_children():
            widget.destroy()
        for sid, title in db.get_all_sessions():
            btn = ctk.CTkButton(self.session_frame, text=title, anchor="w",
                                fg_color="transparent", hover_color="#bfdbfe",
                                text_color="#1e3a8a", corner_radius=6,
                                command=lambda s=sid: self._switch_session(s))
            btn.pack(fill="x", pady=2)

    def _switch_session(self, session_id):
        self.current_session_id = session_id
        messages = db.load_messages(session_id)
        self.chat_history = messages
        self._clear_chat()
        for msg in messages:
            is_luna = msg["role"] == "assistant"
            name = "Luna" if is_luna else "You"
            self._add_bubble(name, msg["content"], is_luna=is_luna)

    def _clear_chat(self):
        for widget in self.chat_scroll.winfo_children():
            widget.destroy()

    def _add_bubble(self, sender, text, is_luna=True):
        bubble_color = "#dbeafe" if is_luna else "#3b82f6"
        text_color = "#1e3a8a" if is_luna else "white"
        anchor = "w" if is_luna else "e"
        padx = (8, 80) if is_luna else (80, 8)

        frame = ctk.CTkFrame(self.chat_scroll, fg_color="transparent")
        frame.pack(fill="x", pady=4, padx=8)

        bubble = ctk.CTkLabel(frame, text=text, fg_color=bubble_color,
                              text_color=text_color, corner_radius=14,
                              wraplength=480, justify="left",
                              font=ctk.CTkFont(size=14),
                              padx=14, pady=10)
        bubble.pack(anchor=anchor, padx=padx)
        self._scroll_to_bottom()
        return bubble

    def _scroll_to_bottom(self):
        self.after(100, lambda: self.chat_scroll._parent_canvas.yview_moveto(1.0))

    def _send_message(self):
        if self.is_generating:
            return
        text = self.input_box.get().strip()
        if not text:
            return
        if not ai.is_model_loaded():
            self._add_bubble("Luna", "hold on, you haven't loaded a model yet! click '⚙ Load Model' first 😅", is_luna=True)
            return

        self.input_box.delete(0, "end")
        self._add_bubble("You", text, is_luna=False)
        db.save_message(self.current_session_id, "user", text)
        self.chat_history.append({"role": "user", "content": text})

        if len(self.chat_history) == 1:
            db.update_session_title(self.current_session_id, text[:30])
            self._load_sessions()

        self.is_generating = True
        self.send_btn.configure(state="disabled")

        typing_bubble = self._add_bubble("Luna", "...", is_luna=True)

        def stream():
            full = ""
            def on_token(tok):
                nonlocal full
                full += tok
                self.after(0, lambda t=full: typing_bubble.configure(text=t))
                self.after(0, self._scroll_to_bottom)

            response = ai.generate_response(self.chat_history, on_token=on_token)
            db.save_message(self.current_session_id, "assistant", response)
            self.chat_history.append({"role": "assistant", "content": response})
            self.after(0, lambda: self.send_btn.configure(state="normal"))
            self.is_generating = False

        threading.Thread(target=stream, daemon=True).start()