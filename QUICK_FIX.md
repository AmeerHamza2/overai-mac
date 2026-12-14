# ⚡ QUICK FIX - Get OverAI Working in 60 Seconds

## Your Problem
YouTube plays, but **no text appears in the chat input field**.

## The Cause
BlackHole is NOT set as your input device.

## The Fix (3 Steps)

### 1️⃣ Open System Settings
- Click the Apple logo (top left)
- Click "System Settings" (or "System Preferences")

### 2️⃣ Go to Sound → Output
- Click "Sound" in the left sidebar
- Click the "Output" tab
- Select: **Multi-Output Device**

### 3️⃣ Go to Sound → Input ⚠️ CRITICAL
- Still in Sound settings
- Click the "Input" tab
- Select: **BlackHole 2ch**

## ✅ Test It
```bash
# Run OverAI
overai

# Open YouTube and play ANY video
# You should see text appearing in 2-3 seconds!
```

---

## 🔍 Verify Setup (Optional)
```bash
python3 test_audio_setup.py
```

Expected output: "🎉 ALL CHECKS PASSED"

---

## ⚠️ Common Issues

### "I don't see BlackHole 2ch in the Input list"
Run the auto-fixer:
```bash
./fix_audio.sh
```

### "Volume control is grayed out"
**This is NORMAL** for Multi-Output devices.
- Use keyboard: F11 (quieter) / F12 (louder)
- Or adjust volume in YouTube/Zoom directly

### "I see BlackHole but it's not showing up in System Settings"
1. Restart your Mac
2. Try again

### "Still not working after setting input to BlackHole"
1. Kill OverAI: `pkill -f overai`
2. Restart it: `overai`
3. Play a YouTube video

---

## 📚 More Help

- **Detailed Setup:** `FIX_AUDIO_SETUP.md`
- **Your Exact Problem:** `YOUR_PROBLEM_AND_FIX.md`
- **Auto-Fixer:** `./fix_audio.sh`
- **Diagnostic Tool:** `python3 test_audio_setup.py`

---

## 🎯 Summary

**The ONE thing you need to do:**
→ **System Settings → Sound → Input → BlackHole 2ch**

That's it! Then run `overai` and play a YouTube video.
