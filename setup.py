# setup.py
from setuptools import setup

APP = ["OverAI.py"]
DATA_FILES = []
OPTIONS = {
    # Bundle your package directory so imports “just work”
    "packages": ["overai"],
    "includes": [],
    # GUI app (no console window)
    "argv_emulation": False,
    # Optional: your .icns icon
    "iconfile": "overai/logo/icon.icns",
    # Allow microphone & Accessibility prompts by embedding Info.plist keys:
        "plist": {
            "NSMicrophoneUsageDescription": "OverAI needs your mic to capture and transcribe the interviewer's voice from your speakers during meetings.",
            "NSSpeechRecognitionUsageDescription": "OverAI needs speech recognition to transcribe meeting audio into text automatically.",
            "NSCameraUsageDescription": "OverAI may need camera permission for screen recording features (optional).",
            "NSAppleEventsUsageDescription": "OverAI needs accessibility permission for hotkeys.",
            "NSDesktopFolderUsageDescription": "OverAI may need screen recording permission to capture system audio (optional)."
        },
}

setup(
    app=APP,
    data_files=DATA_FILES,
    options={"py2app": OPTIONS},
    setup_requires=["py2app"],
)