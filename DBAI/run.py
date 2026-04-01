#!/usr/bin/env python3
"""Entry point – run DBAI API server."""
import os
import sys

# Ensure project root is on the path
sys.path.insert(0, os.path.dirname(__file__))

from dotenv import load_dotenv
load_dotenv()

import uvicorn

if __name__ == "__main__":
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", "7089"))
    print(f"\n🚀 DBAI starting on http://{host}:{port}\n")
    uvicorn.run(
        "src.api:app",
        host=host,
        port=port,
        reload=False,
        log_level="info",
    )
