import { useState } from 'react';
import { chat, type ChatResponse } from '../api';

export default function ChatPanel() {
  const [question, setQuestion] = useState('');
  const [response, setResponse] = useState<ChatResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim()) return;

    setLoading(true);
    setError(null);
    setResponse(null);

    try {
      const result = await chat(question.trim());
      setResponse(result);
    } catch {
      setError('Failed to get a response. Is the API running?');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="chat-panel">
      <form className="chat-form" onSubmit={handleSubmit}>
        <label className="form-label" htmlFor="chat-question">
          Ask a question
        </label>
        <input
          id="chat-question"
          className="form-input"
          type="text"
          placeholder="e.g. What are my Python tips?"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          disabled={loading}
          required
        />
        <button
          className="btn btn--primary"
          type="submit"
          disabled={loading || !question.trim()}
        >
          {loading ? 'Thinking…' : 'Ask'}
        </button>
      </form>

      {loading && <p className="chat-loading">Loading…</p>}

      {error && <p className="form-error">{error}</p>}

      {response && (
        <div className="chat-response">
          <p className="chat-answer">{response.answer}</p>
          {response.context_note_ids.length > 0 && (
            <p className="chat-context">
              Based on notes:{' '}
              {response.context_note_ids.map((id) => (
                <span key={id} className="tag">
                  #{id}
                </span>
              ))}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
