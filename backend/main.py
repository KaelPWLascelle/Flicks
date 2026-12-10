from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from api import config_router, video_router

app = FastAPI(
    title="Flicks",
    description="Backend API for Flicks media streaming app",
    version="1.0.0",
)

# The allowed hosts are the Vite app and group session device
# Both are allowed all HTTP methods denoted by ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(config_router)
app.include_router(video_router)


@app.exception_handler(Exception)
def global_error_handler(request: Request, exception: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint, basic API information."""
    return JSONResponse(
        content={"name": "Flicks API", "version": "1.0.0", "docs": "/docs"}
    )


if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
