import type { Note } from '../api';
import { PlusIcon, SunIcon, MoonIcon } from '../icons';
import NoteSidebarItem from './NoteSidebarItem';

interface SidebarProps {
  notes: Note[];
  theme: 'light' | 'dark';
  onNewNote: () => void;
  onNoteClick: (note: Note) => void;
  onToggleTheme: () => void;
  collapsed: boolean;
  onClose: () => void;
}

export default function Sidebar({
  notes,
  theme,
  onNewNote,
  onNoteClick,
  onToggleTheme,
  collapsed,
  onClose,
}: SidebarProps) {
  return (
    <>
      {!collapsed && (
        <div className="sidebar-overlay" onClick={onClose} aria-hidden="true" />
      )}
      <aside className={`sidebar${collapsed ? ' sidebar--collapsed' : ''}`} aria-label="Notes sidebar">
        <div className="sidebar-top">
          <span className="sidebar-brand">comnota</span>
          <button className="btn-new-note" onClick={onNewNote} aria-label="New note">
            <PlusIcon />
            New Note
          </button>
        </div>

        <nav className="sidebar-notes" aria-label="Notes list">
          {notes.length === 0 ? (
            <div className="sidebar-empty">
              <p>No notes yet</p>
              <p className="sidebar-empty-hint">Click + New to get started</p>
            </div>
          ) : (
            notes.map((note) => (
              <NoteSidebarItem key={note.id} note={note} onClick={onNoteClick} />
            ))
          )}
        </nav>

        <div className="sidebar-bottom">
          <button
            className="icon-btn theme-toggle"
            onClick={onToggleTheme}
            aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
          >
            {theme === 'dark' ? <SunIcon /> : <MoonIcon />}
          </button>
        </div>
      </aside>
    </>
  );
}
