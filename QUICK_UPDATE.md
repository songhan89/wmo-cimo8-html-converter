# Quick Reference: Content Update

## One-Line Update Command

For quick updates after placing new PDFs in `resources/`:

```bash
cd /Users/songhanwong/Projects/wmo-cimo8 && ./update_content.sh
```

## Manual Step-by-Step

If you prefer manual control:

```bash
# 1. Activate Python environment
cd /Users/songhanwong/Projects/wmo-cimo8
source venv/bin/activate

# 2. Process PDFs
python scripts/process_volumes.py

# 3. Copy resources
cp resources/*.pdf wmo-reader/public/resources/

# 4. Test
cd wmo-reader
npm run dev
```

## File Locations

| What | Where |
|------|-------|
| **Source PDFs** | `/Users/songhanwong/Projects/wmo-cimo8/resources/` |
| **Processing Script** | `/Users/songhanwong/Projects/wmo-cimo8/scripts/process_volumes.py` |
| **Generated JSON** | `/Users/songhanwong/Projects/wmo-cimo8/wmo-reader/src/data/cimo_guide.json` |
| **Public PDFs** | `/Users/songhanwong/Projects/wmo-cimo8/wmo-reader/public/resources/` |
| **Extracted Images** | `/Users/songhanwong/Projects/wmo-cimo8/wmo-reader/public/assets/images/` |

## If PDF Filenames Change

Update the mapping in `wmo-reader/src/components/ContentReader.jsx`:

```javascript
const pdfMap = {
    'vol1': 'NEW-FILENAME-FOR-VOLUME-1.pdf',
    'vol2': 'NEW-FILENAME-FOR-VOLUME-2.pdf',
    // ... etc
};
```

## Official WMO Source

Download PDFs from:
https://library.wmo.int/records?search=&fulltext=1&refine[WMO_number][]=8&refine[Languages_EN][]=English

---

For detailed documentation, see **UPDATE_GUIDE.md**
