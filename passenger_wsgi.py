"""Passenger entry point for the cPanel development deployment."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from njedger import create_app

application = create_app()
