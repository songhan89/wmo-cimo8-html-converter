import React, { useEffect, useRef } from 'react';
import { useParams, Navigate } from 'react-router-dom';
import AISummary from './AISummary';

const ContentReader = ({ data }) => {
    const { volId, chapId } = useParams();
    const topRef = useRef(null);

    // Map of volumeId to original filename in /resources directory
    const pdfMap = {
        'vol1': 'WMO-8-vI-2024_en-Volume I –Measurement of Meteorological Variables.pdf',
        'vol2': 'WMO-8-vII-2024_en-Volume II – Measurement of Cryospheric Variables.pdf',
        'vol3': 'WMO-8-vIII-2024_en-Volume III – Observing Systems.pdf',
        'vol4': 'WMO-8_IV_2021_en-Volume IV – Space‑based Observations.pdf',
        'vol5': 'WMO-8_V-2023_en-Volume V – Quality Assurance and Management of Observing Systems.pdf'
    };

    const originalFilename = pdfMap[volId];
    const downloadPath = originalFilename ? `/resources/${originalFilename}` : section.pdfPath;

    // Find the content - hierarchical structure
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

    return (
        <div className="content-reader">
            <div ref={topRef} />

            {/* Header with metadata */}
            <div className="section-header">
                <nav className="breadcrumb">
                    Vol. {volume.volumeNum}: {volume.volumeTitle} › {chapter.chapterTitle}
                </nav>

                <div className="section-meta">
                    <span className="version-badge">WMO-8 {volume.version}</span>
                    {section.pdfPath && (
                        <a
                            href={downloadPath}
                            className="pdf-download-btn"
                            download={originalFilename || section.pdfPath.split('/').pop().split('#')[0]}
                            target="_blank"
                            rel="noopener noreferrer"
                        >
                            <span className="pdf-icon">📄</span>
                            <span className="pdf-text">Download PDF</span>
                        </a>
                    )}
                </div>
            </div>

            <h1>{section.sectionId} {section.title}</h1>

            {/* AI Explanation & Summary */}
            <AISummary
                sectionTitle={`${section.sectionId} ${section.title}`}
                sectionContent={section.contentHtml || ''}
                cacheKey={`${volId}-${section.sectionId}`}
            />

            <hr className="section-divider" />

            {/* Render HTML content with formatting */}
            <div
                className="chapter-content"
                dangerouslySetInnerHTML={{ __html: section.contentHtml || '' }}
            />
        </div>
    );
};

export default ContentReader;

