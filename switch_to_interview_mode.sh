#!/bin/bash

# Quick switch to Interview Mode for OverAI
# This sets up audio for transcription

echo "======================================================================"
echo "🎯 SWITCHING TO INTERVIEW MODE"
echo "======================================================================"
echo ""
echo "Please complete these steps:"
echo ""
echo "1️⃣  System Settings → Sound → Output → Multi-Output Device"
echo "2️⃣  System Settings → Sound → Input → BlackHole 2ch"
echo ""
echo "Then run: overai"
echo ""
echo "💡 TIP: Leave this terminal open during your interview"
echo "======================================================================"
echo ""

read -p "Press Enter after you've switched the audio settings..."

echo ""
echo "✅ Starting OverAI..."
overai
