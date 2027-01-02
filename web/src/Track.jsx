import { useEffect, useState } from "react";
import Progress, { pct } from "./Progress.jsx";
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

export default function Track({ view, account, onAccount }) {
  const progress = view === "progress";
  const [file, setFile] = useState(null);
  const [spot, setSpot] = useState(null);
  const [radius, setRadius] = useState(0.04);
  const [local, setLocal] = useState(load); // scores kept in this browser
  const [mine, setMine] = useState(null); // scores and photos kept in the account
  const [keep, setKeep] = useState(true);
  const [saving, setSaving] = useState(false);
  const [problem, setProblem] = useState(null);
  const scores = (account ? mine : local) || [];
  const [mark, setMark] = useState(() => load().at(-1)?.mark || "");
  const [date, setDate] = useState(today);
  const request = useRequest();
  const { busy, data, error, run, reset } = request;

  const store = (next) => {
    localStorage.setItem(STORE, JSON.stringify(next));
    setLocal(next);
  };
  const fail = (e) => {
    if (e.status === 401) onAccount(null); // signed out somewhere else, or after 30 days
    setProblem(e.message);
  };
  const refresh = () => send("entries", null, "GET").then(setMine);
  useEffect(() => {
    setMine(null);
    if (account) refresh().catch(fail);
  }, [account]);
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
  // adds scores without photos and says how many were new
  const add = async (found) => {
    if (account) {
      const { added } = await send("entries/scores", found);
      await refresh();
      return added;
    }
    const key = (s) => `${s.date} ${s.contrast.toFixed(6)} ${s.mark}`;
    const have = new Set(local.map(key));
    const fresh = found.filter((s) => !have.has(key(s)) && have.add(key(s)));
    store([...local, ...fresh.map((s) => ({ ...s, id: crypto.randomUUID() }))]);
    return fresh.length;
  };
  const remove = async (id) => {
    if (!account) return store(local.filter((s) => s.id !== id));
    setProblem(null);
    try {
      await send(`entries/${id}`, null, "DELETE");
      await refresh();
    } catch (e) {
      fail(e);
    }
  };
  const move = async () => {
    setProblem(null);
    try {
      await add(local.map(({ mark, date, contrast }) => ({ mark, date, contrast })));
      store([]);
    } catch (e) {
      fail(e);
    }
  };
  const save = async (e) => {
    e.preventDefault();
    setSaving(true);
    setProblem(null);
    try {
      if (account && keep) {
        const body = new FormData();
        Object.entries({ photo: file, ...spot, radius, mark: mark.trim(), date }).forEach(([k, v]) => body.append(k, v));
        await send("entries", body);
        await refresh();
      } else if (account) await add([{ mark: mark.trim(), date, contrast: data.contrast }]);
      else store([...local, { id: crypto.randomUUID(), mark: mark.trim(), date, contrast: data.contrast }]);
    } catch (e) {
      return fail(e);
    } finally {
      setSaving(false);
    }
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
      {account !== undefined && (
        <p className="who">
          {account ? <>Signed in as <strong>{account}</strong>. <a href="#/account">Your account</a></> : <><a href="#/account">Sign in</a> to keep your photos and compare them over time.</>}
        </p>
      )}
      <Problem>{problem}</Problem>
      {account && local.length > 0 && (
        <div className="note move">
          <p>This browser has {local.length} {local.length === 1 ? "score" : "scores"} saved without an account.</p>
          <button className="second" onClick={move}>Move to my account</button>
        </div>
      )}
      {progress ? (
        account === undefined || (account && !mine) ? null : <Progress scores={scores} signedIn={!!account} onDelete={remove} onRestore={add} />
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
                  {account && (
                    <label className="check field">
                      <input type="checkbox" checked={keep} onChange={(e) => setKeep(e.target.checked)} />
                      <span>Keep this photo in my account, so I can compare it later</span>
                    </label>
                  )}
                  <button className="main" disabled={saving}>{saving ? "Saving" : account && keep ? "Save photo and score" : "Save score"}</button>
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
                <p className="fine">{account ? "Nothing is saved until you choose to save it." : "Your photo is not saved. Scores stay in this browser."}</p>
              </>
            )}
          </Panel>
        </div>
      )}
    </>
  );
}
