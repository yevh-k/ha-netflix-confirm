from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from playwright.sync_api import sync_playwright
import time
import logging

app = FastAPI()
logger = logging.getLogger("click-server")

CONFIRM_SELECTORS = [
    'button[data-uia="action-confirm"]',
    'button:has-text("Підтвердити")',
    'button:has-text("Confirm")',
    'button:has-text("Продовжити")',
    'button:has-text("Continue")',
    'a:has-text("Підтвердити")',
    'a:has-text("Confirm")',
    '[data-testid="confirm-button"]',
    'button[type="submit"]',
]


class ClickRequest(BaseModel):
    url: str


@app.post("/click")
async def click_link(req: ClickRequest):
    """Open URL and click the confirmation button."""
    logger.info(f"Clicking URL: {req.url[:80]}...")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        )
        page = context.new_page()
        try:
            page.goto(req.url, timeout=15000, wait_until="networkidle")
            time.sleep(2)

            for selector in CONFIRM_SELECTORS:
                try:
                    btn = page.locator(selector).first
                    if btn.is_visible(timeout=3000):
                        btn.click()
                        time.sleep(3)
                        browser.close()
                        return {
                            "status": "success",
                            "selector": selector,
                            "url": req.url,
                        }
                except Exception:
                    continue

            browser.close()
            raise HTTPException(status_code=404, detail="Confirmation button not found")
        except Exception as e:
            browser.close()
            logger.error(f"Error clicking: {e}")
            raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "ok"}
