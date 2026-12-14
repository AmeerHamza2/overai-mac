"""
meeting_detector.py
Detects when meeting applications (Zoom, Teams, Webex) are running.
"""

import subprocess
from typing import List, Callable, Optional
from AppKit import NSWorkspace

# Known meeting application bundle identifiers
MEETING_APPS = {
    "Zoom": ["us.zoom.xos", "us.zoom.ZoomOpener"],
    "Microsoft Teams": ["com.microsoft.teams"],
    "Webex": ["com.cisco.webexmeetingsapp", "com.cisco.webex"],
    "Google Meet": ["com.google.Chrome", "com.google.Chrome.canary"],  # Usually in browser
    "Skype": ["com.skype.skype"],
}

class MeetingDetector:
    """Detects when meeting applications are running."""
    
    def __init__(self, callback: Optional[Callable[[bool], None]] = None):
        """
        Initialize the meeting detector.
        
        Args:
            callback: Function to call when meeting status changes (takes bool: is_meeting_active)
        """
        self.callback = callback
        self.last_status = False
        self._check_interval = 2.0  # Check every 2 seconds
        
    def is_meeting_active(self) -> bool:
        """
        Check if any meeting application is currently running.
        
        Returns:
            True if a meeting app is running, False otherwise.
        """
        running_apps = NSWorkspace.sharedWorkspace().runningApplications()
        running_bundle_ids = {app.bundleIdentifier() for app in running_apps if app.bundleIdentifier()}
        
        for app_name, bundle_ids in MEETING_APPS.items():
            if any(bid in running_bundle_ids for bid in bundle_ids):
                # Additional check: for browser-based meetings, don't auto-detect
                # Google Meet detection is unreliable without checking tabs, so skip it
                if app_name == "Google Meet":
                    # Skip Google Meet detection to avoid false positives
                    # User can manually enable transcription if needed
                    continue
                else:
                    return True
        
        return False
    
    def _is_chrome_with_meet(self) -> bool:
        """Check if Chrome has a Google Meet tab open."""
        try:
            # Try to check Chrome tabs (requires additional permissions or AppleScript)
            # For now, we'll just check if Chrome is running
            # A more robust implementation could use AppleScript to check tabs
            return True  # Simplified: if Chrome is running, assume it could be a meeting
        except:
            return False
    
    def check_and_notify(self):
        """Check meeting status and notify callback if it changed."""
        current_status = self.is_meeting_active()
        if current_status != self.last_status:
            self.last_status = current_status
            if self.callback:
                self.callback(current_status)
        return current_status
    
    def get_active_meeting_app(self) -> Optional[str]:
        """Get the name of the currently active meeting app, if any."""
        running_apps = NSWorkspace.sharedWorkspace().runningApplications()
        running_bundle_ids = {app.bundleIdentifier() for app in running_apps if app.bundleIdentifier()}
        
        for app_name, bundle_ids in MEETING_APPS.items():
            if any(bid in running_bundle_ids for bid in bundle_ids):
                return app_name
        return None

