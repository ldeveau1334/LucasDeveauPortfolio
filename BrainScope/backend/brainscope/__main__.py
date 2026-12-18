"""Start the server: python -m brainscope"""

import os

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "brainscope.api:app",
        host=os.environ.get("BRAINSCOPE_HOST", "127.0.0.1"),
        port=int(os.environ.get("BRAINSCOPE_PORT", "8000")),
    )
