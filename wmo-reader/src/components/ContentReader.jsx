import React, { useEffect, useRef } from 'react';
import { useParams, Navigate } from 'react-router-dom';
import AISummary from './AISummary';

const ContentReader = ({ data }) => {
    const { volId, chapId } = useParams();
    const topRef = useRef(null);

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
                            href={section.pdfPath}
                            className="pdf-download-btn"
                            download
                            target="_blank"
                            rel="noopener noreferrer"
                        >
                            📄 Download PDF
                        </a>
                    )}
                </div>
            </div>

            <h1>{section.sectionId} {section.title}</h1>

            {/* AI Explanation & Summary */}
            <AISummary
                sectionTitle={`${section.sectionId} ${section.title}`}
                sectionContent={section.contentHtml || ''}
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

