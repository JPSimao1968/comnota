import { useEffect, useRef, useState } from 'react';
import type { Note } from '../api';
import { createNote, deleteNote } from '../api';
import { TrashIcon, CloseIcon } from '../icons';

type ModalMode = 'read' | 'create';

interface NoteModalProps {
  mode: ModalMode;
  note?: Note;
  onClose: () => void;
  onSaved: () => void;
  onDeleted: () => void;
}

function relativeTime(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return 'just now';
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  if (days < 30) return `${days}d ago`;
  return new Date(iso).toLocaleDateString();
}

export default function NoteModal({ mode, note, onClose, onSaved, onDeleted }: NoteModalProps) {
  const [title, setTitle] = useState('');
  const [body, setBody] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const backdropRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    document.addEventListener('keydown', handleKey);
    return () => document.removeEventListener('keydown', handleKey);
  }, [onClose]);

  const handleBackdropClick = (e: React.MouseEvent<HTMLDivElement>) => {
    if (e.target === backdropRef.current) onClose();
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !body.trim()) return;
    setSubmitting(true);
    setError(null);
    try {
      await createNote(title.trim(), body.trim());
      onSaved();
    } catch {
      setError('Failed to create note. Is the API running?');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async () => {
    if (!note) return;
    if (!confirm(`Delete "${note.title}"? This cannot be undone.`)) return;
    try {
      await deleteNote(note.id);
      onDeleted();
    } catch {
      setError('Failed to delete note.');
    }
  };

  return (
    <div
      className="modal-backdrop"
      ref={backdropRef}
      onClick={handleBackdropClick}
      role="dialog"
      aria-modal="true"
      aria-label={mode === 'create' ? 'New note' : note?.title}
    >
      <div className="modal-panel">
        <div className="modal-header">
          <span className="modal-title-label">
            {mode === 'create' ? 'New note' : ''}
          </span>
          <button className="icon-btn" onClick={onClose} aria-label="Close modal">
            <CloseIcon />
          </button>
        </div>

        {mode === 'create' ? (
          <form onSubmit={handleSave} className="modal-form">
            <input
              className="modal-input"
              type="text"
              placeholder="Title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              disabled={submitting}
              required
              autoFocus
            />
            <textarea
              className="modal-textarea"
              placeholder="Write your note here…"
              value={body}
              onChange={(e) => setBody(e.target.value)}
              rows={6}
              disabled={submitting}
              required
            />
            {error && <p className="modal-error">{error}</p>}
            <div className="modal-actions">
              <button
                type="button"
                className="btn-secondary"
                onClick={onClose}
                disabled={submitting}
              >
                Cancel
              </button>
              <button
                type="submit"
                className="btn-primary"
                disabled={submitting || !title.trim() || !body.trim()}
              >
                {submitting ? 'Saving…' : 'Save'}
              </button>
            </div>
          </form>
        ) : note ? (
          <div className="modal-read">
            <h2 className="modal-note-title">{note.title}</h2>
            <p className="modal-note-time">{relativeTime(note.created_at)}</p>
            <p className="modal-note-body">{note.body}</p>
            {note.tags.length > 0 && (
              <div className="modal-note-tags">
                {note.tags.map((tag) => (
                  <span key={tag} className="chip">{tag}</span>
                ))}
              </div>
            )}
            {error && <p className="modal-error">{error}</p>}
            <div className="modal-actions">
              <button
                type="button"
                className="btn-danger"
                onClick={handleDelete}
              >
                <TrashIcon /> Delete
              </button>
              <button
                type="button"
                className="btn-secondary"
                onClick={onClose}
              >
                Close
              </button>
            </div>
          </div>
        ) : null}
      </div>
    </div>
  );
}
