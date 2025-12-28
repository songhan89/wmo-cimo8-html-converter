#!/usr/bin/env python3
"""
Process complete WMO CIMO Guide 8 PDF volumes.
Extracts TOC, builds navigation structure, and converts content to HTML.
"""

import os
import json
import re
import html
import shutil
from pathlib import Path
from collections import defaultdict

import pdfplumber
from PIL import Image

# Configuration
BASE_DIR = Path(__file__).resolve().parent.parent
RESOURCES_DIR = BASE_DIR / "resources"
OUTPUT_DIR = BASE_DIR / "wmo-reader/src/data"
IMAGES_OUTPUT_DIR = BASE_DIR / "wmo-reader/public/assets/images"
PDFS_OUTPUT_DIR = BASE_DIR / "wmo-reader/public/pdfs"

# Ensure output directories exist
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
IMAGES_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
PDFS_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Volume info mapping - ordered by length for correct matching
VOLUME_PATTERNS = [
    ('Volume III', {'id': 'vol3', 'num': 'III'}),
    ('Volume II', {'id': 'vol2', 'num': 'II'}),
    ('Volume IV', {'id': 'vol4', 'num': 'IV'}),
    ('Volume V', {'id': 'vol5', 'num': 'V'}),
    ('Volume I', {'id': 'vol1', 'num': 'I'}),  # Check last since 'Volume I' matches 'Volume II', etc.
]


def extract_volume_metadata(filename):
    """Extract volume ID, number, title, and version from filename."""
    # Check patterns in order (longer matches first)
    for vol_key, vol_data in VOLUME_PATTERNS:
        if vol_key in filename:
            # Extract year
            year_match = re.search(r'(\d{4})', filename)
            version = year_match.group(1) if year_match else "Unknown"
            
            # Extract title after Volume X – or Volume X -
            title_match = re.search(rf'{re.escape(vol_key)}\s*[–\-]\s*(.+?)(?:\.pdf)?$', filename)
            title = title_match.group(1).strip() if title_match else vol_key
            
            return {
                'volumeId': vol_data['id'],
                'volumeNum': vol_data['num'],
                'volumeTitle': title,
                'version': version
            }
    
    return {'volumeId': 'other', 'volumeNum': '?', 'volumeTitle': filename, 'version': 'Unknown'}


def parse_toc(pdf, max_pages=30):
    """Parse table of contents from first pages of PDF, extracting only 2 levels."""
    toc_text = ""
    toc_started = False
    
    for i in range(min(max_pages, len(pdf.pages))):
        page = pdf.pages[i]
        text = page.extract_text() or ""
        
        if 'CONTENTS' in text.upper() or 'TABLE OF CONTENTS' in text.upper():
            toc_started = True
        
        if toc_started:
            toc_text += text + "\n"
            
            # Stop if we've clearly moved past TOC
            if 'FOREWORD' in text and i > 10:
                break
    
    # Parse chapter headers: "CHAPTER N. TITLE" or "CHAPTER N  TITLE"
    chapter_pattern = r'CHAPTER\s+(\d+)\s*[.\s]+\s*([A-Z][A-Z\s,\-]+)'
    chapters = {}
    for m in re.finditer(chapter_pattern, toc_text):
        chap_num = int(m.group(1))
        chap_title = m.group(2).strip().title()
        chapters[chap_num] = {'num': chap_num, 'title': chap_title, 'sections': []}
    
    # Parse all sections: "1.2.3 Title ........ 42"
    section_pattern = r'^(\d+(?:\.\d+)*)\s+([^.]+?)\.{2,}\s*(\d+)'
    all_sections = []
    for m in re.finditer(section_pattern, toc_text, re.MULTILINE):
        section_id = m.group(1)
        section_title = m.group(2).strip()
        page_num = int(m.group(3))
        
        all_sections.append({
            'id': section_id,
            'title': section_title,
            'page': page_num,
            'level': section_id.count('.') + 1
        })
    
    # Group sections by chapter and only keep level 1-2
    # For level 3+, we'll track them but merge their content into parent
    for section in all_sections:
        chap_num = int(section['id'].split('.')[0])
        level = section['level']
        
        if chap_num in chapters:
            # Only add level 1 and 2 sections to navigation
            if level <= 2:
                chapters[chap_num]['sections'].append({
                    'id': section['id'],
                    'title': section['title'],
                    'page': section['page'],
                    'level': level,
                    'subsections': []  # Will store level 3+ for content merging
                })
            elif level == 3:
                # Find parent section (level 2) and add as subsection
                parent_id = '.'.join(section['id'].split('.')[:2])
                for sec in chapters[chap_num]['sections']:
                    if sec['id'] == parent_id:
                        sec['subsections'].append(section)
                        break
    
    # Also try to find annexes
    annex_pattern = r'(ANNEX\s+\d+[A-Z]?)\s*[.\s]*([^.]+?)\.{2,}\s*(\d+)'
    annexes = []
    for m in re.finditer(annex_pattern, toc_text, re.IGNORECASE):
        annexes.append({
            'id': m.group(1).upper().replace(' ', '-'),
            'title': m.group(2).strip(),
            'page': int(m.group(3)),
            'level': 1,
            'subsections': []
        })
    
    if annexes:
        chapters[999] = {'num': 999, 'title': 'Annexes', 'sections': annexes}
    
    return chapters


def extract_page_images(page, page_num, vol_id, section_id, output_dir):
    """Extract images from a PDF page."""
    images_info = []
    
    # Use a generic bucket for the section if the section_id is not yet precise, 
    # but for now we will just use the passed section_id.
    # We replace dots with underscores for file safety
    safe_section_id = section_id.replace('.', '_')
    
    img_dir = output_dir / vol_id / safe_section_id
    img_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        if not page.images:
            return []
            
        for img_idx, img in enumerate(page.images):
            x0, top, x1, bottom = img['x0'], img['top'], img['x1'], img['bottom']
            
            try:
                # Only extract images of decent size
                if (x1 - x0) < 50 or (bottom - top) < 50:
                    continue

                page_img = page.to_image(resolution=150)
                scale = 150 / 72
                crop_box = (
                    int(x0 * scale),
                    int(top * scale),
                    int(x1 * scale),
                    int(bottom * scale)
                )
                
                pil_img = page_img.original
                if crop_box[2] > crop_box[0] and crop_box[3] > crop_box[1]:
                    cropped_img = pil_img.crop(crop_box)
                    
                    img_filename = f"p{page_num:03d}_img{img_idx:03d}.png"
                    img_path = img_dir / img_filename
                    cropped_img.save(str(img_path), 'PNG')
                    
                    images_info.append({
                        'filename': img_filename,
                        'page': page_num,
                        'top': top,
                        'path': f"/assets/images/{vol_id}/{safe_section_id}/{img_filename}"
                    })
            except Exception as e:
                pass
    except Exception as e:
        pass
    
    return images_info


def detect_equation_regions(chars):
    """Detect potential equation regions based on patterns."""
    if not chars:
        return []
    
    lines = defaultdict(list)
    for char in chars:
        line_y = round(char['top'] / 5) * 5
        lines[line_y].append(char)
    
    equation_regions = []
    eq_pattern = re.compile(r'\(\d+\.\d+[a-z]?\)$')
    
    for line_y in sorted(lines.keys()):
        line_chars = sorted(lines[line_y], key=lambda c: c['x0'])
        if not line_chars:
            continue
        
        line_text = ''.join(c.get('text', '') for c in line_chars).strip()
        
        # Check for equation number pattern
        if eq_pattern.search(line_text) and len(line_text) < 150:
            x0 = min(c['x0'] for c in line_chars)
            x1 = max(c['x1'] for c in line_chars)
            top = min(c['top'] for c in line_chars)
            bottom = max(c['bottom'] for c in line_chars)
            
            equation_regions.append({
                'bbox': (max(0, x0 - 10), max(0, top - 5), x1 + 10, bottom + 5),
                'top': top,
                'text': line_text
            })
    
    return equation_regions


def extract_equation_images(page, page_num, vol_id, section_id, output_dir, eq_regions):
    """Extract equation regions as images."""
    eq_images = []
    if not eq_regions:
        return eq_images
    
    safe_section_id = section_id.replace('.', '_')
    img_dir = output_dir / vol_id / safe_section_id
    img_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        page_img = page.to_image(resolution=200)
        pil_img = page_img.original
        scale = 200 / 72
        
        for eq_idx, eq_region in enumerate(eq_regions):
            x0, top, x1, bottom = eq_region['bbox']
            crop_box = (
                int(x0 * scale),
                int(top * scale),
                int(x1 * scale),
                int(bottom * scale)
            )
            
            if crop_box[2] > crop_box[0] and crop_box[3] > crop_box[1]:
                cropped_img = pil_img.crop(crop_box)
                if cropped_img.width > 50 and cropped_img.height > 15:
                    eq_filename = f"p{page_num:03d}_eq{eq_idx:03d}.png"
                    eq_path = img_dir / eq_filename
                    
                    if cropped_img.mode == 'RGBA':
                        bg = Image.new('RGB', cropped_img.size, (255, 255, 255))
                        bg.paste(cropped_img, mask=cropped_img.split()[3])
                        cropped_img = bg
                    
                    cropped_img.save(str(eq_path), 'PNG')
                    eq_images.append({
                        'filename': eq_filename,
                        'page': page_num,
                        'path': f"/assets/images/{vol_id}/{safe_section_id}/{eq_filename}"
                    })
    except Exception as e:
        pass
    
    return eq_images


def find_content_start_offset(pdf):
    """Find the PDF page index where actual content starts (after front matter/TOC).
    
    Returns the 0-indexed PDF page number where Chapter 1 content begins.
    TOC pages contain 'CONTENTS' and many dotted lines - we skip those.
    """
    for i in range(min(50, len(pdf.pages))):
        page = pdf.pages[i]
        text = page.extract_text() or ""
        
        # Skip TOC pages - they contain "CONTENTS" header or many dotted lines
        if 'CONTENTS' in text.upper():
            continue
        if text.count('...') > 5 or text.count('. . .') > 5:
            continue
        
        # Look for "CHAPTER 1." as a standalone heading (not in TOC format)
        # In actual content, it appears as "CHAPTER 1. GENERAL" without dots after
        if re.search(r'^CHAPTER\s+1\.\s+[A-Z]', text, re.MULTILINE):
            return i
            
        # Also check for "1.1" section heading as actual content
        # In content: "1.1 OBSERVATION OF THE CRYOSPHERE" 
        # In TOC: "1.1 Observation... 1" (has dots and page number)
        if re.search(r'^1\.1\s+[A-Z]', text, re.MULTILINE) and '...' not in text:
            return i
    
    return 10  # Default fallback


def process_chapter_content(pdf, chapter_info, vol_id, output_dir, next_chap_page=None):
    """
    Process full chapter content by reading all pages and splitting based on section headers.
    This fixes issues with pages containing multiple sections.
    """
    
    # 1. Flatten all sections (including subgroups) to have a strict order list
    all_sections = []
    
    def flatten_sections(sections_list):
        for sec in sections_list:
            all_sections.append(sec)
            if 'subsections' in sec and sec['subsections']:
                flatten_sections(sec['subsections'])
    
    flatten_sections(chapter_info['sections'])
    
    if not all_sections:
        return {}
    
    # 2. Determine page range
    # page_offset is the PDF page index (0-indexed) where document page 1 starts
    # section['page'] is the document page number (1-indexed from content start)
    # Formula: PDF page index = page_offset + document_page - 1
    page_offset = find_content_start_offset(pdf)
    start_page = page_offset + all_sections[0]['page'] - 1
    
    if next_chap_page:
        end_page = page_offset + next_chap_page - 1
    else:
        # Heuristic: Read until end of PDF or reasonable limit
        end_page = min(len(pdf.pages), start_page + 100)
    
    # Ensure valid range
    start_page = max(0, start_page)
    # If a section's page is somehow > end_page, extend end_page
    last_sec_page = page_offset + all_sections[-1]['page'] - 1
    end_page = max(end_page, last_sec_page + 2)
    end_page = min(len(pdf.pages), end_page)
    
    print(f"    Extracting Chapter {chapter_info['num']} Pages {start_page+1} to {end_page} (offset={page_offset})")
    
    # 3. Initialize mapping and state
    content_map = defaultdict(lambda: {'html': [], 'images': []})
    
    # We will track the *active* section ID.
    # Start with the first section of the chapter.
    current_section = all_sections[0]
    current_section_idx = 0
    
    # 4. Process pages
    for page_idx in range(start_page, end_page):
        page = pdf.pages[page_idx]
        page_num = page_idx + 1
        
        # A. Pre-extract images for this page
        # Note: We associate images with the *currently active section* at the time of page processing.
        # This is an approximation. If a section splits mid-page, images might be misattributed.
        # But usually images are pertinent to the dominant text.
        # We'll attach images at the end of the page loop.
        
        # B. Extract text and split lines
        text = page.extract_text(layout=True, x_tolerance=3, y_tolerance=3)
        if not text:
            continue
        
        # Skip TOC/front matter pages that may have snuck in
        if 'CONTENTS' in text.upper() and text.count('...') > 5:
            continue
            
        lines = text.split('\n')
        
        # HTML lists state
        in_ul = False
        in_ol = False
        
        page_html_parts = []
        
        for line in lines:
            line_stripped = line.strip()
            if not line_stripped:
                continue
            
            # Check for Page Number artifacts (digits only)
            if re.match(r'^\s*\d+\s*$', line_stripped):
                continue
            
            # Check for Section Header
            # We look ahead at the next sections to see if we've reached one
            # We check the next 5 sections to handle skipped subsections or mis-ordered toc
            match_found = False
            
            for check_idx in range(current_section_idx + 1, min(len(all_sections), current_section_idx + 6)):
                candidate = all_sections[check_idx]
                candidate_id = candidate['id']
                
                # Check for strict ID start: "1.2.3 "
                # Also allow "1.2.3." or "1.2.3" at exact start
                # Fuzzy match title? 
                
                # Regex: Start with ID, followed by space or dot, then roughly the title
                # We be lenient on the title matching
                id_pattern = re.escape(candidate_id)
                if re.match(rf'^\s*{id_pattern}\s+', line_stripped):
                    # Found a new section!
                    
                    # 1. Close any open lists in previous section
                    if in_ul:
                        content_map[current_section['id']]['html'].append('</ul>')
                        in_ul = False
                    if in_ol:
                        content_map[current_section['id']]['html'].append('</ol>')
                        in_ol = False
                        
                    # 2. Switch section
                    current_section = candidate
                    current_section_idx = check_idx
                    match_found = True
                    
                    # 3. Add header as H tag
                    level = candidate['level']
                    tag = f'h{min(level+1, 5)}' # h2 for level 1, h3 for level 2...
                    content_map[current_section['id']]['html'].append(f'<{tag}>{html.escape(line_stripped)}</{tag}>')
                    break
            
            if match_found:
                continue
            
            # If line matches the CURRENT section header (e.g. at the very start of chapter), 
            # we might want to discard it if we already added it, or format it.
            # But usually we just format it.
            
            # Process normal line (lists, paragraphs)
            # Check for list items
            is_ul_item = bool(re.match(r'^\s*[-•*+]\s+', line_stripped))
            is_ol_item = bool(re.match(r'^\s*(\d+\.|[a-z]\))\s+', line_stripped))
            
            html_line = ""
            
            if in_ul and not is_ul_item:
                html_line += '</ul>'
                in_ul = False
            if in_ol and not is_ol_item:
                html_line += '</ol>'
                in_ol = False
            
            # Detect sub-headings (bold/styles) - hard without font info
            # Detect other pattern headings
            
            if is_ul_item:
                if not in_ul:
                    html_line += '<ul>'
                    in_ul = True
                content = re.sub(r'^\s*[-•*+]\s+', '', line_stripped)
                html_line += f'<li>{html.escape(content)}</li>'
                
            elif is_ol_item:
                if not in_ol:
                    html_line += '<ol>'
                    in_ol = True
                content = re.sub(r'^\s*(\d+\.|[a-z]\))\s+', '', line_stripped)
                html_line += f'<li>{html.escape(content)}</li>'
                
            else:
                # Regular paragraph
                html_line += f'<p>{html.escape(line_stripped)}</p>'
            
            # Append to current section
            content_map[current_section['id']]['html'].append(html_line)
        
        # End of page: close lists
        if in_ul:
            content_map[current_section['id']]['html'].append('</ul>')
        if in_ol:
            content_map[current_section['id']]['html'].append('</ol>')
            
        # Extract Images and Equations for this page
        # Assign to the current_section (the one active at end of page)
        # This is a heuristic.
        current_sec_id = current_section['id']
        
        # Images
        page_images = extract_page_images(page, page_idx+1, vol_id, current_sec_id, output_dir)
        for img in page_images:
            figure_html = f'<figure class="inline-figure"><img src="{img["path"]}" alt="Figure" loading="lazy" /><figcaption>Figure (Page {page_num})</figcaption></figure>'
            content_map[current_sec_id]['html'].append(figure_html)
            content_map[current_sec_id]['images'].append(img['path'])
            
        # Equations
        chars = page.chars or []
        eq_regions = detect_equation_regions(chars)
        eq_images = extract_equation_images(page, page_idx+1, vol_id, current_sec_id, output_dir, eq_regions)
        for eq in eq_images:
            eq_html = f'<figure class="equation-figure"><img src="{eq["path"]}" alt="Equation" class="equation-image" loading="lazy" /></figure>'
            content_map[current_sec_id]['html'].append(eq_html)
            content_map[current_sec_id]['images'].append(eq['path'])

    # Join HTML lists
    final_map = {}
    for sec_id, data in content_map.items():
        final_map[sec_id] = {
            'contentHtml': '\n'.join(data['html']),
            'images': data['images']
        }
    
    return final_map


def process_volume(pdf_path):
    """Process a complete volume PDF."""
    print(f"\nProcessing: {pdf_path.name}")
    
    # Extract metadata
    metadata = extract_volume_metadata(pdf_path.name)
    vol_id = metadata['volumeId']
    
    # Copy PDF to public folder
    dest_pdf = PDFS_OUTPUT_DIR / f"{vol_id}.pdf"
    shutil.copy2(pdf_path, dest_pdf)
    metadata['pdfPath'] = f"/pdfs/{vol_id}.pdf"
    
    with pdfplumber.open(pdf_path) as pdf:
        print(f"  Total pages: {len(pdf.pages)}")
        
        # Parse TOC
        chapters = parse_toc(pdf)
        print(f"  Found {len(chapters)} chapters")
        
        # Build chapter data with content
        chapters_data = []
        chapter_nums = sorted(chapters.keys())
        
        for i, chap_num in enumerate(chapter_nums):
            chap_info = chapters[chap_num]
            print(f"  Processing Chapter {chap_num}: {chap_info['title']}")
            
            # Determine End Page for Chapter (Start of Next Chapter)
            next_chap_page = None
            if i + 1 < len(chapter_nums):
                next_chap_num = chapter_nums[i+1]
                next_chap = chapters[next_chap_num]
                # First section of next chapter
                if next_chap['sections']:
                     next_chap_page = next_chap['sections'][0]['page']
            
            # Extract FULL CONTENT for the chapter with splitting
            chapter_content_map = process_chapter_content(
                pdf, 
                chap_info, 
                vol_id, 
                IMAGES_OUTPUT_DIR,
                next_chap_page
            )
            
            sections_data = []
            
            def process_sections_recursive(sections_list):
                results = []
                for section in sections_list:
                    sec_id = section['id']
                    
                    # Get extracted content or empty
                    extracted = chapter_content_map.get(sec_id, {'contentHtml': '', 'images': []})
                    
                    section_data = {
                        'id': sec_id.replace('.', '_'),
                        'sectionId': sec_id,
                        'title': section['title'],
                        'page': section['page'],
                        'level': section['level'],
                        'pdfPath': f"{metadata['pdfPath']}#page={section['page']}",
                        'contentHtml': extracted['contentHtml'],
                        'images': extracted['images']
                    }
                    
                    # Note: We flatten the structure for the JSON data array somewhat
                    # but typically we keep the hierarchy in the main list
                    # The original script put everything in `sections_data` list flat.
                    results.append(section_data)
                    
                    # If this section has subsections, we should also look them up
                    # Because `process_chapter_content` extracts them separately
                    # But the main UI expects flat list for matching?
                    # The `parse_toc` put subsections into `subsections` list.
                    # The React App typically iterates `sections` array.
                    # Does it handle nested sections?
                    # Looking at Sidebar.jsx: it handles nested sections if present, OR it expects them in the main list.
                    # The `parse_toc` logic: `chapters[chap_num]['sections'].append(...)`.
                    # Level 2 sections are in main list.
                    # Level 3 sections are in `subsections` of Level 2.
                    
                    # We need to make sure we include the Level 3 content!
                    # If the content was split into Level 3 ID, we need to attach it to Level 2?
                    # Or does the UI support Level 3?
                    # Sidebar.jsx: `sections.map((section) => ...)`
                    # It does NOT iterate subsections.
                    # So if we have content for "1.2.1", we should append it to "1.2"?
                    # OR we should just assume the UI only shows L1/L2, so "1.2.1" content should be merged into "1.2".
                    
                    # In `process_chapter_content`, we flatten EVERYTHING.
                    # So we have separate content for 1.2 and 1.2.1.
                    # Since the UI only links to 1.2, we should merge 1.2.1 content into 1.2.
                    
                    if 'subsections' in section and section['subsections']:
                        for sub in section['subsections']:
                            sub_extracted = chapter_content_map.get(sub['id'], {'contentHtml': '', 'images': []})
                            # Append subsection content to parent
                            if sub_extracted['contentHtml']:
                                section_data['contentHtml'] += f"\n<h{min(sub['level']+1, 5)}>{sub['id']} {sub['title']}</h{min(sub['level']+1, 5)}>\n"
                                section_data['contentHtml'] += sub_extracted['contentHtml']
                                section_data['images'].extend(sub_extracted['images'])
                    
                return results

            sections_data = process_sections_recursive(chap_info['sections'])
            
            chapters_data.append({
                'chapterNum': chap_num,
                'chapterTitle': chap_info['title'],
                'sections': sections_data
            })
        
        metadata['chapters'] = chapters_data
    
    return metadata


def main():
    """Main processing function."""
    volumes_data = []
    
    # Find all PDF files in resources
    pdf_files = sorted(RESOURCES_DIR.glob("*.pdf"))
    print(f"Found {len(pdf_files)} PDF files")
    
    for pdf_path in pdf_files:
        if pdf_path.name.startswith('.'):
            continue
        
        try:
            volume_data = process_volume(pdf_path)
            volumes_data.append(volume_data)
        except Exception as e:
            print(f"Error processing {pdf_path.name}: {e}")
            import traceback
            traceback.print_exc()
    
    # Sort by volume number
    vol_order = {'vol1': 1, 'vol2': 2, 'vol3': 3, 'vol4': 4, 'vol5': 5, 'other': 99}
    volumes_data.sort(key=lambda v: vol_order.get(v['volumeId'], 99))
    
    # Save to JSON
    output_path = OUTPUT_DIR / "cimo_guide.json"
    with open(output_path, "w") as f:
        json.dump(volumes_data, f, indent=2)
    
    print(f"\nDone! Data saved to {output_path}")
    
    # Print summary
    for vol in volumes_data:
        total_sections = sum(len(c['sections']) for c in vol['chapters'])
        print(f"  {vol['volumeNum']}: {vol['volumeTitle']} - {len(vol['chapters'])} chapters, {total_sections} sections")


if __name__ == "__main__":
    main()
