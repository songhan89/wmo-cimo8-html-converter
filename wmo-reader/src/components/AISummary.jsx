import React, { useState, useEffect } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkMath from 'remark-math';
import remarkGfm from 'remark-gfm';
import rehypeKatex from 'rehype-katex';
import 'katex/dist/katex.min.css'; // Import KaTeX CSS for equation styling

const MODELS = [
    { id: 'models/gemini-3-flash-preview', name: 'Gemini 3.0 Flash' },
    { id: 'models/gemma-3-27b-it', name: 'Gemma 3 27B' }
];

const DEFAULT_PROMPT = `

The content is poorly formatted. 

Your task is to reformat the content to make it well formatted. Do not change the content.

Keep the image layout unchanged and continue to reference it.

Ignore things like literature references.

-----

The content is as followed:

{sectionTitle}

{sectionContent}



`;

const AISummary = ({ sectionTitle, sectionContent, cacheKey }) => {
    const [isOpen, setIsOpen] = useState(false);
    const [selectedModel, setSelectedModel] = useState(MODELS[0].id);
    const [summary, setSummary] = useState('');
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');

    // Reset summary and check cache when content or model changes
    useEffect(() => {
        setLoading(false);
        setError('');

        // Check cache
        if (cacheKey) {
            const storageKey = `wmo_ai_summary_${cacheKey}_${selectedModel}`;
            const cached = localStorage.getItem(storageKey);
            if (cached) {
                setSummary(cached);
            } else {
                setSummary('');
            }
        }
    }, [sectionContent, sectionTitle, cacheKey, selectedModel]);

    // Reset panel state only when section changes (navigation), not when model changes
    useEffect(() => {
        setIsOpen(false);
    }, [sectionContent, sectionTitle]);

    const generateSummary = async () => {
        setLoading(true);
        setError('');
        setSummary('');

        const apiKey = import.meta.env.VITE_GEMINI_API_KEY;
        if (!apiKey) {
            setError('API key not configured. Please set VITE_GEMINI_API_KEY in .env file.');
            setLoading(false);
            return;
        }

        const cleanContent = sectionContent
            .replace(/<[^>]*>/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, 15000);

        const prompt = DEFAULT_PROMPT
            .replace('{sectionTitle}', sectionTitle)
            .replace('{sectionContent}', cleanContent);

        try {
            const response = await fetch(
                `https://generativelanguage.googleapis.com/v1beta/${selectedModel}:generateContent?key=${apiKey}`,
                {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        contents: [{ parts: [{ text: prompt }] }],
                        generationConfig: {
                            temperature: 0,
                            topP: 0.95,
                            topK: 40,
                            maxOutputTokens: 15000,
                        }
                    })
                }
            );

            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.error?.message || 'Failed to generate summary');
            }

            const data = await response.json();
            const generatedText = data.candidates?.[0]?.content?.parts?.[0]?.text || 'No response generated';
            setSummary(generatedText);

            // Save to cache
            if (cacheKey) {
                localStorage.setItem(`wmo_ai_summary_${cacheKey}_${selectedModel}`, generatedText);
            }
        } catch (err) {
            setError(err.message || 'Failed to generate AI summary');
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="ai-summary-container">
            <button className="ai-summary-toggle" onClick={() => setIsOpen(!isOpen)}>
                🤖 Click to view reformatted content by AI
                <span className="toggle-icon">{isOpen ? '▼' : '▶'}</span>
            </button>

            {isOpen && (
                <div className="ai-summary-panel">
                    <div className="ai-controls">
                        <label htmlFor="model-select">Model:</label>
                        <select
                            id="model-select"
                            value={selectedModel}
                            onChange={(e) => setSelectedModel(e.target.value)}
                            disabled={loading}
                        >
                            {MODELS.map(model => (
                                <option key={model.id} value={model.id}>{model.name}</option>
                            ))}
                        </select>

                        <button className="generate-btn" onClick={generateSummary} disabled={loading}>
                            {loading ? 'Generating...' : 'Generate Content'}
                        </button>
                    </div>

                    {error && <div className="ai-error">⚠️ {error}</div>}
                    {loading && <div className="ai-loading"><span>Analyzing content with AI...</span></div>}

                    {summary && (
                        <div className="ai-response">
                            <div className="ai-response-content">
                                <ReactMarkdown
                                    remarkPlugins={[remarkMath, remarkGfm]}
                                    rehypePlugins={[rehypeKatex]}
                                >
                                    {summary}
                                </ReactMarkdown>
                            </div>
                        </div>
                    )}
                </div>
            )}
        </div>
    );
};

export default AISummary;
