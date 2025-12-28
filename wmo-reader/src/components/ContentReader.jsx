import React, { useEffect, useRef } from 'react';
import { useParams, Navigate } from 'react-router-dom';
import katex from 'katex';
import 'katex/dist/katex.min.css';

// Function to detect and render LaTeX-like equations
const renderLatex = (text) => {
    // Pattern to detect equations: lines with = and common math symbols
    // This is a heuristic - not perfect
    const mathPatterns = [
        /([A-Za-z])\s*=\s*([A-Za-z0-9\s\+\-\*\/\(\)\^\[\]\{\}\.σστλμπαβγδεηθ∑∫√≤≥≠±∞]+)/g,
    ];

    let result = text;

    // Simple inline equation detection (text between dollar signs would be ideal, but we don't have that)
    // For now, we'll wrap detected patterns in spans and try rendering

    return result;
};

// Function to parse content into structured elements (headings, paragraphs)
const parseContent = (content) => {
    if (!content) return [];

    const lines = content.split('\n');
    const elements = [];
    let currentParagraph = [];

    const flushParagraph = () => {
        if (currentParagraph.length > 0) {
            const text = currentParagraph.join(' ').trim();
            if (text) {
                elements.push({ type: 'paragraph', text });
            }
            currentParagraph = [];
        }
    };

    for (const line of lines) {
        const trimmedLine = line.trim();

        // Skip form feed characters
        if (trimmedLine === '' || trimmedLine === '\f') {
            flushParagraph();
            continue;
        }

        // Detect CHAPTER headings
        const chapterMatch = trimmedLine.match(/^CHAPTER\s+(\d+)\.\s+(.+)$/i);
        if (chapterMatch) {
            flushParagraph();
            elements.push({ type: 'h1', text: `Chapter ${chapterMatch[1]}: ${chapterMatch[2]}` });
            continue;
        }

        // Detect ANNEX headings
        const annexMatch = trimmedLine.match(/^ANNEX\s+([A-Z0-9\.]+)\.\s*(.+)$/i);
        if (annexMatch) {
            flushParagraph();
            elements.push({ type: 'h1', text: `Annex ${annexMatch[1]}: ${annexMatch[2]}` });
            continue;
        }

        // Detect section headings: 1.1.1  Title (numbered sections at start of line)
        const sectionMatch = trimmedLine.match(/^(\d+(?:\.\d+)*)\s{2,}([A-Z][A-Za-z\s,\-\(\)]+)$/);
        if (sectionMatch) {
            flushParagraph();
            const level = sectionMatch[1].split('.').length;
            const headingType = level === 1 ? 'h2' : level === 2 ? 'h3' : 'h4';
            elements.push({ type: headingType, text: `${sectionMatch[1]} ${sectionMatch[2]}` });
            continue;
        }

        // Detect uppercase-only lines as potential subheadings
        if (trimmedLine === trimmedLine.toUpperCase() && trimmedLine.length > 5 && trimmedLine.length < 100 && !trimmedLine.match(/^\d/)) {
            flushParagraph();
            elements.push({ type: 'h3', text: trimmedLine });
            continue;
        }

        // Regular paragraph line
        currentParagraph.push(trimmedLine);
    }

    flushParagraph();
    return elements;
};

// Component to render a math equation with KaTeX
const MathEquation = ({ latex }) => {
    const containerRef = useRef(null);

    useEffect(() => {
        if (containerRef.current) {
            try {
                katex.render(latex, containerRef.current, {
                    throwOnError: false,
                    displayMode: true
                });
            } catch (e) {
                containerRef.current.textContent = latex;
            }
        }
    }, [latex]);

    return <div ref={containerRef} className="math-equation" />;
};

const ContentReader = ({ data }) => {
    const { volId, chapId } = useParams();
    const topRef = useRef(null);

    // Find the content - now with hierarchical structure
    const volume = data.find(v => v.volumeId === volId);
    let section = null;
    let chapter = null;

    if (volume) {
        for (const chap of volume.chapters) {
            const found = chap.sections.find(s => s.id === chapId);
            if (found) {
                section = found;
                chapter = chap;
                break;
            }
        }
    }

    // Scroll to top on navigation
    useEffect(() => {
        if (topRef.current) {
            topRef.current.scrollIntoView({ behavior: 'smooth' });
        }
    }, [volId, chapId]);

    if (!data.length) return <div>Loading...</div>;
    if (!volume || !section) return <Navigate to="/" replace />;

    const parsedContent = parseContent(section.content);

    return (
        <div className="content-reader">
            <div ref={topRef} />

            <nav className="breadcrumb" style={{ fontSize: '0.85em', color: '#666', marginBottom: '1rem' }}>
                Vol. {volume.volumeNum}: {volume.volumeTitle} › {chapter.chapterTitle}
            </nav>

            <h1>{section.sectionId} {section.title}</h1>

            <hr style={{ margin: '2rem 0', opacity: 0.2 }} />

            <div className="chapter-text">
                {parsedContent.map((element, idx) => {
                    switch (element.type) {
                        case 'h1':
                            return <h1 key={idx}>{element.text}</h1>;
                        case 'h2':
                            return <h2 key={idx}>{element.text}</h2>;
                        case 'h3':
                            return <h3 key={idx}>{element.text}</h3>;
                        case 'h4':
                            return <h4 key={idx}>{element.text}</h4>;
                        case 'paragraph':
                        default:
                            return <p key={idx}>{element.text}</p>;
                    }
                })}
            </div>

            {section.images && section.images.length > 0 && (
                <div className="chapter-images">
                    <h2>Figures & Images</h2>
                    <div style={{ display: 'grid', gap: '2rem', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))' }}>
                        {section.images.map((imgSrc, idx) => (
                            <div key={idx} className="content-image-container">
                                <img
                                    src={imgSrc}
                                    alt={`Figure ${idx + 1}`}
                                    className="content-image"
                                    loading="lazy"
                                    onError={(e) => { e.target.style.display = 'none'; }}
                                />
                                <p style={{ fontSize: '0.8em', color: '#666', textAlign: 'center' }}>Figure {idx + 1}</p>
                            </div>
                        ))}
                    </div>
                </div>
            )}
        </div>
    );
};

export default ContentReader;
