import tkinter as tk
from tkinter import messagebox
import sqlite3
import os
import time
import sys
import math

# ---------------- SETTINGS ----------------

MAX_GAP = 5
UPDATE_INTERVAL = 1000
MAX_NAME_LENGTH = 40

# ---------------- DATABASE LOCATION ----------------

# Database stays next to the Python file or EXE

if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DB_FILE = os.path.join(BASE_DIR, "project_times.db")

# ---------------- DATABASE ----------------

conn = sqlite3.connect(DB_FILE, timeout=5)
conn.execute("PRAGMA busy_timeout = 5000")

cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    seconds REAL NOT NULL DEFAULT 0
)
""")

conn.commit()


# ---------------- APPLICATION ----------------

class TimeTracker:

    def __init__(self, root):

        self.root = root
        self.root.title("Project Time Tracker")
        self.root.geometry("370x430")
        self.root.resizable(False, False)
        self.root.attributes("-topmost", True)
        self.root.configure(bg="#f0f0f0")

        self.active_project = None
        self.last_tick = None
        self.project_rows = {}
        self.closing = False

        # Header

        tk.Label(
            root,
            text="PROJECT TIME TRACKER",
            font=("Arial", 12, "bold"),
            bg="#f0f0f0"
        ).pack(pady=10)

        # Always on top

        self.topmost_var = tk.BooleanVar(value=True)

        tk.Checkbutton(
            root,
            text="Always on top",
            variable=self.topmost_var,
            command=self.toggle_topmost,
            bg="#f0f0f0"
        ).pack()

        # Project list

        self.project_frame = tk.Frame(
            root,
            bg="white",
            bd=1,
            relief="solid"
        )

        self.project_frame.pack(
            fill="both",
            expand=True,
            padx=12,
            pady=10
        )

        # Stop all

        tk.Button(
            root,
            text="STOP ALL",
            command=self.stop_all,
            bg="#d9534f",
            fg="white",
            font=("Arial", 10, "bold"),
            width=22
        ).pack(pady=5)

        # Reset

        tk.Button(
            root,
            text="RESET ALL TIMES",
            command=self.reset_all,
            width=22
        ).pack(pady=(5, 12))

        self.load_projects()
        self.add_empty_row()

        self.root.protocol(
            "WM_DELETE_WINDOW",
            self.close_app
        )

        self.update_timers()

    # ---------------- FORMAT TIME ----------------

    def format_time(self, seconds):

        try:
            seconds = float(seconds)

            if not math.isfinite(seconds) or seconds < 0:
                seconds = 0

        except (ValueError, TypeError, OverflowError):
            seconds = 0

        seconds = int(seconds)

        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        secs = seconds % 60

        return f"{hours:02}:{minutes:02}:{secs:02}"

    # ---------------- LOAD PROJECTS ----------------

    def load_projects(self):

        cursor.execute(
            "SELECT id, name, seconds FROM projects ORDER BY id"
        )

        for project_id, name, seconds in cursor.fetchall():

            try:
                seconds = float(seconds)

                if not math.isfinite(seconds) or seconds < 0:
                    seconds = 0

            except (ValueError, TypeError, OverflowError):
                seconds = 0

            cursor.execute(
                "UPDATE projects SET seconds = ? WHERE id = ?",
                (seconds, project_id)
            )

            self.create_project_row(
                project_id,
                name,
                seconds
            )

        conn.commit()

    # ---------------- CREATE PROJECT ROW ----------------

    def create_project_row(self, project_id, name, seconds):

        row = tk.Frame(
            self.project_frame,
            bg="white"
        )

        row.pack(
            fill="x",
            padx=5,
            pady=4
        )

        # Play / Pause button

        play_button = tk.Button(
            row,
            text="▶",
            width=3,
            command=lambda pid=project_id: self.toggle_project(pid)
        )

        play_button.pack(side="left", padx=3)

        # Project name

        name_label = tk.Label(
            row,
            text=name,
            bg="white",
            anchor="w",
            width=13,
            font=("Arial", 9)
        )

        name_label.pack(side="left", padx=3)

        # Time

        time_label = tk.Label(
            row,
            text=self.format_time(seconds),
            bg="white",
            font=("Arial", 9, "bold"),
            width=10
        )

        time_label.pack(side="right", padx=3)

        # Delete button

        delete_button = tk.Button(
            row,
            text="×",
            width=2,
            fg="#d9534f",
            font=("Arial", 10, "bold"),
            relief="flat",
            bg="white",
            command=lambda pid=project_id: self.delete_project(pid)
        )

        delete_button.pack(side="right", padx=2)

        self.project_rows[project_id] = {
            "row": row,
            "button": play_button,
            "time_label": time_label,
            "seconds": seconds,
            "default_bg": play_button.cget("bg")
        }

    # ---------------- DELETE PROJECT ----------------

    def delete_project(self, project_id):

        confirm = messagebox.askyesno(
            "Delete Project",
            "Delete this project and all its recorded time?"
        )

        if not confirm:
            return

        if self.active_project == project_id:

            self.save_active_time()

            self.active_project = None
            self.last_tick = None

        cursor.execute(
            "DELETE FROM projects WHERE id = ?",
            (project_id,)
        )

        conn.commit()

        self.project_rows[project_id]["row"].destroy()

        del self.project_rows[project_id]

        self.update_buttons()

    # ---------------- EMPTY PROJECT ROW ----------------

    def add_empty_row(self):

        row = tk.Frame(
            self.project_frame,
            bg="white"
        )

        row.pack(
            fill="x",
            padx=5,
            pady=4
        )

        tk.Label(
            row,
            text="＋",
            bg="white",
            width=3
        ).pack(side="left", padx=3)

        entry = tk.Entry(
            row,
            font=("Arial", 9),
            relief="flat",
            bg="#f5f5f5"
        )

        entry.pack(
            side="left",
            fill="x",
            expand=True,
            padx=3,
            ipady=3
        )

        entry.bind(
            "<Return>",
            lambda event: self.save_new_project(entry, row)
        )

        entry.bind(
            "<FocusOut>",
            lambda event: self.save_new_project(entry, row)
        )

    def save_new_project(self, entry, row):

        if not row.winfo_exists():
            return

        name = entry.get().strip()

        if not name:
            return

        if len(name) > MAX_NAME_LENGTH:

            messagebox.showwarning(
                "Name too long",
                f"Project names must be {MAX_NAME_LENGTH} characters or fewer."
            )

            entry.focus_set()
            return

        cursor.execute(
            "SELECT id FROM projects WHERE name = ? COLLATE NOCASE",
            (name,)
        )

        if cursor.fetchone():

            messagebox.showwarning(
                "Project exists",
                "This project already exists."
            )

            entry.focus_set()
            return

        try:

            cursor.execute(
                "INSERT INTO projects (name, seconds) VALUES (?, 0)",
                (name,)
            )

            conn.commit()

        except sqlite3.IntegrityError:

            messagebox.showwarning(
                "Project exists",
                "This project already exists."
            )

            entry.focus_set()
            return

        project_id = cursor.lastrowid

        row.destroy()

        self.create_project_row(
            project_id,
            name,
            0
        )

        self.add_empty_row()

    # ---------------- PLAY / PAUSE ----------------

    def toggle_project(self, project_id):

        if self.active_project == project_id:

            self.save_active_time()

            self.active_project = None
            self.last_tick = None

        else:

            if self.active_project is not None:
                self.save_active_time()

            self.active_project = project_id
            self.last_tick = time.monotonic()

        self.update_buttons()

    # ---------------- SAVE ACTIVE TIME ----------------

    def save_active_time(self):

        if self.active_project is None:
            return False

        now = time.monotonic()
        elapsed = now - self.last_tick

        # Detect long interruptions, including computer sleep

        if elapsed > MAX_GAP:

            self.active_project = None
            self.last_tick = None

            self.update_buttons()

            messagebox.showwarning(
                "Timer paused",
                "A long interruption was detected. "
                "The timer has been paused to prevent incorrect time recording."
            )

            return False

        project_id = self.active_project

        self.project_rows[project_id]["seconds"] += elapsed

        cursor.execute(
            "UPDATE projects SET seconds = seconds + ? WHERE id = ?",
            (elapsed, project_id)
        )

        conn.commit()

        self.last_tick = now

        self.project_rows[project_id]["time_label"].config(
            text=self.format_time(
                self.project_rows[project_id]["seconds"]
            )
        )

        return True

    # ---------------- STOP ALL ----------------

    def stop_all(self):

        if self.active_project is not None:
            self.save_active_time()

        self.active_project = None
        self.last_tick = None

        self.update_buttons()

    # ---------------- RESET ----------------

    def reset_all(self):

        confirm = messagebox.askyesno(
            "Reset Times",
            "Reset all project times to zero?"
        )

        if not confirm:
            return

        self.active_project = None
        self.last_tick = None

        cursor.execute(
            "UPDATE projects SET seconds = 0"
        )

        conn.commit()

        for data in self.project_rows.values():

            data["seconds"] = 0

            data["time_label"].config(
                text="00:00:00"
            )

        self.update_buttons()

    # ---------------- UPDATE BUTTONS ----------------

    def update_buttons(self):

        for project_id, data in self.project_rows.items():

            if project_id == self.active_project:

                data["button"].config(
                    text="❚❚",
                    bg="#f0ad4e"
                )

            else:

                data["button"].config(
                    text="▶",
                    bg=data["default_bg"]
                )

    # ---------------- TIMER DISPLAY ----------------

    def update_timers(self):

        if self.closing:
            return

        if self.active_project is not None:
            self.save_active_time()

        if not self.closing:
            self.root.after(
                UPDATE_INTERVAL,
                self.update_timers
            )

    # ---------------- WINDOW SETTINGS ----------------

    def toggle_topmost(self):

        self.root.attributes(
            "-topmost",
            self.topmost_var.get()
        )

    # ---------------- CLOSE ----------------

    def close_app(self):

        self.closing = True

        if self.active_project is not None:
            self.save_active_time()

        conn.commit()
        conn.close()

        self.root.destroy()


# ---------------- RUN ----------------

if __name__ == "__main__":

    root = tk.Tk()
    app = TimeTracker(root)
    root.mainloop()