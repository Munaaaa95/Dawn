import { useEffect, useMemo, useState } from "react";
import { Busy, Panel, PhotoInput, Problem, send, stageOf, useRequest } from "./shared.jsx";

const STORE = "dawn.scores";
const load = () => {
  try {
    return JSON.parse(localStorage.getItem(STORE)) || [];
  } catch {
    return [];
  }
};
const today = () => {
  const d = new Date();
  return new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
};
const pct = (v) => `${Math.round(v * 100)}%`;
const nice = (iso) => new Date(`${iso}T12:00`).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
const clamp = (v) => Math.min(0.999, Math.max(0, v));

function Picker({ url, spot, radius, outline, onSpot }) {
  const [size, setSize] = useState(null);
  const nudge = (e) => {
    const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
    if (!step) return;
    e.preventDefault();
    const from = spot || { x: 0.5, y: 0.5 };
    onSpot({ x: clamp(from.x + step[0] * 0.005), y: clamp(from.y + step[1] * 0.005) });
  };
  return (
    <div
      className="picker"
      tabIndex={0}
      role="group"
      aria-label="Tap the mark in your photo, or move the circle with the arrow keys"
      onKeyDown={nudge}
      onClick={(e) => {
        const b = e.currentTarget.getBoundingClientRect();
        onSpot({ x: clamp((e.clientX - b.left) / b.width), y: clamp((e.clientY - b.top) / b.height) });
      }}
    >
      <img src={url} alt="Your photo" onLoad={(e) => setSize([e.target.naturalWidth, e.target.naturalHeight])} />
      {size && spot && (
        <svg viewBox={`0 0 ${size[0]} ${size[1]}`} aria-hidden="true">
          <circle className="ring under" cx={spot.x * size[0]} cy={spot.y * size[1]} r={radius * Math.min(...size)} />
          <circle className="ring" cx={spot.x * size[0]} cy={spot.y * size[1]} r={radius * Math.min(...size)} />
          {outline?.length > 0 && <polygon points={outline.map(([x, y]) => `${x * size[0]},${y * size[1]}`).join(" ")} />}
        </svg>
      )}
    </div>
  );
}

function Chart({ rows }) {
  const W = 560, H = 220, L = 44, R = 16, T = 14, B = 34;
  const times = rows.map((r) => Date.parse(r.date));
  const [t0, t1] = [Math.min(...times), Math.max(...times)];
  const top = Math.max(0.2, Math.ceil(Math.max(...rows.map((r) => r.contrast)) * 10) / 10);
  const x = (t) => (t1 === t0 ? (L + W - R) / 2 : L + 10 + ((t - t0) / (t1 - t0)) * (W - L - R - 20));
  const y = (v) => H - B - (v / top) * (H - T - B);
  return (
    <svg className="chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Darkness of the mark over time. The same numbers are in the list below.">
      {[0, top / 2, top].map((v) => (
        <g key={v}>
          <line x1={L} x2={W - R} y1={y(v)} y2={y(v)} />
          <text x={L - 8} y={y(v) + 4} textAnchor="end">{pct(v)}</text>
        </g>
      ))}
      <polyline points={rows.map((r, i) => `${x(times[i])},${y(r.contrast)}`).join(" ")} />
      {rows.map((r, i) => (
        <circle key={r.id} cx={x(times[i])} cy={y(r.contrast)} r="5"><title>{`${nice(r.date)}: ${pct(r.contrast)}`}</title></circle>
      ))}
      <text x={x(t0)} y={H - 10} textAnchor={t1 === t0 ? "middle" : "start"}>{nice(rows[0].date)}</text>
      {t1 !== t0 && <text x={W - R} y={H - 10} textAnchor="end">{nice(rows.at(-1).date)}</text>}
    </svg>
  );
}

function trendText(t) {
  if (t.direction === "not_enough_photos")
    return ["Keep going", `Add photos from ${t.needed} more ${t.needed === 1 ? "day" : "days"} to see a trend.`];
  const amount = `${Math.abs(Math.round(t.change * 100))}% over ${t.days} days`;
  return {
    fading: ["Looks like it is fading", `About ${amount}, compared with the skin around it.`],
    darkening: ["Looks like it is getting darker", `About ${amount}. If you are using a treatment, ask a doctor or pharmacist about it.`],
    no_clear_change: ["No clear change yet", "Your scores have changed too little, or go up and down too much, to say."],
  }[t.direction];
}

function History({ scores, onDelete }) {
  const marks = useMemo(() => [...new Set(scores.map((s) => s.mark))], [scores]);
  const [chosen, setChosen] = useState(null);
  const mark = marks.includes(chosen) ? chosen : scores.at(-1)?.mark;
  const rows = useMemo(
    () => scores.filter((s) => s.mark === mark).sort((a, b) => a.date.localeCompare(b.date)),
    [scores, mark],
  );
  const [trend, setTrend] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    if (!rows.length) return;
    let live = true;
    setTrend(null);
    setError(null);
    send("track/trend", rows.map(({ date, contrast }) => ({ date, contrast })))
      .then((t) => live && setTrend(t))
      .catch((e) => live && setError(e.message));
    return () => {
      live = false;
    };
  }, [rows]);

  if (!rows.length)
    return (
      <div className="none">
        <h2>No scores yet</h2>
        <p>Measure a mark and save its score. Your progress will build up here.</p>
        <a className="main" href="#/track">Measure a mark</a>
      </div>
    );
  const [title, text] = trend ? trendText(trend) : ["", ""];
  return (
    <div className="progress">
      {marks.length > 1 && (
        <div className="marks" role="group" aria-label="Choose a mark">
          {marks.map((m) => <button key={m} aria-pressed={m === mark} onClick={() => setChosen(m)}>{m}</button>)}
        </div>
      )}
      <div className="progress-grid">
        <section className="record">
          <h2>{mark}</h2>
          <p className="fine">How much darker the mark is than the skin around it</p>
          <Chart rows={rows} />
        </section>
        <section>
          <div aria-live="polite" className="trend">
            <Problem>{error}</Problem>
            {trend && <><h3>{title}</h3><p>{text}</p></>}
          </div>
          <ul className="scores">
            {rows.toReversed().map((r) => (
              <li key={r.id}>
                <span>{nice(r.date)}</span>
                <b>{pct(r.contrast)}</b>
                <button onClick={() => onDelete(r.id)} aria-label={`Delete the score from ${nice(r.date)}`}>Delete</button>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}

export default function Track({ view }) {
  const progress = view === "progress";
  const [file, setFile] = useState(null);
  const [spot, setSpot] = useState(null);
  const [radius, setRadius] = useState(0.04);
  const [scores, setScores] = useState(load);
  const [mark, setMark] = useState(() => load().at(-1)?.mark || "");
  const [date, setDate] = useState(today);
  const request = useRequest();
  const { busy, data, error, run, reset } = request;

  const store = (next) => {
    localStorage.setItem(STORE, JSON.stringify(next));
    setScores(next);
  };
  const change = (set) => (v) => {
    set(v);
    reset();
  };
  const submit = () => {
    const body = new FormData();
    body.append("photo", file);
    body.append("x", spot.x);
    body.append("y", spot.y);
    body.append("radius", radius);
    run("track/score", body);
  };
  const save = (e) => {
    e.preventDefault();
    store([...scores, { id: crypto.randomUUID(), mark: mark.trim(), date, contrast: data.contrast }]);
    setFile(null);
    setSpot(null);
    setDate(today());
    reset();
    window.location.hash = "#/track/progress";
  };

  return (
    <>
      <div className="head">
        <h1>Is this mark fading?</h1>
        <p>Measure a dark mark against the skin around it, then come back every week or so.</p>
      </div>
      <nav className="tabs" aria-label="Mark tracker">
        <a href="#/track" aria-current={progress ? undefined : "page"}>Measure</a>
        <a href="#/track/progress" aria-current={progress ? "page" : undefined}>Progress</a>
      </nav>
      {progress ? (
        <History scores={scores} onDelete={(id) => store(scores.filter((s) => s.id !== id))} />
      ) : (
        <div className="work">
          <div>
            <PhotoInput
              file={file}
              onFile={(f) => {
                change(setFile)(f);
                setSpot(null);
              }}
              label="Show Dawn the mark"
              hint="Close up, with clear skin all around it"
            >
              {(url) => <Picker url={url} spot={spot} radius={radius} outline={data?.outline} onSpot={change(setSpot)} />}
            </PhotoInput>
            {file && (
              <label className="field">
                Circle size
                <span className="fine">{spot ? "The circle should just cover the mark." : "First, tap the mark in your photo."}</span>
                <input type="range" min="0.01" max="0.2" step="0.005" value={radius} onChange={(e) => change(setRadius)(Number(e.target.value))} />
              </label>
            )}
          </div>
          <Panel stage={stageOf(request)}>
            {busy && <Busy>Measuring the mark.</Busy>}
            {data?.status === "ok" && (
              <>
                <p className="lead">Compared with the skin around it, this mark is</p>
                <p className="big">{pct(data.contrast)} <span>darker</span></p>
                <p>Check that the outline sits on the mark. If it does not, tap again or change the circle size.</p>
                <form onSubmit={save}>
                  <label className="field">
                    Name this mark
                    <input required maxLength={40} pattern=".*\S.*" list="marks" placeholder="Left cheek" value={mark} onChange={(e) => setMark(e.target.value)} />
                    <datalist id="marks">{[...new Set(scores.map((s) => s.mark))].map((m) => <option key={m} value={m} />)}</datalist>
                  </label>
                  <label className="field">
                    Date of the photo
                    <input required type="date" max={today()} value={date} onChange={(e) => setDate(e.target.value)} />
                  </label>
                  <button className="main">Save score</button>
                </form>
              </>
            )}
            {data && data.status !== "ok" && (
              <>
                <h2>{data.status === "retake" ? "Please retake the photo" : "No distinct mark here"}</h2>
                <p>{data.status === "retake" ? data.reason : "The spot is too close in colour to the skin around it. Try tapping the darkest part or making the circle smaller."}</p>
              </>
            )}
            {!busy && !data && (
              <>
                <h2>For scores you can compare</h2>
                <ul className="tips">
                  <li>Use the same phone, distance and angle each time.</li>
                  <li>Choose soft, even light. Avoid flash and direct sun.</li>
                  <li>Keep the photo in focus, with bare skin around the mark.</li>
                </ul>
                <Problem>{error}</Problem>
                <button className="main" disabled={!spot} onClick={submit}>Measure mark</button>
                <p className="fine">Your photo is not saved. Scores stay in this browser.</p>
              </>
            )}
          </Panel>
        </div>
      )}
    </>
  );
}
