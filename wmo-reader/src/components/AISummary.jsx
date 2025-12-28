import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkMath from 'remark-math';
import remarkGfm from 'remark-gfm';
import rehypeKatex from 'rehype-katex';
import 'katex/dist/katex.min.css'; // Import KaTeX CSS for equation styling

const MODELS = [
    { id: 'models/gemini-3-flash-preview', name: 'Gemini 3.0 Flash' },
    { id: 'models/gemma-3-27b-it', name: 'Gemma 3 27B' }
];

const DEFAULT_PROMPT = `You are an expert in meteorological instrumentation and the WMO CIMO Guide 8. 

The content is not well layout. 

Please help to make the content nicely presented, keep the content unchanged but rewrite it in a better layout. For equation, please use MathJax to render it.

Ignore things like literature references.

At the top of the content, add a summary of the content.

At the bottom of the content, add a list of key points.

----

The content is as followed:

{sectionTitle}

{sectionContent}



`;

const AISummary = ({ sectionTitle, sectionContent }) => {
    const [isOpen, setIsOpen] = useState(false);
    const [selectedModel, setSelectedModel] = useState(MODELS[0].id);
    const [promptTemplate, setPromptTemplate] = useState(DEFAULT_PROMPT);
    const [showPromptEditor, setShowPromptEditor] = useState(false);
    const [summary, setSummary] = useState('');
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');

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

        const prompt = promptTemplate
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
                            maxOutputTokens: 8192,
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
        } catch (err) {
            setError(err.message || 'Failed to generate AI summary');
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="ai-summary-container">
            <button className="ai-summary-toggle" onClick={() => setIsOpen(!isOpen)}>
                🤖 AI Content Generation (for reformatting purpose)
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

                        <button onClick={() => setShowPromptEditor(!showPromptEditor)} disabled={loading}>
                            {showPromptEditor ? 'Hide Prompt' : 'Edit Prompt'}
                        </button>

                        <button className="generate-btn" onClick={generateSummary} disabled={loading}>
                            {loading ? 'Generating...' : 'Generate Content'}
                        </button>
                    </div>

                    {showPromptEditor && (
                        <div className="prompt-editor" style={{ marginTop: '10px' }}>
                            <textarea
                                style={{ width: '100%', minHeight: '150px', padding: '8px' }}
                                value={promptTemplate}
                                onChange={(e) => setPromptTemplate(e.target.value)}
                                disabled={loading}
                            />
                            <small>Use <code>{'{sectionTitle}'}</code> and <code>{'{sectionContent}'}</code> as placeholders.</small>
                        </div>
                    )}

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
