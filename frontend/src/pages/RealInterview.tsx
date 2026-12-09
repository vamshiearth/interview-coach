import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  abandonInterview,
  answerInterview,
  listInterviews,
  startInterview,
} from "../api";
import { useSpeechRecognition } from "../hooks/useSpeechRecognition";
import { useSpeechSynthesis } from "../hooks/useSpeechSynthesis";
import type {
  FinalReport,
  InterviewAnswerResult,
  InterviewQuestion,
  InterviewState,
  RoundSummary,
} from "../types";
import { ResultView, scoreClass } from "./Practice";

type Phase = "start" | "question" | "feedback" | "roundSummary" | "final";

interface RoundMeta {
  round_number: number;
  name: string;
  difficulty: string;
  question_count: number;
  blurb: string;
}

const ROUND_META: RoundMeta[] = [
  {
    round_number: 1,
    name: "HR & Introduction",
    difficulty: "Easy",
    question_count: 4,
    blurb: "Introduce yourself, your background, and why this role.",
  },
  {
    round_number: 2,
    name: "Technical Core",
    difficulty: "Medium",
    question_count: 4,
    blurb: "Core concepts from your stack, explained clearly.",
  },
  {
    round_number: 3,
    name: "Technical Deep Dive",
    difficulty: "Hard",
    question_count: 3,
    blurb: "Deeper design, trade-offs, and problem solving.",
  },
  {
    round_number: 4,
    name: "Closing & Offer",
    difficulty: "Easy–Medium",
    question_count: 3,
    blurb: "Questions for them, expectations, and closing strong.",
  },
];

function formatTime(totalSeconds: number): string {
  const m = Math.floor(totalSeconds / 60);
  const s = totalSeconds % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

function SummaryLists({ summary }: { summary: RoundSummary }) {
  return (
    <>
      {summary.strongest_answer && (
        <div className="result-section">
          <h3>Strongest answer</h3>
          <p>
            {summary.strongest_answer.question_prompt}{" "}
            <span className={`score-badge ${scoreClass(summary.strongest_answer.score)}`}>
              {summary.strongest_answer.score}
            </span>
          </p>
        </div>
      )}
      {summary.weakest_point && (
        <div className="result-section">
          <h3>Weakest point</h3>
          <p>{summary.weakest_point}</p>
        </div>
      )}
      <div className="points-grid">
        <div className="points-col points-missed">
          <h3>Mistakes I made</h3>
          {summary.mistakes.length > 0 ? (
            <ul className="summary-list">
              {summary.mistakes.map((m, i) => (
                <li key={i}>{m}</li>
              ))}
            </ul>
          ) : (
            <p className="points-empty">No mistakes flagged this round.</p>
          )}
        </div>
        <div className="points-col points-hit">
          <h3>Improvements to work on</h3>
          {summary.improvements.length > 0 ? (
            <ul className="summary-list summary-list-improve">
              {summary.improvements.map((m, i) => (
                <li key={i}>{m}</li>
              ))}
            </ul>
          ) : (
            <p className="points-empty">Nothing specific — keep it up.</p>
          )}
        </div>
      </div>
    </>
  );
}

export default function RealInterview() {
  const [phase, setPhase] = useState<Phase>("start");
  const [session, setSession] = useState<InterviewState | null>(null);
  const [current, setCurrent] = useState<InterviewQuestion | null>(null);
  const [answer, setAnswer] = useState("");
  const [seconds, setSeconds] = useState(0);
  const [starting, setStarting] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastResult, setLastResult] = useState<InterviewAnswerResult | null>(null);
  const [lastAnswer, setLastAnswer] = useState("");
  const [finalReport, setFinalReport] = useState<FinalReport | null>(null);
  const [hasInProgress, setHasInProgress] = useState(false);

  const tts = useSpeechSynthesis();
  const spokenForRef = useRef<number | null>(null);

  // Dictation merge pattern (same as Practice).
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

  // Note any unfinished session (no resume UI — starting fresh is fine).
  useEffect(() => {
    let cancelled = false;
    listInterviews()
      .then((items) => {
        if (!cancelled) {
          setHasInProgress(items.some((i) => i.status === "in_progress"));
        }
      })
      .catch(() => {
        // Non-critical.
      });
    return () => {
      cancelled = true;
    };
  }, [phase]);

  // Timer while answering.
  useEffect(() => {
    if (phase !== "question") return;
    const id = window.setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => window.clearInterval(id);
  }, [phase, current]);

  // Auto-speak each new question once.
  useEffect(() => {
    if (phase !== "question" || !current) return;
    if (spokenForRef.current === current.id) return;
    spokenForRef.current = current.id;
    tts.speak(current.prompt);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [phase, current]);

  const goToQuestion = useCallback((q: InterviewQuestion) => {
    setCurrent(q);
    setAnswer("");
    setSeconds(0);
    setError(null);
    setPhase("question");
  }, []);

  const resetToStart = useCallback(() => {
    tts.cancel();
    speech.stop();
    setSession(null);
    setCurrent(null);
    setAnswer("");
    setSeconds(0);
    setLastResult(null);
    setLastAnswer("");
    setFinalReport(null);
    setError(null);
    spokenForRef.current = null;
    setPhase("start");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const begin = async (mode: "full" | "single", targetRound?: number) => {
    if (starting) return;
    setStarting(true);
    setError(null);
    try {
      const state = await startInterview(mode, targetRound);
      setSession(state);
      setLastResult(null);
      setFinalReport(null);
      if (state.next_question) {
        spokenForRef.current = null;
        goToQuestion(state.next_question);
      } else {
        setError("The interview started but no first question was returned.");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start the interview.");
    } finally {
      setStarting(false);
    }
  };

  const onSubmit = async () => {
    if (!session || !current || submitting || answer.trim().length === 0) return;
    tts.cancel();
    speech.stop();
    setSubmitting(true);
    setError(null);
    try {
      const res = await answerInterview(session.id, current.id, answer);
      setLastResult(res);
      setLastAnswer(answer);
      if (res.final_report) setFinalReport(res.final_report);
      setPhase("feedback");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit your answer.");
    } finally {
      setSubmitting(false);
    }
  };

  const onEndInterview = async () => {
    tts.cancel();
    speech.stop();
    if (session) {
      try {
        await abandonInterview(session.id);
      } catch {
        // Ending locally regardless.
      }
    }
    resetToStart();
  };

  const onFeedbackContinue = () => {
    if (!lastResult) return;
    if (lastResult.interview_complete) {
      if (lastResult.round_summary) {
        setPhase("roundSummary");
      } else if (lastResult.final_report) {
        setPhase("final");
      } else {
        resetToStart();
      }
      return;
    }
    if (lastResult.round_complete && lastResult.round_summary) {
      setPhase("roundSummary");
      return;
    }
    if (lastResult.next_question) {
      goToQuestion(lastResult.next_question);
    }
  };

  const onRoundSummaryContinue = () => {
    if (!lastResult) {
      resetToStart();
      return;
    }
    if (lastResult.interview_complete) {
      if (finalReport ?? lastResult.final_report) {
        setFinalReport(finalReport ?? lastResult.final_report);
        setPhase("final");
      } else {
        resetToStart();
      }
      return;
    }
    if (lastResult.next_question) {
      goToQuestion(lastResult.next_question);
    } else {
      resetToStart();
    }
  };

  const roundNameFor = (q: InterviewQuestion | null): string => {
    if (!q) return "";
    const fromSession = session?.rounds.find((r) => r.round_number === q.round_number);
    if (fromSession) return fromSession.name;
    const meta = ROUND_META.find((r) => r.round_number === q.round_number);
    return meta ? meta.name : `Round ${q.round_number}`;
  };

  /* ---------------- Final phase ---------------- */
  if (phase === "final" && finalReport) {
    return (
      <div>
        <h1 className="page-title">Interview complete</h1>
        <p className="page-subtitle">
          {finalReport.mode === "single" ? "Round practice report" : "Full interview report"}
        </p>
        <div className="card">
          <div className="result-score">
            <div
              className={`big-score ${scoreClass(finalReport.overall_score)}`}
              style={{ background: "none" }}
            >
              {finalReport.overall_score}
              <small> / 100</small>
            </div>
            <div className="score-label">Overall score</div>
            <p style={{ marginTop: 12 }}>{finalReport.verdict}</p>
          </div>

          <div className="result-section">
            <h3>Round scores</h3>
            {finalReport.rounds.map((r) => (
              <div className="progress-row" key={r.round_number}>
                <div className="progress-row-head">
                  <span className="topic-name">
                    Round {r.round_number}: {r.round_name}
                  </span>
                  <span className={`score-badge ${scoreClass(r.score)}`}>{r.score}</span>
                </div>
                <div className="bar-track">
                  <div className="bar-fill" style={{ width: `${r.score}%` }} />
                </div>
              </div>
            ))}
          </div>

          {finalReport.rounds.map((r) => (
            <div className="result-section" key={`detail-${r.round_number}`}>
              <h3>
                Round {r.round_number}: {r.round_name} — {r.verdict}
              </h3>
              <SummaryLists summary={r} />
            </div>
          ))}

          <div className="result-actions">
            <button type="button" className="btn" onClick={resetToStart}>
              Back to Real Interview
            </button>
            <Link to="/profile" className="btn btn-secondary">
              View profile
            </Link>
          </div>
        </div>
      </div>
    );
  }

  /* ---------------- Round summary phase ---------------- */
  if (phase === "roundSummary" && lastResult?.round_summary) {
    const summary = lastResult.round_summary;
    const isComplete = lastResult.interview_complete;
    return (
      <div>
        <h1 className="page-title">
          Round {summary.round_number} complete
        </h1>
        <p className="page-subtitle">{summary.round_name}</p>
        <div className="card">
          <div className="result-score">
            <div
              className={`big-score ${scoreClass(summary.score)}`}
              style={{ background: "none" }}
            >
              {summary.score}
              <small> / 100</small>
            </div>
            <div className="score-label">
              {summary.questions_answered} question
              {summary.questions_answered === 1 ? "" : "s"} answered
            </div>
            <p style={{ marginTop: 12 }}>{summary.verdict}</p>
          </div>

          <SummaryLists summary={summary} />

          <div className="result-actions">
            {isComplete ? (
              <button type="button" className="btn" onClick={onRoundSummaryContinue}>
                See full report
              </button>
            ) : lastResult.next_question ? (
              <button type="button" className="btn" onClick={onRoundSummaryContinue}>
                Continue to next round
              </button>
            ) : (
              <button type="button" className="btn" onClick={onRoundSummaryContinue}>
                Finish
              </button>
            )}
            <button type="button" className="btn btn-secondary" onClick={resetToStart}>
              Back to Real Interview
            </button>
          </div>
        </div>
      </div>
    );
  }

  /* ---------------- Feedback phase ---------------- */
  if (phase === "feedback" && lastResult) {
    const continueLabel = lastResult.interview_complete
      ? lastResult.round_summary
        ? "See round summary"
        : "See full report"
      : lastResult.round_complete
        ? "See round summary"
        : "Next question";
    return (
      <div>
        <h1 className="page-title">Feedback</h1>
        <p className="page-subtitle">{current?.prompt}</p>
        <ResultView
          score={lastResult.score}
          scoringMode={lastResult.scoring_mode}
          hitPoints={lastResult.hit_points}
          missedPoints={lastResult.missed_points}
          feedback={lastResult.feedback}
          modelAnswer={lastResult.model_answer}
          answerText={lastAnswer}
          actions={
            <>
              <button type="button" className="btn" onClick={onFeedbackContinue}>
                {continueLabel}
              </button>
              <button type="button" className="btn btn-ghost" onClick={onEndInterview}>
                End interview
              </button>
            </>
          }
        />
      </div>
    );
  }

  /* ---------------- Question phase ---------------- */
  if (phase === "question" && current && session) {
    return (
      <div>
        <div className="interview-topbar">
          <button type="button" className="btn btn-ghost" onClick={onEndInterview}>
            End interview
          </button>
        </div>
        <div className="card" style={{ marginTop: 12 }}>
          <div className="question-head">
            <span className="badge">
              Round {current.round_number}: {roundNameFor(current)}
            </span>
            <span className="badge badge-gray">
              {session.mode === "full" ? "Full interview" : "Round practice"}
            </span>
            <span className="badge badge-gray">
              Question {current.question_index} of {current.question_count}
            </span>
            {current.personalized && <span className="badge">Personalized</span>}
            <span className="timer">{formatTime(seconds)}</span>
          </div>
          <p className="question-prompt">{current.prompt}</p>

          <div style={{ marginBottom: 14 }}>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => tts.speak(current.prompt)}
              disabled={!tts.supported}
            >
              🔊 Replay question
            </button>
            {!tts.supported && (
              <span className="small muted" style={{ marginLeft: 10 }}>
                Voice playback isn't supported in this browser — read the question above.
              </span>
            )}
            {tts.speaking && (
              <span className="small muted" style={{ marginLeft: 10 }}>
                Interviewer is speaking…
              </span>
            )}
          </div>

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
              Listening… your words are being added to the answer above. You can edit
              them, or clear the box and record again.
            </p>
          )}
        </div>
      </div>
    );
  }

  /* ---------------- Start phase ---------------- */
  return (
    <div>
      <h1 className="page-title">Real Interview</h1>
      <p className="page-subtitle">
        A spoken mock interview in four rounds. The interviewer reads each question
        aloud and listens to your answer — just like the real thing.
      </p>

      {error && <div className="error-box">{error}</div>}
      {hasInProgress && (
        <div className="callout callout-warn">
          <strong>Unfinished interview</strong>
          You have an interview still in progress. Starting a new one below is fine —
          the old one will be left as-is.
        </div>
      )}

      <div className="round-grid">
        {ROUND_META.map((r) => (
          <div className="card round-card" key={r.round_number}>
            <div className="round-card-head">
              <span className="badge">Round {r.round_number}</span>
              <span className="badge badge-gray">{r.difficulty}</span>
            </div>
            <h3>{r.name}</h3>
            <p className="muted small" style={{ margin: 0 }}>
              {r.blurb}
            </p>
            <p className="small muted" style={{ margin: 0 }}>
              {r.question_count} questions
            </p>
          </div>
        ))}
      </div>

      <div className="card" style={{ marginBottom: 16 }}>
        <h3 style={{ marginTop: 0 }}>Full interview</h3>
        <p className="muted">
          All four rounds back to back, with a round-by-round report and an overall
          score at the end.
        </p>
        <button
          type="button"
          className="btn"
          onClick={() => begin("full")}
          disabled={starting}
        >
          {starting ? "Starting…" : "Start full interview"}
        </button>
      </div>

      <div className="card" style={{ marginBottom: 16 }}>
        <h3 style={{ marginTop: 0 }}>Practice a single round</h3>
        <p className="muted">Short on time? Run just one round.</p>
        <div className="round-buttons">
          {ROUND_META.map((r) => (
            <button
              type="button"
              key={r.round_number}
              className="btn btn-secondary"
              onClick={() => begin("single", r.round_number)}
              disabled={starting}
            >
              Round {r.round_number}: {r.name}
            </button>
          ))}
        </div>
      </div>

      <p className="small muted">
        🎙️ The interviewer speaks questions aloud and listens to your answers — allow
        microphone access when prompted. Typing always works too, and you can edit a
        spoken answer before submitting.
      </p>
    </div>
  );
}
