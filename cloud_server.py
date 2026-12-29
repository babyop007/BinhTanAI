"""Production ASGI entrypoint for the Linux Cloud VM / Docker container."""
import os
import uvicorn


if __name__ == "__main__":
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "10000"))
    uvicorn.run(
        "app:app",
        host=host,
        port=port,
        proxy_headers=True,
        forwarded_allow_ips="*",
        access_log=False,
        log_level="info",
    )
