import { useEffect, useState } from 'react';
import { fetchNotes, deleteNote, type Note } from './api';
import NewNoteForm from './components/NewNoteForm';
import NotesList from './components/NotesList';
import ChatPanel from './components/ChatPanel';

export default function App() {
  const [notes, setNotes] = useState<Note[]>([]);

  const refresh = () => {
    fetchNotes()
      .then(setNotes)
      .catch(console.error);
  };

  useEffect(() => {
    refresh();
  }, []);

  const handleDelete = (id: number) => {
    deleteNote(id).then(refresh).catch(console.error);
  };

  return (
    <div className="app">
      <header className="app-header">
        <h1>comnota</h1>
        <p>Write notes, tag them, ask questions.</p>
      </header>
      <main className="app-main">
        <section className="panel panel--new">
          <h2>New Note</h2>
          <NewNoteForm onCreate={refresh} />
        </section>
        <section className="panel panel--list">
          <h2>Notes</h2>
          <NotesList notes={notes} onDelete={handleDelete} />
        </section>
        <section className="panel panel--chat">
          <h2>Chat</h2>
          <ChatPanel />
        </section>
      </main>
    </div>
  );
}
