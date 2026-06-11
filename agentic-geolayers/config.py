import os
from dotenv import load_dotenv

load_dotenv()

# Cast environment string directly to a Python boolean state helper
USE_LOCAL_MOCKUP = os.getenv("USE_LOCAL_MOCKUP", "True").lower() in ("true", "1", "t")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GOOGLE_SHEET_NAME = os.getenv("GOOGLE_SHEET_NAME", "Agentic Spatiotemporal Records")
GOOGLE_DRIVE_FOLDER_ID = os.getenv("GOOGLE_DRIVE_FOLDER_ID", "")