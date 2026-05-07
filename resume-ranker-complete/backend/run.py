"""
Entry point for the Flask application.
Run with: python run.py
"""

import os

print("--- RUN.PY START ---", flush=True)

print("Importing create_app...", flush=True)
from app import create_app

print("Creating app...", flush=True)
app = create_app()

if __name__ == "__main__":
    print("Running app...", flush=True)
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
