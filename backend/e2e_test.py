import asyncio
from playwright.async_api import async_playwright
import sys

async def run_e2e_tests():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()

        errors = []
        page.on("console", lambda msg: errors.append(f"CONSOLE: {msg.type}: {msg.text}") if msg.type == "error" else None)
        page.on("pageerror", lambda err: errors.append(f"PAGE ERROR: {err}"))
        
        print("Navigating to frontend...")
        await page.goto("http://localhost:5174/")
        
        test_queries = [
            "Analyze NVIDIA AI Business",
            "A" # Very short query
        ]
        
        for idx, query in enumerate(test_queries):
            print(f"\n--- Running Test {idx+1}: {query} ---")
            textarea = page.locator("textarea[placeholder='Enter any market, industry trend, or research topic...']")
            await textarea.fill(query)
            
            button = page.locator("button", has_text="Launch Research Crew")
            await button.click()
            
            print("Waiting for completion...")
            try:
                # Poll page specifically looking for "Final Report" in h3 or similar headings
                # The workflow completes when it shows the final report or a specific success badge
                for i in range(300):
                    await asyncio.sleep(2)
                    
                    completed = await page.locator("h3:has-text('Final Report')").count()
                    workflow_error = await page.locator("span:has-text('Failed')").count()
                    form_error = await page.locator("div.text-red-400").count()
                    
                    if form_error > 0:
                        error_text = await page.locator("div.text-red-400").inner_text()
                        print(f"Form error detected in UI at {i*2}s: {error_text}")
                        break
                        
                    if workflow_error > 0:
                        print(f"Workflow error detected in UI at {i*2}s.")
                        break
                    
                    if completed > 0:
                        print(f"Test {idx+1} seems to have completed successfully in {i*2}s!")
                        break
                        
                    if i % 10 == 0:
                        print(f"Waiting... {i*2}s")
            except Exception as e:
                print(f"Timeout or exception waiting for completion: {e}")
                
            # Click "Start New Research" to reset
            try:
                new_btn = page.locator("button", has_text="Start New Research")
                if await new_btn.count() > 0:
                    await new_btn.click()
            except:
                pass
            
            await asyncio.sleep(2)

        if errors:
            print("\nBROWSER ERRORS DETECTED:")
            for err in errors:
                print(err)
                
        await browser.close()

if __name__ == "__main__":
    asyncio.run(run_e2e_tests())
