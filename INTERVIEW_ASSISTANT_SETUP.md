# 🎯 Interview Assistant Setup Guide

## Current Implementation

Your OverAI app now works as an **Interview Assistant** (like Parakeet AI / Final Round AI):

✅ **Captures interviewer questions** from Zoom/Teams/Meet
✅ **Transcribes in real-time** to AI chat interface
✅ **Manual mute** when you're speaking (⌘+M)
✅ **Auto-clears** between questions

---

## 🎤 Audio Capture Modes

### **Mode 1: Microphone (Current - Requires Manual Mute)**

**How it works:**
- Captures audio from your **microphone**
- ⚠️ **Captures BOTH you AND the interviewer**
- You must press **⌘+M** when speaking to avoid capturing your own voice

**Usage:**
1. Enable Interview Assistant from menu bar
2. When **interviewer** speaks → Text appears in chat
3. Press **⌘+M** before **you** speak → Mutes transcription
4. Press **⌘+M** again when done → Resumes transcription

**Pros:** Works immediately, no setup
**Cons:** Manual muting required

---

### **Mode 2: System Audio (Recommended - BlackHole)** ⭐

**How it works:**
- Captures audio from your **speakers** (system audio)
- ✅ **Captures ONLY the interviewer** (not your mic)
- No manual muting needed!

**Setup (5 minutes):**

#### Step 1: Install BlackHole
```bash
# Option A: Homebrew (recommended)
brew install blackhole-2ch

# Option B: Manual download
# Visit: https://github.com/ExistentialAudio/BlackHole/releases
# Download and install BlackHole 2ch
```

#### Step 2: Create Multi-Output Device
1. Open **Audio MIDI Setup** (Cmd+Space → "Audio MIDI Setup")
2. Click **+** button (bottom left) → **Create Multi-Output Device**
3. Check BOTH:
   - ✅ Your speakers/headphones
   - ✅ BlackHole 2ch
4. Rename to "Interview Output"

#### Step 3: Set macOS Output
1. **System Settings** → **Sound**
2. Set **Output** to "Interview Output"
3. (You'll still hear audio normally)

#### Step 4: Configure OverAI (Coming in next update)
```python
# In transcription_service.py, we'll add:
# Option to select BlackHole as input source
```

**Pros:** Automatic, only captures interviewer
**Cons:** 5-minute setup required

---

## 🎯 How to Use During Interview

### **Before Interview:**
1. Join Zoom/Teams/Meet call
2. Start OverAI → Enable Interview Assistant
3. If using microphone mode: Test ⌘+M mute toggle

### **During Interview:**

**When interviewer speaks:**
- Text appears automatically → "📝 [INTERVIEWER]: What is your experience with React?"
- Question appears in chat input field
- Get AI-powered answer suggestions

**When you speak (Microphone Mode only):**
- Press **⌘+M** → See "🔇 [MUTE] Transcription muted"
- Speak your answer
- Press **⌘+M** again → See "🔊 [UNMUTE] Transcription active"

**When you send answer:**
- Click send or press Enter
- Input field clears automatically
- Ready for next question

---

## 🚀 Additional Suggestions for Interview Assistant

After implementing system audio, here are the next features to add:

### **1. Question History Panel** 📋
- Keep track of all interviewer questions
- Review what was asked
- Prepare follow-up answers

### **2. Smart Answer Suggestions** 🤖
- Send question directly to AI (ChatGPT/Claude/Gemini)
- Get suggested STAR format answers
- Code snippet suggestions for technical questions

### **3. Interview Prep Mode** 📚
- Upload resume/job description
- AI analyzes and prepares potential questions
- Practice mode with sample answers

### **4. Real-time Notes** 📝
- Take quick notes during interview
- Tag questions (technical/behavioral/cultural fit)
- Export interview summary afterwards

### **5. Voice Commands** 🗣️
- "Hey OverAI, mute" - hands-free mute
- "Hey OverAI, summarize" - get question summary
- "Hey OverAI, elaborate" - expand AI answer

### **6. Multi-Language Support** 🌍
- Detect interviewer language
- Provide answers in same language
- Useful for international interviews

### **7. Interview Analytics** 📊
- Track interview length
- Question categories breakdown
- Response time analytics

### **8. Code Editor Integration** 💻
- Detect coding questions
- Open mini code editor
- Syntax highlighting + AI hints

### **9. Custom Prompts** ⚙️
- "Answer as a senior engineer"
- "Be concise" / "Be detailed"
- Industry-specific (startup/enterprise/etc)

### **10. Privacy Features** 🔒
- Local-only mode (no cloud)
- Encrypted question storage
- Auto-delete after interview

---

## 🧪 Testing Your Setup

### Test 1: Basic Transcription
1. Enable Interview Assistant
2. Play a YouTube interview video
3. Verify text appears in chat

### Test 2: Mute Function (Microphone Mode)
1. Speak into mic → Should transcribe
2. Press ⌘+M → Should show "[MUTED]"
3. Speak again → Should NOT transcribe
4. Press ⌘+M → Should resume

### Test 3: Auto-Clear
1. Get a transcription
2. Send the message
3. Speak again → New text should replace old

---

## 📝 Current Status

✅ Real-time transcription
✅ Manual mute toggle (⌘+M)
✅ Auto-clear on send
✅ Interview-optimized UI
✅ Contextual AI hints
✅ On-device recognition
⏳ BlackHole system audio (setup guide ready, integration pending)
⏳ Question history
⏳ Smart answer suggestions

---

## 🔧 Troubleshooting

**Problem:** Transcription captures my voice
**Solution:** Use ⌘+M when speaking OR install BlackHole

**Problem:** No audio captured
**Solution:** Check microphone permissions in System Settings

**Problem:** Mute doesn't work
**Solution:** Restart app, enable Interview Assistant first

**Problem:** Old text doesn't clear
**Solution:** Fixed! Should auto-clear after sending

---

## 📞 Support

For issues or feature requests, check:
- Project README
- GitHub Issues
- Terminal debug logs

Good luck with your interviews! 🚀
