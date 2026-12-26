"""Start the app:  python run.py"""
import os

import uvicorn

if __name__ == "__main__":
    # access_log off: request URLs are not needed and keeping logs small avoids leaking identifiers
    uvicorn.run("app.main:create_app", factory=True, host=os.environ.get("HOST", "127.0.0.1"),
                port=int(os.environ.get("PORT", "8000")), access_log=False)
