import asyncio
import json
import logging
from playwright.async_api import async_playwright, Page
import sys
import os

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("e2e_tests")

async def run_test(page: Page, query: str):
    logger.info(f"Starting test for query: {query}")
    try:
        await page.goto("http://localhost:5173/")
        await page.wait_for_selector('textarea[placeholder*="Enter any market"]', timeout=10000)
        
        # Fill the query
        await page.fill('textarea[placeholder*="Enter any market"]', query)
        
        # Click Start Research button (or similar)
        # Using a more generic selector for the submit button or pressing Enter
        await page.click('button:has-text("Launch Research Crew")')
        
        logger.info(f"Waiting for research to complete for: {query}")
        
        # Wait up to 10 minutes
        try:
            # We look for a sign of completion. Might need to adjust selector based on actual app.
            # Just wait for the progress to complete or report to appear.
            await page.wait_for_selector('text="COMPLETED"', timeout=600000, state='visible')
            logger.info(f"Test for '{query}' completed successfully.")
            return True, None
        except Exception as e:
            logger.error(f"Timeout or error waiting for completion for '{query}': {e}")
            await page.screenshot(path=f"error_{hash(query)}.png")
            return False, str(e)
            
    except Exception as e:
        logger.error(f"Failed to start test for '{query}': {e}")
        return False, str(e)

async def main():
    queries = [
        "NVIDIA AI Business",
        "Generative AI Market",
        "Healthcare AI",
        "Tesla Annual Report",
        "Cloud Computing Trends",
        "Cybersecurity Industry",
        "A",
        "Very long query that goes on and on and on and on and on and on and on and on",
        "",
        "!@#$%^&*()",
        "こんにちは",
    ]
    
    results = {}
    console_errors = []
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        page = await context.new_page()
        
        # Listen for console errors
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda err: console_errors.append(str(err)))
        
        for query in queries:
            success, error = await run_test(page, query)
            results[query] = {"success": success, "error": error}
            
        await browser.close()
        
    print(json.dumps({"results": results, "console_errors": console_errors}, indent=2))
    
    if console_errors:
        print("\nFound console errors:")
        for err in console_errors:
            print(f"- {err}")
            
    failures = [q for q, r in results.items() if not r["success"]]
    if failures:
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
