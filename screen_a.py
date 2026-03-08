import tkinter as tk
from tkinter import Canvas, Toplevel
from PIL import Image, ImageGrab, ImageTk
from pynput import keyboard
import os
import datetime
import subprocess
import threading
import ctypes

# Set DPI awareness for accurate screen capture on Windows
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

class ScreenCaptureTool:
    def __init__(self):
        self.root = tk.Tk()
        self.root.withdraw()  # Hide the main window
        
        # Variables to store coordinates
        self.start_x = 0
        self.start_y = 0
        self.cur_x = 0
        self.cur_y = 0
        
        self.rect_id = None
        self.overlay_window = None
        self.canvas = None
        self.screenshot_image = None
        self.tk_image = None
        
        self.is_capturing_active = False # Flag to prevent duplicate runs

        # Ensure capture directory exists
        self.capture_dir = os.path.join(os.getcwd(), "captured_images")
        if not os.path.exists(self.capture_dir):
            os.makedirs(self.capture_dir)

        # Start Hotkey Listener
        self.listener = keyboard.GlobalHotKeys({
            '<ctrl>+<shift>+a': self.on_activate
        })
        self.listener.start()

        print("ScreenA Tool Started.")
        print("Press Ctrl + Shift + A to capture.")
        print("Press Ctrl + C in this terminal to exit.")
        
        self.root.mainloop()

    def on_activate(self):
        """Triggered by Hotkey. Must allow Tkinter to handle GUI in main thread."""
        if not self.is_capturing_active:
            self.root.after(0, self.start_capture)

    def start_capture(self):
        self.is_capturing_active = True
        
        # 1. Take specific screenshot
        # Grab full screen
        self.screenshot_image = ImageGrab.grab(all_screens=True)
        self.tk_image = ImageTk.PhotoImage(self.screenshot_image)
        
        # 2. Setup Overlay Window
        self.overlay_window = Toplevel(self.root)
        self.overlay_window.attributes('-fullscreen', True)
        self.overlay_window.attributes('-topmost', True)
        self.overlay_window.attributes('-alpha', 1.0) # Full opacity window, we handle transparency content manually
        
        # Remove window decorations just in case (though fullscreen usually does this)
        self.overlay_window.overrideredirect(True)
        
        # 3. Canvas
        self.canvas = Canvas(self.overlay_window, cursor="cross", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        
        # Draw the screenshot as the background
        self.canvas.create_image(0, 0, image=self.tk_image, anchor="nw")
        
        # Draw semi-transparent white overlay
        # Tkinter canvas doesn't support alpha values for rectangles directly easily without images
        # So we create a semi-transparent image to overlay
        width, height = self.screenshot_image.size
        
        # Create a white overlay image with alpha
        overlay_img = Image.new('RGBA', (width, height), (255, 255, 255, 100)) # White, 100/255 alpha (~40%)
        self.tk_overlay = ImageTk.PhotoImage(overlay_img)
        self.canvas.create_image(0, 0, image=self.tk_overlay, anchor="nw")
        
        # Bind Events - CHANGED TO LEFT CLICK (<Button-1>)
        self.canvas.bind("<ButtonPress-1>", self.on_button_press) # Left click
        self.canvas.bind("<B1-Motion>", self.on_move_press)       # Left drag
        self.canvas.bind("<ButtonRelease-1>", self.on_button_release) # Left release
        self.overlay_window.bind("<Escape>", self.cancel_capture)

    def on_button_press(self, event):
        # Save start coordinates
        self.start_x = self.canvas.canvasx(event.x)
        self.start_y = self.canvas.canvasy(event.y)
        
        # Draw initial rectangle (border only initially)
        self.rect_id = self.canvas.create_rectangle(
            self.start_x, self.start_y, self.start_x, self.start_y, 
            outline='#3EB489', width=1) # Mint color

    def on_move_press(self, event):
        self.cur_x = self.canvas.canvasx(event.x)
        self.cur_y = self.canvas.canvasy(event.y)
        
        # Update rectangle coords
        self.canvas.coords(self.rect_id, self.start_x, self.start_y, self.cur_x, self.cur_y)
        
        # "Clear" the overlay selection
        # We do this by redrawing the chunk of the ORIGINAL screenshot over the overlay
        # It's a bit heavy to do on every mouse move, but modern PCs handle it okay.
        # Better optimization: delete old 'clear' image item and invoke new one.
        
        # 1. Calculate integer coords
        x1, y1 = int(self.start_x), int(self.start_y)
        x2, y2 = int(self.cur_x), int(self.cur_y)
        
        # Normalize
        left = min(x1, x2)
        top = min(y1, y2)
        right = max(x1, x2)
        bottom = max(y1, y2)
        
        if right - left > 0 and bottom - top > 0:
            # Crop from original screenshot
            crop = self.screenshot_image.crop((left, top, right, bottom))
            self.current_crop_tk = ImageTk.PhotoImage(crop)
            
            # Remove previous "clear" area if exists (we tag it)
            self.canvas.delete("clear_area")
            
            # Draw the original image chunk on top of the white overlay
            self.canvas.create_image(left, top, image=self.current_crop_tk, anchor="nw", tags="clear_area")
            
            # Raise the border to be on top of the clear image
            self.canvas.tag_raise(self.rect_id)

    def on_button_release(self, event):
        # Calculate final coordinates
        x1, y1 = int(self.start_x), int(self.start_y)
        x2, y2 = int(self.canvas.canvasx(event.x)), int(self.canvas.canvasy(event.y))

        # Normalize coordinates
        left = min(x1, x2)
        top = min(y1, y2)
        right = max(x1, x2)
        bottom = max(y1, y2)

        # Close overlay immediately
        self.overlay_window.destroy()
        self.overlay_window = None
        
        self.is_capturing_active = False

        # Process Capture if area is valid
        if right - left > 5 and bottom - top > 5:
            # Capture and save in a separate thread so the GUI overlay closes INSTANTLY
            threading.Thread(target=self.save_capture, args=(left, top, right, bottom)).start()
            
    def cancel_capture(self, event):
        if self.overlay_window:
            self.overlay_window.destroy()
            self.overlay_window = None
        self.is_capturing_active = False

    def save_capture(self, left, top, right, bottom):
        try:
            # Crop form original image
            cropped_image = self.screenshot_image.crop((left, top, right, bottom))
            
            filename = f"Capture_{datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.png"
            filepath = os.path.join(self.capture_dir, filename)
            
            cropped_image.save(filepath)
            print(f"Saved: {filepath}")
            
            # Use ctypes to rapidly check open window titles without blocking or flashing consoles
            EnumWindows = ctypes.windll.user32.EnumWindows
            EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int))
            GetWindowText = ctypes.windll.user32.GetWindowTextW
            GetWindowTextLength = ctypes.windll.user32.GetWindowTextLengthW
            IsWindowVisible = ctypes.windll.user32.IsWindowVisible

            is_open = False
            def foreach_window(hwnd, lParam):
                nonlocal is_open
                if IsWindowVisible(hwnd):
                    length = GetWindowTextLength(hwnd)
                    buff = ctypes.create_unicode_buffer(length + 1)
                    GetWindowText(hwnd, buff, length + 1)
                    # Check if 'captured_images' folder title is open
                    if os.path.basename(self.capture_dir).lower() in buff.value.lower():
                        is_open = True
                return True
                
            EnumWindows(EnumWindowsProc(foreach_window), 0)
            
            if not is_open:
                subprocess.Popen(f'explorer /select,"{filepath}"')
                print("Opened a new Explorer window.")
            else:
                print("Folder is already open! Skipping to prevent overlapping windows.")
                
        except Exception as e:
            print(f"Error saving capture: {e}")

if __name__ == "__main__":
    app = ScreenCaptureTool()
