"""
Combined Microservice — AEM Algorithm
Includes both Card Generator (catbox.moe) and Twitter/X posting.

Deploy on Render.com free tier to save resources.
POST /generate  ->  {image_url}
POST /tweet     ->  {success, tweet_url}
GET  /health    ->  {status: ok}
"""

import io
import os
import sys
import tempfile
from pathlib import Path
from typing import Optional

import requests
import uvicorn
import uuid
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, Field
from requests_oauthlib import OAuth1

# ---------------------------------------------------------
# CARD GENERATOR MODULE SETUP
# ---------------------------------------------------------
CARD_MODULE_PATH = Path(__file__).parent
sys.path.insert(0, str(CARD_MODULE_PATH))

try:
    from instagram_definition_card import generate_card
except ImportError:
    raise RuntimeError(
        "instagram_definition_card.py must be in the same directory as app.py"
    )

try:
    from card_composer import CardGeometryError, compose_card
except ImportError:
    raise RuntimeError("card_composer.py must be in the same directory as app.py")

CATBOX_URL = "https://catbox.moe/user/api.php"
CATBOX_USERHASH = os.getenv("CATBOX_USERHASH", "")  # optional catbox account

# ---------------------------------------------------------
# TWITTER OAUTH SETUP
# ---------------------------------------------------------
API_KEY = os.getenv("TWITTER_API_KEY", "")
API_SECRET = os.getenv("TWITTER_API_SECRET", "")
ACCESS_TOKEN = os.getenv("TWITTER_ACCESS_TOKEN", "")
ACCESS_TOKEN_SECRET = os.getenv("TWITTER_ACCESS_TOKEN_SECRET", "")

TWEET_CREATE_URL = "https://api.twitter.com/2/tweets"
MEDIA_UPLOAD_URL = "https://upload.twitter.com/1.1/media/upload.json"

# ---------------------------------------------------------
# FASTAPI APP SETUP
# ---------------------------------------------------------
app = FastAPI(
    title="AEM Combined Cloud Service",
    description="Card Generator & Twitter Post service combined to save Render free tier.",
    version="1.1.0",
)

IMG_DIR = Path(__file__).parent / "images"
IMG_DIR.mkdir(exist_ok=True)
app.mount("/images", StaticFiles(directory=str(IMG_DIR)), name="images")

# --- Models ---
class CardRequest(BaseModel):
    term: str
    explanation: str
    day_num: int | None = None
    date: str | None = None      # e.g. "March 11, 2026"
    day_name: str | None = None  # e.g. "Wednesday"

class CardResponse(BaseModel):
    image_url: str
    term: str

class VisualCardRequest(BaseModel):
    image_url: str
    headline: str
    subtitle: str = ""
    variant: str = "auto"

class VisualCardResponse(BaseModel):
    image_url: str
    canvas: str
    geometry_ok: bool
    metrics: dict

class TweetRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=280)
    image_url: Optional[str] = None

class TweetResponse(BaseModel):
    success: bool
    tweet_id: str = ""
    tweet_url: str = ""
    error: str = ""

# ---------------------------------------------------------
# ROUTES
# ---------------------------------------------------------

@app.get("/health")
async def health():
    return {"status": "ok", "service": "aem-combined-service"}


def upload_card_to_relay(output_path: str) -> str:
    """Store the finished card in the Relay Worker's KV and return its public URL."""
    relay = os.getenv("RELAY_URL", "https://aem-telegram-relay.tin-tran-84f.workers.dev").rstrip("/")
    with open(output_path, "rb") as handle:
        resp = requests.post(f"{relay}/images/upload", files={"file": handle}, timeout=30)
    resp.raise_for_status()
    url = resp.json().get("url")
    if not url:
        raise HTTPException(status_code=502, detail="Relay returned no image url")
    return url


def pick_card_variant() -> str:
    """Ask the Relay Worker for the next dark/light alternation."""
    relay = os.getenv("RELAY_URL", "https://aem-telegram-relay.tin-tran-84f.workers.dev").rstrip("/")
    secret = os.getenv("RELAY_SHARED_SECRET", "")
    try:
        resp = requests.post(
            f"{relay}/card/variant",
            headers={"X-Relay-Secret": secret},
            timeout=15,
        )
        resp.raise_for_status()
        variant = resp.json().get("variant")
        if variant in ("dark", "light"):
            return variant
    except Exception as exc:
        print(f"card variant lookup failed, using dark: {exc}")
    return "dark"


@app.post("/card", response_model=VisualCardResponse)
async def visual_card(req: VisualCardRequest):
    """Compose the guideline card (1050x613) from a raw AI visual plus the copy.

    Returns the hosted card URL and the measured geometry. A card that violates the
    guideline is rejected with 422 instead of being handed to a publisher.
    """
    if not req.image_url or not req.headline:
        raise HTTPException(status_code=400, detail="image_url and headline are required")

    filename = f"card_{uuid.uuid4().hex[:10]}.png"
    output_path = str(IMG_DIR / filename)

    try:
        try:
            fetched = requests.get(req.image_url, timeout=30)
            fetched.raise_for_status()
        except requests.RequestException as exc:
            raise HTTPException(status_code=400, detail=f"could not fetch image_url: {exc}") from exc

        import io

        visual = Image.open(io.BytesIO(fetched.content))
        variant = pick_card_variant() if req.variant == "auto" else req.variant
        canvas, metrics = compose_card(visual, req.headline, req.subtitle, variant)

        if metrics["geometry_problems"]:
            raise HTTPException(
                status_code=422,
                detail={"message": "card violates the visual guideline", "problems": metrics["geometry_problems"]},
            )

        canvas.save(output_path, "PNG")
        image_url = upload_card_to_relay(output_path)
        return VisualCardResponse(
            image_url=image_url,
            canvas=metrics["canvas"],
            geometry_ok=True,
            metrics=metrics,
        )
    except CardGeometryError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        try:
            os.unlink(output_path)
        except OSError:
            pass


# --- 1) CARD GENERATION PIPELINE ---
def upload_to_catbox(file_path: str) -> str:
    """Upload a file to catbox.moe and return the public URL. Fallbacks to uguu.se if blocked."""
    catbox_hash = CATBOX_USERHASH.strip()
    try:
        with open(file_path, "rb") as f:
            payload = {"reqtype": "fileupload"}
            if catbox_hash:
                payload["userhash"] = catbox_hash
            resp = requests.post(
                CATBOX_URL,
                files={"fileToUpload": f},
                data=payload,
                timeout=30,
            )
        resp.raise_for_status()
        url = resp.text.strip()
        if url.startswith("http"):
            return url
    except Exception as e:
        print(f"Catbox failed: {e}. Falling back to tmpfiles.org...")

    # Fallback to tmpfiles.org (ephemeral upload)
    try:
        with open(file_path, "rb") as f:
            resp = requests.post(
                "https://tmpfiles.org/api/v1/upload",
                files={"file": f},
                timeout=30,
            )
        resp.raise_for_status()
        url = resp.json()["data"]["url"]
        # Convert to direct download link
        return url.replace("tmpfiles.org/", "tmpfiles.org/dl/")
    except Exception as e:
        raise RuntimeError(f"Both catbox and tmpfiles failed: {e}")

@app.post("/generate", response_model=CardResponse)
async def generate(req: CardRequest):
    """
    Generate a branded card image. Host it directly on Render's ephemeral disk.
    Returns the public URL to use with Instagram Graph API / Telegram / Twitter.
    """
    if not req.term or not req.explanation:
        raise HTTPException(status_code=400, detail="term and explanation are required")

    filename = f"card_{uuid.uuid4().hex[:10]}.png"
    output_path = str(IMG_DIR / filename)

    try:
        generate_card(
            term=req.term,
            explanation=req.explanation,
            output_path=output_path,
        )
        # Upload it to our own Cloudflare Relay which has permanent KV storage
        import requests
        cf_url = os.getenv("RELAY_URL", "https://aem-telegram-relay.tin-tran-84f.workers.dev")
        with open(output_path, "rb") as f:
            resp = requests.post(f"{cf_url}/images/upload", files={"file": f}, timeout=30)
            resp.raise_for_status()
            image_url = resp.json().get("url")
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        try:
            os.unlink(output_path)
        except OSError:
            pass

    return CardResponse(image_url=image_url, term=req.term)


# --- 2) TWITTER PIPELINE ---
def _oauth() -> OAuth1:
    if not (API_KEY and API_SECRET and ACCESS_TOKEN and ACCESS_TOKEN_SECRET):
        raise HTTPException(
            status_code=500,
            detail=(
                "Twitter credentials missing. Required env vars: "
                "TWITTER_API_KEY, TWITTER_API_SECRET, TWITTER_ACCESS_TOKEN, "
                "TWITTER_ACCESS_TOKEN_SECRET"
            ),
        )
    return OAuth1(API_KEY, API_SECRET, ACCESS_TOKEN, ACCESS_TOKEN_SECRET)

def _upload_media_from_url(image_url: str) -> str:
    import time
    headers = {"User-Agent": "AEM-Bot/1.0 (https://aem-algorithm.com)"}
    last_exc = None
    download_resp = None
    for attempt in range(3):
        try:
            download_resp = requests.get(image_url, timeout=30, headers=headers)
            download_resp.raise_for_status()
            break
        except Exception as exc:
            last_exc = exc
            time.sleep(2 * (attempt + 1))
    if download_resp is None or download_resp.status_code != 200:
        raise RuntimeError(f"Failed to download image_url after 3 retries: {last_exc}")

    try:
        upload_resp = requests.post(
            MEDIA_UPLOAD_URL,
            auth=_oauth(),
            files={"media": ("image.jpg", download_resp.content)},
            timeout=30,
        )
        upload_resp.raise_for_status()
        payload = upload_resp.json()
    except Exception as exc:
        raise RuntimeError(f"Failed to upload media to X: {exc}")

    media_id = payload.get("media_id_string")
    if not media_id:
        raise RuntimeError(f"media_id_string missing in upload response: {payload}")
    return media_id

def _create_tweet(text: str, media_id: Optional[str] = None) -> dict:
    body: dict[str, object] = {"text": text}
    if media_id:
        body["media"] = {"media_ids": [media_id]}

    try:
        resp = requests.post(
            TWEET_CREATE_URL,
            auth=_oauth(),
            json=body,
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:
        raise RuntimeError(f"Failed to create tweet: {exc}")

@app.post("/tweet", response_model=TweetResponse)
async def tweet(req: TweetRequest):
    text = req.text.strip()
    if len(text) > 280:
        return TweetResponse(success=False, error="text must be <= 280 characters")

    try:
        media_id = _upload_media_from_url(req.image_url) if req.image_url else None
        result = _create_tweet(text=text, media_id=media_id)

        tweet_id = (result.get("data") or {}).get("id", "")
        tweet_url = ""
        if tweet_id:
            tweet_url = f"https://x.com/i/web/status/{tweet_id}"

        return TweetResponse(success=True, tweet_id=tweet_id, tweet_url=tweet_url)
    except HTTPException:
        raise
    except Exception as exc:
        return TweetResponse(success=False, error=str(exc))


if __name__ == "__main__":
    port = int(os.getenv("PORT", 8000))
    uvicorn.run("app:app", host="0.0.0.0", port=port, reload=False)
