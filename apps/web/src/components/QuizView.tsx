import { useState } from "react";

interface Question {
  id: string;
  prompt: string;
  type: string;
  options: string[];
}

interface QuizViewProps {
  questions: Question[];
  onSubmit: (answers: { question_id: string; selected_answer: string }[]) => void;
  loading?: boolean;
}

export function QuizView({ questions, onSubmit, loading }: QuizViewProps) {
  const [currentIdx, setCurrentIdx] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>({});

  const current = questions[currentIdx];
  const allAnswered = questions.every((q) => answers[q.id]);

  const selectAnswer = (questionId: string, answer: string) => {
    setAnswers((prev) => ({ ...prev, [questionId]: answer }));
  };

  const handleSubmit = () => {
    const formatted = questions.map((q) => ({
      question_id: q.id,
      selected_answer: answers[q.id] || "",
    }));
    onSubmit(formatted);
  };

  return (
    <div style={{ maxWidth: 640, margin: "40px auto", padding: "0 24px" }}>
      {/* Progress */}
      <div style={{ marginBottom: 24 }}>
        <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 8, fontSize: 14, color: "#94a3b8" }}>
          <span>Question {currentIdx + 1} of {questions.length}</span>
          <span>{Object.keys(answers).length}/{questions.length} answered</span>
        </div>
        <div style={{ height: 4, background: "#1e293b", borderRadius: 2 }}>
          <div
            style={{
              height: "100%",
              width: `${((currentIdx + 1) / questions.length) * 100}%`,
              background: "#3b82f6",
              borderRadius: 2,
              transition: "width 0.3s",
            }}
          />
        </div>
      </div>

      {/* Question */}
      <div style={{ background: "#1e293b", borderRadius: 12, padding: 24, marginBottom: 24 }}>
        <p style={{ fontSize: 17, fontWeight: 500, lineHeight: 1.6, marginBottom: 20 }}>
          {current.prompt}
        </p>

        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          {current.options.map((opt, i) => {
            const selected = answers[current.id] === opt;
            return (
              <button
                key={i}
                onClick={() => selectAnswer(current.id, opt)}
                style={{
                  padding: "12px 16px",
                  borderRadius: 8,
                  border: selected ? "2px solid #3b82f6" : "1px solid #334155",
                  background: selected ? "#1e3a5f" : "transparent",
                  color: "#e2e8f0",
                  textAlign: "left",
                  cursor: "pointer",
                  fontSize: 14,
                }}
              >
                {String.fromCharCode(65 + i)}. {opt}
              </button>
            );
          })}
        </div>
      </div>

      {/* Navigation */}
      <div style={{ display: "flex", justifyContent: "space-between" }}>
        <button
          onClick={() => setCurrentIdx(Math.max(0, currentIdx - 1))}
          disabled={currentIdx === 0}
          style={{
            padding: "8px 20px", borderRadius: 6, border: "1px solid #475569",
            background: "transparent", color: "#94a3b8", cursor: currentIdx === 0 ? "not-allowed" : "pointer",
          }}
        >
          Previous
        </button>

        {currentIdx < questions.length - 1 ? (
          <button
            onClick={() => setCurrentIdx(currentIdx + 1)}
            style={{
              padding: "8px 20px", borderRadius: 6, border: "none",
              background: "#334155", color: "#e2e8f0", cursor: "pointer",
            }}
          >
            Next
          </button>
        ) : (
          <button
            onClick={handleSubmit}
            disabled={!allAnswered || loading}
            style={{
              padding: "8px 24px", borderRadius: 6, border: "none",
              background: allAnswered && !loading ? "#3b82f6" : "#334155",
              color: "#fff", fontWeight: 600, cursor: allAnswered ? "pointer" : "not-allowed",
            }}
          >
            {loading ? "Grading..." : "Submit Quiz"}
          </button>
        )}
      </div>
    </div>
  );
}
