import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { getQuestions, getTopics, submitAttempt } from "../api";
import { useSpeechRecognition } from "../hooks/useSpeechRecognition";
import type { AttemptResult, Question, ScoringMode } from "../types";

export function scoreClass(score: number): string {
  if (score >= 70) return "score-high";
  if (score >= 40) return "score-mid";
  return "score-low";
}

export function ResultView({
  score,
  scoringMode,
  hitPoints,
  missedPoints,
  feedback,
  modelAnswer,
  answerText,
  header,
  actions,
}: {
  score: number;
  scoringMode: ScoringMode;
  hitPoints: string[];
  missedPoints: string[];
  feedback: string;
  modelAnswer: string;
  answerText?: string;
  header?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <div className="card">
      {header}
      <div className="result-score">
        <div className={`big-score ${scoreClass(score)}`} style={{ background: "none" }}>
          {score}
          <small> / 100</small>
        </div>
        <div className="score-label">
          {scoringMode === "llm" ? "Scored by AI model" : "Scored by rubric"}
        </div>
        {scoringMode === "rubric" && (
          <div>
            <span className="rubric-note">
              Scored by rubric key-point matching (no AI key configured)
            </span>
          </div>
        )}
      </div>

      <div className="points-grid">
        <div className="points-col points-hit">
          <h3>You covered</h3>
          {hitPoints.length > 0 ? (
            <ul>
              {hitPoints.map((p, i) => (
                <li key={i}>{p}</li>
              ))}
            </ul>
          ) : (
            <p className="points-empty">No key points hit this time.</p>
          )}
        </div>
        <div className="points-col points-missed">
          <h3>You missed</h3>
          {missedPoints.length > 0 ? (
            <ul>
              {missedPoints.map((p, i) => (
                <li key={i}>{p}</li>
              ))}
            </ul>
          ) : (
            <p className="points-empty">Nothing missed — full coverage.</p>
          )}
        </div>
      </div>

      {answerText !== undefined && (
        <div className="result-section">
          <h3>Your answer</h3>
          <div className="your-answer">{answerText || "(no answer given)"}</div>
        </div>
      )}

      <div className="result-section">
        <h3>Feedback</h3>
        <p>{feedback}</p>
      </div>

      <div className="result-section">
        <h3>Model answer</h3>
        <div className="model-answer">{modelAnswer}</div>
      </div>

      {actions && <div className="result-actions">{actions}</div>}
    </div>
  );
}

function formatTime(totalSeconds: number): string {
  const m = Math.floor(totalSeconds / 60);
  const s = totalSeconds % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

type Phase = "choose" | "answer" | "result";

export default function Practice() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const topicParam = searchParams.get("topic") ?? "mixed";
  const difficultyParam = searchParams.get("difficulty") ?? "";

  const [topicNames, setTopicNames] = useState<string[]>([]);
  const [questions, setQuestions] = useState<Question[]>([]);
  const [loadingQuestions, setLoadingQuestions] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [phase, setPhase] = useState<Phase>("choose");
  const [current, setCurrent] = useState<Question | null>(null);
  const [answer, setAnswer] = useState("");
  const [seconds, setSeconds] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<AttemptResult | null>(null);

  const isMixed = topicParam === "mixed" || topicParam === "";

  // Text that existed before the current dictation session started.
  const dictationBaseRef = useRef("");
  const handleTranscript = useCallback((transcript: string) => {
    const base = dictationBaseRef.current;
    const sep = base && !base.endsWith(" ") && !base.endsWith("\n") ? " " : "";
    setAnswer(base + sep + transcript);
  }, []);
  const speech = useSpeechRecognition(handleTranscript);

  const handleMicToggle = () => {
    if (speech.listening) {
      speech.stop();
    } else {
      dictationBaseRef.current = answer;
      speech.start();
    }
  };

  // Load topic names for the selector.
  useEffect(() => {
    let cancelled = false;
    getTopics()
      .then((topics) => {
        if (!cancelled) setTopicNames(topics.map((t) => t.topic));
      })
      .catch(() => {
        // Selector falls back to just "Mixed practice".
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // Load questions whenever topic/difficulty change (choose phase only).
  useEffect(() => {
    if (phase !== "choose") return;
    let cancelled = false;
    setLoadingQuestions(true);
    setError(null);
    getQuestions(isMixed ? undefined : topicParam, difficultyParam || undefined)
      .then((qs) => {
        if (!cancelled) setQuestions(qs);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not load questions.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoadingQuestions(false);
      });
    return () => {
      cancelled = true;
    };
  }, [phase, isMixed, topicParam, difficultyParam]);

  // Timer while answering.
  useEffect(() => {
    if (phase !== "answer") return;
    const id = window.setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => window.clearInterval(id);
  }, [phase]);

  const setParam = (key: string, value: string) => {
    const next = new URLSearchParams(searchParams);
    if (value) next.set(key, value);
    else next.delete(key);
    setSearchParams(next, { replace: true });
  };

  const startQuestion = (q: Question) => {
    speech.stop();
    setCurrent(q);
    setAnswer("");
    setSeconds(0);
    setResult(null);
    setError(null);
    setPhase("answer");
  };

  const startRandom = () => {
    if (questions.length === 0) return;
    const q = questions[Math.floor(Math.random() * questions.length)];
    startQuestion(q);
  };

  const onSubmit = async () => {
    if (!current || submitting) return;
    speech.stop();
    setSubmitting(true);
    setError(null);
    try {
      const res = await submitAttempt(current.id, answer, seconds);
      setResult(res);
      setPhase("result");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit your answer.");
    } finally {
      setSubmitting(false);
    }
  };

  const nextQuestion = () => {
    setResult(null);
    setCurrent(null);
    setAnswer("");
    setSeconds(0);
    if (isMixed) {
      // For mixed practice, jump straight to another random question.
      if (questions.length > 0) {
        const pool =
          questions.length > 1 && current
            ? questions.filter((q) => q.id !== current.id)
            : questions;
        startQuestion(pool[Math.floor(Math.random() * pool.length)]);
        return;
      }
    }
    setPhase("choose");
  };

  /* ---------------- Result phase ---------------- */
  if (phase === "result" && result && current) {
    return (
      <div>
        <h1 className="page-title">Your result</h1>
        <p className="page-subtitle">{current.prompt}</p>
        <ResultView
          score={result.score}
          scoringMode={result.scoring_mode}
          hitPoints={result.hit_points}
          missedPoints={result.missed_points}
          feedback={result.feedback}
          modelAnswer={result.model_answer}
          answerText={answer}
          actions={
            <>
              <button type="button" className="btn" onClick={nextQuestion}>
                Next question
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => navigate("/")}
              >
                Back to topics
              </button>
            </>
          }
        />
      </div>
    );
  }

  /* ---------------- Answer phase ---------------- */
  if (phase === "answer" && current) {
    return (
      <div>
        <button
          type="button"
          className="btn btn-ghost"
          onClick={() => {
            speech.stop();
            setPhase("choose");
          }}
        >
          ← Back to questions
        </button>
        <div className="card" style={{ marginTop: 12 }}>
          <div className="question-head">
            <span className="badge">{current.topic}</span>
            <span className={`badge badge-${current.difficulty}`}>
              {current.difficulty}
            </span>
            <span className="timer">{formatTime(seconds)}</span>
          </div>
          <p className="question-prompt">{current.prompt}</p>

          {error && <div className="error-box">{error}</div>}

          <textarea
            className="answer-area"
            placeholder="Type your answer here, or use the microphone to speak it…"
            value={answer}
            onChange={(e) => setAnswer(e.target.value)}
          />

          <div className="answer-actions">
            {speech.supported ? (
              <button
                type="button"
                className={`mic-btn${speech.listening ? " recording" : ""}`}
                onClick={handleMicToggle}
              >
                <span className="mic-dot" />
                {speech.listening ? "Stop recording" : "Speak your answer"}
              </button>
            ) : (
              <>
                <button type="button" className="mic-btn" disabled>
                  <span className="mic-dot" />
                  Speak your answer
                </button>
                <span className="small muted">
                  Voice input isn't supported in this browser — typing works fine.
                </span>
              </>
            )}
            <span style={{ flex: 1 }} />
            <button
              type="button"
              className="btn"
              onClick={onSubmit}
              disabled={submitting || answer.trim().length === 0}
            >
              {submitting ? "Scoring…" : "Submit answer"}
            </button>
          </div>
          {speech.listening && (
            <p className="small muted" style={{ marginTop: 10 }}>
              Listening… your words are being added to the answer above.
            </p>
          )}
        </div>
      </div>
    );
  }

  /* ---------------- Choose phase ---------------- */
  return (
    <div>
      <h1 className="page-title">{isMixed ? "Mixed practice" : `${topicParam} practice`}</h1>
      <p className="page-subtitle">Choose a question, or let one be picked for you.</p>

      <div className="practice-controls">
        <div className="form-group">
          <label htmlFor="topic-select">Topic</label>
          <select
            id="topic-select"
            value={topicParam}
            onChange={(e) => setParam("topic", e.target.value)}
          >
            <option value="mixed">Mixed practice (all topics)</option>
            {topicNames.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
            {!isMixed && !topicNames.includes(topicParam) && (
              <option value={topicParam}>{topicParam}</option>
            )}
          </select>
        </div>
        <div className="form-group">
          <label htmlFor="difficulty-select">Difficulty</label>
          <select
            id="difficulty-select"
            value={difficultyParam}
            onChange={(e) => setParam("difficulty", e.target.value)}
          >
            <option value="">Any</option>
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
          </select>
        </div>
      </div>

      {error && <div className="error-box">{error}</div>}

      {loadingQuestions ? (
        <p className="muted">Loading questions…</p>
      ) : questions.length === 0 ? (
        <div className="card">
          <p style={{ margin: 0 }}>
            No questions match this topic and difficulty. Try a different combination.
          </p>
        </div>
      ) : (
        <>
          <div style={{ marginBottom: 16 }}>
            <button type="button" className="btn" onClick={startRandom}>
              {isMixed ? "Start a random question" : "Pick a random question"}
            </button>
            <span className="small muted" style={{ marginLeft: 12 }}>
              {questions.length} question{questions.length === 1 ? "" : "s"} available
            </span>
          </div>
          <div className="question-list">
            {questions.map((q) => (
              <button
                type="button"
                key={q.id}
                className="question-item"
                onClick={() => startQuestion(q)}
              >
                <span>{q.prompt}</span>
                <span className="badges">
                  {isMixed && <span className="badge badge-gray">{q.topic}</span>}
                  <span className={`badge badge-${q.difficulty}`}>{q.difficulty}</span>
                </span>
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
