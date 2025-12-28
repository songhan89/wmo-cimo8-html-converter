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


def extract_page_content(page, page_num):
    """Extract content from a single page with better layout preservation."""
    # Use pdfplumber's extract_text with layout mode for better alignment
    text = page.extract_text(layout=True, x_tolerance=3, y_tolerance=3)
    
    if not text:
        return ""
    
    html_parts = []
    lines = text.split('\n')
    
    for line in lines:
        line_stripped = line.strip()
        
        # Skip empty lines, page numbers, and short headers
        if not line_stripped:
            continue
        if re.match(r'^\s*\d+\s*$', line_stripped):
            continue
        if 'CHAPTER' in line_stripped and len(line_stripped) < 50:
            continue
        
        # Detect headings by pattern (section numbers followed by title)
        if re.match(r'^\d+(\.\d+)*\s+[A-Z]', line_stripped) and len(line_stripped) < 100:
            level = line_stripped.split()[0].count('.') + 2
            tag = f'h{min(level, 4)}'
            html_parts.append(f'<{tag}>{html.escape(line_stripped)}</{tag}>')
        else:
            # For regular text, preserve some formatting
            # Check if line looks like a list item
            if re.match(r'^\s*[-•]\s+', line_stripped) or re.match(r'^\s*\(\w+\)\s+', line_stripped):
                html_parts.append(f'<li>{html.escape(line_stripped[2:].strip())}</li>')
            elif re.match(r'^\s*\d+\.\s+', line_stripped):
                html_parts.append(f'<li>{html.escape(line_stripped.split(".", 1)[1].strip())}</li>')
            else:
                # Regular paragraph
                if line_stripped:
                    html_parts.append(f'<p>{html.escape(line_stripped)}</p>')
    
    return '\n'.join(html_parts)


def format_line_with_styling(chars):
    """Apply bold/italic formatting based on font names."""
    result = []
    current_text = []
    current_bold = False
    current_italic = False
    
    for char in chars:
        text = char.get('text', '')
        if not text:
            continue
            
        fontname = char.get('fontname', '')
        is_bold = any(p in fontname for p in ['Bold', 'bold', 'BOLD', '-B'])
        is_italic = any(p in fontname for p in ['Italic', 'italic', 'ITALIC', '-I', 'Oblique'])
        
        if is_bold != current_bold or is_italic != current_italic:
            if current_text:
                formatted = ''.join(current_text)
                if current_bold and current_italic:
                    result.append(f'<strong><em>{html.escape(formatted)}</em></strong>')
                elif current_bold:
                    result.append(f'<strong>{html.escape(formatted)}</strong>')
                elif current_italic:
                    result.append(f'<em>{html.escape(formatted)}</em>')
                else:
                    result.append(html.escape(formatted))
                current_text = []
            current_bold = is_bold
            current_italic = is_italic
        
        current_text.append(text)
    
    # Flush remaining
    if current_text:
        formatted = ''.join(current_text)
        if current_bold and current_italic:
            result.append(f'<strong><em>{html.escape(formatted)}</em></strong>')
        elif current_bold:
            result.append(f'<strong>{html.escape(formatted)}</strong>')
        elif current_italic:
            result.append(f'<em>{html.escape(formatted)}</em>')
        else:
            result.append(html.escape(formatted))
    
    return ''.join(result)



def extract_section_content(pdf, start_page, end_page, vol_id, section_id, output_dir):
    """Extract content for a section between start and end pages, including images."""
    html_content = []
    images = []
    
    # Find page offset
    page_offset = find_content_start_offset(pdf)
    
    actual_start = start_page + page_offset - 1
    actual_end = end_page + page_offset - 1 if end_page else actual_start + 5
    
    # Limit to reasonable range
    actual_start = max(0, actual_start)
    actual_end = min(len(pdf.pages), actual_end)
    
    for page_idx in range(actual_start, actual_end):
        page = pdf.pages[page_idx]
        rel_page = page_idx - actual_start + 1
        
        # Extract text content
        page_html = extract_page_content(page, page_idx + 1)
        
        # Extract images from this page
        page_images = extract_page_images(page, page_idx + 1, vol_id, section_id, output_dir)
        
        # Detect and extract equations
        chars = page.chars or []
        eq_regions = detect_equation_regions(chars)
        eq_images = extract_equation_images(page, page_idx + 1, vol_id, section_id, output_dir, eq_regions)
        
        # Add content
        html_content.append(page_html)
        
        # Add equation images inline
        for eq in eq_images:
            html_content.append(f'<figure class="equation-figure"><img src="{eq["path"]}" alt="Equation" class="equation-image" loading="lazy" /></figure>')
            images.append(eq['path'])
        
        # Add figure images
        for img in page_images:
            html_content.append(f'<figure class="inline-figure"><img src="{img["path"]}" alt="Figure" loading="lazy" /><figcaption>Figure (Page {rel_page})</figcaption></figure>')
            images.append(img['path'])
    
    return '\n'.join(html_content), images


def extract_page_images(page, page_num, vol_id, section_id, output_dir):
    """Extract images from a PDF page."""
    images_info = []
    img_dir = output_dir / vol_id / section_id
    img_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        for img_idx, img in enumerate(page.images):
            x0, top, x1, bottom = img['x0'], img['top'], img['x1'], img['bottom']
            
            try:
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
                    if cropped_img.width > 50 and cropped_img.height > 50:
                        img_filename = f"p{page_num:03d}_img{img_idx:03d}.png"
                        img_path = img_dir / img_filename
                        cropped_img.save(str(img_path), 'PNG')
                        
                        images_info.append({
                            'filename': img_filename,
                            'page': page_num,
                            'top': top,
                            'path': f"/assets/images/{vol_id}/{section_id}/{img_filename}"
                        })
            except Exception as e:
                pass  # Skip failed images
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
    
    img_dir = output_dir / vol_id / section_id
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
                        'path': f"/assets/images/{vol_id}/{section_id}/{eq_filename}"
                    })
    except Exception as e:
        pass
    
    return eq_images


def find_content_start_offset(pdf):
    """Find the page offset where actual content starts (after front matter)."""
    for i in range(min(30, len(pdf.pages))):
        page = pdf.pages[i]
        text = page.extract_text() or ""
        # Look for "CHAPTER 1" or "1.1" to find where content starts
        if re.search(r'\bCHAPTER\s+1\b', text) or re.search(r'^1\.1\s+', text, re.MULTILINE):
            return i
    return 20  # Default offset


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
            
            sections_data = []
            sections = chap_info['sections']
            
            for j, section in enumerate(sections):
                # Calculate end page for this section
                # Need to consider subsections when determining end page
                if 'subsections' in section and section['subsections']:
                    # End at last subsection's page + buffer
                    last_subsec = section['subsections'][-1]
                    # Find next section after all subsections
                    if j + 1 < len(sections):
                        end_page = sections[j + 1]['page']
                    else:
                        end_page = last_subsec['page'] + 5
                else:
                    # No subsections - end at next section or +5
                    if j + 1 < len(sections):
                        end_page = sections[j + 1]['page']
                    else:
                        end_page = section['page'] + 5
                
                # Extract content with images and equations
                # This will include content from parent section AND all subsections
                content_html, images = extract_section_content(
                    pdf, 
                    section['page'], 
                    end_page, 
                    vol_id, 
                    section['id'].replace('.', '_'),
                    IMAGES_OUTPUT_DIR
                )
                
                section_data = {
                    'id': section['id'].replace('.', '_'),
                    'sectionId': section['id'],
                    'title': section['title'],
                    'page': section['page'],
                    'level': section['level'],
                    'pdfPath': f"{metadata['pdfPath']}#page={section['page']}",
                    'contentHtml': content_html,
                    'images': images
                }
                sections_data.append(section_data)
            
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
