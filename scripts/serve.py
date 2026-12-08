"""Start the API and web UI:  python scripts/serve.py  ->  http://127.0.0.1:8000/"""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "apps", "api"))
sys.path.insert(0, os.path.join(ROOT, "packages"))
sys.path.insert(0, ROOT)

import uvicorn

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print(f"Open http://127.0.0.1:{port}/  (Ctrl+C to stop)")
    uvicorn.run("main:app", host="127.0.0.1", port=port, log_level="info")
