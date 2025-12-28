import React, { useState, useMemo } from 'react';
import { NavLink } from 'react-router-dom';
import Fuse from 'fuse.js';

const Sidebar = ({ data, isOpen, onClose }) => {
    const [searchQuery, setSearchQuery] = useState('');
    const [expandedVolumes, setExpandedVolumes] = useState({});
    const [expandedChapters, setExpandedChapters] = useState({});

    // Setup Fuse.js for search - flatten all sections
    const fuse = useMemo(() => {
        if (!data) return null;
        const flatSections = [];
        data.forEach(vol => {
            vol.chapters.forEach(chap => {
                chap.sections.forEach(sec => {
                    flatSections.push({
                        volId: vol.volumeId,
                        volTitle: vol.volumeTitle,
                        chapterTitle: chap.chapterTitle,
                        ...sec
                    });
                });
            });
        });

        return new Fuse(flatSections, {
            keys: ['title', 'content', 'volTitle', 'chapterTitle'],
            threshold: 0.3,
            ignoreLocation: true
        });
    }, [data]);

    const searchResults = useMemo(() => {
        if (!searchQuery || !fuse) return null;
        return fuse.search(searchQuery).slice(0, 20).map(result => result.item);
    }, [searchQuery, fuse]);

    const isSearching = !!searchQuery;

    const toggleVolume = (volId) => {
        setExpandedVolumes(prev => ({ ...prev, [volId]: !prev[volId] }));
    };

    const toggleChapter = (key) => {
        setExpandedChapters(prev => ({ ...prev, [key]: !prev[key] }));
    };

    return (
        <aside className={`sidebar ${isOpen ? 'open' : ''}`}>
            <h2>WMO CIMO Guide 8</h2>

            <div className="search-container">
                <input
                    type="text"
                    className="search-input"
                    placeholder="Search guide..."
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                />
            </div>

            <nav>
                {isSearching ? (
                    <div className="search-results">
                        {searchResults.length === 0 ? (
                            <p>No results found.</p>
                        ) : (
                            searchResults.map((item, idx) => (
                                <NavLink
                                    key={`${item.id}-${idx}`}
                                    to={`/read/${item.volId}/${item.id}`}
                                    className="chapter-link"
                                    onClick={onClose}
                                >
                                    <small style={{ display: 'block', opacity: 0.6, fontSize: '0.75em' }}>
                                        {item.volTitle} › {item.chapterTitle}
                                    </small>
                                    <span style={{ fontWeight: 500 }}>{item.sectionId}</span> {item.title}
                                </NavLink>
                            ))
                        )}
                    </div>
                ) : (
                    data.map((volume) => (
                        <div key={volume.volumeId} className="volume-section">
                            <div
                                className="volume-title"
                                onClick={() => toggleVolume(volume.volumeId)}
                                style={{ cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.5rem' }}
                            >
                                <span style={{ fontSize: '0.8em', opacity: 0.7 }}>
                                    {expandedVolumes[volume.volumeId] ? '▼' : '▶'}
                                </span>
                                <span>Vol. {volume.volumeNum}: {volume.volumeTitle}</span>
                            </div>

                            {expandedVolumes[volume.volumeId] && (
                                <div className="chapters-container" style={{ paddingLeft: '0.5rem' }}>
                                    {volume.chapters.map((chapter) => {
                                        const chapterKey = `${volume.volumeId}-${chapter.chapterNum}`;
                                        return (
                                            <div key={chapterKey} className="chapter-group">
                                                <div
                                                    className="chapter-title"
                                                    onClick={() => toggleChapter(chapterKey)}
                                                    style={{
                                                        cursor: 'pointer',
                                                        padding: '0.4rem 0.25rem',
                                                        fontSize: '0.85em',
                                                        fontWeight: 600,
                                                        color: 'var(--ifm-color-primary)',
                                                        display: 'flex',
                                                        alignItems: 'center',
                                                        gap: '0.4rem'
                                                    }}
                                                >
                                                    <span style={{ fontSize: '0.7em', opacity: 0.7 }}>
                                                        {expandedChapters[chapterKey] ? '▼' : '▶'}
                                                    </span>
                                                    {chapter.chapterTitle}
                                                </div>

                                                {expandedChapters[chapterKey] && (
                                                    <div className="sections-container" style={{ paddingLeft: '0.75rem' }}>
                                                        {chapter.sections.map((section) => (
                                                            <NavLink
                                                                key={section.id}
                                                                to={`/read/${volume.volumeId}/${section.id}`}
                                                                className={({ isActive }) => `chapter-link ${isActive ? 'active' : ''}`}
                                                                onClick={onClose}
                                                                title={section.title}
                                                            >
                                                                <span style={{ opacity: 0.6, marginRight: '0.3rem' }}>{section.sectionId}</span>
                                                                {section.title.length > 30 ? section.title.substring(0, 30) + '...' : section.title}
                                                            </NavLink>
                                                        ))}
                                                    </div>
                                                )}
                                            </div>
                                        );
                                    })}
                                </div>
                            )}
                        </div>
                    ))
                )}
            </nav>
        </aside>
    );
};

export default Sidebar;
