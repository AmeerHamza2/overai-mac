# 🧪 Testing Meeting Transcription Feature

Step-by-step guide to test the meeting transcription functionality.

## Prerequisites Setup

### Step 1: Install Dependencies
```bash
cd /Users/dev/Documents/projects/portfolio/overai-mac

# Activate virtual environment (if using one)
python3 -m venv .venv
source .venv/bin/activate

# Install/Update dependencies
pip install --upgrade pip
pip install -r requirements.txt
```

### Step 2: Verify Required Frameworks
The app needs:
- ✅ PyObjC (for macOS APIs)
- ✅ pyobjc-framework-AVFoundation (for audio)
- ✅ pyobjc-framework-Speech (for speech recognition)
- ✅ pyobjc-framework-WebKit (for web view)

Check if they're installed:
```bash
python3 -c "import AVFoundation; import Speech; print('✅ Frameworks OK')"
```

---

## Running the Application

### Step 3: Launch OverAI
You can run it in one of these ways:

**Option A: Using the root entry point**
```bash
python3 OverAI.py
```

**Option B: Using module entry point**
```bash
python3 -m overai
```

**Option C: If installed as package**
```bash
overai
```

### Step 4: Grant Permissions
When you first launch, macOS will ask for permissions:

1. **Microphone Permission** microphone
   - System Settings → Privacy & Security → Microphone
   - Enable OverAI/Python

2. **Speech Recognition Permission** 🎤
   - System Settings → Privacy & Security → Speech Recognition
   - Enable OverAI/Python

3. **Accessibility Permission** ⌨️
   - System Settings → Privacy & Security → Accessibility
   - Enable OverAI/Python (for hotkeys)

**You'll see these prompts when the app starts.**

---

## Testing the Transcription Feature

### Step 5: Enable Transcription
1. **Look for the status bar icon** (OverAI logo in menu bar - top right)
2. **Right-click the icon** → Click **"Enable Meeting Transcription"**
3. **Check the menu** - it should now say "Disable Meeting Transcription"

### Step 6: Test Without a Real Meeting (Simple Test)
Since you want to test the functionality, you can simulate it:

**Option 1: Play Audio from Your Mac**
1. Open a YouTube video or any audio player
2. Play a video with clear speech (e.g., a podcast, interview, TED talk)
3. Turn up your speaker volume
4. Position your microphone to pick up the audio from speakers
5. The transcription should start automatically (if audio is detected)

**Option 2: Use Text-to-Speech**
1. Open Terminal and run:
   ```bash
   say "Hello, this is a test of the transcription feature. Can you hear me clearly?"
   ```
2. Make sure your microphone can pick up the Mac's speaker output
3. Watch the chat input field - it should fill with transcribed text

### Step 7: Test with a Real Meeting App (Full Test)
1. **Open Zoom, Teams, or Webex** (or any meeting app)
2. **Join a test meeting** (or start one)
3. **The app should detect the meeting automatically** (you'll see a message in terminal: "Meeting detected: [App Name]")
4. **If transcription is enabled**, it should start automatically
5. **Have someone speak** in the meeting (or play audio)
6. **Watch the OverAI chat window** - transcribed text should appear in the input field

---

## Verifying It's Working

### Step 8: Check Console Output
Open Terminal to see debug messages:
```bash
# If running from terminal, you'll see:
# - "Meeting status changed: True/False"
# - "Meeting detected: [App Name]"
# - "Transcription started - capturing audio for interviewer voice."
# - "Transcription: [text here]"
```

### Step 9: Watch for Auto-Fill
1. Open OverAI window (press `⌘+G` or click the status bar icon)
2. Select an AI service (ChatGPT, Grok, etc.)
3. When transcription works, you should see:
   - Text automatically appearing in the chat input field
   - The input field gets filled with transcribed text
   - You can then just click "Send" to get the AI response

### Step 10: Test Edge Cases
- ✅ **Speaker volume** - Try different volume levels
- ✅ **Microphone position** - Move mic closer/farther from speakers
- ✅ **Background noise** - Test in quiet vs. noisy environment
- ✅ **Your own voice** - Note: it will also transcribe your voice if you speak

---

## Troubleshooting

### ❌ Transcription Not Starting
**Check:**
1. Microphone permission granted?
   ```bash
   # Check in System Settings → Privacy & Security → Microphone
   ```
2. Speech Recognition permission granted?
   ```bash
   # Check in System Settings → Privacy & Security → Speech Recognition
   ```
3. Meeting detected?
   - Look for "Meeting detected: [App Name]" in terminal output
4. Transcription enabled?
   - Status bar menu should show "Disable Meeting Transcription"

### ❌ No Text Appearing in Input Field
**Check:**
1. WebView loaded? (is the chat interface visible?)
2. Input field exists? (some sites may need time to load)
3. Check terminal for errors
4. Try speaking louder or adjusting speaker volume

### ❌ Audio Not Being Captured
**Check:**
1. Microphone is working? (test in other apps)
2. Speaker volume is loud enough?
3. Microphone is positioned to pick up speaker audio?
4. Audio session permissions granted?

---

## Quick Test Checklist

- [ ] Dependencies installed
- [ ] App launched successfully
- [ ] Microphone permission granted
- [ ] Speech Recognition permission granted
- [ ] Transcription enabled in menu
- [ ] Meeting detected (or audio playing)
- [ ] Transcription started (check terminal)
- [ ] Text appears in chat input field
- [ ] Can click Send to get AI response

---

## Expected Behavior

When working correctly:
1. ✅ Meeting app detected → "Meeting detected: Zoom" (for example)
2. ✅ Transcription starts → "Transcription started - capturing audio..."
3. ✅ Audio captured → Console shows "Transcription: [text]"
4. ✅ Auto-fill works → Text appears in chat input field
5. ✅ You click Send → AI responds to the transcribed question

---

## Manual Test Script

You can also test programmatically:

```python
# Quick test script (optional)
# Save as test_transcription.py

import time
import subprocess

print("🧪 Testing Transcription...")
print("1. Launch OverAI")
print("2. Enable transcription from menu")
print("3. Playing test audio in 5 seconds...")

time.sleep(5)

# Play test audio
subprocess.run(["say", "This is a test of the transcription feature. If you can read this, it is working correctly."])

print("✅ Test audio played. Check OverAI input field for transcribed text.")
```

Run with:
```bash
python3 test_transcription.py
```

---

## Notes

- **Microphone captures everything** it hears, including:
  - Interviewer's voice from speakers ✅
  - Your voice if you speak ⚠️
  - Background noise ⚠️

- **For best results:**
  - Position mic near speakers
  - Increase speaker volume
  - Minimize background noise
  - Don't speak while interviewer is speaking

- **Current limitation:**
  - Uses microphone (not direct system audio capture)
  - Requires speakers to be loud enough for mic to pick up
  - May capture your voice if you speak

---

## Success Criteria

✅ **Success** if:
- Meeting is detected
- Transcription starts automatically
- Text appears in chat input field
- You can click Send and get AI response

❌ **Needs fixing** if:
- No meeting detection
- Transcription doesn't start
- No text in input field
- Errors in console

