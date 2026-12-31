**Quick Start for Windows Users:**

> Download the `.exe` file from the [Releases page](https://github.com/aymalkhalid/mp4-to-mp3/releases) and run it—no installation required! No need to install Python or any dependencies.

![App Screenshot](screen_image_github.png)

# MP4/WAV to MP3 Converter

A simple GUI application to convert MP4 video or WAV audio files to high-quality MP3 using Python and Tkinter.

## Features

- **User-friendly GUI**: Easy-to-use interface with file browsers
- **Multiple input formats**: Supports both MP4 and WAV input files
- **High-quality MP3 output**: Encodes with `libmp3lame` and selectable bitrate (`192k`, `256k`, `320k`)
- **File information display**: Shows media duration, file size, and format-specific details
- **Progress and Cancel**: Shows the percentage done, and a conversion can be stopped at any time
- **Safe saving**: Asks before replacing an MP3, and only replaces it once the conversion succeeds
- **Auto-naming**: Automatically suggests output filename based on input file
- **Error handling**: Plain error messages, with technical information under "Details"
- **Threaded conversion**: Non-blocking conversion process

## Installation and Usage

### Option 1: Run from Source

1. Install Python 3.9 or higher
2. Install required packages:
   ```bash
   pip install -r requirements_gui.txt
   ```
3. Run the application:
   ```bash
   python mp4_to_mp3_gui.py
   ```

### Option 2: Build Executable

1. Install Python 3.9 or higher
2. Run the build script, or double-click `build_exe.bat` on Windows:
   ```bash
   python build_exe.py
   ```
3. The executable will be created in the `dist` folder. Publish it on the Releases page together with `THIRD_PARTY_NOTICES.txt`, rather than committing it

## How to Use

1. **Select Input File**: Click "Browse" next to "Input MP4/WAV File" to select your media file
2. **Choose Output Location**: Click "Browse" next to "Output MP3 File" to choose where to save the audio file (or use the auto-generated name)
3. **Choose MP3 Quality**: Select your preferred bitrate (default is `320k` for highest quality)
4. **View File Information**: The application will display information about your media file
5. **Convert**: Click "Convert to MP3" to start the conversion process
6. **Monitor Progress**: Watch the percentage, or click "Cancel" to stop
7. **Done**: You'll get a success message when conversion is complete

## Requirements

- Python 3.9+
- moviepy 2.0 or newer (for video processing)
- tkinter (usually included with Python)
- pyinstaller (for building executable)

## File Structure

```
mp4tomp3/
├── mp4_to_mp3.py          # Original simple script
├── mp4_to_mp3_gui.py      # GUI application
├── requirements_gui.txt    # Python dependencies
├── build_exe.py           # Build script (Python)
├── build_exe.bat          # Runs build_exe.py with a double-click
├── icon.ico               # App icon
├── version_info.txt       # Version details for the executable
├── LICENSE                # MIT License for this project
├── THIRD_PARTY_NOTICES.txt # Licenses of the software inside the .exe
└── README.md              # This file
```

## Troubleshooting

### Common Issues

1. **"This video has no audio to convert"**: The selected MP4 file doesn't contain audio
2. **"The app cannot save files in this folder"**: Choose a different output folder
3. **"The input file was not found"**: Ensure the input file path is correct

### Performance Tips

- Larger video files take longer to convert
- The application shows file information before conversion
- Conversion runs in the background. The file and quality fields are locked until it ends

## Building for Distribution

The executable created by PyInstaller is self-contained and can be run on Windows machines without Python installed. The build process:

1. Creates a virtual environment in the `venv` folder
2. Installs all required packages
3. Uses PyInstaller to create a single executable file
4. Includes all necessary libraries and dependencies

## License

The source code of this project is open source under the [MIT License](LICENSE).

The `.exe` also contains other open-source software under its own licenses, including [FFmpeg](https://ffmpeg.org) under the GNU GPL v3. See [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt) for the full list, the license texts and links to the source code.

---

## Author

**Aymal Khalid Khan**  
[LinkedIn](https://www.linkedin.com/in/aymal-khalid-khan-52537a154/)

