# 🚀 Quick Test Guide - Meeting Transcription

## Step 1: Install Dependencies
```bash
cd /Users/dev/Documents/projects/portfolio/overai-mac
pip install -r requirements.txt
```

## Step 2: Run the App
```bash
python3 OverAI.py
```
or
```bash
python3 -m overai
```

## Step 3: Grant Permissions
When prompted, grant:
- 🎤 **Microphone** access
- 🎤 **Speech Recognition** access  
- ⌨️ **Accessibility** access (for hotkeys)

Go to: **System Settings → Privacy & Security**

## Step 4: Enable Transcription
1. Look for **OverAI icon** in menu bar (top right)
2. **Right-click** the icon
3. Click **"Enable Meeting Transcription"**

## Step 5: Test Transcription

### Simple Test (No Meeting Needed):
1. Open a **YouTube video** or **podcast** with clear speech
2. **Turn up speakers** loud enough
3. Position **microphone** to pick up speaker audio
4. Watch the **OverAI chat window** - text should appear in input field

OR use Mac's text-to-speech:
```bash
say "Hello, this is a test of transcription. Can you hear me?"
```

### Full Test (With Meeting):
1. Open **Zoom/Teams/Webex**
2. Join a test meeting
3. App should detect meeting automatically
4. Have someone speak in the meeting
5. Check chat input field - transcribed text appears automatically

## Step 6: Verify It's Working

✅ **Check Terminal Output:**
- Should see: `"Meeting detected: [App Name]"`
- Should see: `"Transcription started - capturing audio..."`
- Should see: `"Transcription: [text here]"`

✅ **Check Chat Window:**
- Text automatically fills the input field
- You can click "Send" to get AI response

## Troubleshooting

**No transcription?**
- Check microphone permission
- Check speech recognition permission
- Make sure speakers are loud enough
- Check terminal for errors

**No text in input field?**
- Make sure chat window is loaded
- Try speaking louder or increasing volume
- Check terminal for errors

## Expected Result

When working:
1. ✅ Meeting/app detected
2. ✅ Transcription starts automatically
3. ✅ Text appears in chat input field
4. ✅ You click Send → AI responds

---

**Need help?** Check the console output for error messages!

