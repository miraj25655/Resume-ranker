import sys
import os

print("--- DEBUG START ---", flush=True)

# Add the current directory to sys.path to import app
sys.path.append(os.getcwd())

print("Importing NLPEngine...", flush=True)
from app.services.nlp_engine import NLPEngine

print("Initializing NLPEngine...", flush=True)
engine = NLPEngine()
print("NLPEngine initialized successfully!", flush=True)
