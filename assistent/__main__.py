import os

import uvicorn

if __name__ == "__main__":
    uvicorn.run("assistent.app:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8000")), proxy_headers=True)
