# HouseSigma Property Downloader

A Python tool to download property details from HouseSigma URLs for personal reference.

## ⚠️ Disclaimer

**THIS TOOL IS FOR PERSONAL USE ONLY.**

- This tool is intended for individual, personal use only (e.g., saving information about properties you are interested in).
- Do NOT use this tool for bulk scraping, data mining, commercial purposes, or any large-scale data collection.
- Respect the terms of service of HouseSigma and the rights of property owners and listing agents.
- The downloaded images and data remain the property of their respective owners.

## Acknowledgements

- **[HouseSigma](https://housesigma.com)** - All property data, images, and content are sourced from HouseSigma. HouseSigma is a registered real estate brokerage in Ontario.
- **Property Owners & Listing Agents** - All photos and listing information are the property of their respective owners and are used here for personal reference only.

## Installation

```bash
pip install -r requirements.txt
playwright install chromium
```

## Usage

```bash
python3 housesigma_downloader.py "https://housesigma.com/..."
```

### Options

- `-o, --output`: Specify output directory (default: `properties`)

### Example

```bash
python3 housesigma_downloader.py "https://housesigma.com/on/city-real-estate/123-street-name/home/xxxxx?id_listing=xxxxx" -o my_properties
```

Replace the URL with the actual HouseSigma property listing URL.

## Output

For each property, the tool creates a folder named after the address containing:

- `property_data.json` - Structured property data (price, rooms, schools, demographics, etc.)
- `raw_content.txt` - Raw text content from the page
- `screenshot.png` - Screenshot of the listing page
- `images/` - Property photos (from the listing only, excludes comparables)

## Extracted Data

The tool extracts:

- **Basic Info**: Address, price, bedrooms, bathrooms, garage, property type, size, lot size, tax
- **Listing Details**: Listing #, brokerage, days on site, added/updated dates
- **Descriptions**: Full original description + AI summary
- **Valuations**: SigmaEstimate, estimated rent, rental yield
- **Property Specs**: Style, heating/cooling, construction, parking, etc.
- **Room Details**: Each room with dimensions (m² & sqft), features, level, per-level totals
- **Schools**: Nearby schools with ratings, distance, grades, rankings
- **Demographics**: Statistics Canada area data (population, income, education, etc.)
- **Images**: All property photos from the listing

## Requirements

- Python 3.8+
- Playwright