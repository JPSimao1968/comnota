import { useEffect, useState, useCallback } from 'react';
import { fetchNotes, chatStream, type Note } from './api';
import { getTheme, setTheme, toggleTheme } from './theme';
import Sidebar from './components/Sidebar';
import ChatThread from './components/ChatThread';
import ChatComposer from './components/ChatComposer';
import NoteModal from './components/NoteModal';
import { MenuIcon } from './icons';

export type Message =
  | { id: string; role: 'user'; text: string }
  | { id: string; role: 'assistant'; text: string; contextNoteIds: number[]; status: 'done' | 'error' | 'streaming' };

type ModalState =
  | { open: false }
  | { open: true; mode: 'create' }
  | { open: true; mode: 'read'; note: Note };

function uid(): string {
  return Math.random().toString(36).slice(2);
}

export default function App() {
  const [notes, setNotes] = useState<Note[]>([]);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [modal, setModal] = useState<ModalState>({ open: false });
  const [theme, setThemeState] = useState<'light' | 'dark'>(() => getTheme());
  const [sidebarOpen, setSidebarOpen] = useState(true);

  // Apply theme on mount and update
  useEffect(() => {
    setTheme(theme);
  }, [theme]);

  const refresh = useCallback(() => {
    fetchNotes()
      .then(setNotes)
      .catch(console.error);
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const handleToggleTheme = () => {
    const next = toggleTheme();
    setThemeState(next);
  };

  const handleSampleClick = (text: string) => {
    handleSubmit(text);
  };

  const handleSubmit = async (textArg?: string) => {
    const trimmed = (textArg ?? input).trim();
    if (!trimmed || loading) return;

    const userMsg: Message = { id: uid(), role: 'user', text: trimmed };
    setMessages((prev) => [...prev, userMsg]);
    setInput('');
    setLoading(true);

    const assistantId = uid();
    const placeholder: Message = {
      id: assistantId,
      role: 'assistant',
      text: '',
      contextNoteIds: [],
      status: 'streaming',
    };
    setMessages((prev) => [...prev, placeholder]);

    try {
      await chatStream(trimmed, (event) => {
        if (event.type === 'context') {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId && m.role === 'assistant'
                ? { ...m, contextNoteIds: event.context_note_ids }
                : m,
            ),
          );
        } else if (event.type === 'token') {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId && m.role === 'assistant'
                ? { ...m, text: m.text + event.text }
                : m,
            ),
          );
        } else if (event.type === 'done') {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId && m.role === 'assistant'
                ? { ...m, status: 'done' }
                : m,
            ),
          );
        } else if (event.type === 'error') {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId && m.role === 'assistant'
                ? { ...m, text: event.message, status: 'error' }
                : m,
            ),
          );
        }
      });
    } catch {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantId && m.role === 'assistant'
            ? {
                ...m,
                text: 'Failed to get a response. Is the API running?',
                status: 'error',
              }
            : m,
        ),
      );
    } finally {
      setLoading(false);
    }
  };

  const openNote = (note: Note) => setModal({ open: true, mode: 'read', note });
  const openNewNote = () => setModal({ open: true, mode: 'create' });
  const closeModal = () => setModal({ open: false });

  const handleSaved = () => {
    closeModal();
    refresh();
  };

  const handleDeleted = () => {
    closeModal();
    refresh();
  };

  return (
    <div className="layout">
      <Sidebar
        notes={notes}
        theme={theme}
        onNewNote={openNewNote}
        onNoteClick={openNote}
        onToggleTheme={handleToggleTheme}
        collapsed={!sidebarOpen}
        onClose={() => setSidebarOpen(false)}
      />

      <main className="canvas">
        <div className="canvas-topbar">
          <button
            className="icon-btn hamburger"
            onClick={() => setSidebarOpen((v) => !v)}
            aria-label={sidebarOpen ? 'Close sidebar' : 'Open sidebar'}
          >
            <MenuIcon />
          </button>
        </div>

        <ChatThread
          messages={messages}
          notes={notes}
          loading={loading}
          onCitationClick={openNote}
          onSampleClick={handleSampleClick}
        />

        <ChatComposer
          value={input}
          onChange={setInput}
          onSubmit={handleSubmit}
          disabled={loading}
        />
      </main>

      {modal.open && modal.mode === 'create' && (
        <NoteModal
          mode="create"
          onClose={closeModal}
          onSaved={handleSaved}
          onDeleted={handleDeleted}
        />
      )}
      {modal.open && modal.mode === 'read' && (
        <NoteModal
          mode="read"
          note={modal.note}
          onClose={closeModal}
          onSaved={handleSaved}
          onDeleted={handleDeleted}
        />
      )}
    </div>
  );
}
