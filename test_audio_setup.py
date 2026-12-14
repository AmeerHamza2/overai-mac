#!/usr/bin/env python3
"""
Quick audio setup tester for OverAI
Tests if BlackHole and Multi-Output Device are configured correctly
"""

import subprocess
import sys

def check_audio_setup():
    """Check if audio devices are properly configured."""
    print("="*70)
    print("🔍 TESTING OVERAI AUDIO SETUP")
    print("="*70)
    print()

    try:
        # Get audio device information
        result = subprocess.run(
            ['system_profiler', 'SPAudioDataType'],
            capture_output=True,
            text=True,
            timeout=10
        )

        output = result.stdout

        # Track results
        blackhole_installed = False
        multi_output_exists = False
        multi_output_is_output = False
        blackhole_is_input = False

        # Check 1: Is BlackHole installed?
        if 'BlackHole' in output:
            print("✅ BlackHole is INSTALLED")
            blackhole_installed = True
        else:
            print("❌ BlackHole is NOT installed")
            print("   Fix: brew install blackhole-2ch")
            print()

        # Check 2: Does Multi-Output Device exist?
        if 'Multi-Output Device' in output:
            print("✅ Multi-Output Device EXISTS")
            multi_output_exists = True
        else:
            print("❌ Multi-Output Device does NOT exist")
            print("   Fix: Open Audio MIDI Setup → + → Create Multi-Output Device")
            print()

        # Check 3: Is Multi-Output Device set as OUTPUT?
        if 'Default Output Device' in output:
            output_start = output.find('Default Output Device')
            output_section = output[output_start:output_start+300]

            if 'Multi-Output' in output_section:
                print("✅ Multi-Output Device is set as OUTPUT")
                multi_output_is_output = True
            else:
                print("❌ Multi-Output Device is NOT set as output")
                print("   Fix: System Settings → Sound → Output → Multi-Output Device")
                print()

                # Show what IS the output
                for line in output_section.split('\n'):
                    if line.strip() and 'Default Output Device' not in line:
                        print(f"   Current output: {line.strip()}")
                        break

        # Check 4: Is BlackHole set as INPUT?
        if 'Default Input Device' in output:
            input_start = output.find('Default Input Device')
            input_section = output[input_start:input_start+300]

            if 'BlackHole' in input_section:
                print("✅ BlackHole is set as INPUT")
                blackhole_is_input = True
            else:
                print("❌ BlackHole is NOT set as input")
                print("   Fix: System Settings → Sound → Input → BlackHole 2ch")
                print()

                # Show what IS the input
                for line in input_section.split('\n'):
                    if line.strip() and 'Default Input Device' not in line:
                        print(f"   Current input: {line.strip()}")
                        break

        print()
        print("="*70)
        print("📊 SETUP STATUS")
        print("="*70)

        all_good = blackhole_installed and multi_output_exists and multi_output_is_output and blackhole_is_input

        if all_good:
            print("🎉 ALL CHECKS PASSED - Your audio setup is correct!")
            print()
            print("Next steps:")
            print("1. Run: overai")
            print("2. Play a YouTube video")
            print("3. You should see transcription appearing in the chat input field")
            print()
        else:
            print("⚠️  SOME CHECKS FAILED - Please fix the issues above")
            print()
            print("Quick setup guide:")
            print("1. Install BlackHole: brew install blackhole-2ch")
            print("2. Create Multi-Output Device in Audio MIDI Setup")
            print("3. Set Multi-Output Device as output in System Settings")
            print("4. Set BlackHole 2ch as input in System Settings")
            print()
            print("📖 See FIX_AUDIO_SETUP.md for detailed instructions")

        print("="*70)

        # Additional diagnostics
        print()
        print("🔧 TROUBLESHOOTING INFO")
        print("="*70)

        # List all audio devices
        print()
        print("Available audio devices:")
        try:
            import sounddevice as sd
            for i, dev in enumerate(sd.query_devices()):
                device_type = []
                if dev['max_input_channels'] > 0:
                    device_type.append('INPUT')
                if dev['max_output_channels'] > 0:
                    device_type.append('OUTPUT')

                type_str = '/'.join(device_type)
                marker = ''

                if 'BlackHole' in dev['name']:
                    marker = ' ✅ (TARGET INPUT)'
                elif 'Multi-Output' in dev['name']:
                    marker = ' ✅ (TARGET OUTPUT)'

                print(f"   [{i}] {dev['name']} - {type_str}{marker}")
        except Exception as e:
            print(f"   Could not list devices: {e}")
            print("   Install sounddevice: pip install sounddevice")

        print()
        print("="*70)

        return all_good

    except subprocess.TimeoutExpired:
        print("❌ ERROR: system_profiler command timed out")
        return False
    except Exception as e:
        print(f"❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = check_audio_setup()
    sys.exit(0 if success else 1)
