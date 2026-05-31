export default function TypingIndicator() {
  return (
    <div className="msg-row msg-row--assistant">
      <div className="bubble bubble--assistant typing-indicator" aria-label="Assistant is typing">
        <span className="dot" />
        <span className="dot" />
        <span className="dot" />
      </div>
    </div>
  );
}
