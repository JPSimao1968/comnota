import type { Note } from '../api';

interface NotesListProps {
  notes: Note[];
  onDelete: (id: number) => void;
}

function truncate(text: string, max = 140): string {
  return text.length <= max ? text : text.slice(0, max) + '…';
}

export default function NotesList({ notes, onDelete }: NotesListProps) {
  if (notes.length === 0) {
    return <p className="notes-empty">No notes yet. Create one!</p>;
  }

  return (
    <ul className="notes-list">
      {notes.map((note) => (
        <li key={note.id} className="note-item">
          <div className="note-header">
            <strong className="note-title">{note.title}</strong>
            <button
              className="btn btn--danger btn--sm"
              onClick={() => onDelete(note.id)}
              aria-label={`Delete note: ${note.title}`}
            >
              Delete
            </button>
          </div>
          <p className="note-body">{truncate(note.body)}</p>
          {note.tags.length > 0 && (
            <div className="note-tags">
              {note.tags.map((tag) => (
                <span key={tag} className="tag">
                  #{tag}
                </span>
              ))}
            </div>
          )}
        </li>
      ))}
    </ul>
  );
}
