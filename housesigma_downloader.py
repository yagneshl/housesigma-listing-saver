#!/usr/bin/env python3
"""
HouseSigma Property Downloader

DISCLAIMER: This tool is for PERSONAL USE ONLY.
- Do NOT use for bulk scraping, data mining, or commercial purposes
- Respect HouseSigma's terms of service and property owners' rights
- All data and images remain the property of their respective owners

Downloads property details from HouseSigma URLs for personal reference.
"""
import argparse
import asyncio
import json
import re
from datetime import datetime
from pathlib import Path
from playwright.async_api import async_playwright

class HouseSigmaDownloader:
    def __init__(self, output_dir="properties", session_dir=".sessions"):
        self.output_dir = Path(output_dir)
        self.session_dir = Path(session_dir)
        self.session_dir.mkdir(exist_ok=True)
        self.session_file = self.session_dir / "housesigma_state.json"

    def sanitize_filename(self, name):
        """Sanitize a string for use as a filename."""
        name = re.sub(r'[<>:"/\\|?*]', '', name)
        name = re.sub(r'\s+', ' ', name)
        return name.strip()[:200]

    def extract_address(self, text_content):
        """Extract address from page content."""
        lines = text_content.split('\n')
        for i, line in enumerate(lines):
            line = line.strip()
            if re.match(r'^\d+\s+[A-Za-z\s]+(Drive|Street|Road|Ave|Avenue|Blvd|Boulevard|Lane|Court|Circle|Way|Place|Trail| Gardens|Crescent)', line, re.IGNORECASE):
                return line
        return "Unknown Address"

    async def check_login_required(self, page):
        """Check if the page requires login."""
        try:
            await page.wait_for_load_state('domcontentloaded', timeout=5000)

            # Check if page content is hidden/limited (sign of needing login)
            body_text = await page.evaluate('() => document.body.innerText')

            # Check for specific text that indicates content is hidden behind login
            if 'Login Required' in body_text or 'require you to be signed in' in body_text:
                return True

            # If we got here and have decent content, assume we're logged in
            return False

        except:
            return False

    async def download_property(self, url):
        """Download property details from a HouseSigma URL."""
        print(f"Fetching: {url}")

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)

            # Load previous session if available
            context = None
            if self.session_file.exists():
                print("Loading saved session...")
                try:
                    context = await browser.new_context(
                        user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
                        viewport={'width': 1920, 'height': 1080},
                        storage_state=str(self.session_file)
                    )
                except Exception as e:
                    print(f"Could not load session: {e}")
                    context = None

            if context is None:
                context = await browser.new_context(
                    user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
                    viewport={'width': 1920, 'height': 1080}
                )

            page = await context.new_page()

            # Navigate to page
            await page.goto(url, wait_until='domcontentloaded', timeout=30000)
            await asyncio.sleep(3)

            # Check if we were redirected
            actual_url = page.url
            if actual_url != url:
                print(f"Redirected to: {actual_url}")

            # Check if login is required
            login_needed = await self.check_login_required(page)

            if login_needed:
                print()
                print("=" * 60)
                print("LOGIN REQUIRED")
                print("=" * 60)
                print()
                print("This content requires you to be logged in to HouseSigma.")
                print()
                print("Please run the manual login helper first:")
                print()
                print("  python3 manual_login.py")
                print()
                print("This will open a browser where you can log in with your")
                print("credentials or Google. Your session will be saved and")
                print("reused automatically.")
                print("=" * 60)
                print()
                raise Exception("Login required. Run 'python3 manual_login.py' first.")

            # Try to click "See all X photos" to load all images
            try:
                see_all_button = page.locator('text=/See all \\d+ photos/')
                if await see_all_button.count() > 0:
                    print("Found 'See all photos' button, clicking to load all images...")
                    await see_all_button.first.click()
                    await asyncio.sleep(3)
            except:
                pass

            # Get page content
            title = await page.title()
            text_content = await page.evaluate('''() => {
                return document.body.innerText;
            }''')

            # Extract address from page
            address = self.extract_address(text_content)

            # Create output folder
            folder_name = self.sanitize_filename(address)
            output_folder = self.output_dir / folder_name
            output_folder.mkdir(parents=True, exist_ok=True)

            print(f"Saving to: {output_folder}")

            # Save raw content
            (output_folder / "raw_content.txt").write_text(text_content, encoding='utf-8')

            # Parse structured data from text content
            property_data = self.parse_property_data(text_content, url, title)

            # Save as JSON
            json_path = output_folder / "property_data.json"
            json_path.write_text(json.dumps(property_data, indent=2, ensure_ascii=False), encoding='utf-8')
            print(f"Saved: {json_path}")

            # Take a screenshot
            screenshot_path = output_folder / "screenshot.png"
            await page.screenshot(path=str(screenshot_path), full_page=False)
            print(f"Screenshot saved: {screenshot_path}")

            # Download all images (filtered to main property only)
            listing_number = property_data.get("listing_number", "").replace("N", "")
            await self.download_all_images(page, output_folder, listing_number)

            await browser.close()

            return output_folder

    def parse_property_data(self, text, url, title):
        """Parse structured property data from text content."""
        data = {
            "url": url,
            "title": title,
            "scraped_at": datetime.now().isoformat(),
        }

        # Basic property info
        data["address"] = self.extract_address(text)
        data["price"] = self.extract_field(text, r'Listed for:\s*\$\s*([\d,]+)')
        data["original_price"] = self.extract_field(text, r'(\$\s*[\d,]+)\s+Listed')
        if not data["price"] and data.get("original_price"):
            data["price"] = data["original_price"].replace('$', '').replace(',', '').strip()
        data["bedrooms"] = self.extract_field(text, r'(\d+)\s+Bedrooms?')
        data["bathrooms"] = self.extract_field(text, r'(\d+)\s+Bathrooms?')
        data["garage"] = self.extract_field(text, r'(\d+)\s+Garage')

        # Key facts
        data["property_type"] = self.extract_field(text, r'Property Type:\s*\n([^\n]+)')
        data["building_age"] = self.extract_field(text, r'Building Age:\s*\n([^\n]+)')
        data["size"] = self.extract_field(text, r'Size:\s*\n([^\n]+)')
        data["lot_size"] = self.extract_field(text, r'Lot Size:\s*\n([^\n]+)')
        data["parking"] = self.extract_field(text, r'Parking:\s*\n([^\n]+)')
        data["basement"] = self.extract_field(text, r'Basement:\s*\n([^\n]+)')
        data["tax"] = self.extract_field(text, r'Tax:\s*\n([^\n]+)')
        data["listing_number"] = self.extract_field(text, r'Listing #:\s*\n([^\n]+)')
        data["listing_brokerage"] = self.extract_field(text, r'Listing Brokerage:\s*\n([^\n]+)')
        data["days_on_site"] = self.extract_field(text, r'Days on Site:\s*\n([^\n]+)')
        data["added_date"] = self.extract_field(text, r'Added to HouseSigma:\s*\n([^\n]+)')
        data["updated_date"] = self.extract_field(text, r'Updated on:\s*\n([^\n]+)')
        data["market_demand"] = self.extract_field(text, r'Market Demand:\s*\n([^\n]+)')

        # Description sections
        data["description_original"] = self.extract_description_original(text)
        data["description_ai_summary"] = self.extract_ai_summary(text)

        # Valuation info
        data["sigma_estimate"] = self.extract_field(text, r'SigmaEstimate\s+\$\s*([\d,]+)')
        data["estimated_rent"] = self.extract_field(text, r'Estimated Rent\s+\$\s*([\d,]+)')
        data["rental_yield"] = self.extract_field(text, r'Rental Yield\s+([\d.]+%?)')
        data["rental_dom"] = self.extract_field(text, r'Rental DOM\s+(\d+)')
        data["estimated_date"] = self.extract_field(text, r'Estimated Date\s+(\d{4}-\d{2}-\d{2})')

        # Property details
        data["style"] = self.extract_field(text, r'Style:\s*\n([^\n]+)')
        data["fronting_on"] = self.extract_field(text, r'Fronting on:\s*\n([^\n]+)')
        data["community"] = self.extract_field(text, r'Community:\s*\n([^\n]+)')
        data["municipality"] = self.extract_field(text, r'Municipality:\s*\n([^\n]+)')
        data["kitchens"] = self.extract_field(text, r'Kitchens:\s*\n(\d+)')
        data["total_rooms"] = self.extract_field(text, r'Rooms:\s*\n(\d+)')
        data["family_room"] = self.extract_field(text, r'Family Room:\s*\n([^\n]+)')
        data["fireplace"] = self.extract_field(text, r'Fireplace:\s*\n([^\n]+)')
        data["cooling"] = self.extract_field(text, r'Cooling:\s*\n([^\n]+)')
        data["heating_type"] = self.extract_field(text, r'Heating Type:\s*\n([^\n]+)')
        data["heating_fuel"] = self.extract_field(text, r'Heating Fuel:\s*\n([^\n]+)')
        data["construction"] = self.extract_field(text, r'Construction:\s*\n([^\n]+)')
        data["driveway"] = self.extract_field(text, r'Driveway:\s*\n([^\n]+)')
        data["garage_type"] = self.extract_field(text, r'Garage Type:\s*\n([^\n]+)')
        data["sewer"] = self.extract_field(text, r'Sewer:\s*\n([^\n]+)')
        data["frontage"] = self.extract_field(text, r'Frontage:\s*\n(\d+)')
        data["depth"] = self.extract_field(text, r'Depth:\s*\n(\d+)')
        data["cross_street"] = self.extract_field(text, r'Cross Street:\s*\n([^\n]+)')

        # Room details with dimensions
        data["rooms"] = self.extract_room_details(text)

        # Schools information
        data["schools"] = self.extract_schools(text)

        # Statistics Canada demographics
        data["demographics"] = self.extract_demographics(text)

        return data

    def extract_description_original(self, text):
        """Extract the original description text."""
        # Find the description section
        lines = text.split('\n')
        for i, line in enumerate(lines):
            if 'Description:' in line and i + 2 < len(lines):
                # Skip the "Original Summary AI" line
                if i + 3 < len(lines) and lines[i+1].strip() in ['Original', 'Summary', 'AI']:
                    # Find the actual description content
                    for j in range(i+2, min(i+50, len(lines))):
                        content = lines[j].strip()
                        if content and len(content) > 50:  # Description is typically long
                            return content
                elif i + 1 < len(lines):
                    content = lines[i+1].strip()
                    if content and len(content) > 50:
                        return content
        return None

    def extract_ai_summary(self, text):
        """Extract the AI generated summary points."""
        lines = text.split('\n')
        summary_points = []
        capturing = False

        for i, line in enumerate(lines):
            line = line.strip()

            # Look for AI summary pattern (lines starting with "The house", "The property", etc.)
            if line.startswith('The house') or line.startswith('The property') or line.startswith('The interior'):
                capturing = True

            if capturing:
                if line.startswith('Show More') or line.startswith('Property listed'):
                    break
                if line and len(line) > 20:
                    summary_points.append(line)

        return summary_points if summary_points else None

    def extract_room_details(self, text):
        """Extract room details with dimensions."""
        lines = text.split('\n')
        rooms = []
        current_room = None

        for i, line in enumerate(lines):
            line = line.strip()

            # Check if this line looks like a room name
            # Room names are typically followed by dimension pattern on next line
            room_patterns = [
                'Living Room', 'Dining Room', 'Kitchen', 'Family Room', 'Laundry',
                'Primary Bedroom', 'Bedroom', 'Recreation', 'Bathroom', 'Den',
                'Office', 'Bonus Room', 'Master Bedroom'
            ]

            is_room_name = any(room.lower() in line.lower() for room in room_patterns)

            if is_room_name:
                # Save previous room if exists
                if current_room and current_room.get('dimensions_m'):
                    rooms.append(current_room)

                current_room = {"name": line}

            elif current_room and not current_room.get('dimensions_m'):
                # Check if this is a dimension line (e.g., "(4.88 x 3.6 m）")
                dim_match = re.search(r'\(([\d.]+)\s*x\s*([\d.]+)\s*m[）)]', line)
                if dim_match:
                    width_m = float(dim_match.group(1))
                    length_m = float(dim_match.group(2))
                    # Convert to sqft (1 m² = 10.764 sqft)
                    area_m2 = width_m * length_m
                    area_sqft = round(area_m2 * 10.764, 1)

                    current_room['dimensions_m'] = f"{width_m} x {length_m} m"
                    current_room['dimensions_ft'] = f"{round(width_m * 3.281, 1)} x {round(length_m * 3.281, 1)} ft"
                    current_room['area_m2'] = round(area_m2, 2)
                    current_room['area_sqft'] = area_sqft

                    # Look for level on same or next line
                    level_match = re.search(r'Level:\s*(\w+)', line)
                    if level_match:
                        current_room['level'] = level_match.group(1)

                    # Look for features on same line or next lines
                    features = re.sub(r'\([^)]+\)', '', line)  # Remove dimensions
                    features = re.sub(r'Level:\s*\w+', '', features).strip()
                    if features:
                        current_room['features'] = features

            elif current_room and current_room.get('dimensions_m'):
                # Check for level info if not already captured
                if 'level:' in line.lower() and not current_room.get('level'):
                    level_match = re.search(r'Level:\s*(\w+)', line)
                    if level_match:
                        current_room['level'] = level_match.group(1)

        # Add last room
        if current_room and current_room.get('dimensions_m'):
            rooms.append(current_room)

        # Calculate per-level totals
        level_totals = {}
        for room in rooms:
            level = room.get('level', 'Unknown')
            if level not in level_totals:
                level_totals[level] = {"rooms": [], "total_m2": 0, "total_sqft": 0}
            level_totals[level]["rooms"].append(room["name"])
            level_totals[level]["total_m2"] += room.get("area_m2", 0)
            level_totals[level]["total_sqft"] += room.get("area_sqft", 0)

        return {
            "rooms": rooms,
            "level_totals": level_totals
        }

    def extract_schools(self, text):
        """Extract school information with scores."""
        lines = text.split('\n')
        schools = []

        # Find "Catchment Schools" section
        in_schools_section = False
        for i, line in enumerate(lines):
            line = line.strip()

            # Start of schools section
            if 'Catchment Schools' in line or 'Catchment schools' in line:
                in_schools_section = True
                continue

            # Exit schools section if we hit another major section
            if in_schools_section and line and line[0].isupper() and line not in ['Catchment Schools', 'Catchment schools']:
                # Check if this is a section header (single words, not school names)
                if line in ['Community', 'Demographics', 'Overview', 'Property', 'Home']:
                    break

            if not in_schools_section:
                continue

            # Look for rating pattern: "9.9" followed by "of 10"
            rating_match = re.match(r'^(\d+\.?\d*)$', line)
            if rating_match and i + 1 < len(lines):
                next_line = lines[i+1].strip()
                if next_line == 'of 10':
                    rating = rating_match.group(1)
                    # Look ahead for school name (skip blank lines)
                    for j in range(i+2, min(i+6, len(lines))):
                        school_line = lines[j].strip()
                        if not school_line:
                            continue
                        # Skip these metadata lines
                        if school_line in ['English', 'French', 'French Immersion', 'Catholic', 'Gift', 'IB', 'Art', 'AP']:
                            continue
                        if school_line.startswith('JK-') or re.match(r'^\d+-\d+$', school_line):
                            continue
                        if school_line == 'km' or ' km' in school_line:
                            continue
                        # This should be the school name
                        if len(school_line) > 3:  # Minimum reasonable school name length
                            current_school = {"name": school_line, "rating": rating}
                            schools.append(current_school)
                            break

        # Now fill in details for each school by scanning again
        for school_idx, school in enumerate(schools):
            school_name = school['name']
            # Find where this school appears in the text
            for i, line in enumerate(lines):
                if line.strip() == school_name:
                    # Look ahead for details
                    for j in range(i+1, min(i+30, len(lines))):
                        detail_line = lines[j].strip()

                        # Distance (e.g., "2.5 km")
                        dist_match = re.match(r'^([\d.]+)\s+km$', detail_line)
                        if dist_match and not school.get('distance_km'):
                            school['distance_km'] = dist_match.group(1)

                        # Grades (e.g., "9-12", "JK-8")
                        if re.match(r'^[JK\d-]+$', detail_line) and not school.get('grades'):
                            school['grades'] = detail_line

                        # Address
                        if detail_line == 'Address' and j+1 < len(lines):
                            school['address'] = lines[j+1].strip()

                        # School Type
                        if detail_line == 'School Type' and j+1 < len(lines):
                            school['school_type'] = lines[j+1].strip()

                        # Website
                        if detail_line == 'Web Site' and j+1 < len(lines):
                            url = lines[j+1].strip()
                            if url.startswith('http'):
                                school['website'] = url

                        # Academic Performance
                        if detail_line == 'Academic Performance' and not school.get('latest_rank'):
                            # Look for 2023 ranking
                            for k in range(j+1, min(j+8, len(lines))):
                                perf_line = lines[k].strip()
                                year_match = re.match(r'^(2023|2022)Rank:\s*(\d+)/(\d+)Score:\s*([\d.]+)', perf_line)
                                if year_match:
                                    school['latest_rank'] = {
                                        "year": year_match.group(1),
                                        "rank": f"{year_match.group(2)}/{year_match.group(3)}",
                                        "score": year_match.group(4)
                                    }
                                    # Also capture all historical rankings
                                    school['history'] = []
                                    for m in range(j+1, min(j+10, len(lines))):
                                        hist_line = lines[m].strip()
                                        hist_match = re.match(r'^(\d{4})Rank:\s*(\d+)/(\d+)Score:\s*([\d.]+)', hist_line)
                                        if hist_match:
                                            school['history'].append({
                                                "year": hist_match.group(1),
                                                "rank": f"{hist_match.group(2)}/{hist_match.group(3)}",
                                                "score": hist_match.group(4)
                                            })
                                    break
                    break

        return schools if schools else None

    def extract_demographics(self, text):
        """Extract Statistics Canada demographic data."""
        lines = text.split('\n')

        # Find "Demographics by Statistics Canada" section
        for i, line in enumerate(lines):
            if 'Demographics by Statistics Canada' in line:
                # Look for demographic data in the next ~50 lines
                demographics = {}
                area_id = None

                for j in range(i, min(i+50, len(lines))):
                    line = lines[j].strip()

                    # Area ID
                    if 'Statistics Canada: Area #' in line:
                        area_match = re.search(r'Area #(\d+)', line)
                        if area_match:
                            area_id = area_match.group(1)

                    # Extract key-value pairs
                    if ':' in line and j+1 < len(lines):
                        key = line.rstrip(':').strip()
                        value_line = lines[j+1].strip()

                        # Skip if value_line looks like another key (has colon) or is empty
                        if not value_line or ':' in value_line:
                            continue

                        # Capture the demographic metrics
                        if key in ['Population 2021', 'Average Age', 'Household Average Size',
                                   'Average Household Income', 'Renters', 'Immigrants', 'Condos',
                                   'College/University Education', 'Average Home Value', 'Low Income',
                                   'Not in Labour Force', 'Single', 'Households with Children']:
                            # Clean up key name
                            clean_key = key.replace(' 2021', '').replace(' ', '_').lower()
                            demographics[clean_key] = value_line

                if area_id:
                    demographics['area_id'] = area_id

                return demographics if demographics else None

        return None

    def extract_field(self, text, pattern):
        """Extract a field using regex pattern."""
        match = re.search(pattern, text)
        if match:
            try:
                return match.group(1) if match.lastindex else match.group(0)
            except IndexError:
                return match.group(0) if match else None
        return None

    async def download_all_images(self, page, output_folder, listing_number=None):
        """Download ALL property images."""
        images_folder = output_folder / "images"
        images_folder.mkdir(exist_ok=True)

        # Get the listing number from data if not provided
        if not listing_number:
            listing_number = await page.evaluate('''() => {
                // Try to find listing number in page
                const text = document.body.innerText;
                const match = text.match(/Listing#:\\\\s*([A-Z]\\d+)/);
                return match ? match[1] : null;
            }''')

        # Get ALL image URLs from the page, but filter for main property only
        image_urls = await page.evaluate('''() => {
            const urls = [];

            // Find the main image gallery/carousel section
            // We want images from the photo gallery, NOT from comparables/similar listings
            const images = document.querySelectorAll('img');

            // Also track if we've hit the comparables section
            let inMainSection = true;

            images.forEach(img => {
                const src = img.src || img.getAttribute('data-src');
                if (!src) return;

                // Check if this image is in the main gallery
                // Main property images are typically in carousel/gallery containers
                const parent = img.closest('[class*="gallery"], [class*="carousel"], [class*="photo"], [class*="slider"]');
                const isGallery = parent !== null;

                // Skip images from comparables/similar listings sections
                const inComparables = img.closest('[class*="comparable"], [class*="similar"]') !== null;

                // Focus on actual property images - these usually have the listing ID in URL
                // or are in the main photo gallery
                if (src.includes('/file/') && !inComparables) {
                    // Clean up URL - remove query params for uniqueness
                    const cleanUrl = src.split('?')[0];

                    // Prefer images with listing ID or from gallery sections
                    // Also prefer jpg/jpeg over webp (webp often from comparables)
                    if (isGallery || !cleanUrl.includes('.webp')) {
                        urls.push(cleanUrl);
                    }
                }
            });

            return [...new Set(urls)];
        }''')

        # Further filter: remove webp images if we have jpgs (webp are likely comparables)
        has_jpg = any('.jpg' in url or '.jpeg' in url for url in image_urls)
        if has_jpg:
            filtered_urls = [url for url in image_urls if '.webp' not in url]
            if filtered_urls:
                image_urls = filtered_urls

        # If we have listing number, filter to only include images with that ID
        if listing_number:
            listing_urls = [url for url in image_urls if listing_number in url]
            if listing_urls:
                image_urls = listing_urls

        print(f"Found {len(image_urls)} property images")

        # Download images
        context = page.context
        downloaded = 0
        failed = 0

        for i, img_url in enumerate(image_urls):
            try:
                result = await context.request.get(img_url)
                if result.ok:
                    ext = img_url.split('.')[-1].split('?')[0].lower()
                    if ext not in ['jpg', 'jpeg', 'png', 'webp', 'gif']:
                        ext = 'jpg'
                    filename = f"image_{i+1:02d}.{ext}"
                    filepath = images_folder / filename
                    buffer = await result.body()
                    filepath.write_bytes(buffer)
                    downloaded += 1
                    print(f"  [{downloaded:2d}/{len(image_urls)}] Downloaded: {filename}")
                else:
                    failed += 1
            except Exception as e:
                failed += 1
                if failed <= 5:
                    print(f"  Error: {img_url[:60]}...")

        print(f"Downloaded {downloaded}/{len(image_urls)} images")


async def main():
    parser = argparse.ArgumentParser(
        description='Download HouseSigma property details (for personal use only)',
        epilog='DISCLAIMER: This tool is for personal reference only. Do not use for bulk scraping.'
    )
    parser.add_argument('url', help='HouseSigma property URL')
    parser.add_argument('-o', '--output', default='properties', help='Output directory (default: properties)')

    args = parser.parse_args()

    downloader = HouseSigmaDownloader(output_dir=args.output)
    output_folder = await downloader.download_property(args.url)
    print(f"\nDone! Property saved to: {output_folder}")


if __name__ == "__main__":
    asyncio.run(main())
