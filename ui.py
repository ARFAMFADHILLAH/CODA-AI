import tkinter as tk
from tkinter import font
import queue
import time

class CodaUI:
    """UI lingkaran minimalis yang bisa diklik."""

    COLORS = {
        "bg": "#111827",
        "text": "#ffffff",
        "accent": "#38bdf8",
        "accent_green": "#34d399",
        "accent_blue": "#60a5fa"
    }

    def __init__(self, on_click=None):
        self.root = tk.Tk()
        self.root.withdraw()
        self.on_click = on_click

        self.radius = 40
        self.width = 80
        self.height = 80
        self.status = "idle"

        self.create_widgets()
        self.position_window()
        self.show()
        self.greet()

    def create_widgets(self):
        self.canvas = tk.Canvas(
            self.root,
            bg=self.COLORS["bg"],
            highlightthickness=0,
            width=self.width,
            height=self.height
        )
        self.canvas.pack()

        self.labels = {}
        for state in ["idle", "listening", "thinking", "speaking"]:
            label = tk.Label(
                self.root,
                bg=self.COLORS["bg"],
                fg=self.COLORS["text"],
                font=("Segoe UI", 10),
                text=""
            )
            label.pack(anchor=tk.CENTER)
            self.labels[state] = label

        self.after_cancelled_id = None

    def position_window(self):
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        taskbar_height = 40

        x = (screen_width - self.width) // 2
        y = screen_height - self.height - taskbar_height

        self.canvas.place(x=x, y=y, width=self.width, height=self.height)

    def create_circle(self, color):
        x, y = self.width // 2, self.height // 2
        self.canvas.create_oval(
            x - self.radius - 2, y - self.radius - 2,
            x + self.radius + 2, y + self.radius + 2,
            outline=color, width=3
        )
        self.canvas.create_oval(
            x - self.radius, y - self.radius,
            x + self.radius, y + self.radius,
            fill=color
        )

    def show(self):
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 1)

        if self.status == "idle":
            self.create_circle(self.COLORS["accent"])
        elif self.status == "listening":
            self.create_circle(self.COLORS["accent_green"])
        elif self.status == "thinking":
            self.create_circle(self.COLORS["accent_blue"])
        elif self.status == "speaking":
            self.create_circle(self.COLORS["accent"])

    def update_status(self, new_status, text=None):
        prev_status = self.status
        self.status = new_status

        for state, label in self.labels.items():
            if state == new_status:
                label.config(text=text)

        if prev_status != "idle" and new_status == "idle":
            if self.after_cancelled_id:
                self.root.after_cancel(self.after_cancelled_id)
            self.after_cancelled_id = self.root.after(100, self.hide)
        else:
            if self.after_cancelled_id:
                self.root.after_cancel(self.after_cancelled_id)
            self.after_cancelled_id = self.root.after(0, self.show)

    def hide(self):
        self.root.attributes("-alpha", 0)

    def update_text(self, text):
        self.update_status("speaking", text)

    def greet(self):
        if self.on_click:
            self.on_click()
        self.update_status("idle", "Halo, Coda di sini")

    def destroy(self):
        if self.after_cancelled_id:
            self.root.after_cancel(self.after_cancelled_id)
        self.root.destroy()
