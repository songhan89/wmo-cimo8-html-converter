# WMO CIMO Guide 8 - Content Update Guide

This guide explains how to update the WMO CIMO Guide 8 HTML reader when new PDF versions are released.

## Overview

The system converts official WMO CIMO Guide 8 PDF files into an interactive HTML reader with:
- Searchable navigation
- AI-powered summaries
- Responsive design
- Original PDF downloads

## Prerequisites

Before updating, ensure you have:
- Python 3.8 or higher
- Required Python packages (see Installation section)
- New PDF files from the official WMO library
- At least 2GB free disk space

## Installation

1. **Set up Python virtual environment** (first time only):
   ```bash
   cd /Users/songhanwong/Projects/wmo-cimo8
   python3 -m venv venv
   source venv/bin/activate
   ```

2. **Install required packages**:
   ```bash
   pip install pdfplumber pillow
   ```

## Update Process

### Step 1: Download New PDFs

1. Visit the official WMO Library:
   ```
   https://library.wmo.int/records?search=&fulltext=1&refine[WMO_number][]=8&refine[Languages_EN][]=English
   ```

2. Download updated PDF files for any volumes that have changed

3. Save them to the `resources/` directory:
   ```bash
   /Users/songhanwong/Projects/wmo-cimo8/resources/
   ```

### Step 2: Organize PDF Files

The PDF files should be named following this pattern:
```
WMO-8-v[ROMAN_NUMERAL]-[YEAR]_en-Volume [ROMAN_NUMERAL] – [TITLE].pdf
```

Examples:
- `WMO-8-vI-2024_en-Volume I –Measurement of Meteorological Variables.pdf`
- `WMO-8-vII-2024_en-Volume II – Measurement of Cryospheric Variables.pdf`
- `WMO-8-vIII-2024_en-Volume III – Observing Systems.pdf`
- `WMO-8_IV_2021_en-Volume IV – Space‑based Observations.pdf`
- `WMO-8_V-2023_en-Volume V – Quality Assurance and Management of Observing Systems.pdf`

**Important**: Keep the original filenames as downloaded from WMO, as the script uses them to extract metadata.

### Step 3: Run the Update Script

1. **Activate virtual environment**:
   ```bash
   cd /Users/songhanwong/Projects/wmo-cimo8
   source venv/bin/activate
   ```

2. **Run the processing script**:
   ```bash
   python scripts/process_volumes.py
   ```

3. **Wait for completion**. The script will:
   - Parse each PDF's table of contents
   - Extract chapter and section structure
   - Convert content to HTML
   - Extract images and equations
   - Generate the navigation JSON
   - Copy PDFs to the public directory

   This may take 5-15 minutes depending on PDF sizes.

### Step 4: Update Resource Files

After processing, copy the original PDFs to the web app's public resources:

```bash
cd /Users/songhanwong/Projects/wmo-cimo8
mkdir -p wmo-reader/public/resources
cp resources/*.pdf wmo-reader/public/resources/
```

### Step 5: Update Content Reader Mapping

If volume IDs or filenames change, update the PDF mapping in:
```
wmo-reader/src/components/ContentReader.jsx
```

Look for the `pdfMap` constant and update the filenames:
```javascript
const pdfMap = {
    'vol1': 'WMO-8-vI-2024_en-Volume I –Measurement of Meteorological Variables.pdf',
    'vol2': 'WMO-8-vII-2024_en-Volume II – Measurement of Cryospheric Variables.pdf',
    // ... update as needed
};
```

### Step 6: Test the Application

1. **Start the development server**:
   ```bash
   cd wmo-reader
   npm run dev
   ```

2. **Verify the following**:
   - [ ] All volumes appear in the sidebar
   - [ ] Navigation structure is correct
   - [ ] Content displays properly
   - [ ] Images load correctly
   - [ ] PDF download links work
   - [ ] Search functionality works
   - [ ] AI summary feature works (if configured)

### Step 7: Build for Production (Optional)

If you want to deploy the updated version:

```bash
cd wmo-reader
npm run build
```

The production-ready files will be in `wmo-reader/dist/`.

## Troubleshooting

### Script Fails to Parse TOC

**Problem**: Table of contents not extracted correctly

**Solution**: 
- Check if TOC format has changed in the new PDF
- Adjust the regex patterns in `scripts/process_volumes.py`:
  - Line 83: `chapter_pattern`
  - Line 91: `section_pattern`

### Images Not Extracting

**Problem**: Figures/diagrams missing from content

**Solution**:
- Ensure PDFs aren't password-protected or DRM-restricted
- Check disk space (image extraction requires significant space)
- Review image extraction settings in `extract_page_images()` function

### Missing Volumes

**Problem**: Some PDFs not processing

**Solution**:
- Check PDF filename matches expected pattern
- Review `VOLUME_PATTERNS` in `scripts/process_volumes.py` (lines 31-37)
- Check console output for specific error messages

### Content Formatting Issues

**Problem**: Text layout looks wrong

**Solution**:
- The `extract_page_content()` function handles layout
- Adjust `x_tolerance` and `y_tolerance` parameters (line 150)
- Check for new PDF formatting styles that need special handling

## Directory Structure

```
wmo-cimo8/
├── resources/                          # Source PDF files
│   ├── WMO-8-vI-2024_en-Volume I...pdf
│   ├── WMO-8-vII-2024_en-Volume II...pdf
│   └── ...
├── scripts/                            # Processing scripts
│   └── process_volumes.py              # Main conversion script
├── wmo-reader/                         # Web application
│   ├── public/
│   │   ├── pdfs/                       # Processed PDFs (auto-generated)
│   │   ├── resources/                  # Original PDFs for download
│   │   └── assets/images/              # Extracted images (auto-generated)
│   └── src/
│       ├── data/
│       │   └── cimo_guide.json         # Navigation data (auto-generated)
│       └── components/
│           └── ContentReader.jsx        # May need manual PDF mapping updates
└── venv/                               # Python virtual environment
```

## Output Files

After running the update script, these files are generated:

1. **`wmo-reader/src/data/cimo_guide.json`**
   - Main navigation and content data
   - Used by the React app

2. **`wmo-reader/public/pdfs/vol*.pdf`**
   - Processed PDFs with simplified names
   - Used for inline viewing

3. **`wmo-reader/public/resources/*.pdf`**
   - Original PDFs (manually copied)
   - Used for downloads with original names

4. **`wmo-reader/public/assets/images/[volId]/[sectionId]/*.png`**
   - Extracted images and equations
   - Referenced in HTML content

## Automation Script

For convenience, you can run all update steps with:

```bash
cd /Users/songhanwong/Projects/wmo-cimo8
./update_content.sh
```

This script (see next section) automates steps 3-4.

## Notes

- **Backup First**: Always backup the current `cimo_guide.json` before updating
- **Version Control**: Use git to track changes to the JSON file
- **Testing**: Test thoroughly before deploying to production
- **PDF Quality**: Higher quality PDFs produce better text extraction
- **Performance**: Large PDFs may require significant processing time

## Support

For issues or questions:
- GitHub: [@songhan89](https://github.com/songhan89)
- LinkedIn: [Song Han Wong](https://linkedin.com/in/songhanwong)

## Official Source

Always refer to the official WMO library for authoritative content:
https://library.wmo.int/records?search=&fulltext=1&refine[WMO_number][]=8&refine[Languages_EN][]=English
