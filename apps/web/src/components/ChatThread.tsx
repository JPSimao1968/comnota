import { useEffect, useRef } from 'react';
import type { Note } from '../api';
import type { Message } from '../App';
import UserMessage from './UserMessage';
import AssistantMessage from './AssistantMessage';
import TypingIndicator from './TypingIndicator';
import ChatEmptyState from './ChatEmptyState';

interface ChatThreadProps {
  messages: Message[];
  notes: Note[];
  loading: boolean;
  onCitationClick: (note: Note) => void;
  onSampleClick: (text: string) => void;
}

export default function ChatThread({
  messages,
  notes,
  loading,
  onCitationClick,
  onSampleClick,
}: ChatThreadProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  if (messages.length === 0 && !loading) {
    return (
      <div className="thread thread--empty">
        <ChatEmptyState onSampleClick={onSampleClick} />
      </div>
    );
  }

  // Determine if we're in a streaming state (last assistant msg is streaming
  // with no text yet) — in that case the streaming bubble itself shows the
  // indicator, so we don't also show the standalone TypingIndicator.
  const lastMsg = messages.length > 0 ? messages[messages.length - 1] : null;
  const streamingInProgress =
    lastMsg?.role === 'assistant' &&
    (lastMsg as Extract<typeof lastMsg, { role: 'assistant' }>).status === 'streaming';

  return (
    <div className="thread" role="log" aria-live="polite" aria-label="Chat conversation">
      {messages.map((msg) => {
        if (msg.role === 'user') {
          return <UserMessage key={msg.id} text={msg.text} />;
        }
        return (
          <AssistantMessage
            key={msg.id}
            text={msg.text}
            contextNoteIds={msg.contextNoteIds}
            status={msg.status}
            notes={notes}
            onCitationClick={onCitationClick}
          />
        );
      })}
      {loading && !streamingInProgress && <TypingIndicator />}
      <div ref={bottomRef} />
    </div>
  );
}
