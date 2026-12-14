#!/usr/bin/env python3
"""
Quick test script for transcription feature.
This simulates audio that should be picked up by the microphone.
"""

import time
import subprocess
import sys

def test_transcription():
    print("🧪 Testing OverAI Transcription Feature")
    print("=" * 50)
    print()
    print("Prerequisites:")
    print("  1. OverAI should be running")
    print("  2. Transcription should be enabled (from menu)")
    print("  3. Microphone permission granted")
    print("  4. Speech Recognition permission granted")
    print()
    print("This script will play test audio using Mac's 'say' command.")
    print("Make sure your microphone can pick up your Mac's speakers!")
    print()
    
    response = input("Ready to start test? (y/n): ")
    if response.lower() != 'y':
        print("Test cancelled.")
        return
    
    print()
    print("⏱️  Starting test in 5 seconds...")
    print("   (Make sure OverAI window is visible)")
    print()
    
    for i in range(5, 0, -1):
        print(f"   {i}...")
        time.sleep(1)
    
    print()
    print("🎤 Playing test audio #1...")
    subprocess.run([
        "say", 
        "-v", "Alex",
        "Hello, this is test number one. Can you hear me clearly?"
    ])
    
    time.sleep(2)
    
    print()
    print("🎤 Playing test audio #2...")
    subprocess.run([
        "say",
        "-v", "Samantha", 
        "This is test number two. If you can read this, the transcription feature is working correctly."
    ])
    
    time.sleep(2)
    
    print()
    print("🎤 Playing test audio #3 (Interview question simulation)...")
    subprocess.run([
        "say",
        "-v", "Daniel",
        "Tell me about your experience with Python programming and how you would approach building a real-time transcription system."
    ])
    
    print()
    print("=" * 50)
    print("✅ Test audio played!")
    print()
    print("Expected result:")
    print("  - Check OverAI chat window")
    print("  - Text should appear in the input field automatically")
    print("  - Transcribed text from the audio should be visible")
    print()
    print("If text appears: ✅ Transcription is working!")
    print("If no text: ⚠️  Check permissions, microphone, and speaker volume")
    print()

if __name__ == "__main__":
    try:
        test_transcription()
    except KeyboardInterrupt:
        print("\n\nTest interrupted.")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)

