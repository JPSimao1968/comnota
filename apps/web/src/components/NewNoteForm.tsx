import { useState } from 'react';
import { createNote } from '../api';

interface NewNoteFormProps {
  onCreate: () => void;
}

export default function NewNoteForm({ onCreate }: NewNoteFormProps) {
  const [title, setTitle] = useState('');
  const [body, setBody] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !body.trim()) return;

    setSubmitting(true);
    setError(null);

    try {
      await createNote(title.trim(), body.trim());
      setTitle('');
      setBody('');
      onCreate();
    } catch {
      setError('Failed to create note. Is the API running?');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form className="note-form" onSubmit={handleSubmit}>
      <label className="form-label" htmlFor="note-title">
        Title
      </label>
      <input
        id="note-title"
        className="form-input"
        type="text"
        placeholder="Note title"
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        disabled={submitting}
        required
      />
      <label className="form-label" htmlFor="note-body">
        Body
      </label>
      <textarea
        id="note-body"
        className="form-textarea"
        placeholder="Write your note here. Use #hashtags to tag it."
        value={body}
        onChange={(e) => setBody(e.target.value)}
        rows={5}
        disabled={submitting}
        required
      />
      {error && <p className="form-error">{error}</p>}
      <button
        className="btn btn--primary"
        type="submit"
        disabled={submitting || !title.trim() || !body.trim()}
      >
        {submitting ? 'Saving…' : 'Save Note'}
      </button>
    </form>
  );
}
