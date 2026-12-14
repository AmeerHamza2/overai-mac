#!/bin/bash
# Quick test script to verify fixes

cd /Users/dev/Documents/projects/portfolio/overai-mac
source .venv/bin/activate 2>/dev/null || true

echo "🧪 Testing Imports..."
python3 -c "from overai.transcription_service import TranscriptionService; from overai.app import AppDelegate; print('✅ All imports OK')" 2>&1

if [ $? -eq 0 ]; then
    echo "✅ Import test PASSED"
else
    echo "❌ Import test FAILED"
    exit 1
fi

echo ""
echo "📋 Check if app can be imported..."
python3 -c "from overai.main import main; print('✅ Main module imports OK')" 2>&1

if [ $? -eq 0 ]; then
    echo "✅ Module import test PASSED"
else
    echo "❌ Module import test FAILED"
    exit 1
fi

echo ""
echo "🚀 All import tests passed!"
echo ""
echo "Next step: Launch the app manually with:"
echo "   python3 OverAI.py"
echo ""

