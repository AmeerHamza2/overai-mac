"""
transcription_service.py
Real-time speech-to-text transcription using macOS Speech Recognition.

Audio source, in order of preference:

1. System audio (what plays through the speakers/headphones), captured with
   ScreenCaptureKit on macOS 13+. No virtual audio driver such as BlackHole and
   no Audio MIDI setup is needed. macOS asks once for Screen Recording
   permission, which is what gates system-audio capture.
2. The default microphone via AVAudioEngine, used only when system audio is
   unavailable (older macOS, or the permission was not granted).
"""

import threading
import time

import objc
from AppKit import NSObject
from AVFoundation import AVAudioEngine
from Foundation import NSBundle, NSLocale, NSThread, NSTimer
from PyObjCTools import AppHelper
from Speech import SFSpeechAudioBufferRecognitionRequest, SFSpeechRecognizer

from .constants import (
    TRANSCRIPTION_LOCALE,
    TRANSCRIPTION_ON_DEVICE,
    TRANSCRIPTION_VOCABULARY,
)
from .whisper_refiner import WhisperRefiner

# Shared by every TranscriptionService (starts loading the model at app launch).
_refiner = None


def _get_refiner():
    global _refiner
    if _refiner is None:
        try:
            _refiner = WhisperRefiner(TRANSCRIPTION_VOCABULARY)
        except Exception as e:
            print(f"[WHISPER] Disabled: {e}")
            _refiner = False
    return _refiner or None

# ScreenCaptureKit gives us system audio without any extra driver.
try:
    import CoreMedia
    from ScreenCaptureKit import (
        SCContentFilter,
        SCShareableContent,
        SCStream,
        SCStreamConfiguration,
    )
    SCREEN_CAPTURE_KIT_AVAILABLE = True
except Exception as _sck_error:  # ImportError on old macOS / missing bindings
    SCREEN_CAPTURE_KIT_AVAILABLE = False
    print(f"ScreenCaptureKit not available ({_sck_error}). Will use the microphone.")

try:
    from Quartz import CGPreflightScreenCaptureAccess, CGRequestScreenCaptureAccess
except Exception:
    CGPreflightScreenCaptureAccess = None
    CGRequestScreenCaptureAccess = None

try:
    import dispatch as _dispatch
except Exception:
    _dispatch = None

# SCStreamOutputType values
_SC_OUTPUT_SCREEN = 0
_SC_OUTPUT_AUDIO = 1

# SFSpeechRecognizerAuthorizationStatus values
_SPEECH_AUTH_NOT_DETERMINED = 0
_SPEECH_AUTH_DENIED = 1
_SPEECH_AUTH_RESTRICTED = 2

# SFSpeechRecognitionTaskState values
_TASK_STATE_CANCELING = 3
_TASK_STATE_COMPLETED = 4

SYSTEM_AUDIO_SAMPLE_RATE = 16000  # plenty for speech, and light on the bridge
LOCALE_IDENTIFIER = TRANSCRIPTION_LOCALE or "en-US"
# Apple uses at most ~100 contextual phrases
CONTEXTUAL_STRINGS = list(dict.fromkeys(TRANSCRIPTION_VOCABULARY))[:100]
_TASK_HINT_DICTATION = 1  # SFSpeechRecognitionTaskHintDictation: long-form natural speech
WATCHDOG_INTERVAL = 10.0
MAX_SYSTEM_AUDIO_RETRIES = 3


def system_audio_supported():
    """True when this macOS can capture system audio through ScreenCaptureKit."""
    if not SCREEN_CAPTURE_KIT_AVAILABLE:
        return False
    try:
        # capturesAudio was added in macOS 13.
        return bool(SCStreamConfiguration.instancesRespondToSelector_("setCapturesAudio:"))
    except Exception:
        return False


class SystemAudioCapture(NSObject):
    """Captures system audio with ScreenCaptureKit and hands out CMSampleBuffers.

    One instance is used per capture session; create a new one to restart.
    """

    def init(self):
        self = objc.super(SystemAudioCapture, self).init()
        if self is None:
            return None
        self.stream = None
        self.onAudio = None      # f(sampleBuffer), called on a background queue
        self.onStarted = None    # f(capture), main thread
        self.onFailed = None     # f(capture, reason), main thread, never started
        self.onStopped = None    # f(capture, reason), main thread, died while running
        self._stopping = False
        self._queue = None
        if _dispatch is not None:
            try:
                self._queue = _dispatch.dispatch_queue_create(b"overai.system-audio", None)
            except Exception:
                self._queue = None
        return self

    @objc.python_method
    def start(self, onAudio, onStarted, onFailed, onStopped):
        self.onAudio = onAudio
        self.onStarted = onStarted
        self.onFailed = onFailed
        self.onStopped = onStopped

        def contentHandler(content, error):
            AppHelper.callAfter(self._contentReady, content, error)

        try:
            SCShareableContent.getShareableContentExcludingDesktopWindows_onScreenWindowsOnly_completionHandler_(
                False, False, contentHandler
            )
        except Exception as e:
            AppHelper.callAfter(self._fail, f"could not query shareable content: {e}")

    @objc.python_method
    def stop(self):
        self._stopping = True
        stream, self.stream = self.stream, None
        if stream is not None:
            try:
                stream.stopCaptureWithCompletionHandler_(lambda error: None)
            except Exception:
                pass

    @objc.python_method
    def _fail(self, reason):
        if self._stopping:
            return
        self._stopping = True
        self.stream = None
        if self.onFailed:
            self.onFailed(self, reason)

    @objc.python_method
    def _contentReady(self, content, error):
        if self._stopping:
            return
        if error is not None or content is None:
            self._fail(_describe_error(error))
            return
        displays = content.displays()
        if displays is None or len(displays) == 0:
            self._fail("no display found to attach the audio capture to")
            return
        try:
            contentFilter = SCContentFilter.alloc().initWithDisplay_excludingWindows_(displays[0], [])
            config = SCStreamConfiguration.alloc().init()
            config.setCapturesAudio_(True)
            config.setExcludesCurrentProcessAudio_(True)
            # macOS 15+ can also record the microphone in the same stream: keep it off.
            try:
                if config.respondsToSelector_("setCaptureMicrophone:"):
                    config.setCaptureMicrophone_(False)
            except Exception:
                pass
            config.setSampleRate_(SYSTEM_AUDIO_SAMPLE_RATE)
            config.setChannelCount_(1)
            # We only want audio: keep the mandatory video stream as cheap as possible.
            config.setWidth_(2)
            config.setHeight_(2)
            config.setShowsCursor_(False)
            try:
                config.setMinimumFrameInterval_(CoreMedia.CMTimeMake(1, 1))
            except Exception:
                pass

            stream = SCStream.alloc().initWithFilter_configuration_delegate_(contentFilter, config, self)
            ok, err = stream.addStreamOutput_type_sampleHandlerQueue_error_(
                self, _SC_OUTPUT_AUDIO, self._queue, None
            )
            if not ok:
                self._fail(f"could not add audio output: {_describe_error(err)}")
                return
            # Also register for (ignored) video frames so macOS doesn't log a
            # dropped-frame warning for every frame.
            try:
                stream.addStreamOutput_type_sampleHandlerQueue_error_(
                    self, _SC_OUTPUT_SCREEN, self._queue, None
                )
            except Exception:
                pass

            def startHandler(startError):
                AppHelper.callAfter(self._started, startError)

            self.stream = stream
            stream.startCaptureWithCompletionHandler_(startHandler)
        except Exception as e:
            self._fail(f"could not set up the capture stream: {e}")

    @objc.python_method
    def _started(self, error):
        if self._stopping:
            return
        if error is not None:
            self._fail(_describe_error(error))
            return
        if self.onStarted:
            self.onStarted(self)

    @objc.python_method
    def _stopped(self, error):
        if self._stopping:
            return
        self._stopping = True
        self.stream = None
        if self.onStopped:
            self.onStopped(self, _describe_error(error))

    # SCStreamOutput
    def stream_didOutputSampleBuffer_ofType_(self, stream, sampleBuffer, outputType):
        if outputType != _SC_OUTPUT_AUDIO or self._stopping or sampleBuffer is None:
            return
        callback = self.onAudio
        if callback is None:
            return
        try:
            callback(sampleBuffer)
        except Exception:
            pass

    # SCStreamDelegate
    def stream_didStopWithError_(self, stream, error):
        AppHelper.callAfter(self._stopped, error)


def _describe_error(error):
    if error is None:
        return "unknown error"
    try:
        return f"{error.localizedDescription()} (code {error.code()})"
    except Exception:
        return str(error)


class TranscriptionService(NSObject):
    """Real-time speech-to-text for whatever is playing on this Mac."""

    def init(self):
        self = objc.super(TranscriptionService, self).init()
        if self is None:
            return None

        self.isTranscribing = False
        self.isMuted = False
        self.preferSystemAudio = True
        # Never transcribe the microphone: it would pick up YOUR voice. Only what
        # plays on the Mac (the interviewer) is transcribed.
        self.allowMicrophone = False
        self.systemAudioError = None     # why system audio isn't running (shown in the UI)
        self._permissionRequested = False
        self.audioSource = None  # "system", "microphone" or None while starting
        self.onTranscriptCallback = None
        self.onResetCallback = None
        self.lastTranscript = ""
        self.currentTranscript = ""

        # The transcript is a list of finished sentences plus the one in progress.
        # Finished sentences get replaced by Whisper's corrected version.
        self._segments = []          # [{"id": int, "text": str}]
        self._partial = ""
        self._nextSegmentId = 1
        self._session = 0            # bumped on reset; stale corrections are ignored
        self._audioLock = threading.Lock()
        self._segmentAudio = []      # raw audio bytes of the sentence in progress
        self._segmentAudioBytes = 0
        self._segmentAudioStart = 0.0   # seconds into the current request where the buffer starts
        self._segmentAudioValid = True
        self._audioFormat = None     # (sampleRate, channels, formatFlags, bitsPerChannel)
        self._refiner = _get_refiner()

        self.audioEngine = None  # created lazily, microphone fallback only
        self.speechRecognizer = None
        self.recognitionRequest = None
        self.recognitionTask = None

        self._systemCapture = None
        self._systemAudioRetries = 0
        self._generation = 0          # bumped for every recognition task
        self._taskStartTime = 0.0
        self._consecutiveQuickFailures = 0
        self._lastErrorCode = None
        self._lastAudioTime = 0.0
        self._lastResultTime = 0.0
        self._restartTimer = None
        self._retryTimer = None
        self._watchdogTimer = None

        try:
            locale = NSLocale.alloc().initWithLocaleIdentifier_(LOCALE_IDENTIFIER)
            self.speechRecognizer = SFSpeechRecognizer.alloc().initWithLocale_(locale)
        except Exception as e:
            print(f"Error creating speech recognizer: {e}")
            self.speechRecognizer = None

        if not self.speechRecognizer:
            print(f"Error: Could not create speech recognizer for '{LOCALE_IDENTIFIER}'.")
            return None
        try:
            mode = "on-device" if (TRANSCRIPTION_ON_DEVICE and self.speechRecognizer.supportsOnDeviceRecognition()) else "Apple servers"
            print(f"[TRANSCRIPTION] Language: {LOCALE_IDENTIFIER}, recognition: {mode}, vocabulary: {len(CONTEXTUAL_STRINGS)} terms")
        except Exception:
            pass
        try:
            if not self.speechRecognizer.isAvailable():
                print("Warning: Speech Recognition is not available on this system.")
                return None
        except Exception as e:
            print(f"Warning: Error checking speech recognition availability: {e}")
            return None

        return self

    # ------------------------------------------------------------------
    # Public API (used by app.py)
    # ------------------------------------------------------------------

    @objc.python_method
    def startTranscription(self, callback, resetCallback=None):
        """Start transcribing. `callback(text)` gets every partial/final result.

        `resetCallback()` is called when recognition is restarted on purpose
        (the user sent the message) so the app can clear its buffers.
        """
        if self.isTranscribing:
            print("Transcription already in progress.")
            return
        if not self.speechRecognizer or not self.speechRecognizer.isAvailable():
            print("Speech Recognition is not available.")
            return

        self.onTranscriptCallback = callback
        self.onResetCallback = resetCallback
        self._checkSpeechAuthorization()

        self.isTranscribing = True
        self.audioSource = None
        self._systemAudioRetries = 0
        self._consecutiveQuickFailures = 0
        self._lastErrorCode = None
        self.lastTranscript = ""
        self.currentTranscript = ""
        self._resetTranscript()

        try:
            # Recognition first, so no audio is dropped once capture begins.
            self._beginRecognition()
            self._startAudio()
            self._startWatchdog()
        except Exception as e:
            print(f"Error starting transcription: {e}")
            import traceback
            traceback.print_exc()
            self.stopTranscription()

    @objc.python_method
    def stopTranscription(self):
        """Stop transcribing and release the audio source."""
        if not self.isTranscribing:
            return
        self.isTranscribing = False
        self._generation += 1  # make any in-flight result handlers stale

        self._stopWatchdog()
        self._invalidateTimer("_restartTimer")
        self._invalidateTimer("_retryTimer")

        task, self.recognitionTask = self.recognitionTask, None
        request, self.recognitionRequest = self.recognitionRequest, None
        if task is not None:
            try:
                task.cancel()
            except Exception:
                pass
        if request is not None:
            try:
                request.endAudio()
            except Exception:
                pass

        self._stopSystemAudio()
        self._stopMicrophone()
        self.audioSource = None
        self._resetTranscript()
        print("Transcription stopped.")

    @objc.python_method
    def manualRestart(self):
        """Start a fresh utterance (called when the user sends the message)."""
        if not self.isTranscribing:
            return
        print("[TRANSCRIPTION] Manual restart")
        self.lastTranscript = ""
        self.currentTranscript = ""
        self._resetTranscript()
        if self.onResetCallback:
            self.onResetCallback()
        self._beginRecognition()

    @objc.python_method
    def setMuted(self, muted):
        """While muted no audio reaches the recognizer, so nothing leaks into
        the transcript afterwards."""
        self.isMuted = bool(muted)

    # ------------------------------------------------------------------
    # Permissions
    # ------------------------------------------------------------------

    @objc.python_method
    def _checkSpeechAuthorization(self):
        try:
            status = SFSpeechRecognizer.authorizationStatus()
        except Exception:
            return
        if status in (_SPEECH_AUTH_DENIED, _SPEECH_AUTH_RESTRICTED):
            print("⚠️  Speech Recognition permission is off for this app.")
            print("   Enable it in System Settings → Privacy & Security → Speech Recognition.")
        elif status == _SPEECH_AUTH_NOT_DETERMINED:
            # Asking explicitly is only safe from a bundled app that carries the
            # usage description; a bare `python` process would be killed by macOS.
            try:
                info = NSBundle.mainBundle().infoDictionary()
                hasUsageText = bool(info and info.objectForKey_("NSSpeechRecognitionUsageDescription"))
            except Exception:
                hasUsageText = False
            if hasUsageText:
                try:
                    SFSpeechRecognizer.requestAuthorization_(
                        lambda newStatus: print(f"[SPEECH] Authorization status: {newStatus}")
                    )
                except Exception as e:
                    print(f"Note: could not request speech authorization: {e}")

    # ------------------------------------------------------------------
    # Audio sources
    # ------------------------------------------------------------------

    @objc.python_method
    def _startAudio(self):
        if self.preferSystemAudio and system_audio_supported():
            self._startSystemAudio()
        elif self.allowMicrophone:
            self._startMicrophone()
        else:
            self._reportAudioProblem("System audio capture needs macOS 13 or later.")

    @objc.python_method
    def _startSystemAudio(self):
        # Screen Recording permission is what allows system-audio capture.
        try:
            if CGPreflightScreenCaptureAccess is not None and not CGPreflightScreenCaptureAccess():
                if not self._permissionRequested:
                    self._permissionRequested = True
                    print("[AUDIO] Requesting Screen Recording permission (needed for system audio)...")
                    if CGRequestScreenCaptureAccess is not None:
                        CGRequestScreenCaptureAccess()
        except Exception:
            pass

        capture = SystemAudioCapture.alloc().init()
        if capture is None:
            self._reportAudioProblem("could not create the system audio capture")
            return
        self._systemCapture = capture
        capture.start(
            self._appendSampleBuffer,
            self._onSystemAudioStarted,
            self._onSystemAudioFailed,
            self._onSystemAudioStopped,
        )

    @objc.python_method
    def _stopSystemAudio(self):
        capture, self._systemCapture = self._systemCapture, None
        if capture is not None:
            capture.stop()

    @objc.python_method
    def _onSystemAudioStarted(self, capture):
        if capture is not self._systemCapture or not self.isTranscribing:
            return
        self.audioSource = "system"
        self.systemAudioError = None
        self._systemAudioRetries = 0
        self._lastAudioTime = time.time()
        print("🔊 [AUDIO] Capturing system audio directly - no BlackHole or audio setup needed.")
        print("   Only what plays through your speakers/headphones is transcribed, not your mic.")

    @objc.python_method
    def _onSystemAudioFailed(self, capture, reason):
        if capture is not self._systemCapture or not self.isTranscribing:
            return
        self._systemCapture = None
        if self.allowMicrophone:
            print(f"⚠️  [AUDIO] System audio capture could not start: {reason} - using the microphone.")
            self._startMicrophone()
            return
        self._reportAudioProblem(reason)

    @objc.python_method
    def _onSystemAudioStopped(self, capture, reason):
        if capture is not self._systemCapture or not self.isTranscribing:
            return
        self._systemCapture = None
        self.audioSource = None
        self._systemAudioRetries += 1
        if self._systemAudioRetries > MAX_SYSTEM_AUDIO_RETRIES:
            if self.allowMicrophone:
                print(f"⚠️  [AUDIO] System audio capture keeps stopping ({reason}) - using the microphone.")
                self._startMicrophone()
            else:
                self._reportAudioProblem(f"system audio keeps stopping ({reason})")
            return
        print(f"[AUDIO] System audio capture stopped ({reason}) - restarting...")
        self._invalidateTimer("_retryTimer")
        self._retryTimer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            1.0, self, "retrySystemAudio:", None, False
        )

    @objc.python_method
    def _reportAudioProblem(self, reason):
        """System audio isn't available. Don't fall back to the mic (that would
        transcribe your own voice) - explain once and keep retrying quietly."""
        self.audioSource = None
        if self.systemAudioError != reason:
            self.systemAudioError = reason
            print(f"⚠️  [AUDIO] Can't capture system audio: {reason}")
            print("   Transcription is paused - your microphone is NOT used, so your own voice never gets in.")
            print("   Fix: System Settings → Privacy & Security → Screen & System Audio Recording →")
            print("   turn on Terminal (or OverAI), then quit and restart OverAI.")

    def retrySystemAudio_(self, timer):
        self._retryTimer = None
        if self.isTranscribing and self._systemCapture is None and self.audioSource is None:
            self._startSystemAudio()

    @objc.python_method
    def _startMicrophone(self):
        try:
            if self.audioEngine is None:
                self.audioEngine = AVAudioEngine.alloc().init()
            inputNode = self.audioEngine.inputNode()
            if not inputNode:
                print("No audio input available.")
                return
            try:
                inputNode.removeTapOnBus_(0)
            except Exception:
                pass
            recordingFormat = inputNode.outputFormatForBus_(0)
            inputNode.installTapOnBus_bufferSize_format_block_(
                0, 1024, recordingFormat,
                lambda buffer, when: self._appendPCMBuffer(buffer),
            )
            self.audioEngine.prepare()
            success, error = self.audioEngine.startAndReturnError_(None)
            if not success:
                print(f"Failed to start the microphone: {_describe_error(error)}")
                return
            self.audioSource = "microphone"
            self._lastAudioTime = time.time()
            print("🎤 [AUDIO] Using the microphone. It hears you as well as the speakers,")
            print("   so press ⌘+M while you are talking.")
        except Exception as e:
            print(f"Error starting the microphone: {e}")

    @objc.python_method
    def _stopMicrophone(self):
        engine = self.audioEngine
        if engine is None:
            return
        try:
            if engine.isRunning():
                engine.stop()
            inputNode = engine.inputNode()
            if inputNode:
                inputNode.removeTapOnBus_(0)
        except Exception:
            pass

    # Audio callbacks: these run on background audio threads.

    @objc.python_method
    def _appendSampleBuffer(self, sampleBuffer):
        if not self.isTranscribing or self.isMuted:
            return
        request = self.recognitionRequest
        if request is None:
            return
        try:
            request.appendAudioSampleBuffer_(sampleBuffer)
            self._lastAudioTime = time.time()
        except Exception:
            pass
        refiner = self._refiner
        if refiner is not None and refiner.available:
            self._keepAudioForWhisper(sampleBuffer)

    @objc.python_method
    def _keepAudioForWhisper(self, sampleBuffer):
        """Copy this audio chunk so the finished sentence can be re-transcribed."""
        try:
            blockBuffer = CoreMedia.CMSampleBufferGetDataBuffer(sampleBuffer)
            if blockBuffer is None:
                return
            length = CoreMedia.CMBlockBufferGetDataLength(blockBuffer)
            if not length:
                return
            status, data = CoreMedia.CMBlockBufferCopyDataBytes(blockBuffer, 0, length, None)
            if status != 0 or data is None:
                return
            if self._audioFormat is None:
                desc = CoreMedia.CMSampleBufferGetFormatDescription(sampleBuffer)
                asbd = CoreMedia.CMAudioFormatDescriptionGetStreamBasicDescription(desc)
                try:
                    fmt = (float(asbd.mSampleRate), int(asbd.mChannelsPerFrame),
                           int(asbd.mFormatFlags), int(asbd.mBitsPerChannel))
                except AttributeError:
                    fmt = (float(asbd[0]), int(asbd[6]), int(asbd[2]), int(asbd[7]))
                self._audioFormat = fmt
            chunk = bytes(data)
            with self._audioLock:
                # Cap at ~2 minutes of audio per sentence
                if self._segmentAudioBytes < 16000 * 4 * 120:
                    self._segmentAudio.append(chunk)
                    self._segmentAudioBytes += len(chunk)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Transcript assembly (all on the main thread)
    # ------------------------------------------------------------------

    @objc.python_method
    def _resetTranscript(self):
        self._session += 1
        self._segments = []
        self._partial = ""
        self._segmentAudioStart = 0.0
        self._segmentAudioValid = True
        with self._audioLock:
            self._segmentAudio = []
            self._segmentAudioBytes = 0

    @objc.python_method
    def _fullTranscript(self):
        parts = [s["text"] for s in self._segments if s["text"]]
        if self._partial:
            parts.append(self._partial)
        return " ".join(parts).strip()

    @objc.python_method
    def _emit(self):
        if self.isMuted or not self.onTranscriptCallback:
            return
        text = self._fullTranscript()
        try:
            self.onTranscriptCallback(text)
        except Exception as e:
            print(f"[TRANSCRIPTION] Transcript callback failed: {e}")

    @objc.python_method
    def _finishSentence(self):
        """Close the sentence in progress and send its audio to Whisper."""
        with self._audioLock:
            chunks, self._segmentAudio = self._segmentAudio, []
            self._segmentAudioBytes = 0
        valid = self._segmentAudioValid
        self._segmentAudioStart = 0.0    # a new recognition request starts now
        self._segmentAudioValid = True
        text = self._partial.strip()
        self._partial = ""
        if not text:
            return
        self._addSentence(text, chunks if valid else None)

    @objc.python_method
    def _addSentence(self, text, chunks):
        segment = {"id": self._nextSegmentId, "text": text}
        self._nextSegmentId += 1
        self._segments.append(segment)
        refiner = self._refiner
        if refiner is not None and refiner.ready and chunks:
            refiner.submit(segment["id"], self._session, chunks, self._audioFormat,
                           text, self._onSentenceCorrected)

    @staticmethod
    def _isContinuation(previous, new):
        """Is `new` the same sentence growing, or did Apple start a fresh one?"""
        p, n = previous.lower().strip(), new.lower().strip()
        if not p or not n:
            return True
        k = min(15, len(p), len(n))
        if p[:k] == n[:k]:
            return True
        # first two words still the same (Apple sometimes re-spells the start)
        if p.split()[:2] == n.split()[:2]:
            return True
        # new text is not shorter: probably a revision of the same sentence
        return len(n) >= len(p) * 0.9

    @objc.python_method
    def _keepEarlierSentence(self, previous, result):
        """Apple dropped `previous` from its result after a pause: keep it as a
        finished sentence, and split the audio at the point the new text starts."""
        cut = None
        try:
            segs = result.bestTranscription().segments()
            if segs and len(segs) > 0:
                cut = float(segs[0].timestamp())
        except Exception:
            cut = None
        with self._audioLock:
            chunks, self._segmentAudio = self._segmentAudio, []
            self._segmentAudioBytes = 0
        old_chunks, new_chunks = None, []
        fmt = self._audioFormat
        if self._segmentAudioValid and chunks and fmt and cut is not None:
            rate, channels, flags, bits = fmt
            frame = max(1, int(channels) * int(bits) // 8)
            data = b"".join(chunks)
            pos = int((cut - self._segmentAudioStart) * rate) * frame
            if 0 < pos < len(data):
                old_chunks, new_chunks = [data[:pos]], [data[pos:]]
                self._segmentAudioStart = cut
        if old_chunks is None:
            # Couldn't split the audio safely: skip the accuracy pass for these two
            self._segmentAudioValid = False
        with self._audioLock:
            self._segmentAudio = new_chunks + self._segmentAudio
            self._segmentAudioBytes = sum(len(c) for c in self._segmentAudio)
        self._addSentence(previous.strip(), old_chunks)

    @objc.python_method
    def _onSentenceCorrected(self, segmentId, session, text):
        if session != self._session or not self.isTranscribing:
            return
        for segment in self._segments:
            if segment["id"] == segmentId:
                if segment["text"] != text:
                    segment["text"] = text
                    self._emit()
                return

    @objc.python_method
    def _appendPCMBuffer(self, buffer):
        if not self.isTranscribing or self.isMuted:
            return
        request = self.recognitionRequest
        if request is None:
            return
        try:
            request.appendAudioPCMBuffer_(buffer)
            self._lastAudioTime = time.time()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Recognition
    # ------------------------------------------------------------------

    @objc.python_method
    def _makeRequest(self):
        request = SFSpeechAudioBufferRecognitionRequest.alloc().init()
        if request is None:
            return None
        try:
            request.setShouldReportPartialResults_(True)
        except Exception as e:
            print(f"Note: Could not enable partial results: {e}")
        # On-device: private and no time limit. Server: usually more accurate.
        try:
            onDevice = bool(TRANSCRIPTION_ON_DEVICE) and self.speechRecognizer.supportsOnDeviceRecognition()
            request.setRequiresOnDeviceRecognition_(onDevice)
        except Exception:
            pass
        # Tuned for continuous, natural speech (rather than short commands)
        try:
            request.setTaskHint_(_TASK_HINT_DICTATION)
        except Exception:
            pass
        # Automatic punctuation (macOS 13+) gives the AI cleaner questions
        try:
            if request.respondsToSelector_("setAddsPunctuation:"):
                request.setAddsPunctuation_(True)
        except Exception:
            pass
        try:
            request.setContextualStrings_(CONTEXTUAL_STRINGS)
        except Exception:
            pass
        return request

    @objc.python_method
    def _beginRecognition(self):
        """(Re)start recognition with a fresh request. Audio keeps flowing."""
        if not self.isTranscribing:
            return
        self._invalidateTimer("_restartTimer")

        request = self._makeRequest()
        if request is None:
            print("Failed to create recognition request.")
            self._scheduleRestart(1.0)
            return

        self._finishSentence()
        self._generation += 1
        generation = self._generation
        oldTask = self.recognitionTask
        oldRequest = self.recognitionRequest
        # Swap the request first so incoming audio goes to the new one.
        self.recognitionRequest = request
        self.recognitionTask = None
        if oldTask is not None:
            try:
                oldTask.cancel()
            except Exception:
                pass
        if oldRequest is not None:
            try:
                oldRequest.endAudio()
            except Exception:
                pass

        def resultHandler(result, error):
            if NSThread.isMainThread():
                self._handleResult(generation, result, error)
            else:
                AppHelper.callAfter(self._handleResult, generation, result, error)

        self._taskStartTime = time.time()
        self.recognitionTask = self.speechRecognizer.recognitionTaskWithRequest_resultHandler_(
            request, resultHandler
        )
        if self.recognitionTask is None:
            print("Failed to create recognition task.")
            self._scheduleRestart(1.0)

    @objc.python_method
    def _handleResult(self, generation, result, error):
        # Results from a task we already replaced (or stopped) are ignored.
        if generation != self._generation or not self.isTranscribing:
            return

        if error is not None:
            # Every error ends the task ("no speech detected" after silence is
            # the common one), so always start a new one.
            try:
                code = error.code()
            except Exception:
                code = None
            if code != self._lastErrorCode:
                if code == 201:
                    print("❌ [TRANSCRIPTION] macOS speech recognition is switched off (Siri and Dictation are disabled).")
                    print("   Turn on: System Settings → Keyboard → Dictation, then restart OverAI.")
                else:
                    print(f"[TRANSCRIPTION] Recognition ended ({_describe_error(error)}) - restarting")
                self._lastErrorCode = code
            self._restartAfterTaskEnd()
            return

        if result is None:
            return

        text = ""
        try:
            best = result.bestTranscription()
            if best is not None:
                text = str(best.formattedString() or "")
        except Exception:
            text = ""

        if text:
            self._lastResultTime = time.time()
            self._lastErrorCode = None
            self._consecutiveQuickFailures = 0
            self.currentTranscript = text
            if self._partial and not self._isContinuation(self._partial, text):
                self._keepEarlierSentence(self._partial, result)
            self._partial = text
            self._emit()

        try:
            isFinal = bool(result.isFinal())
        except Exception:
            isFinal = False
        if isFinal:
            # The task is done; keep listening with a new one.
            self._restartAfterTaskEnd()

    @objc.python_method
    def _restartAfterTaskEnd(self):
        """Restart at once after a normal task end, back off if tasks die instantly."""
        lifetime = time.time() - self._taskStartTime
        if lifetime >= 3.0:
            self._consecutiveQuickFailures = 0
            self._beginRecognition()
            return
        self._consecutiveQuickFailures += 1
        delay = min(0.25 * (2 ** (self._consecutiveQuickFailures - 1)), 3.0)
        self._scheduleRestart(delay)

    @objc.python_method
    def _scheduleRestart(self, delay):
        self._invalidateTimer("_restartTimer")
        self._restartTimer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            delay, self, "restartTimerFired:", None, False
        )

    def restartTimerFired_(self, timer):
        self._restartTimer = None
        if self.isTranscribing:
            self._beginRecognition()

    # ------------------------------------------------------------------
    # Watchdog
    # ------------------------------------------------------------------

    @objc.python_method
    def _startWatchdog(self):
        self._stopWatchdog()
        self._watchdogTimer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            WATCHDOG_INTERVAL, self, "watchdogCheck:", None, True
        )

    @objc.python_method
    def _stopWatchdog(self):
        self._invalidateTimer("_watchdogTimer")

    def watchdogCheck_(self, timer):
        """Recover from a recognition task or audio source that died quietly."""
        if not self.isTranscribing:
            return

        if self._restartTimer is None:
            task = self.recognitionTask
            dead = task is None
            if not dead:
                try:
                    dead = task.state() in (_TASK_STATE_CANCELING, _TASK_STATE_COMPLETED)
                except Exception:
                    dead = False
            if dead:
                print("[WATCHDOG] Recognition task is not running - restarting it")
                self._beginRecognition()

        if self.audioSource == "microphone":
            try:
                running = self.audioEngine is not None and self.audioEngine.isRunning()
            except Exception:
                running = True
            if not running:
                print("[WATCHDOG] Microphone stopped (device change?) - restarting it")
                self._stopMicrophone()
                self._startMicrophone()
        elif self.audioSource is None and self._systemCapture is None and self._retryTimer is None:
            # No source at all (every attempt failed): try again now and then.
            self._watchdogRetries = getattr(self, "_watchdogRetries", 0) + 1
            if self._watchdogRetries % 3 == 0:
                self._startAudio()

    @objc.python_method
    def _invalidateTimer(self, attributeName):
        timer = getattr(self, attributeName, None)
        if timer is not None:
            try:
                timer.invalidate()
            except Exception:
                pass
            setattr(self, attributeName, None)
