import React, { useState, useEffect, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkMath from 'remark-math';
import remarkGfm from 'remark-gfm';
import rehypeKatex from 'rehype-katex';
import 'katex/dist/katex.min.css';

const ChatModal = ({ isOpen, onClose, guideData }) => {
    const [messages, setMessages] = useState([]);
    const [inputMessage, setInputMessage] = useState('');
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');
    const messagesEndRef = useRef(null);

    // Scroll to bottom when messages change
    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }, [messages]);

    // Prepare context from guide data
    const prepareContext = () => {
        if (!guideData || guideData.length === 0) return '';

        let context = 'You are an expert assistant for the WMO CIMO Guide 8 (Guide to Meteorological Instruments and Methods of Observation).\n\n';
        context += 'Here is the complete structure and content of the guide:\n\n';

        guideData.forEach(volume => {
            context += `## Volume ${volume.volumeNum}: ${volume.volumeTitle}\n`;
            volume.chapters.forEach(chapter => {
                context += `### Chapter ${chapter.chapterNum}: ${chapter.chapterTitle}\n`;
                chapter.sections.forEach(section => {
                    context += `#### Section ${section.sectionId}: ${section.title}\n`;
                    // Include a snippet of content (first 500 chars to keep context manageable)
                    const cleanContent = section.contentHtml
                        ?.replace(/<[^>]*>/g, ' ')
                        .replace(/\s+/g, ' ')
                        .trim()
                        .slice(0, 500);
                    if (cleanContent) {
                        context += `${cleanContent}...\n\n`;
                    }
                });
            });
        });

        return context;
    };

    const sendMessage = async () => {
        if (!inputMessage.trim()) return;

        const userMessage = { role: 'user', content: inputMessage };
        setMessages(prev => [...prev, userMessage]);
        setInputMessage('');
        setLoading(true);
        setError('');

        const apiKey = import.meta.env.VITE_GEMINI_API_KEY;
        if (!apiKey) {
            setError('API key not configured. Please set VITE_GEMINI_API_KEY in .env file.');
            setLoading(false);
            return;
        }

        try {
            // Build conversation history for API
            const contents = [];

            // Add system context as first user message if this is the first message
            if (messages.length === 0) {
                const context = prepareContext();
                contents.push({
                    role: 'user',
                    parts: [{ text: context }]
                });
                contents.push({
                    role: 'model',
                    parts: [{ text: 'I understand. I am ready to answer questions about the WMO CIMO Guide 8.' }]
                });
            }

            // Add conversation history
            messages.forEach(msg => {
                contents.push({
                    role: msg.role === 'user' ? 'user' : 'model',
                    parts: [{ text: msg.content }]
                });
            });

            // Add current user message
            contents.push({
                role: 'user',
                parts: [{ text: inputMessage }]
            });

            const response = await fetch(
                `https://generativelanguage.googleapis.com/v1beta/models/gemini-3-flash-preview:generateContent?key=${apiKey}`,
                {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        contents: contents,
                        generationConfig: {
                            temperature: 0.7,
                            topP: 0.95,
                            topK: 40,
                            maxOutputTokens: 8192,
                        }
                    })
                }
            );

            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.error?.message || 'Failed to get response');
            }

            const data = await response.json();
            const aiResponse = data.candidates?.[0]?.content?.parts?.[0]?.text || 'No response generated';

            setMessages(prev => [...prev, { role: 'assistant', content: aiResponse }]);
        } catch (err) {
            setError(err.message || 'Failed to send message');
        } finally {
            setLoading(false);
        }
    };

    const handleKeyPress = (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    };

    if (!isOpen) return null;

    return (
        <div className="chat-modal-overlay" onClick={onClose}>
            <div className="chat-modal" onClick={(e) => e.stopPropagation()}>
                <div className="chat-modal-header">
                    <h3>💬 Chat with CIMO Guide AI</h3>
                    <button className="chat-close-btn" onClick={onClose}>×</button>
                </div>

                <div className="chat-messages">
                    {messages.length === 0 && (
                        <div className="chat-welcome">
                            <p>👋 Hello! I'm your WMO CIMO Guide 8 assistant.</p>
                            <p>Ask me anything about meteorological instruments and observation methods!</p>
                        </div>
                    )}

                    {messages.map((msg, idx) => (
                        <div key={idx} className={`chat-message ${msg.role}`}>
                            <div className="chat-message-content">
                                <ReactMarkdown
                                    remarkPlugins={[remarkMath, remarkGfm]}
                                    rehypePlugins={[rehypeKatex]}
                                >
                                    {msg.content}
                                </ReactMarkdown>
                            </div>
                        </div>
                    ))}

                    {loading && (
                        <div className="chat-message assistant">
                            <div className="chat-message-content">
                                <span className="chat-loading">Thinking...</span>
                            </div>
                        </div>
                    )}

                    {error && <div className="chat-error">⚠️ {error}</div>}
                    <div ref={messagesEndRef} />
                </div>

                <div className="chat-input-container">
                    <textarea
                        className="chat-input"
                        placeholder="Ask about instruments, measurements, or procedures..."
                        value={inputMessage}
                        onChange={(e) => setInputMessage(e.target.value)}
                        onKeyPress={handleKeyPress}
                        disabled={loading}
                        rows={2}
                    />
                    <button
                        className="chat-send-btn"
                        onClick={sendMessage}
                        disabled={loading || !inputMessage.trim()}
                    >
                        Send
                    </button>
                </div>
            </div>
        </div>
    );
};

export default ChatModal;
