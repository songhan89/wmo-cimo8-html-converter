import React, { useState, useEffect } from 'react';
import { HashRouter as Router, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import Sidebar from './components/Sidebar';
import ContentReader from './components/ContentReader';

function Layout({ data }) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [expandedVolumes, setExpandedVolumes] = useState({});
  const location = useLocation();

  // Close sidebar on route change (mobile)
  useEffect(() => {
    setSidebarOpen(false);
  }, [location]);

  const toggleVolume = (volId) => {
    setExpandedVolumes(prev => ({ ...prev, [volId]: !prev[volId] }));
  };

  const expandVolume = (volId) => {
    const isExpanding = !expandedVolumes[volId];
    setExpandedVolumes(prev => ({ ...prev, [volId]: isExpanding }));
    if (isExpanding) {
      setSidebarOpen(true); // Open sidebar if it was closed (mobile)
    }
  };

  return (
    <div className="app-container">
      <Sidebar
        data={data}
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        expandedVolumes={expandedVolumes}
        onToggleVolume={toggleVolume}
      />

      <main className="main-content">
        <button
          className="menu-toggle"
          onClick={() => setSidebarOpen(!sidebarOpen)}
          aria-label="Toggle Menu"
        >
          ☰
        </button>

        <div className="content-container">
          <Routes>
            <Route path="/read/:volId/:chapId" element={<ContentReader data={data} />} />
            <Route path="/" element={<Home data={data} onExpandVolume={expandVolume} />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </div>
      </main>
    </div>
  );
}

function Home({ data, onExpandVolume }) {
  return (
    <div className="home-page">
      <h1>Unofficial WMO CIMO Guide 8 (HTML)</h1>
      <p>
        Welcome to the digital reader for the <strong>Guide to Meteorological Instruments and Methods of Observation</strong> (WMO-No. 8).
      </p>

      <p style={{ color: '#666' }}>
        Use the sidebar to navigate through the five volumes. Expand each volume to see chapters and sections.
      </p>

      <div style={{ marginTop: '2rem' }}>
        <h3>Volumes</h3>
        <p style={{ fontSize: '0.9rem', color: '#888', marginBottom: '1rem' }}>Click a volume to explore its contents in the sidebar</p>
        <div style={{ display: 'grid', gap: '1rem', marginTop: '1rem' }}>
          {data.map(v => (
            <div
              key={v.volumeId}
              onClick={() => onExpandVolume(v.volumeId)}
              style={{
                padding: '1rem 1.25rem',
                background: 'var(--ifm-background-surface-color)',
                borderRadius: '8px',
                borderLeft: '4px solid var(--ifm-color-primary)',
                cursor: 'pointer'
              }}
              className="volume-card"
            >
              <strong style={{ color: 'var(--ifm-color-primary)' }}>Volume {v.volumeNum}</strong>
              <div style={{ marginTop: '0.25rem' }}>{v.volumeTitle}</div>
              <div style={{ fontSize: '0.85em', color: '#888', marginTop: '0.25rem' }}>
                {v.chapters.length} chapters, {v.chapters.reduce((sum, c) => sum + c.sections.length, 0)} sections
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function App() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    import('./data/cimo_guide.json')
      .then((module) => {
        setData(module.default || module);
        setLoading(false);
      })
      .catch((err) => {
        console.error("Failed to load guide data:", err);
        setLoading(false);
      });
  }, []);

  if (loading) {
    return (
      <div style={{
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'center',
        height: '100vh',
        color: '#2e8555'
      }}>
        <h2>Loading Guide Content...</h2>
      </div>
    );
  }

  if (!data) {
    return (
      <div style={{ padding: '2rem', textAlign: 'center' }}>
        <h1>Data not found</h1>
        <p>Please run the data processing script to generate <code>src/data/cimo_guide.json</code>.</p>
      </div>
    );
  }

  return (
    <Router>
      <Layout data={data} />
    </Router>
  );
}

export default App;
