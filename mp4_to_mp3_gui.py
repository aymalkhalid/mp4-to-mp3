import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from moviepy import VideoFileClip, AudioFileClip
from moviepy.audio.io.ffmpeg_audiowriter import FFMPEG_AudioWriter
import ctypes
import os
import queue
import sys
import tempfile
import threading
from pathlib import Path


class ConversionError(Exception):
    """A failure with a message that can be shown to the user as it is."""


class ConversionCancelled(Exception):
    """The user stopped the conversion."""


def enable_high_dpi():
    """Ask Windows not to stretch (and blur) the window. Call before tk.Tk()."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass


def resource_path(name):
    """Path of a bundled file, both from source and inside the .exe."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / name


class MP4ToMP3Converter:
    SUPPORTED_INPUT_EXTENSIONS = {".mp4", ".wav"}
    HIGH_QUALITY_MP3_CODEC = "libmp3lame"
    DEFAULT_MP3_BITRATE = "320k"
    MP3_BITRATE_OPTIONS = ("192k", "256k", "320k")
    AUDIO_CHUNK_SIZE = 2000
    POLL_INTERVAL_MS = 100

    def __init__(self, root):
        self.root = root
        self.root.title("MP4/WAV to MP3 Converter")
        self.set_window_icon()
        self.root.resizable(True, True)
        self.is_fullscreen = False
        self.set_startup_window_size()
        
        # Configure style
        self.style = ttk.Style()
        self.style.theme_use('clam')
        
        # Variables
        self.input_file = tk.StringVar()
        self.output_file = tk.StringVar()
        self.mp3_quality = tk.StringVar(value=self.DEFAULT_MP3_BITRATE)
        self.conversion_running = False
        self.input_has_audio = True
        self.confirmed_output = None  # Existing file already confirmed in the Save dialog
        self.cancel_event = threading.Event()
        self.conversion_events = queue.Queue()  # Worker thread -> window
        self.closing = False
        
        self.setup_ui()
        self.setup_window_bindings()

    def set_window_icon(self):
        try:
            self.root.iconbitmap(default=str(resource_path("icon.ico")))
        except tk.TclError:
            pass  # Keep the default icon

    def set_startup_window_size(self):
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()

        # Text grows with Windows display scaling, so the pixel limits must too.
        scale = max(1.0, self.root.winfo_fpixels("1i") / 96)
        max_width = int(screen_width * 0.9)
        max_height = int(screen_height * 0.85)
        self.root.minsize(min(int(700 * scale), max_width), min(int(500 * scale), max_height))

        # Start in normal mode with a practical "half-screen-ish" size.
        width = max(int(780 * scale), min(int(1200 * scale), int(screen_width * 0.55)))
        height = max(int(540 * scale), min(int(800 * scale), int(screen_height * 0.68)))
        width = min(width, max_width)
        height = min(height, max_height)

        x = max(0, (screen_width - width) // 2)
        y = max(0, (screen_height - height) // 3)

        self.root.geometry(f"{width}x{height}+{x}+{y}")
        self.root.state("normal")
        
    def setup_ui(self):
        # Main frame
        self.main_frame = ttk.Frame(self.root, padding="20")
        self.main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        self.main_frame.columnconfigure(1, weight=1)
        self.main_frame.rowconfigure(8, weight=1)
        
        # Title
        title_label = ttk.Label(self.main_frame, text="MP4/WAV to MP3 Converter",
                               font=('Helvetica', 16, 'bold'))
        title_label.grid(row=0, column=0, columnspan=3, pady=(0, 20))
        
        # Input file selection
        ttk.Label(self.main_frame, text="Input MP4/WAV File:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.input_entry = ttk.Entry(self.main_frame, textvariable=self.input_file, width=50)
        self.input_entry.grid(row=1, column=1, sticky=(tk.W, tk.E), padx=(10, 5), pady=5)
        self.input_browse_button = ttk.Button(self.main_frame, text="Browse", 
                                              command=self.browse_input_file)
        self.input_browse_button.grid(row=1, column=2, pady=5)
        
        # Output file selection
        ttk.Label(self.main_frame, text="Output MP3 File:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.output_entry = ttk.Entry(self.main_frame, textvariable=self.output_file, width=50)
        self.output_entry.grid(row=2, column=1, sticky=(tk.W, tk.E), padx=(10, 5), pady=5)
        self.output_browse_button = ttk.Button(self.main_frame, text="Browse", 
                                               command=self.browse_output_file)
        self.output_browse_button.grid(row=2, column=2, pady=5)

        # MP3 quality selection
        ttk.Label(self.main_frame, text="MP3 Quality:").grid(row=3, column=0, sticky=tk.W, pady=5)
        self.quality_combo = ttk.Combobox(
            self.main_frame,
            textvariable=self.mp3_quality,
            values=self.MP3_BITRATE_OPTIONS,
            state="readonly",
            width=12
        )
        self.quality_combo.grid(row=3, column=1, sticky=tk.W, padx=(10, 5), pady=5)
        self.quality_combo.set(self.DEFAULT_MP3_BITRATE)

        # View controls
        view_controls = ttk.Frame(self.main_frame)
        view_controls.grid(row=4, column=0, columnspan=3, pady=(10, 5))
        self.view_toggle_button = ttk.Button(
            view_controls,
            text="Maximize (F11)",
            command=self.toggle_window_view
        )
        self.view_toggle_button.grid(row=0, column=0, padx=5)
        ttk.Button(
            view_controls,
            text="Normal View (Esc)",
            command=self.set_normal_view
        ).grid(row=0, column=1, padx=5)
        
        # Convert and Cancel buttons
        convert_controls = ttk.Frame(self.main_frame)
        convert_controls.grid(row=5, column=0, columnspan=3, pady=15)
        self.convert_button = ttk.Button(convert_controls, text="Convert to MP3", 
                                        command=self.start_conversion)
        self.convert_button.grid(row=0, column=0, padx=5)
        self.cancel_button = ttk.Button(convert_controls, text="Cancel",
                                        command=self.cancel_conversion, state='disabled')
        self.cancel_button.grid(row=0, column=1, padx=5)
        
        # Progress bar
        self.progress = ttk.Progressbar(self.main_frame, mode='determinate', maximum=100)
        self.progress.grid(row=6, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=5)
        
        # Status label
        self.status_label = ttk.Label(self.main_frame, text="Ready to convert", foreground="green")
        self.status_label.grid(row=7, column=0, columnspan=3, pady=5)
        
        # File info frame
        info_frame = ttk.LabelFrame(self.main_frame, text="File Information", padding="10")
        info_frame.grid(row=8, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(20, 0))
        info_frame.columnconfigure(0, weight=1)
        
        self.info_text = tk.Text(info_frame, height=10, width=70, wrap=tk.WORD)
        scrollbar = ttk.Scrollbar(info_frame, orient="vertical", command=self.info_text.yview)
        self.info_text.configure(yscrollcommand=scrollbar.set)
        
        self.info_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        
        info_frame.rowconfigure(0, weight=1)

    def setup_window_bindings(self):
        self.root.bind("<F11>", self.toggle_window_view)
        self.root.bind("<Escape>", self.set_normal_view)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.input_file.trace_add("write", self.on_input_changed)

    def toggle_window_view(self, event=None):
        if self.is_fullscreen:
            self.set_normal_view()
        else:
            self.set_fullscreen_view()

    def set_fullscreen_view(self, event=None):
        self.is_fullscreen = True
        self.root.state("zoomed")
        self.view_toggle_button.config(text="Restore (F11)")

    def set_normal_view(self, event=None):
        self.is_fullscreen = False
        self.root.state("normal")
        self.view_toggle_button.config(text="Maximize (F11)")
        
    def on_input_changed(self, *args):
        # A new input has not been checked yet, so allow converting again.
        self.input_has_audio = True
        if not self.conversion_running:
            self.convert_button.config(state='normal')
            self.progress.config(value=0)
            self.status_label.config(text="Ready to convert", foreground="green")

    def set_controls_running(self, running):
        """Lock the inputs while converting and unlock them afterwards."""
        self.conversion_running = running
        state = 'disabled' if running else 'normal'
        for widget in (self.input_entry, self.input_browse_button,
                       self.output_entry, self.output_browse_button, self.convert_button):
            widget.config(state=state)
        self.quality_combo.config(state='disabled' if running else 'readonly')
        self.cancel_button.config(state='normal' if running else 'disabled')

    def on_close(self):
        if self.conversion_running:
            if not messagebox.askyesno(
                "Conversion is running",
                "Stop the conversion and close the app?\nThe unfinished MP3 will be deleted.",
                icon="warning", default="no"
            ):
                return
        if self.conversion_running:
            # Close once the worker has stopped and removed its unfinished file.
            self.closing = True
            self.cancel_conversion()
        else:
            self.root.destroy()

    def browse_input_file(self):
        filename = filedialog.askopenfilename(
            title="Select MP4 or WAV file",
            filetypes=[
                ("Media files", "*.mp4 *.wav"),
                ("MP4 files", "*.mp4"),
                ("WAV files", "*.wav"),
                ("All files", "*.*")
            ]
        )
        if filename:
            self.input_file.set(filename)
            # Keep output in the same directory as the selected input file
            input_path = Path(filename)
            output_path = input_path.with_suffix('.mp3')
            self.output_file.set(str(output_path))
            self.show_file_info(filename)
            
    def browse_output_file(self):
        input_path = Path(self.input_file.get()) if self.input_file.get() else None
        if input_path:
            default_dir = str(input_path.parent)
            default_name = input_path.with_suffix('.mp3').name
        else:
            default_dir = os.path.join(os.path.expanduser("~"), "Documents")
            default_name = Path(self.output_file.get()).name if self.output_file.get() else "output.mp3"
        
        filename = filedialog.asksaveasfilename(
            title="Save MP3 file as",
            defaultextension=".mp3",
            initialdir=default_dir,
            initialfile=default_name,
            filetypes=[("MP3 files", "*.mp3"), ("All files", "*.*")]
        )
        if filename:
            self.output_file.set(filename)
            # The Save dialog has already asked about replacing an existing file
            self.confirmed_output = Path(filename) if os.path.exists(filename) else None
            
    def show_file_info(self, filename):
        try:
            # Get file size
            file_size = os.path.getsize(filename) / (1024 * 1024)  # MB
            input_path = Path(filename)
            input_ext = input_path.suffix.lower()

            info = f"File: {os.path.basename(filename)}\n"
            info += f"Size: {file_size:.1f} MB\n"

            if input_ext == ".mp4":
                with VideoFileClip(filename) as video:
                    duration = video.duration
                    fps = video.fps
                    resolution = f"{video.w}x{video.h}"
                    has_audio = video.audio is not None

                info += "Type: Video (MP4)\n"
                info += f"Duration: {duration:.1f} seconds ({duration//60:.0f}m {duration%60:.0f}s)\n"
                info += f"Resolution: {resolution}\n"
                info += f"FPS: {fps:.1f}\n"
                info += f"Has Audio: {'Yes' if has_audio else 'No'}\n"
                if not has_audio:
                    self.input_has_audio = False
                    self.convert_button.config(state='disabled')
                    self.status_label.config(text="This video has no audio to convert", foreground="red")
            elif input_ext == ".wav":
                with AudioFileClip(filename) as audio:
                    duration = audio.duration
                    sample_rate = getattr(audio, "fps", "Unknown")
                    channels = getattr(audio, "nchannels", "Unknown")

                info += "Type: Audio (WAV)\n"
                info += f"Duration: {duration:.1f} seconds ({duration//60:.0f}m {duration%60:.0f}s)\n"
                info += f"Sample Rate: {sample_rate} Hz\n"
                info += f"Channels: {channels}\n"
            else:
                raise Exception("Unsupported input format. Please select an MP4 or WAV file.")
            
            self.info_text.delete(1.0, tk.END)
            self.info_text.insert(1.0, info)
            
        except Exception as e:
            self.info_text.delete(1.0, tk.END)
            self.info_text.insert(1.0, f"Error reading file info: {str(e)}")
            
    def resolve_output_path(self, input_path):
        """Turn the output field into a full path ending in .mp3."""
        output_path = Path(self.output_file.get().strip().strip('"'))
        if not output_path.is_absolute():
            output_path = input_path.parent / output_path
        if output_path.is_dir():
            return output_path / f"{input_path.stem}.mp3"

        suffix = output_path.suffix.lower()
        if suffix in self.SUPPORTED_INPUT_EXTENSIONS:
            return output_path.with_suffix(".mp3")
        if suffix != ".mp3":
            # Append, so that a name such as "my.song" stays complete
            return output_path.with_name(output_path.name + ".mp3")
        return output_path

    def start_conversion(self):
        if self.conversion_running:
            messagebox.showwarning("Warning", "Conversion is already running")
            return

        input_name = self.input_file.get().strip().strip('"')
        if not input_name:
            messagebox.showerror("Error", "Please select an input MP4 or WAV file")
            return
            
        if not self.output_file.get().strip().strip('"'):
            messagebox.showerror("Error", "Please specify an output MP3 file")
            return

        input_path = Path(input_name)
        if input_path.suffix.lower() not in self.SUPPORTED_INPUT_EXTENSIONS:
            messagebox.showerror("Error", "Unsupported input format. Please select an MP4 or WAV file.")
            return
        if not input_path.is_file():
            messagebox.showerror("Error", f"The input file was not found:\n{input_path}")
            return

        output_path = self.resolve_output_path(input_path)
        if not output_path.parent.is_dir():
            messagebox.showerror("Error", f"The output folder was not found:\n{output_path.parent}")
            return
        self.output_file.set(str(output_path))

        if output_path.exists() and output_path != self.confirmed_output:
            if not messagebox.askyesno(
                "Replace file?",
                f"This file already exists:\n{output_path}\n\nDo you want to replace it?",
                icon="warning", default="no"
            ):
                return
        self.confirmed_output = None

        # Everything the worker needs is read here, because only this thread may use the window
        bitrate = self.mp3_quality.get()
        self.cancel_event.clear()
        self.set_controls_running(True)
        self.progress.config(value=0)
        self.status_label.config(text="Converting... 0%", foreground="orange")

        # Start conversion in a separate thread
        threading.Thread(
            target=self.convert_file, args=(input_path, output_path, bitrate), daemon=True
        ).start()
        self.root.after(self.POLL_INTERVAL_MS, self.poll_conversion)

    def cancel_conversion(self):
        self.cancel_event.set()
        self.cancel_button.config(state='disabled')
        self.status_label.config(text="Cancelling...", foreground="orange")

    def poll_conversion(self):
        """Show what the worker thread has reported since the last check."""
        while True:
            try:
                event, *data = self.conversion_events.get_nowait()
            except queue.Empty:
                break
            if event == "progress":
                if not self.cancel_event.is_set():
                    self.progress.config(value=data[0])
                    self.status_label.config(text=f"Converting... {data[0]}%")
                continue

            # Any other event means that the worker has finished
            if self.closing:
                self.root.destroy()
            elif event == "complete":
                self.conversion_complete(*data)
            elif event == "cancelled":
                self.conversion_cancelled()
            else:
                self.conversion_error(*data)
            return
        self.root.after(self.POLL_INTERVAL_MS, self.poll_conversion)
        
    def write_high_quality_mp3(self, audio_clip, output_path, bitrate, debug_info):
        """Encode the clip, reporting progress and stopping when cancelled."""
        debug_info.append(
            f"Encoding MP3 with codec={self.HIGH_QUALITY_MP3_CODEC}, bitrate={bitrate}"
        )
        fps = audio_clip.fps
        total_chunks = int(fps * audio_clip.duration) // self.AUDIO_CHUNK_SIZE + 1
        last_percent = 0

        # The "with" block closes FFmpeg on every exit, so its file can be deleted afterwards
        with FFMPEG_AudioWriter(
            output_path, fps, nbytes=2, nchannels=audio_clip.nchannels,
            codec=self.HIGH_QUALITY_MP3_CODEC, bitrate=bitrate
        ) as writer:
            process = writer.proc
            chunks = audio_clip.iter_chunks(
                chunksize=self.AUDIO_CHUNK_SIZE, quantize=True, nbytes=2, fps=fps, logger=None
            )
            for number, chunk in enumerate(chunks, start=1):
                if self.cancel_event.is_set():
                    raise ConversionCancelled()
                try:
                    writer.write_frames(chunk)
                except OSError as error:
                    raise ConversionError("The MP3 could not be written. The disk may be full.") from error
                percent = min(99, number * 100 // total_chunks)
                if percent != last_percent:
                    last_percent = percent
                    self.conversion_events.put(("progress", percent))

        if process.returncode != 0:
            raise ConversionError("The MP3 could not be written. The disk may be full.")
        debug_info.append("Audio conversion completed: OK")

    def convert_file(self, input_path, output_path, bitrate):
        """Runs in the worker thread. Reports only through conversion_events."""
        debug_info = [
            f"Input path: {input_path}",
            f"Output path: {output_path}",
        ]
        temp_path = None
        try:
            # Encode to a temporary file, so an existing MP3 is only replaced on success
            try:
                handle, temp_path = tempfile.mkstemp(
                    prefix="~converting_", suffix=".mp3", dir=output_path.parent
                )
                os.close(handle)
            except OSError as error:
                raise ConversionError(
                    f"The app cannot save files in this folder:\n{output_path.parent}\n\n"
                    "Choose another output folder."
                ) from error
            debug_info.append("Output folder is writable: OK")

            if input_path.suffix.lower() == ".mp4":
                debug_info.append("Loading MP4 video file...")
                with VideoFileClip(str(input_path)) as video:
                    debug_info.append(f"Video loaded successfully. Duration: {video.duration}")
                    if video.audio is None:
                        raise ConversionError("This video has no audio to convert.")
                    self.write_high_quality_mp3(video.audio, temp_path, bitrate, debug_info)
            else:
                debug_info.append("Loading WAV audio file...")
                with AudioFileClip(str(input_path)) as audio:
                    debug_info.append(f"Audio loaded successfully. Duration: {audio.duration}")
                    self.write_high_quality_mp3(audio, temp_path, bitrate, debug_info)

            if self.cancel_event.is_set():
                raise ConversionCancelled()
            try:
                os.replace(temp_path, output_path)
            except OSError as error:
                raise ConversionError(
                    f"The MP3 could not be saved as:\n{output_path}\n\n"
                    "If it is open in another program, close it and try again."
                ) from error
            temp_path = None
            result = ("complete", output_path)

        except ConversionCancelled:
            result = ("cancelled",)
        except Exception as error:
            if isinstance(error, ConversionError):
                message = str(error)
            else:
                message = "The file could not be converted. It may be damaged or in an unsupported format."
            cause = error.__cause__ or error
            debug_info.append(f"{type(cause).__name__}: {cause}")
            result = ("error", message, "\n".join(debug_info))

        if temp_path:
            try:
                os.remove(temp_path)
            except OSError:
                pass
        self.conversion_events.put(result)
            
    def conversion_complete(self, output_path):
        self.set_controls_running(False)
        self.progress.config(value=100)
        self.status_label.config(text="Conversion completed successfully!", foreground="green")
        
        # Show file size of output
        try:
            output_size = os.path.getsize(output_path) / (1024 * 1024)
            self.info_text.insert(tk.END, f"\nOutput MP3 Size: {output_size:.1f} MB")
        except OSError:
            pass
            
        messagebox.showinfo("Success", f"Conversion completed!\nFile saved as: {output_path}")

    def conversion_cancelled(self):
        self.set_controls_running(False)
        self.progress.config(value=0)
        self.status_label.config(text="Conversion cancelled", foreground="orange")
        
    def conversion_error(self, message, details):
        self.set_controls_running(False)
        self.progress.config(value=0)
        self.status_label.config(text="Conversion failed", foreground="red")
        
        # Add system information for debugging exe issues
        system_info = []
        system_info.append(f"Python executable: {sys.executable}")
        system_info.append(f"Running from: {'Executable' if getattr(sys, 'frozen', False) else 'Script'}")
        system_info.append(f"Current working directory: {os.getcwd()}")
        system_info.append(f"Temp directory: {os.environ.get('TEMP', 'Not found')}")
        
        # Check if FFmpeg is available
        try:
            import imageio_ffmpeg
            ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
            system_info.append(f"FFmpeg path: {ffmpeg_path}")
            system_info.append(f"FFmpeg exists: {os.path.exists(ffmpeg_path)}")
        except Exception as ffmpeg_error:
            system_info.append(f"FFmpeg check failed: {str(ffmpeg_error)}")
        
        self.show_error_dialog(
            "Conversion Error", message,
            f"{details}\n\n--- System Information ---\n{chr(10).join(system_info)}"
        )

    def show_error_dialog(self, title, message, details):
        """A plain error message, with the technical text behind a Details button."""
        dialog = tk.Toplevel(self.root)
        dialog.withdraw()
        dialog.title(title)
        dialog.transient(self.root)
        dialog.resizable(False, False)

        frame = ttk.Frame(dialog, padding="20")
        frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        ttk.Label(frame, text=message, wraplength=self.root.winfo_fpixels("4.5i"),
                  justify=tk.LEFT).grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 15))

        details_text = tk.Text(frame, height=12, width=70, wrap=tk.WORD)
        details_text.insert("1.0", details)
        details_text.config(state='disabled')

        def toggle_details():
            if details_text.winfo_ismapped():
                details_text.grid_remove()
                details_button.config(text="Details")
            else:
                details_text.grid(row=2, column=0, columnspan=2, pady=(15, 0))
                details_button.config(text="Hide details")

        details_button = ttk.Button(frame, text="Details", command=toggle_details)
        details_button.grid(row=1, column=0, sticky=tk.W)
        ok_button = ttk.Button(frame, text="OK", command=dialog.destroy)
        ok_button.grid(row=1, column=1, sticky=tk.E)
        dialog.bind("<Return>", lambda event: dialog.destroy())
        dialog.bind("<Escape>", lambda event: dialog.destroy())

        # Centre it over the main window
        dialog.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - dialog.winfo_reqwidth()) // 2
        y = self.root.winfo_rooty() + self.root.winfo_height() // 4
        dialog.geometry(f"+{max(0, x)}+{max(0, y)}")
        dialog.deiconify()
        dialog.bell()
        dialog.wait_visibility()
        dialog.grab_set()
        ok_button.focus_set()
        self.root.wait_window(dialog)


def main():
    enable_high_dpi()
    root = tk.Tk()
    app = MP4ToMP3Converter(root)
    root.mainloop()


if __name__ == "__main__":
    main()
