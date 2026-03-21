import tkinter as tk
from tkinter import messagebox
from pynput import keyboard
import os
import subprocess
import ctypes
import time

# Set DPI awareness for accurate screen capture on Windows
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

class ScreenBLauncher:
    def __init__(self):
        # Kill other running instances first
        try:
            current_pid = os.getpid()
            ps = (
                "Get-CimInstance Win32_Process -Filter \"Name='python.exe' OR Name='pythonw.exe'\" | "
                "Where-Object { $_.CommandLine -like '*screen_B.py*' -and $_.ProcessId -ne %d } | "
                "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
            ) % current_pid
            subprocess.Popen(["powershell", "-NoProfile", "-Command", ps])
        except Exception:
            pass

        # Single-instance guard
        self.instance_mutex = None
        try:
            self.instance_mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "ScreenBLauncher_SingleInstance")
            if ctypes.windll.kernel32.GetLastError() == 183:
                return
        except Exception:
            pass

        self.root = tk.Tk()
        self.root.withdraw()  # Hide the main window

        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.capture_dir = os.path.join(self.base_dir, "captured_images")

        # Start Hotkey Listener
        self.listener = keyboard.GlobalHotKeys({
            '<ctrl>+<shift>+a': self.on_activate,
        })
        self.listener.start()

        print("ScreenB Launcher Started.")
        print("Press Ctrl + Shift + A to open captured_images.")
        print("Press Ctrl + C in this terminal to exit.")

        self.root.mainloop()

    def on_activate(self):
        self.root.after(0, self.open_latest_in_folder)

    def open_latest_in_folder(self):
        # If folder window is already open, do nothing (prevents duplicate windows).
        if self.is_capture_folder_open():
            return

        latest = self.get_latest_file(self.capture_dir)
        if latest:
            self.open_in_explorer(latest)
        else:
            self.open_folder_only()

    def open_folder_only(self):
        try:
            subprocess.Popen(["explorer.exe", self.capture_dir])
        except Exception:
            pass

    def open_in_explorer(self, file_path):
        try:
            subprocess.Popen(["explorer.exe", "/select,", file_path])
        except Exception:
            try:
                self.open_folder_only()
            except Exception:
                pass

    def get_latest_file(self, folder):
        try:
            if not os.path.isdir(folder):
                return None
            files = [
                os.path.join(folder, f)
                for f in os.listdir(folder)
                if os.path.isfile(os.path.join(folder, f))
            ]
            if not files:
                return None
            return max(files, key=os.path.getmtime)
        except Exception:
            return None

    def is_capture_folder_open(self):
        try:
            capture_name = os.path.basename(self.capture_dir).lower()
            user32 = ctypes.windll.user32
            IsWindowVisible = user32.IsWindowVisible
            GetWindowText = user32.GetWindowTextW
            GetWindowTextLength = user32.GetWindowTextLengthW

            found = ctypes.c_bool(False)

            @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int))
            def enum_proc(hwnd, lParam):
                if IsWindowVisible(hwnd):
                    length = GetWindowTextLength(hwnd)
                    if length > 0:
                        buff = ctypes.create_unicode_buffer(length + 1)
                        GetWindowText(hwnd, buff, length + 1)
                        title = buff.value.lower()
                        if capture_name in title:
                            found.value = True
                            return False
                return True

            user32.EnumWindows(enum_proc, 0)
            return bool(found.value)
        except Exception:
            return False

if __name__ == "__main__":
    app = ScreenBLauncher()
