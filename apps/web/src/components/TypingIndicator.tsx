interface TypingIndicatorProps {
  /** When true, renders just the dots without the outer bubble wrapper (for use inside AssistantMessage). */
  inline?: boolean;
}

export default function TypingIndicator({ inline = false }: TypingIndicatorProps) {
  const dots = (
    <div className="typing-indicator" aria-label="Assistant is typing">
      <span className="dot" />
      <span className="dot" />
      <span className="dot" />
    </div>
  );

  if (inline) {
    return dots;
  }

  return (
    <div className="msg-row msg-row--assistant">
      <div className="bubble bubble--assistant">
        {dots}
      </div>
    </div>
  );
}
