import type { Note } from '../api';

interface NoteSidebarItemProps {
  note: Note;
  onClick: (note: Note) => void;
}

function snippet(text: string, max = 60): string {
  return text.length <= max ? text : text.slice(0, max) + '…';
}

export default function NoteSidebarItem({ note, onClick }: NoteSidebarItemProps) {
  return (
    <button
      className="note-sidebar-item"
      onClick={() => onClick(note)}
      aria-label={`Open note: ${note.title}`}
    >
      <span className="note-sidebar-title">{note.title}</span>
      <span className="note-sidebar-snippet">{snippet(note.body)}</span>
    </button>
  );
}
