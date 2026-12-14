# 🔧 Quick Fix for Better Audio Capture

## Problem: YouTube/Interview Audio Not Being Captured

Your app IS working, but microphone mode has limitations. Here are **immediate fixes**:

---

## ⚡ QUICK FIXES (Try These First!)

### 1. **Increase Speaker Volume** 🔊
```
System Settings → Sound → Output Volume → 70-80%
```
- Higher volume = easier for mic to pick up
- Don't go to 100% (causes distortion)

### 2. **Position Your Mic** 🎤
- **Laptop**: Open lid fully, aim speakers toward keyboard
- **External Mic**: Place 6-12 inches from speakers
- **Headphones**: Switch to speakers during interview (use headphones only for your audio out)

### 3. **Reduce Background Noise** 🤫
- Close windows
- Turn off fans/AC
- Mute notifications
- Use quiet room

### 4. **Test Audio Levels** 📊
```bash
# In Terminal while YouTube is playing:
# You should see "[AUDIO] Receiving audio buffers"
# If not, mic isn't hearing speakers
```

---

## 🎯 IMMEDIATE WORKAROUND

### Use **Loopback Audio** (Free, 5 min setup):

#### Option A: BlackHole (Recommended)
```bash
# Install
brew install blackhole-2ch

# Setup Multi-Output Device (System audio + BlackHole)
1. Open "Audio MIDI Setup"
2. Click + → "Create Multi-Output Device"
3. Check: Your Speakers + BlackHole 2ch
4. System Settings → Sound → Output → "Multi-Output Device"

# Set BlackHole as input in macOS
System Settings → Sound → Input → BlackHole 2ch

# Restart OverAI
python3 OverAI.py
```

**Result**: Captures YouTube/Zoom audio perfectly, NO mic needed!

#### Option B: Soundflower (Alternative)
```bash
brew install soundflower
# Similar setup to BlackHole
```

---

## 📱 INSTANT TEST

### Test if it's working:
1. **Play loud YouTube video** (increase to 70% volume)
2. **Watch terminal output**:
   ```
   [AUDIO] Receiving audio buffers (count: 100)
   [AUDIO] Receiving audio buffers (count: 200)
   ```
3. **If you see this** = Audio is being received
4. **If speaker talks but no transcription** = Speech recognition needs clearer audio

### Make Speaker Louder/Clearer:
- Pause between sentences (helps speech detection)
- Avoid music/background noise in video
- Use videos with clear speech (TED talks, interviews)

---

## 🎤 Current Status Check

Run this to see what's happening:

```bash
python3 OverAI.py

# Look for:
✅ "🔍 SCANNING AUDIO DEVICES" → Shows what devices found
✅ "🎤 USING MICROPHONE MODE" → Confirms mic mode
✅ "[AUDIO] Receiving audio buffers" → Audio is coming in
✅ "[DEBUG] Transcription (partial):" → Speech is being recognized
```

---

## 🚀 Why It Sometimes Misses Audio

1. **Low Volume**: Speakers < 50% → Mic can't hear
2. **Distance**: Mic too far from speakers
3. **Background Noise**: Competing sounds confuse mic
4. **Speech Pauses**: Long silence → Apple's speech recognition thinks speaker stopped
5. **Accent/Speed**: Muy fast or accented speech harder to recognize

---

## 💡 Best Solution (10 min setup)

Install **BlackHole** for perfect capture:

```bash
# 1. Install BlackHole
brew install blackhole-2ch

# 2. Create Multi-Output
# Audio MIDI Setup → + → Multi-Output Device
# Check: Speakers + BlackHole 2ch

# 3. Set as Output
# System Settings → Sound → Output → Multi-Output Device

# 4. Future: OverAI will auto-detect BlackHole
# (Coming in next update)
```

**Then**: 100% capture rate, no volume issues, no mic needed!

---

## 🧪 Test Right Now

```bash
# 1. Restart app
python3 OverAI.py

# 2. Enable Interview Assistant

# 3. Play this test video (clear speech):
# YouTube: "Mock Interview Questions"

# 4. Turn volume to 70%

# 5. Watch terminal for:
[AUDIO] Receiving audio buffers
[DEBUG] Transcription (partial): ...
📝 [INTERVIEWER]: ...

# If you see all 3 → Working!
# If missing #3 → Need louder/clearer audio or BlackHole
```

---

## ⚠️ Current Limitations (Microphone Mode)

| Issue | Why | Fix |
|-------|-----|-----|
| Misses quiet speech | Mic sensitivity | ↑ Volume or BlackHole |
| Captures your voice | Mic hears everything | Use ⌘+M or BlackHole |
| Inconsistent | Ambient noise | Quiet room or BlackHole |
| Cuts off mid-sentence | Pause detection | BlackHole |

**BlackHole solves ALL of these!**

---

## ✅ Quick Checklist

Before your next interview test:

- [ ] Speaker volume at 70-80%
- [ ] Mic physically close to speakers (if laptop)
- [ ] Quiet room, no background noise
- [ ] Test with clear YouTube video first
- [ ] See "[AUDIO] Receiving audio buffers" in terminal
- [ ] See transcriptions appearing
- [ ] (Optional) Install BlackHole for perfect capture

---

## 🎯 Expected Behavior

**Working Correctly:**
```
[AUDIO] Receiving audio buffers (count: 100)
[DEBUG] Transcription (partial): tell me about yourself
[DEBUG] Transcription (partial): tell me about yourself and
[DEBUG] Transcription (partial): tell me about yourself and your experience
📝 [INTERVIEWER]: tell me about yourself and your experience
```

**Not Working:**
```
[AUDIO] Receiving audio buffers (count: 100)
[AUDIO] Receiving audio buffers (count: 200)
(No transcription appears)
```
**Fix**: Increase volume, move mic closer

---

Try these fixes and let me know which works!
