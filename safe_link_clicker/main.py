import json
import logging
import secrets
import threading
from pathlib import Path
from typing import Any
from urllib.parse import SplitResult, urlsplit, urlunsplit

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright


OPTIONS_PATH = Path("/data/options.json")
DEFAULT_TOKEN = "CHANGE_THIS_TO_A_LONG_RANDOM_SECRET"

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
LOGGER = logging.getLogger("safe_link_clicker")


def load_options() -> dict[str, Any]:
    with OPTIONS_PATH.open("r", encoding="utf-8") as options_file:
        options = json.load(options_file)

    api_token = str(options.get("api_token", ""))
    if api_token == DEFAULT_TOKEN or len(api_token) < 24:
        raise RuntimeError(
            "Set api_token in the app configuration to a unique value of at least 24 characters."
        )

    return options


OPTIONS = load_options()
API_TOKEN = str(OPTIONS["api_token"])
ALLOWED_HOSTS = {str(host).lower().rstrip(".") for host in OPTIONS["allowed_hosts"]}
ALLOWED_PATHS = tuple(str(path).rstrip("/") for path in OPTIONS["allowed_paths"])
BUTTON_TEXTS = tuple(str(text) for text in OPTIONS["button_texts"])
CLICK_LOCK = threading.Lock()
BLOCKED_CLICK_PATH_SEGMENTS = {"login", "signup", "password", "payment"}

app = FastAPI(title="Safe Link Clicker", docs_url=None, redoc_url=None)


class ClickRequest(BaseModel):
    url: str


def validate_origin(url: str) -> SplitResult:
    try:
        parsed = urlsplit(url)
        port = parsed.port
    except ValueError as error:
        raise HTTPException(status_code=400, detail="Invalid URL") from error

    hostname = (parsed.hostname or "").lower().rstrip(".")
    if parsed.scheme.lower() != "https":
        raise HTTPException(status_code=400, detail="Only HTTPS URLs are allowed")
    if parsed.username or parsed.password:
        raise HTTPException(status_code=400, detail="Credentials in URLs are not allowed")
    if port not in (None, 443):
        raise HTTPException(status_code=400, detail="Only the standard HTTPS port is allowed")
    if hostname not in ALLOWED_HOSTS:
        raise HTTPException(status_code=403, detail="Host is not allowed")

    return parsed


def validate_url(url: str) -> str:
    parsed = validate_origin(url)
    path = parsed.path.rstrip("/")

    if not any(path == allowed or path.startswith(f"{allowed}/") for allowed in ALLOWED_PATHS):
        raise HTTPException(status_code=403, detail="URL path is not allowed")

    return url


def redacted_url(url: str) -> str:
    parsed = urlsplit(url)
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))


def validate_click_destination(url: str) -> None:
    parsed = validate_origin(url)
    path_segments = {
        segment.lower() for segment in parsed.path.split("/") if segment
    }

    if path_segments & BLOCKED_CLICK_PATH_SEGMENTS:
        raise HTTPException(
            status_code=403,
            detail={
                "message": "Refusing to click on an authentication or account setup page",
                "page": redacted_url(url),
            },
        )


def authorize(authorization: str | None) -> None:
    expected = f"Bearer {API_TOKEN}"
    if authorization is None or not secrets.compare_digest(authorization, expected):
        raise HTTPException(status_code=401, detail="Unauthorized")


def click_approved_control(url: str) -> dict[str, str]:
    with CLICK_LOCK:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage"],
            )
            context = browser.new_context(locale="uk-UA")
            page = context.new_page()
            page.set_default_timeout(10_000)

            try:
                page.goto(url, wait_until="domcontentloaded", timeout=30_000)

                # The submitted URL path is checked before navigation. Netflix may
                # redirect to another path, but the destination must remain on the
                # same explicitly allowed HTTPS host.
                validate_click_destination(page.url)
                page.wait_for_timeout(1_500)

                approved_selectors = (
                    'button[data-uia="set-primary-location-action"]',
                    'button[data-uia="action-confirm"]',
                    '[data-testid="confirm-button"]',
                )
                for selector in approved_selectors:
                    locator = page.locator(selector).first
                    if locator.count() and locator.is_visible():
                        locator.click()
                        page.wait_for_timeout(2_000)
                        return {
                            "result": "clicked",
                            "matched": selector,
                            "final_url": redacted_url(page.url),
                        }

                for button_text in BUTTON_TEXTS:
                    locator = page.get_by_role(
                        "button", name=button_text, exact=True
                    ).first
                    if locator.count() and locator.is_visible():
                        locator.click()
                        page.wait_for_timeout(2_000)
                        return {
                            "result": "clicked",
                            "matched": f"button:{button_text}",
                            "final_url": redacted_url(page.url),
                        }

                raise HTTPException(
                    status_code=404,
                    detail={
                        "message": "Approved button was not found",
                        "page": redacted_url(page.url),
                    },
                )
            except PlaywrightTimeoutError as error:
                raise HTTPException(status_code=504, detail="Page or button timed out") from error
            except PlaywrightError:
                # Playwright errors may contain the full tokenized URL.
                raise HTTPException(status_code=502, detail="Browser navigation failed") from None
            finally:
                context.close()
                browser.close()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/click")
def click_link(
    request: ClickRequest,
    authorization: str | None = Header(default=None),
) -> dict[str, str]:
    authorize(authorization)
    validated_url = validate_url(request.url)
    LOGGER.info("Opening an approved confirmation URL")
    result = click_approved_control(validated_url)
    LOGGER.info("Approved control clicked successfully")
    return result
