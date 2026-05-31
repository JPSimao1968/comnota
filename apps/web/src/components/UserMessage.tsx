interface UserMessageProps {
  text: string;
}

export default function UserMessage({ text }: UserMessageProps) {
  return (
    <div className="msg-row msg-row--user">
      <div className="bubble bubble--user">{text}</div>
    </div>
  );
}
