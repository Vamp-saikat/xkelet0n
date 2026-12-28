"""
Turns an uploaded photo into two web-friendly JPEGs:
  static/uploads/photos/<id>.jpg   (large, for full screen + puzzle)
  static/uploads/thumbs/<id>.jpg   (small, for grids + slider)

All metadata (including GPS location) is removed from the saved copies.
The date and camera are read first so they can be stored in the database.
"""
import os
import uuid
from datetime import datetime

from PIL import Image, ImageOps

import site_settings

EXIF_IFD = 0x8769
TAG_DATETIME_ORIGINAL = 0x9003
TAG_DATETIME = 0x0132
TAG_MODEL = 0x0110


def read_metadata(img):
    """Return (capture_date, camera) from a PIL image's EXIF, or (None, None)."""
    try:
        exif = img.getexif()
    except Exception:
        return None, None
    raw = exif.get_ifd(EXIF_IFD).get(TAG_DATETIME_ORIGINAL) or exif.get(TAG_DATETIME)
    capture_date = None
    if raw:
        try:
            capture_date = datetime.strptime(str(raw).strip()[:19], "%Y:%m:%d %H:%M:%S").date()
        except ValueError:
            pass
    camera = exif.get(TAG_MODEL)
    camera = str(camera).strip("\x00 ").strip() or None if camera else None
    return capture_date, camera


def _save_resized(img, path, max_side, quality):
    copy = img.copy()
    copy.thumbnail((max_side, max_side), Image.LANCZOS)
    copy.save(path, "JPEG", quality=quality, optimize=True, progressive=True)


def process_upload(file_storage, upload_dir):
    """
    Validate and save an uploaded image.
    Returns dict(filename, thumb_filename, capture_date, camera).
    Raises ValueError if the file is not a usable image.
    """
    try:
        img = Image.open(file_storage.stream)
        img.load()
    except Exception:
        raise ValueError("That file isn't an image we can read (use JPG, PNG or WEBP).")

    capture_date, camera = read_metadata(img)
    img = ImageOps.exif_transpose(img)      # apply camera rotation
    if img.mode != "RGB":
        img = img.convert("RGB")

    name = uuid.uuid4().hex[:16] + ".jpg"
    photos_dir = os.path.join(upload_dir, "photos")
    thumbs_dir = os.path.join(upload_dir, "thumbs")
    os.makedirs(photos_dir, exist_ok=True)
    os.makedirs(thumbs_dir, exist_ok=True)

    _save_resized(img, os.path.join(photos_dir, name), site_settings.WEB_IMAGE_SIZE, 85)
    _save_resized(img, os.path.join(thumbs_dir, name), site_settings.THUMB_IMAGE_SIZE, 80)
    return {"filename": name, "thumb_filename": name,
            "capture_date": capture_date, "camera": camera}


def delete_files(photo, upload_dir):
    for sub, name in (("photos", photo.filename), ("thumbs", photo.thumb_filename)):
        path = os.path.join(upload_dir, sub, name)
        if name and os.path.isfile(path):
            os.remove(path)
