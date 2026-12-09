import { Link } from "react-router-dom";

const STEPS = [
  {
    title: "1. Practice by topic",
    text: "Pick a topic, answer out loud with your voice, and get rubric scoring on the key points you hit and missed.",
  },
  {
    title: "2. Real Interview",
    text: "Run a full spoken mock interview across 4 rounds — the interviewer reads each question aloud and listens to your answers.",
  },
  {
    title: "3. Profile readiness",
    text: "See your per-round mastery, the mistakes you keep making, and the improvements to work on next — all on your profile.",
  },
];

const ROUNDS = [
  {
    round_number: 1,
    name: "HR & Introduction",
    difficulty: "Easy",
    blurb: "Introduce yourself, your background, and why this role.",
  },
  {
    round_number: 2,
    name: "Technical Core",
    difficulty: "Medium",
    blurb: "Core concepts from your stack, explained clearly.",
  },
  {
    round_number: 3,
    name: "Technical Deep Dive",
    difficulty: "Hard",
    blurb: "Deeper design, trade-offs, and problem solving.",
  },
  {
    round_number: 4,
    name: "Closing & Offer",
    difficulty: "Easy–Medium",
    blurb: "Questions for them, expectations, and closing strong.",
  },
];

const FEATURES = [
  "Voice answers — speak your answer, or type it if you prefer",
  "Questions spoken aloud, like a real interviewer asking them",
  "Rubric scoring with the key points you hit and the ones you missed",
  "Mistakes & improvements after every round, so you know what to fix",
  "Per-round mastery tracked on your profile",
  "Personalized questions generated from your resume",
];

export default function Landing() {
  return (
    <div className="app-shell">
      <header className="nav">
        <div className="nav-inner">
          <Link to="/" className="nav-brand">
            Interview Coach
          </Link>
          <span style={{ flex: 1 }} />
          <div className="landing-nav-actions">
            <Link to="/login" className="btn btn-ghost">
              Log in
            </Link>
            <Link to="/register" className="btn">
              Create account
            </Link>
          </div>
        </div>
      </header>

      <main className="main landing-main">
        <section className="landing-hero">
          <h1>Practice technical interviews out loud — with an AI interviewer that speaks and scores you</h1>
          <p className="landing-subline">
            Interview Coach asks the questions out loud, listens to your spoken
            answers, and scores them against a transparent rubric — so you walk into
            the real interview having already said the answers once.
          </p>
          <div className="landing-cta-row">
            <Link to="/login" className="btn">
              Try the live demo
            </Link>
            <Link to="/register" className="btn btn-secondary">
              Create a free account
            </Link>
          </div>
        </section>

        <section className="landing-section">
          <h2>How it works</h2>
          <div className="landing-steps">
            {STEPS.map((step) => (
              <div className="card" key={step.title}>
                <h3 style={{ marginTop: 0 }}>{step.title}</h3>
                <p className="muted" style={{ marginBottom: 0 }}>
                  {step.text}
                </p>
              </div>
            ))}
          </div>
        </section>

        <section className="landing-section">
          <h2>The 4 rounds</h2>
          <div className="round-grid">
            {ROUNDS.map((r) => (
              <div className="card round-card" key={r.round_number}>
                <div className="round-card-head">
                  <span className="badge">Round {r.round_number}</span>
                  <span className="badge badge-gray">{r.difficulty}</span>
                </div>
                <h3>{r.name}</h3>
                <p className="muted small" style={{ margin: 0 }}>
                  {r.blurb}
                </p>
              </div>
            ))}
          </div>
        </section>

        <section className="landing-section">
          <h2>What you get</h2>
          <div className="card">
            <ul className="landing-features">
              {FEATURES.map((feature) => (
                <li key={feature}>{feature}</li>
              ))}
            </ul>
          </div>
        </section>

        <section className="landing-section">
          <div className="card landing-demo-card">
            <h3 style={{ marginTop: 0 }}>Try the live demo</h3>
            <p className="muted">
              No sign-up needed — log in with the demo account and run a full
              interview:
            </p>
            <div className="demo-hint" style={{ marginTop: 0 }}>
              <strong>Demo account:</strong>
              <br />
              Email: <code>demo@interviewcoach.demo</code>
              <br />
              Password: <code>InterviewCoach@2026</code>
            </div>
            <div style={{ marginTop: 16 }}>
              <Link to="/login" className="btn">
                Log in
              </Link>
            </div>
          </div>
        </section>

        <section className="landing-section landing-notes">
          <h2>Honest notes</h2>
          <p className="small muted">
            Voice input and output use your browser's built-in speech recognition
            and synthesis — no audio is sent to a speech service. Scoring is
            transparent rubric key-point matching unless an AI model key is
            configured, and every result is labeled with which mode scored it. If
            you upload a resume, parsing happens locally with rules-based
            extraction.
          </p>
        </section>
      </main>

      <footer className="footer">
        Interview Coach — practice answers are scored by an AI model when configured,
        otherwise by transparent rubric key-point matching.
      </footer>
    </div>
  );
}
