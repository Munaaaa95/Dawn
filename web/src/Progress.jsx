import { useEffect, useMemo, useRef, useState } from "react";
import { Routine } from "./Care.jsx";
import { Problem, send } from "./shared.jsx";

export const pct = (v) => `${Math.round(v * 100)}%`;
const nice = (iso) => new Date(`${iso}T12:00`).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
const photoUrl = (r) => `/api/entries/${r.id}/photo`;
const CAMERA = 0.2; // smaller changes could be the camera; the same limit as MIN_CHANGE in tracker.py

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

/** How far the mark has faded since its first photo: 0% is the first score, 100% matches the skin around it. */
function FadeBar({ rows }) {
  const days = new Set(rows.map((r) => r.date)).size;
  if (days < 2)
    return (
      <div className="fade-bar">
        <h3>Your first score is saved</h3>
        <p>Add a photo from another day to start your progress bar.</p>
      </div>
    );
  const change = 1 - rows.at(-1).contrast / rows[0].contrast;
  const faded = Math.max(0, change);
  const small = Math.abs(change) < CAMERA;
  const title = small ? "About the same so far" : change > 0 ? `${pct(change)} faded` : `${pct(-change)} darker than at the start`;
  return (
    <div className="fade-bar">
      <h3>{title}</h3>
      <div className="bar" role="progressbar" aria-label="Faded since the first photo" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(faded * 100)}>
        <i className={small ? "small" : ""} style={{ width: pct(faded) }} />
        <b style={{ left: pct(CAMERA) }} />
      </div>
      <div className="ends" aria-hidden="true"><span>First photo</span><span>Matches your skin</span></div>
      <p className="fine">
        {small
          ? `The score moved by ${pct(Math.abs(change))}. Changes under ${pct(CAMERA)}, the line on the bar, can come from the camera or the light.`
          : "Compares your first and latest scores. One odd photo can move it, so look at the trend too."}
      </p>
    </div>
  );
}

/** The photo cropped around the mark. Both sides use the circle drawn when measuring, so the mark keeps its scale. */
function CloseUp({ row, zoom }) {
  const [size, setSize] = useState(null);
  const [gone, setGone] = useState(false);
  let style = { opacity: 0 };
  if (size) {
    const [w, h] = size;
    const side = Math.min(w, h, 2 * zoom * row.radius * Math.min(w, h));
    const from = (at, full) => Math.min(Math.max(at * full - side / 2, 0), full - side);
    style = { width: `${(w / side) * 100}%`, left: `${(-from(row.x, w) / side) * 100}%`, top: `${(-from(row.y, h) / side) * 100}%` };
  }
  return (
    <div className="close-up">
      {gone ? <p>This photo could not be opened.</p> : (
        <img src={photoUrl(row)} alt={`The mark on ${nice(row.date)}`} style={style} onError={() => setGone(true)}
          onLoad={(e) => setSize([e.target.naturalWidth, e.target.naturalHeight])} />
      )}
    </div>
  );
}

function Compare({ rows }) {
  const shots = rows.filter((r) => r.photo);
  const [pair, setPair] = useState([null, null]);
  const [zoom, setZoom] = useState(3);
  if (shots.length < 2)
    return (
      <section className="compare">
        <h2>Compare photos</h2>
        <p>{shots.length ? "Save one more photo of this mark to see them side by side." : "Save two photos of this mark to see them side by side."}</p>
      </section>
    );
  const chosen = [shots.find((r) => r.id === pair[0]) || shots[0], shots.find((r) => r.id === pair[1]) || shots.at(-1)];
  return (
    <section className="compare">
      <h2>Compare photos</h2>
      <div className="pair">
        {chosen.map((row, i) => (
          <div key={i}>
            <CloseUp key={row.id} row={row} zoom={zoom} />
            <label>
              <span>{i ? "After" : "Before"}: {pct(row.contrast)} darker</span>
              <select value={row.id} onChange={(e) => setPair(i ? [chosen[0].id, e.target.value] : [e.target.value, chosen[1].id])}>
                {shots.map((r) => <option key={r.id} value={r.id}>{nice(r.date)}</option>)}
              </select>
            </label>
          </div>
        ))}
      </div>
      <label className="field">
        Show more of the photo
        <input type="range" min="2" max="14" step="0.5" value={zoom} onChange={(e) => setZoom(Number(e.target.value))} />
      </label>
      <p className="fine">Light and camera settings change how dark a mark looks in a photo. The score allows for the light; your eye may not.</p>
    </section>
  );
}

/** Scores kept only in this browser can be saved to a file and brought back. */
function Backup({ scores, onRestore }) {
  const input = useRef(null);
  const [message, setMessage] = useState(null);
  const [error, setError] = useState(null);
  const save = () => {
    const file = new Blob([JSON.stringify({ dawn: 1, scores: scores.map(({ mark, date, contrast }) => ({ mark, date, contrast })) }, null, 1)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(file);
    a.download = "dawn-scores.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  const restore = async (file) => {
    setMessage(null);
    setError(null);
    try {
      let found;
      try {
        found = JSON.parse(await file.text()).scores;
      } catch {
        found = null;
      }
      const good = (s) => typeof s?.mark === "string" && s.mark.trim() && s.mark.trim().length <= 40 && /^\d{4}-\d{2}-\d{2}$/.test(s.date)
        && !Number.isNaN(Date.parse(s.date)) && s.contrast > 0 && s.contrast < 1;
      if (!Array.isArray(found) || !found.every(good)) throw new Error("That is not a Dawn backup. Choose the dawn-scores.json file.");
      const added = await onRestore(found.map(({ mark, date, contrast }) => ({ mark: mark.trim(), date, contrast })));
      setMessage(added ? `${added} ${added === 1 ? "score" : "scores"} added.` : "You already have all of those scores.");
    } catch (e) {
      setError(e.message);
    }
  };
  return (
    <div className="backup">
      <div className="row">
        {scores.length > 0 && <button className="second" onClick={save}>Back up scores</button>}
        <button className="second" onClick={() => input.current.click()}>Restore a backup</button>
        <input ref={input} type="file" accept="application/json,.json" hidden onChange={(e) => { if (e.target.files[0]) restore(e.target.files[0]); e.target.value = ""; }} />
      </div>
      <div aria-live="polite">{message && <p>{message}</p>}</div>
      <Problem>{error}</Problem>
    </div>
  );
}

export default function Progress({ scores, signedIn, onDelete, onRestore }) {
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

  const [title, text] = trend ? trendText(trend) : ["", ""];
  const remove = (r) => {
    if (!r.photo || window.confirm(`Delete the photo and score from ${nice(r.date)}? This cannot be undone.`)) onDelete(r.id);
  };
  const shown = rows.length > 0 && (
    <div className="progress">
      {marks.length > 1 && (
        <div className="marks" role="group" aria-label="Choose a mark">
          {marks.map((m) => <button key={m} aria-pressed={m === mark} onClick={() => setChosen(m)}>{m}</button>)}
        </div>
      )}
      <FadeBar rows={rows} />
      {signedIn ? <Compare key={mark} rows={rows} /> : (
        <p className="note"><a href="#/account">Sign in</a> to keep your photos too, and compare them side by side.</p>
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
                {r.photo ? <CloseUp row={r} zoom={2.5} /> : <i />}
                <span>{nice(r.date)}</span>
                <b>{pct(r.contrast)}</b>
                <button onClick={() => remove(r)} aria-label={`Delete the ${r.photo ? "photo and score" : "score"} from ${nice(r.date)}`}>Delete</button>
              </li>
            ))}
          </ul>
        </section>
      </div>
      <details className="next">
        <summary>What could help this mark fade</summary>
        <Routine concern="marks" />
      </details>
    </div>
  );
  // the backup buttons keep their place whether or not there are scores, so their message is not lost
  return (
    <>
      {shown || (
        <div className="none">
          <h2>No scores yet</h2>
          <p>Measure a mark and save its score. Your progress will build up here.</p>
          <a className="main" href="#/track">Measure a mark</a>
        </div>
      )}
      <Backup scores={scores} onRestore={onRestore} />
    </>
  );
}
