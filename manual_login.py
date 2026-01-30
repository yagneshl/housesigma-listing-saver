#!/usr/bin/env python3
"""
Manual login helper for HouseSigma.

Opens a browser and waits for you to manually log in,
then saves the session for automatic use.
"""
from playwright.sync_api import sync_playwright

def main():
    print("=" * 60)
    print("HouseSigma Manual Login Helper")
    print("=" * 60)
    print()
    print("1. A browser window will open on the signup/login page")
    print("2. Click 'Log in' at the top")
    print("3. Enter your credentials OR click 'Sign in with Google'")
    print("4. Once you see you're logged in (your name appears),")
    print("   come back here and press ENTER")
    print()

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            args=[
                '--disable-blink-features=AutomationControlled',
                '--no-first-run',
                '--no-default-browser-check'
            ]
        )
        context = browser.new_context(
            viewport={'width': 1280, 'height': 800},
            locale='en-US'
        )
        page = context.new_page()
        page.goto("https://housesigma.com/user/signup")

        print("\n" + "=" * 60)
        print("BROWSER OPENED")
        print("=" * 60)
        print("Please complete the login process in the browser window.")
        print("When you're definitely logged in, press ENTER here...")
        input()

        print("\nVerifying login status...")
        # Check if we're logged in by looking for login required text
        page_text = page.evaluate('() => document.body.innerText')
        is_logged_in = 'Login Required' not in page_text and 'require you to be signed in' not in page_text

        if is_logged_in:
            print("✓ Login verified!")
        else:
            print("⚠ Warning: Could not verify login. Saving anyway...")

        print("Saving session...")
        context.storage_state(path=".sessions/housesigma_state.json")
        print("✓ Session saved to .sessions/housesigma_state.json")
        print()
        print("You can now run housesigma_downloader.py and it will use your session!")

        print("\nPress ENTER to close the browser...")
        input()

        browser.close()

if __name__ == "__main__":
    main()
