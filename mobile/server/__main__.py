import os
import uvicorn

if __name__ == "__main__":
    # Disable access logs: URLs/enrollment identifiers must not be logged.
    uvicorn.run("mobile.server.app:app",host=os.environ.get("HEARVIS_HOST","127.0.0.1"),port=8766,
                workers=1,ws="websockets",ws_max_size=16384,ws_max_queue=4,
                ws_ping_interval=5,ws_ping_timeout=5,ws_per_message_deflate=False,
                access_log=False)
