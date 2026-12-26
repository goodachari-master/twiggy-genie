"""Local single-worker runtime, launched by setup.py."""
import os
import uvicorn

if __name__ == "__main__":
    print("Twiggy: http://127.0.0.1:8000 | MCP: http://127.0.0.1:8000/mcp", flush=True)
    uvicorn.run("backend.app:app", host=os.getenv("BIND_HOST", "127.0.0.1"), port=8000, proxy_headers=False)
