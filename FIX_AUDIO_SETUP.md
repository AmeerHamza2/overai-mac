# 🔧 FIX: Audio Not Being Transcribed from YouTube/Zoom

## Problem
- YouTube videos play but text doesn't appear in input field
- Can't control speaker volume (grayed out)
- Notification shows "multi output device"
- BlackHole is detected but not receiving audio

## Root Cause
Audio is going to your speakers but NOT being routed through BlackHole.

---

## ✅ COMPLETE FIX - Follow Every Step

### Step 1: Open Audio MIDI Setup
1. Press `⌘ + Space` (Spotlight)
2. Type: `Audio MIDI Setup`
3. Press Enter

### Step 2: Create Multi-Output Device
1. Click the **+** button (bottom left corner)
2. Select **"Create Multi-Output Device"**
3. A new device appears called "Multi-Output Device"

### Step 3: Configure Multi-Output Device
**CHECK BOTH of these boxes (CRITICAL):**
- ✅ **MacBook Pro Speakers** (or your speaker/headphone name)
- ✅ **BlackHole 2ch**

**IMPORTANT:** The ORDER matters!
1. **BlackHole 2ch should be FIRST in the list**
2. If it's not first, drag it to the top
3. ✅ Check the box next to "Drift Correction" for BlackHole 2ch

### Step 4: Set as Output Device
1. Open **System Settings** → **Sound**
2. Click **Output** tab
3. Select: **Multi-Output Device**

### Step 5: Create Aggregate Device (For Input)
Go back to **Audio MIDI Setup**:
1. Click **+** button again
2. Select **"Create Aggregate Device"**
3. CHECK these boxes:
   - ✅ **BlackHole 2ch**
   - ✅ **MacBook Pro Microphone** (optional, only if you want mic input too)

### Step 6: Set System Input
1. Open **System Settings** → **Sound**
2. Click **Input** tab
3. Select: **BlackHole 2ch** (or Aggregate Device if you created one)

---

## 🧪 TEST THE SETUP

### Test 1: Volume Control
1. After setting output to "Multi-Output Device"
2. **WARNING:** Volume slider will be GRAYED OUT (this is normal for multi-output)
3. **Solution:** Control volume from the menu bar or use keyboard keys (F11/F12)

### Test 2: YouTube Transcription
1. Run OverAI: `overai`
2. Open YouTube video: https://www.youtube.com/watch?v=dQw4w9WgXcQ
3. Play the video
4. **You should see transcription text appearing in the chat input field within 2-3 seconds**

### Test 3: Audio Output
- You should HEAR audio from your speakers/headphones
- AND OverAI should be capturing it simultaneously

---

## 🎯 VERIFICATION CHECKLIST

Run this after setup:
```bash
system_profiler SPAudioDataType | grep -A 5 "Default Output Device"
```

**Expected output should show:** Multi-Output Device

---

## ⚠️ TROUBLESHOOTING

### Issue: Still no transcription
**Check:**
```bash
# List audio devices
python3 << 'EOF'
import sounddevice as sd
print("Available devices:")
for i, dev in enumerate(sd.query_devices()):
    print(f"{i}: {dev['name']} - IN:{dev['max_input_channels']} OUT:{dev['max_output_channels']}")
EOF
```

Find BlackHole's device number, then test:
```bash
# Test recording from BlackHole (replace X with device number)
python3 << 'EOF'
import sounddevice as sd
import numpy as np

BLACKHOLE_INDEX = None  # Find from list above

# Find BlackHole
for i, dev in enumerate(sd.query_devices()):
    if 'BlackHole' in dev['name']:
        BLACKHOLE_INDEX = i
        print(f"Found BlackHole at index {i}")
        break

if BLACKHOLE_INDEX is None:
    print("ERROR: BlackHole not found!")
else:
    print("Recording 5 seconds from BlackHole... PLAY AUDIO NOW!")
    recording = sd.rec(int(5 * 44100), samplerate=44100, channels=2, device=BLACKHOLE_INDEX)
    sd.wait()

    max_amplitude = np.abs(recording).max()
    print(f"\nMax amplitude: {max_amplitude}")

    if max_amplitude < 0.001:
        print("❌ NO AUDIO DETECTED - Multi-Output not configured correctly")
    else:
        print("✅ AUDIO DETECTED - Setup is correct!")
EOF
```

### Issue: Volume control grayed out
**This is NORMAL** for Multi-Output devices. Solutions:
1. Use keyboard volume keys (F11/F12)
2. Use menu bar volume control
3. Adjust volume in the app playing audio (YouTube, Zoom, etc.)

### Issue: Echo or feedback
- Make sure you're using **Multi-Output** for output
- Make sure you're using **BlackHole 2ch** for input
- Don't use Aggregate Device for output

---

## 🔄 QUICK RESET (if something breaks)

1. **System Settings → Sound → Output:** Change to MacBook Pro Speakers
2. **System Settings → Sound → Input:** Change to MacBook Pro Microphone
3. Wait 5 seconds
4. Follow Steps 4 and 6 above again

---

## 📋 SUMMARY

**Output (what you hear):** Multi-Output Device
- Sends to: Speakers (you hear it) + BlackHole (app captures it)

**Input (what app records):** BlackHole 2ch
- Receives from: Whatever is playing through Multi-Output

**Result:** You hear audio normally, OverAI captures everything, volume works via keyboard.
