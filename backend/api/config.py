import json
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

config_router = APIRouter(prefix="/api/config", tags=["Config"])

# __file__ is api/config.py
# It's parent is api/, whose parent is backend/
CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.json"


class Config(BaseModel):
    media_folder: str


@config_router.put("/media_folder")
def update_media_folder(config: Config):
    folder = Path(config.media_folder)
    if not folder.is_dir():
        raise HTTPException(status_code=404, detail="Selected item is not a folder.")

    data = {"media_folder": str(folder)}
    with open(CONFIG_PATH, "w") as file:
        json.dump(data, file, indent=2)
    return data


@config_router.get("/")
def get_config():
    if not CONFIG_PATH.exists():
        return {"media_folder": None}

    with open(CONFIG_PATH, "r") as file:
        return json.load(file)
