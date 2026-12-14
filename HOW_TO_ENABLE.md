# 📍 How to Enable Transcription - Quick Guide

## Location: Menu Bar (Top Right of Screen)

### Step 1: Find the OverAI Icon
Look at the **top right** of your Mac screen in the menu bar. You should see:
- WiFi icon
- Battery icon  
- **OverAI icon** (small logo/icon)

### Step 2: Right-Click the Icon
**Right-click** (or Control+Click) on the OverAI icon in the menu bar.

### Step 3: Click "Enable Meeting Transcription"
A menu will appear. Look for:
- **"Enable Meeting Transcription"** 
- Click on it!

---

## What Happens Next?

After clicking "Enable Meeting Transcription":

1. **Menu changes**: It will now say "Disable Meeting Transcription"
2. **Terminal shows**:
   ```
   Meeting transcription enabled.
   Starting transcription...
   ✅ Transcription started successfully!
   📢 Now speak or play audio - it should appear in the chat input field!
   ```

---

## Still Can't Find It?

### Option 1: Show OverAI Window First
Press **`⌘+G`** (Command + G) to show the OverAI window. This ensures the app is active and the menu bar icon should be visible.

### Option 2: Check if App is Running
Make sure OverAI is actually running:
- Check terminal - should see "Starting macOS OverAI overlay."
- Look for OverAI window on screen
- If not running, start it: `python3 OverAI.py`

### Option 3: Restart the App
If you can't find the icon, restart OverAI:
1. Stop it (Ctrl+C in terminal)
2. Start it again: `python3 OverAI.py`
3. Look for the icon in menu bar again

---

## Once Enabled - Test It!

1. **Open new terminal window**
2. **Run this command**:
   ```bash
   say "Hello, this is a test of transcription"
   ```
3. **Wait a few seconds**
4. **Check OverAI input field** - text should appear automatically!

---

## Need Help?

If you still can't find it, tell me:
- Can you see the OverAI window?
- Can you press `⌘+G` and see the window appear?
- What do you see in the menu bar (top right)?

