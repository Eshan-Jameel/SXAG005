"""Test script to verify Ollama connection."""
import os
from dotenv import load_dotenv

load_dotenv()

print("========== MemScholAR Ollama Test ==========")
try:
    import ollama
    model = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    print(f"[*] Checking Ollama at {base_url}")
    print(f"[*] Model: {model}")
    
    response = ollama.list()
    models = [m['name'] for m in response.get('models', [])]
    
    if model in models:
        print(f"[OK] ✓ Ollama is running and model '{model}' is available.")
        print("[OK] ✓ Ready to run: streamlit run app.py")
    else:
        print(f"[ERROR] Model '{model}' not found.")
        print(f"[NOTE] Available models: {models}")
        print(f"[FIX] Download with: ollama pull {model}")
except ConnectionError:
    print("[ERROR] Cannot connect to Ollama at http://localhost:11434")
    print("[FIX] Start Ollama with: ollama serve")
except Exception as e:
    print(f"[ERROR] {e}")
print("==========================================")

