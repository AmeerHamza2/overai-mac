# Apple libraries
from Quartz import (
    kCGEventFlagMaskAlternate,
    kCGEventFlagMaskCommand,
    kCGEventFlagMaskControl,
    kCGEventFlagMaskShift,
)

# Main settings and constants for OverAI
WEBSITE = "https://www.grok.com"  
LOGO_WHITE_PATH = "logo/logo_white.png"
LOGO_BLACK_PATH = "logo/logo_black.png"
FRAME_SAVE_NAME = "OverAIWindowFrame"
APP_TITLE = "OverAI"
PERMISSION_CHECK_EXIT = 1
CORNER_RADIUS = 14.0
DRAG_AREA_HEIGHT = 38
STATUS_ITEM_CONTEXT = 1

# Hotkey config: Command+G (key 5 is "g" in macOS virtual keycodes)
LAUNCHER_TRIGGER_MASK = kCGEventFlagMaskCommand
LAUNCHER_TRIGGER = {
    "flags": kCGEventFlagMaskCommand,
    "key": 5  # 'g' key
}

# Silent screenshot to chat: Command+Shift+1 (key 18 is "1" in macOS virtual keycodes)
SCREENSHOT_TRIGGER = {
    "flags": kCGEventFlagMaskCommand | kCGEventFlagMaskShift,
    "key": 18  # '1' key
}

# Start the Interview Assistant (live transcription) automatically when OverAI launches.
# Set to False to require turning it on from the menu bar instead.
AUTO_START_TRANSCRIPTION = True

# ---- Transcription accuracy settings ----
# Speech language/accent. Pick the one closest to how the speaker talks:
#   "en-US" (American), "en-GB" (British), "en-IN" (Indian / South-Asian English),
#   "en-AU", "en-CA". Restart OverAI after changing.
TRANSCRIPTION_LOCALE = "en-US"

# True  = recognition runs only on this Mac (private, no time limits, a bit less accurate).
# False = lets Apple's servers do it when online (usually more accurate; audio is sent to Apple).
TRANSCRIPTION_ON_DEVICE = True

# Words the recognizer should expect. Add names, technologies, company names, etc.
TRANSCRIPTION_VOCABULARY = [
    # AI
    "ChatGPT", "Claude", "Gemini", "Grok", "DeepSeek", "LLM", "AI", "machine learning",
    # Languages and frameworks
    "Python", "JavaScript", "TypeScript", "Java", "C++", "C#", "Go", "Rust", "Kotlin", "Swift",
    "React", "Next.js", "Node.js", "Angular", "Vue", "Django", "Flask", "FastAPI", "Spring Boot",
    # Data
    "SQL", "MySQL", "PostgreSQL", "MongoDB", "Redis", "Kafka", "Spark", "Snowflake", "BigQuery",
    "Power BI", "Tableau", "ETL", "data warehouse", "data pipeline", "pandas", "NumPy",
    # Infrastructure
    "AWS", "Azure", "GCP", "Docker", "Kubernetes", "Terraform", "CI/CD", "microservices",
    "REST API", "GraphQL", "API", "backend", "frontend", "full stack", "DevOps", "Git", "GitHub",
    # Computer science
    "algorithm", "data structure", "time complexity", "space complexity", "Big O",
    "linked list", "binary tree", "hash map", "recursion", "dynamic programming",
    "object-oriented", "polymorphism", "inheritance", "system design", "scalability",
    "load balancer", "caching", "database index", "multithreading", "concurrency",
]
