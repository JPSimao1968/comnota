import type { Note } from '../api';
import TypingIndicator from './TypingIndicator';

interface AssistantMessageProps {
  text: string;
  contextNoteIds: number[];
  status: 'done' | 'error' | 'streaming';
  notes: Note[];
  onCitationClick: (note: Note) => void;
}

export default function AssistantMessage({
  text,
  contextNoteIds,
  status,
  notes,
  onCitationClick,
}: AssistantMessageProps) {
  const cited = contextNoteIds
    .map((id) => notes.find((n) => n.id === id))
    .filter((n): n is Note => n !== undefined);

  return (
    <div className="msg-row msg-row--assistant">
      <div className={`bubble bubble--assistant${status === 'error' ? ' bubble--error' : ''}`}>
        {status === 'streaming' && text === '' ? (
          <TypingIndicator inline />
        ) : (
          <p className="msg-text">{text}</p>
        )}
        {cited.length > 0 && (
          <div className="citations">
            <span className="citations-label">Based on:</span>
            {cited.map((n) => (
              <button
                key={n.id}
                className="chip chip--citation"
                onClick={() => onCitationClick(n)}
                aria-label={`Open note: ${n.title}`}
              >
                {n.title}
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
