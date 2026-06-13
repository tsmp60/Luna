import customtkinter as ctk
import datetime
import calendar
from app import database as db

class TasksWindow(ctk.CTkToplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.title("📋 Luna's Tasks")
        self.geometry("800x600")
        self.minsize(700, 500)
        
        # Track currently viewed month/year
        self.viewed_year = datetime.date.today().year
        self.viewed_month = datetime.date.today().month
        self.selected_date = datetime.date.today()
        
        self._build_layout()
        self._load_calendar()
        self._load_tasks_for_date(self.selected_date)
        self.lift()
    
    def _build_layout(self):
        """
        Layout:
        ┌─────────────────────────────────────────────┐
        │  📋 Luna's Tasks                    [Close] │
        ├─────────────────────────────────────────────┤
        │  [< Month >]            │
        ├─────────────────────────────────────────────┤
        │  Mon  Tue  Wed  Thu  Fri  Sat  Sun          │
        │   1    2    3    4    5    6    7            │  ← calendar grid
        │   8    9   10   11   12   13   14           │
        │  ...                                        │
        ├─────────────────────────────────────────────┤
        │  Tasks for June 13:          [+ Add Task]   │
        │  ○ 09:00 - Team meeting              [✓][✕] │
        │  ✓ 14:00 - Review code              [✓][✕] │
        └─────────────────────────────────────────────┘
        """
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=0)  # calendar fixed height
        self.grid_rowconfigure(3, weight=1)  # task list expands
        
        # Header
        header = ctk.CTkFrame(self, fg_color="#dbeafe", corner_radius=0)
        header.grid(row=0, column=0, sticky="ew", padx=0, pady=0)
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(header, text="📋 Luna's Tasks",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color="#1d4ed8").grid(row=0, column=0, padx=16, pady=12, sticky="w")
        ctk.CTkButton(header, text="Close", command=self.destroy,
                      fg_color="#3b82f6", hover_color="#2563eb",
                      corner_radius=8, width=80).grid(row=0, column=1, padx=16, pady=12)
        
        # Month navigation
        nav = ctk.CTkFrame(self, fg_color="#f0f9ff", corner_radius=0)
        nav.grid(row=1, column=0, sticky="ew", padx=0, pady=0)
        nav.grid_columnconfigure(1, weight=1)
        
        ctk.CTkButton(nav, text="< Prev", width=80,
                      command=self._prev_month,
                      fg_color="#bfdbfe", hover_color="#93c5fd",
                      text_color="#1e3a8a", corner_radius=8
                      ).grid(row=0, column=0, padx=12, pady=8)
        
        self.month_label = ctk.CTkLabel(nav, text="",
                                         font=ctk.CTkFont(size=14, weight="bold"),
                                         text_color="#1e3a8a")
        self.month_label.grid(row=0, column=1, padx=12, pady=8)
        
        ctk.CTkButton(nav, text="Next >", width=80,
                      command=self._next_month,
                      fg_color="#bfdbfe", hover_color="#93c5fd",
                      text_color="#1e3a8a", corner_radius=8
                      ).grid(row=0, column=2, padx=12, pady=8)
        
        # Calendar grid frame
        self.cal_frame = ctk.CTkFrame(self, fg_color="#f0f9ff", corner_radius=0)
        self.cal_frame.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 8))
        
        # Task list area
        task_area = ctk.CTkFrame(self, fg_color="#f0f9ff", corner_radius=0)
        task_area.grid(row=3, column=0, sticky="nsew", padx=0, pady=0)
        task_area.grid_columnconfigure(0, weight=1)
        task_area.grid_rowconfigure(1, weight=1)
        
        # Task list header with add button
        task_header = ctk.CTkFrame(task_area, fg_color="#dbeafe", corner_radius=0)
        task_header.grid(row=0, column=0, sticky="ew")
        task_header.grid_columnconfigure(0, weight=1)
        
        self.task_date_label = ctk.CTkLabel(task_header, text="Tasks for today:",
                                             font=ctk.CTkFont(size=14, weight="bold"),
                                             text_color="#1e3a8a")
        self.task_date_label.grid(row=0, column=0, padx=16, pady=8, sticky="w")
        
        ctk.CTkButton(task_header, text="+ Add Task", width=100,
                      command=self._open_add_task_dialog,
                      fg_color="#3b82f6", hover_color="#2563eb",
                      corner_radius=8).grid(row=0, column=1, padx=16, pady=8)
        
        # Scrollable task list
        self.task_scroll = ctk.CTkScrollableFrame(task_area, fg_color="#f0f9ff")
        self.task_scroll.grid(row=1, column=0, sticky="nsew", padx=8, pady=8)
        self.task_scroll.grid_columnconfigure(0, weight=1)
    
    def _load_calendar(self):
        """Build the calendar grid for the current viewed month."""
        # Clear existing calendar widgets
        for widget in self.cal_frame.winfo_children():
            widget.destroy()
        
        # Update month label
        month_name = datetime.date(self.viewed_year, self.viewed_month, 1).strftime("%B %Y")
        self.month_label.configure(text=month_name)
        
        # Get tasks for this month to know which days have tasks
        month_tasks = db.get_all_tasks_in_month(self.viewed_year, self.viewed_month)
        days_with_tasks = set(t["date"] for t in month_tasks)
        
        # Day headers
        day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        for col, name in enumerate(day_names):
            ctk.CTkLabel(self.cal_frame, text=name,
                         font=ctk.CTkFont(size=12, weight="bold"),
                         text_color="#64748b", width=80).grid(row=0, column=col, padx=2, pady=4)
        
        # Get calendar for this month
        cal = calendar.monthcalendar(self.viewed_year, self.viewed_month)
        today = datetime.date.today()
        
        for week_num, week in enumerate(cal):
            for day_num, day in enumerate(week):
                if day == 0:
                    # Empty cell
                    ctk.CTkLabel(self.cal_frame, text="", width=80
                                 ).grid(row=week_num+1, column=day_num, padx=2, pady=2)
                    continue
                
                date_str = f"{self.viewed_year}-{self.viewed_month:02d}-{day:02d}"
                this_date = datetime.date(self.viewed_year, self.viewed_month, day)
                
                # Determine button color
                is_today = this_date == today
                is_selected = this_date == self.selected_date
                has_tasks = date_str in days_with_tasks
                
                if is_selected:
                    fg = "#3b82f6"
                    tc = "white"
                elif is_today:
                    fg = "#bfdbfe"
                    tc = "#1d4ed8"
                elif has_tasks:
                    fg = "#dbeafe"
                    tc = "#1e3a8a"
                else:
                    fg = "#f0f9ff"
                    tc = "#1e3a8a"
                
                # Add dot indicator for tasks
                label_text = str(day) + (" •" if has_tasks and not is_selected else "")
                
                btn = ctk.CTkButton(
                    self.cal_frame,
                    text=label_text,
                    width=80, height=36,
                    fg_color=fg,
                    hover_color="#93c5fd",
                    text_color=tc,
                    corner_radius=8,
                    command=lambda d=this_date: self._on_date_click(d)
                )
                btn.grid(row=week_num+1, column=day_num, padx=2, pady=2)
    
    def _on_date_click(self, date):
        self.selected_date = date
        self._load_calendar()  # refresh to show selection
        self._load_tasks_for_date(date)
    
    def _prev_month(self):
        if self.viewed_month == 1:
            self.viewed_month = 12
            self.viewed_year -= 1
        else:
            self.viewed_month -= 1
        self._load_calendar()
    
    def _next_month(self):
        if self.viewed_month == 12:
            self.viewed_month = 1
            self.viewed_year += 1
        else:
            self.viewed_month += 1
        self._load_calendar()
    
    def _load_tasks_for_date(self, date):
        """Load and display tasks for the selected date."""
        for widget in self.task_scroll.winfo_children():
            widget.destroy()
        
        date_str = date.strftime("%Y-%m-%d")
        display_str = date.strftime("%B %d, %Y")
        self.task_date_label.configure(text=f"Tasks for {display_str}:")
        
        tasks = db.get_tasks_for_date(date_str)
        
        if not tasks:
            ctk.CTkLabel(self.task_scroll,
                         text="No tasks for this day. Click '+ Add Task' to add one.",
                         text_color="#64748b",
                         font=ctk.CTkFont(size=13)).pack(pady=20)
            return
        
        for task in tasks:
            self._add_task_row(task)
    
    def _add_task_row(self, task):
        """Add a single task row to the task list."""
        row = ctk.CTkFrame(self.task_scroll,
                           fg_color="#dbeafe" if not task["completed"] else "#e0f2fe",
                           corner_radius=8)
        row.pack(fill="x", pady=3, padx=4)
        row.grid_columnconfigure(1, weight=1)
        
        # Time label
        time_text = task["time"] if task["time"] else "  --  "
        ctk.CTkLabel(row, text=time_text,
                     font=ctk.CTkFont(size=12),
                     text_color="#64748b", width=50).grid(row=0, column=0, padx=(8,4), pady=8)
        
        # Title (strikethrough style for completed — use grey color)
        title_color = "#94a3b8" if task["completed"] else "#1e3a8a"
        title_font = ctk.CTkFont(size=13)
        prefix = "✓ " if task["completed"] else "○ "
        ctk.CTkLabel(row, text=prefix + task["title"],
                     font=title_font,
                     text_color=title_color,
                     anchor="w").grid(row=0, column=1, padx=4, pady=8, sticky="ew")
        
        # Complete button (only if not done)
        if not task["completed"]:
            ctk.CTkButton(row, text="✓", width=32,
                          fg_color="#3b82f6", hover_color="#2563eb",
                          corner_radius=6,
                          command=lambda tid=task["id"]: self._complete_task(tid)
                          ).grid(row=0, column=2, padx=4, pady=8)
        
        # Delete button
        ctk.CTkButton(row, text="✕", width=32,
                      fg_color="#f87171", hover_color="#ef4444",
                      corner_radius=6,
                      command=lambda tid=task["id"]: self._delete_task(tid)
                      ).grid(row=0, column=3, padx=(0,8), pady=8)
    
    def _complete_task(self, task_id):
        db.complete_task(task_id)
        self._load_tasks_for_date(self.selected_date)
        self._load_calendar()
    
    def _delete_task(self, task_id):
        db.delete_task(task_id)
        self._load_tasks_for_date(self.selected_date)
        self._load_calendar()
    
    def _open_add_task_dialog(self):
        """Open a small dialog to add a task manually."""
        dialog = ctk.CTkToplevel(self)
        dialog.title("Add Task")
        dialog.geometry("400x300")
        dialog.grab_set()
        dialog.lift()
        
        ctk.CTkLabel(dialog, text="Task title:",
                     font=ctk.CTkFont(size=13)).pack(padx=20, pady=(20,4), anchor="w")
        title_entry = ctk.CTkEntry(dialog, placeholder_text="e.g. Team meeting",
                                   font=ctk.CTkFont(size=13))
        title_entry.pack(padx=20, fill="x")
        
        ctk.CTkLabel(dialog, text="Date (YYYY-MM-DD):",
                     font=ctk.CTkFont(size=13)).pack(padx=20, pady=(12,4), anchor="w")
        date_entry = ctk.CTkEntry(dialog, font=ctk.CTkFont(size=13))
        date_entry.insert(0, self.selected_date.strftime("%Y-%m-%d"))
        date_entry.pack(padx=20, fill="x")
        
        ctk.CTkLabel(dialog, text="Time (HH:MM, optional):",
                     font=ctk.CTkFont(size=13)).pack(padx=20, pady=(12,4), anchor="w")
        time_entry = ctk.CTkEntry(dialog, placeholder_text="e.g. 14:30",
                                  font=ctk.CTkFont(size=13))
        time_entry.pack(padx=20, fill="x")
        
        def save():
            title = title_entry.get().strip()
            date = date_entry.get().strip()
            time = time_entry.get().strip() or None
            if title and date:
                db.add_task(title, date, time)
                self._load_tasks_for_date(self.selected_date)
                self._load_calendar()
                dialog.destroy()
        
        ctk.CTkButton(dialog, text="Add Task", command=save,
                      fg_color="#3b82f6", hover_color="#2563eb",
                      corner_radius=8).pack(pady=20)
    
    def refresh(self):
        """Public method — called from ui.py after Luna adds a task."""
        self._load_calendar()
        self._load_tasks_for_date(self.selected_date)
