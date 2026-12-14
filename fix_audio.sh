#!/bin/bash

# OverAI Audio Setup Fixer
# Attempts to automatically fix common audio issues

set -e

echo "======================================================================"
echo "🔧 OVERAI AUDIO SETUP FIXER"
echo "======================================================================"
echo ""

# Check if BlackHole is installed
if system_profiler SPAudioDataType | grep -q "BlackHole"; then
    echo "✅ BlackHole is installed"
else
    echo "❌ BlackHole is NOT installed"
    echo ""
    echo "Installing BlackHole..."
    brew install blackhole-2ch
    echo "✅ BlackHole installed!"
fi

echo ""
echo "======================================================================"
echo "⚙️  MANUAL STEPS REQUIRED"
echo "======================================================================"
echo ""
echo "Unfortunately, macOS doesn't allow scripts to change audio devices"
echo "for security reasons. Please complete these steps manually:"
echo ""

# Check current status
MULTI_OUTPUT_EXISTS=$(system_profiler SPAudioDataType | grep -c "Multi-Output Device" || echo "0")
CURRENT_OUTPUT=$(system_profiler SPAudioDataType | awk '/Default Output Device/{getline; print; exit}' | xargs)
CURRENT_INPUT=$(system_profiler SPAudioDataType | awk '/Default Input Device/{getline; print; exit}' | xargs)

echo "📊 Current Status:"
echo "   Output: $CURRENT_OUTPUT"
echo "   Input:  $CURRENT_INPUT"
echo ""

# Step 1: Multi-Output Device
if [ "$MULTI_OUTPUT_EXISTS" -eq "0" ]; then
    echo "❌ STEP 1: Create Multi-Output Device"
    echo "   1. Open: Spotlight (⌘+Space) → type 'Audio MIDI Setup'"
    echo "   2. Click the '+' button (bottom left)"
    echo "   3. Select 'Create Multi-Output Device'"
    echo "   4. Check these boxes:"
    echo "      ✅ BlackHole 2ch (drag to TOP)"
    echo "      ✅ Your speakers/headphones"
    echo "   5. Right-click Multi-Output → Use This Device For Sound Output"
    echo ""
else
    echo "✅ STEP 1: Multi-Output Device exists"
    echo ""
fi

# Step 2: Set as Output
if [[ "$CURRENT_OUTPUT" != *"Multi-Output"* ]]; then
    echo "❌ STEP 2: Set Multi-Output as OUTPUT"
    echo "   1. Open: System Settings → Sound"
    echo "   2. Click 'Output' tab"
    echo "   3. Select: Multi-Output Device"
    echo ""
else
    echo "✅ STEP 2: Multi-Output is set as output"
    echo ""
fi

# Step 3: Set as Input
if [[ "$CURRENT_INPUT" != *"BlackHole"* ]]; then
    echo "❌ STEP 3: Set BlackHole as INPUT ⚠️  CRITICAL!"
    echo "   1. Open: System Settings → Sound"
    echo "   2. Click 'Input' tab"
    echo "   3. Select: BlackHole 2ch"
    echo ""
    echo "   ⚠️  THIS IS THE MOST IMPORTANT STEP!"
    echo "   ⚠️  Without this, transcription will NOT work!"
    echo ""
else
    echo "✅ STEP 3: BlackHole is set as input"
    echo ""
fi

echo "======================================================================"
echo "🧪 VERIFY SETUP"
echo "======================================================================"
echo ""
echo "After completing the manual steps above, run:"
echo "   python3 test_audio_setup.py"
echo ""
echo "Or simply try OverAI:"
echo "   overai"
echo ""
echo "Then play a YouTube video - you should see transcription!"
echo "======================================================================"
