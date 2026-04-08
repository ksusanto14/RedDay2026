import { useEffect, useRef, useState } from "react";
import { ChatInput } from "./ChatInput.tsx";
import { ChatMessage } from "./ChatMessage.tsx";

interface Message {
  role: "user" | "assistant";
  content: string;
}

interface OnboardingChatProps {
  sessionId: string;
  accessToken: string;
  onComplete: () => void;
}

export function OnboardingChat({
  sessionId,
  accessToken,
  onComplete,
}: OnboardingChatProps) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(false);
  const [turn, setTurn] = useState(0);
  const bottomRef = useRef<HTMLDivElement>(null);

  // Auto-start the interview
  useEffect(() => {
    if (messages.length === 0) {
      sendIntent("start_onboarding", "Hello, I'd like to start learning!");
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Auto-scroll
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const sendIntent = async (intent: string, content: string) => {
    setLoading(true);

    // Add user message
    if (content) {
      setMessages((prev) => [...prev, { role: "user", content }]);
    }

    try {
      const res = await fetch(`/api/v1/sessions/${sessionId}/messages`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${accessToken}`,
        },
        body: JSON.stringify({ content, intent }),
      });
      const data = await res.json();

      if (data.reasoning) {
        setMessages((prev) => [
          ...prev,
          { role: "assistant", content: data.reasoning },
        ]);
      }

      setTurn((t) => t + 1);

      if (data.state === "PLANNING" || data.state === "CURRICULUM_COMPLETE") {
        onComplete();
      }
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: "Something went wrong. Please try again.",
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleSend = (text: string) => {
    // After first turn, send as onboarding conversation
    const intent =
      turn >= 3 ? "onboarding_complete" : "start_onboarding";
    sendIntent(intent, text);
  };

  return (
    <div
      style={{
        maxWidth: 640,
        margin: "0 auto",
        display: "flex",
        flexDirection: "column",
        height: "calc(100vh - 120px)",
      }}
    >
      {/* Header */}
      <div style={{ padding: "16px 0", borderBottom: "1px solid #1e293b" }}>
        <h2 style={{ fontSize: 20, fontWeight: 600 }}>Onboarding Interview</h2>
        <p style={{ color: "#94a3b8", fontSize: 13, marginTop: 4 }}>
          Step {Math.min(turn + 1, 10)} of ~10 &middot; Tell us about your
          background
        </p>
      </div>

      {/* Messages */}
      <div
        style={{
          flex: 1,
          overflowY: "auto",
          padding: "16px 0",
        }}
      >
        {messages.map((msg, i) => (
          <ChatMessage key={i} role={msg.role} content={msg.content} />
        ))}
        {loading && (
          <div style={{ color: "#64748b", padding: 8, fontSize: 13 }}>
            ACE is thinking...
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <ChatInput
        onSend={handleSend}
        disabled={loading}
        placeholder="Describe your experience..."
      />
    </div>
  );
}
