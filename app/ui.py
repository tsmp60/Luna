import customtkinter as ctk
from tkinter import filedialog
import threading
import uuid
import datetime
import time
import re
import random
from app import database as db
from app import model as ai
from app import memory
from app import voice
from app import tools
from app.tasks_window import TasksWindow

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")


class LunaApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Luna")
        self.geometry("900x650")
        self.minsize(700, 500)

        db.init_db()
        voice.init()
        muted_setting = db.get_setting("voice_muted", "false")
        voice.set_muted(muted_setting == "true")

        # Initialize last_active_date if this is first ever launch
        if db.get_setting("last_active_date") is None:
            db.set_setting("last_active_date", datetime.date.today().isoformat())

        self.current_session_id = None
        self.chat_history = []
        self.is_generating = False

        self._build_layout()
        self._load_sessions()

        # Auto-load last used model if path is saved and file still exists
        self._try_autoload_model()

        # Check if there's already a session from today
        existing_sessions = db.get_all_sessions()
        today_str = datetime.date.today().isoformat()
        todays_session = None
        for sid, title in existing_sessions:
            session_date = db.get_session_date(sid)
            if session_date == today_str:
                todays_session = (sid, title)
                break

        if todays_session:
            self.current_session_id = todays_session[0]
            self.chat_history = db.load_messages(todays_session[0])
            self._clear_chat()
            for msg in self.chat_history:
                is_luna = msg["role"] == "assistant"
                name = "Luna" if is_luna else "You"
                self._add_bubble(name, msg["content"], is_luna=is_luna)
            if not self.chat_history:
                self._add_bubble("Luna", "hey Tan 👋 what's up?", is_luna=True)
        else:
            day_num = len(existing_sessions) + 1
            self._next_day_label = f"Day {day_num} ({today_str})"
            self._new_chat()

        # Run weekly recompression silently on startup
        memory.run_weekly_recompression()
        self._start_day_watcher()
        self.after(3000, self._startup_task_check)
        self._start_task_watcher()
        self.after(1000, self._warmup_luna)
        self.mute_btn.configure(
            text="🔇 Voice Off" if voice.is_muted() else "🔊 Voice On"
        )

    def _build_layout(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # --- Sidebar ---
        self.sidebar = ctk.CTkFrame(self, width=220, fg_color="#dbeafe", corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)
        self.sidebar.grid_rowconfigure(4, weight=1)

        ctk.CTkLabel(self.sidebar, text="✦ Luna", font=ctk.CTkFont(size=22, weight="bold"),
                     text_color="#1d4ed8").grid(row=0, column=0, pady=(20, 10), padx=16, sticky="w")

        self.new_chat_btn = ctk.CTkButton(self.sidebar, text="+ New Chat",
                                          command=self._new_chat,
                                          fg_color="#3b82f6", hover_color="#2563eb",
                                          corner_radius=8)
        self.new_chat_btn.grid(row=1, column=0, padx=12, pady=(0, 8), sticky="ew")

        self.memory_btn = ctk.CTkButton(
            self.sidebar, text="🧠 Memory",
            command=self._open_memory,
            fg_color="#bfdbfe", hover_color="#93c5fd",
            text_color="#1e3a8a", corner_radius=8
        )
        self.memory_btn.grid(row=2, column=0, padx=12, pady=(0, 8), sticky="ew")

        self.tasks_btn = ctk.CTkButton(
            self.sidebar, text="📋 Tasks",
            command=self._open_tasks,
            fg_color="#bfdbfe", hover_color="#93c5fd",
            text_color="#1e3a8a", corner_radius=8
        )
        self.tasks_btn.grid(row=3, column=0, padx=12, pady=(0, 8), sticky="ew")

        self.mute_btn = ctk.CTkButton(
            self.sidebar,
            text="🔊 Voice On",
            command=self._toggle_mute,
            fg_color="#bfdbfe",
            hover_color="#93c5fd",
            text_color="#1e3a8a",
            corner_radius=8
        )
        self.mute_btn.grid(row=4, column=0, padx=12, pady=(0, 8), sticky="ew")

        self.session_frame = ctk.CTkScrollableFrame(self.sidebar, fg_color="#dbeafe", label_text="")
        self.session_frame.grid(row=5, column=0, padx=8, pady=4, sticky="nsew")

        self.model_label = ctk.CTkLabel(self.sidebar, text="No model loaded",
                                        font=ctk.CTkFont(size=11), text_color="#64748b",
                                        wraplength=180)
        self.model_label.grid(row=6, column=0, padx=12, pady=(4, 4))

        self.load_model_btn = ctk.CTkButton(self.sidebar, text="⚙ Load Model",
                                             command=self._load_model,
                                             fg_color="#93c5fd", hover_color="#60a5fa",
                                             text_color="#1e3a8a", corner_radius=8)
        self.load_model_btn.grid(row=7, column=0, padx=12, pady=(0, 16), sticky="ew")

        self.sidebar.grid_rowconfigure(5, weight=1)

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

        self.memory_indicator = ctk.CTkLabel(
            self.main, text="🔍 checking memory...",
            font=ctk.CTkFont(size=11), text_color="#93c5fd",
            fg_color="transparent"
        )
        self.memory_indicator.grid(row=2, column=0, sticky="w", padx=20, pady=(0, 4))
        self.memory_indicator.grid_remove()

    def _load_model(self):
        path = filedialog.askopenfilename(
            title="Select a .gguf model file",
            filetypes=[("GGUF Model", "*.gguf")]
        )
        if path:
            self.model_label.configure(text="Loading model...")
            self.update()
            def do_load():
                success = ai.load_model(path)
                if success:
                    # Save path so it auto-loads next time
                    db.set_setting("last_model_path", path)
                    name = path.split("/")[-1].split("\\")[-1]
                    self.model_label.configure(text=f"✓ {name}")
                else:
                    self.model_label.configure(text="Failed to load model")
            threading.Thread(target=do_load, daemon=True).start()

    def _try_autoload_model(self):
        """
        Check if a model path was saved from last session.
        If the file still exists, load it automatically in the background.
        """
        import os
        saved_path = db.get_setting("last_model_path", None)
        if not saved_path:
            return  # Never loaded a model before
        if not os.path.exists(saved_path):
            # File moved or deleted — clear the saved path
            db.set_setting("last_model_path", "")
            self.model_label.configure(text="Model not found — please reload")
            return
        
        # File exists — auto-load it
        name = saved_path.split("/")[-1].split("\\")[-1]
        self.model_label.configure(text=f"Loading {name}...")
        
        def do_autoload():
            success = ai.load_model(saved_path)
            if success:
                self.model_label.configure(text=f"✓ {name}")
            else:
                self.model_label.configure(text="Auto-load failed — reload manually")
        
        threading.Thread(target=do_autoload, daemon=True).start()

    def _warmup_luna(self):
        """
        Sends a silent internal prompt to Luna on startup to warm up
        the model so the first real user message feels instant.
        Luna's greeting response is shown in chat normally.
        """
        if not ai.is_model_loaded():
            # Model not ready yet — try again in 2 seconds
            self.after(2000, self._warmup_luna)
            return

        warmup_history = [
            {"role": "user", "content": "System online. Send a brief greeting to the user."}
        ]

        def run_warmup():
            greeting_bubble = self._add_bubble("Luna", "...", is_luna=True)
            full = ""

            def on_token(tok):
                nonlocal full
                full += tok
                self.after(0, lambda t=full: greeting_bubble.configure(text=t)
                           if greeting_bubble.winfo_exists() else None)
                self.after(0, self._scroll_to_bottom)

            response = ai.generate_response(warmup_history, on_token=on_token)
            clean = response.strip()
            self.after(0, lambda: greeting_bubble.configure(text=clean)
                       if greeting_bubble.winfo_exists() else None)
            db.save_message(self.current_session_id, "assistant", clean)
            self.chat_history.append({"role": "assistant", "content": clean})
            voice.speak(clean)

        threading.Thread(target=run_warmup, daemon=True).start()

    def _new_chat(self):
        session_id = str(uuid.uuid4())
        if getattr(self, '_next_day_label', None):
            day_label = self._next_day_label
            self._next_day_label = None
        else:
            all_sessions = db.get_all_sessions()
            day_num = len(all_sessions) + 1
            today_str = datetime.date.today().isoformat()
            day_label = f"Day {day_num} ({today_str})"
        db.create_session(session_id, day_label)
        self.current_session_id = session_id
        self.chat_history = []
        self._clear_chat()
        self._load_sessions()
        self._add_bubble("Luna", "hey Tan 👋 what's up?", is_luna=True)

    def _open_memory(self):
        from app.memory_window import MemoryWindow
        if hasattr(self, '_memory_window') and self._memory_window.winfo_exists():
            self._memory_window.lift()
            return
        self._memory_window = MemoryWindow(self, self.current_session_id)
        self._memory_window.lift()

    def _open_tasks(self):
        if hasattr(self, '_tasks_window') and self._tasks_window.winfo_exists():
            self._tasks_window.lift()
            return
        self._tasks_window = TasksWindow(self)
        self._tasks_window.lift()

    def _toggle_mute(self):
        new_muted = not voice.is_muted()
        voice.set_muted(new_muted)
        db.set_setting("voice_muted", "true" if new_muted else "false")
        if new_muted:
            self.mute_btn.configure(text="🔇 Voice Off")
        else:
            self.mute_btn.configure(text="🔊 Voice On")

    def _refresh_memory_window_if_open(self):
        if hasattr(self, '_memory_window') and self._memory_window.winfo_exists():
            self._memory_window._load_summaries()

    def _refresh_tasks_window_if_open(self):
        if hasattr(self, '_tasks_window') and self._tasks_window.winfo_exists():
            self._tasks_window.refresh()

    def _start_day_watcher(self):
        def watch():
            while True:
                time.sleep(60)
                memory.check_and_rollover_day(
                    self.current_session_id,
                    on_new_day_callback=self._on_new_day
                )
        threading.Thread(target=watch, daemon=True).start()

    def _on_new_day(self, new_session_id, day_label):
        self.after(0, lambda: self._switch_to_new_day(new_session_id, day_label))

    def _switch_to_new_day(self, new_session_id, day_label):
        db.create_session(new_session_id, day_label)
        self.current_session_id = new_session_id
        self.chat_history = []
        self._clear_chat()
        self._load_sessions()
        self._add_bubble("Luna", f"hey Tan 👋 new day! it's {day_label}.", is_luna=True)

    def _startup_task_check(self):
        """On app open, Luna mentions today's pending tasks."""
        today_str = datetime.date.today().isoformat()
        tasks = db.get_tasks_for_date(today_str)
        pending = [t for t in tasks if not t['completed']]
        if not pending:
            return  # Nothing to mention, stay quiet
        if len(pending) == 1:
            t = pending[0]
            time_part = f" at {t['time']}" if t['time'] else ""
            msg = f"hey Duxy! just a heads up — you've got '{t['title']}'{time_part} on your list today 📋"
        else:
            task_lines = []
            for t in pending:
                time_part = f" at {t['time']}" if t['time'] else ""
                task_lines.append(f"• {t['title']}{time_part}")
            tasks_text = "\n".join(task_lines)
            msg = f"hey Duxy! you've got {len(pending)} things on your list today 📋\n{tasks_text}"
        self._add_bubble("Luna", msg, is_luna=True)
        voice.speak(msg)

    def _start_task_watcher(self):
        """Check every minute for tasks whose reminder time has arrived."""
        def watch():
            while True:
                time.sleep(60)
                try:
                    pending = db.get_pending_reminders()
                    for task in pending:
                        db.mark_reminded(task['id'])
                        msg = f"hey Duxy! reminder — '{task['title']}' is scheduled for {task['time']} today 🔔"
                        self.after(0, lambda m=msg: self._add_bubble("Luna", m, is_luna=True))
                        self.after(0, lambda m=msg: voice.speak(m))
                except Exception as e:
                    print(f"Task watcher error: {e}")
        threading.Thread(target=watch, daemon=True).start()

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

    def _build_system_chunks(self, user_message: str) -> str:
        """
        Detects intent from user_message using instant keyword checks.
        Returns only the addendum chunks that are needed for this message.
        Result is passed as extra_system to generate_response().
        """
        from app.personality import (
            TOOL_TRIGGER_KEYWORDS,
            MEMORY_TRIGGER_KEYWORDS,
            TASK_TRIGGER_KEYWORDS,
            TOOLS_AWARENESS_ADDENDUM,
            MEMORY_AWARENESS_ADDENDUM,
            TASKS_AWARENESS_ADDENDUM
        )

        msg_lower = user_message.lower()
        chunks = []

        needs_tools = any(kw in msg_lower for kw in TOOL_TRIGGER_KEYWORDS)
        needs_memory = any(kw in msg_lower for kw in MEMORY_TRIGGER_KEYWORDS)
        needs_tasks = any(kw in msg_lower for kw in TASK_TRIGGER_KEYWORDS)

        if needs_tools:
            chunks.append(TOOLS_AWARENESS_ADDENDUM)
        if needs_memory:
            chunks.append(MEMORY_AWARENESS_ADDENDUM)
        if needs_tasks:
            today = datetime.date.today()
            tomorrow = today + datetime.timedelta(days=1)
            # Inject real dates so Luna never writes "today" literally in the tag
            date_context = (
                f"\nCurrent date: {today.strftime('%A, %Y-%m-%d')}"
                f"\nTomorrow's date: {tomorrow.strftime('%A, %Y-%m-%d')}"
                f"\nALWAYS use YYYY-MM-DD format in TASK tags. Never write 'today' or "
                f"'tomorrow' inside a tag — always the real date."
            )
            chunks.append(TASKS_AWARENESS_ADDENDUM + date_context)

        return "\n\n".join(chunks)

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

            # Build system chunks based on intent — instant keyword check, no model call
            extra_system = self._build_system_chunks(text)

            # If memory chunk is active AND message has past-reference keywords,
            # also inject relevant memory context from the database
            if extra_system and memory.should_recall_memory(text):
                self.after(0, self.memory_indicator.grid)
                memory_context = memory.inject_memory_context(text)
                if memory_context:
                    extra_system += "\n\n" + memory_context
                self.after(0, self.memory_indicator.grid_remove)

            # Trim context if needed
            trimmed_history = memory.build_context_messages(self.chat_history, self.current_session_id)

            def on_token(tok):
                nonlocal full
                full += tok
                self.after(0, lambda t=full: typing_bubble.configure(text=t) if typing_bubble.winfo_exists() else None)
                self.after(0, self._scroll_to_bottom)

            response = ai.generate_response(trimmed_history, on_token=on_token, extra_system=extra_system)

            # Strip all tags from response before displaying/saving/speaking
            clean_response = re.sub(r'\[ACTION:[^\]]+\]', '', response)
            clean_response = re.sub(r'\[TOOL:[^\]]+\]', '', clean_response)
            clean_response = re.sub(r'\[TASK:[^\]]+\]', '', clean_response).strip()
            if not clean_response:
                clean_response = ""

            # Execute tool tag if present
            tool_match = re.search(r'\[TOOL:([^\]]+)\]', response)
            if tool_match:
                tool_payload = tool_match.group(1).strip()
                tools.run_from_label(tool_payload)

            # Execute memory action tags if present
            action_summarize_today = re.search(r'\[ACTION:SUMMARIZE_TODAY\]', response)
            action_summarize_session = re.search(r'\[ACTION:SUMMARIZE_SESSION:(.+?)\]', response)

            if action_summarize_today:
                def do_summarize_today():
                    summary = memory.generate_end_of_day_summary(self.current_session_id)
                    if summary:
                        self.after(0, lambda: self._add_bubble(
                            "Luna",
                            "✓ saved today's memory~",
                            is_luna=True
                        ))
                        self.after(0, self._refresh_memory_window_if_open)
                threading.Thread(target=do_summarize_today, daemon=True).start()

            elif action_summarize_session:
                target_label = action_summarize_session.group(1).strip()
                def do_summarize_session(label=target_label):
                    all_sessions = db.get_all_sessions()
                    match = next((sid for sid, title in all_sessions if title == label), None)
                    if match:
                        summary = memory.generate_end_of_day_summary(match)
                        if summary:
                            self.after(0, lambda: self._add_bubble(
                                "Luna",
                                f"✓ summarized {label}~",
                                is_luna=True
                            ))
                            self.after(0, self._refresh_memory_window_if_open)
                    else:
                        self.after(0, lambda: self._add_bubble(
                            "Luna",
                            f"hmm, I couldn't find a session called '{label}' Tan 🤔",
                            is_luna=True
                        ))
                threading.Thread(target=do_summarize_session, daemon=True).start()

            # Detect and execute task action tags
            import re as _re2
            task_add = _re2.search(r'\[TASK:ADD:([^\]]+)\]', response)
            task_done = _re2.search(r'\[TASK:DONE:(\d+)\]', response)
            task_delete = _re2.search(r'\[TASK:DELETE:(\d+)\]', response)
            task_show = _re2.search(r'\[TASK:SHOW_TODAY\]', response)

            if task_add:
                raw_tag = task_add.group(1)
                print(f"[TASK:ADD detected] raw='{raw_tag}'")  # debug
                parts = raw_tag.split("|")
                title = parts[0].strip() if len(parts) > 0 else ""
                date = parts[1].strip() if len(parts) > 1 else ""
                time_val = parts[2].strip() if len(parts) > 2 and parts[2].strip() else None
                desc = parts[3].strip() if len(parts) > 3 and parts[3].strip() else None
                print(f"[TASK:ADD parsed] title='{title}' date='{date}' time='{time_val}'")  # debug
                if title and date:
                    new_id = db.add_task(title, date, time_val, desc)
                    print(f"[TASK:ADD saved] id={new_id}")  # debug
                    self.after(0, self._refresh_tasks_window_if_open)
                else:
                    print(f"[TASK:ADD failed] title or date was empty")  # debug

            elif task_done:
                db.complete_task(int(task_done.group(1)))
                self.after(0, self._refresh_tasks_window_if_open)

            elif task_delete:
                db.delete_task(int(task_delete.group(1)))
                self.after(0, self._refresh_tasks_window_if_open)

            elif task_show:
                today_str = datetime.date.today().isoformat()
                tasks = db.get_tasks_for_date(today_str)
                if tasks:
                    task_lines = []
                    for t in tasks:
                        time_part = f"{t['time']} - " if t['time'] else ""
                        status = "✓" if t['completed'] else "○"
                        task_lines.append(f"{status} {time_part}{t['title']}")
                    task_summary = "\n".join(task_lines)
                    self.after(0, lambda s=task_summary: self._add_bubble(
                        "Luna", f"here's what you've got today Duxy:\n{s}", is_luna=True
                    ))
                else:
                    self.after(0, lambda: self._add_bubble(
                        "Luna", "nothing on your list today Duxy~ enjoy the free time 😌", is_luna=True
                    ))

            self.after(0, lambda: typing_bubble.configure(text=clean_response) if typing_bubble.winfo_exists() else None)
            voice.speak(clean_response)
            db.save_message(self.current_session_id, "assistant", clean_response)
            self.chat_history.append({"role": "assistant", "content": clean_response})
            self.after(0, lambda: self.send_btn.configure(state="normal"))
            self.is_generating = False

        threading.Thread(target=stream, daemon=True).start()