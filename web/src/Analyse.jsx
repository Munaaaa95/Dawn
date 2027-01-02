import { useEffect, useRef, useState } from "react";
import { Routine } from "./Care.jsx";
import { Busy, Panel, PhotoInput, Problem, SeeSomeone, stageOf, useRequest } from "./shared.jsx";

const NAMES = {
  eczema_dermatitis: ["Eczema or dermatitis", "Often dry, itchy or irritated patches."],
  urticaria: ["Hives (urticaria)", "Often raised, itchy welts that come and go."],
  breakouts: ["Breakouts", "Spots such as acne, or inflamed hair follicles."],
};

/** The photo with the squares that pushed the answer most left bright, and the rest dimmed. */
function Looked({ url, looked, on }) {
  const canvas = useRef(null);
  useEffect(() => {
    if (!looked || !on) return;
    const n = looked.grid.length;
    const c = canvas.current;
    c.width = c.height = n;
    const ctx = c.getContext("2d");
    const px = ctx.createImageData(n, n);
    looked.grid.flat().forEach((v, i) => px.data.set([30, 12, 26, Math.round(200 * (1 - v ** 0.7))], i * 4));
    ctx.putImageData(px, 0, 0);
  }, [looked, on]);
  const [left, top, width, height] = (looked?.box || []).map((v) => `${v * 100}%`);
  return (
    <div className="looked">
      <img src={url} alt={on ? "Your photo, with the areas that mattered most left bright" : "Your photo"} />
      {looked && on && <canvas ref={canvas} style={{ left, top, width, height }} />}
    </div>
  );
}

function Result({ data }) {
  if (data.answer === "not_recognised")
    return (
      <>
        <h2>This does not look like a skin photo</h2>
        <p>It is very different from the photos Dawn learned from. Try a clear close-up of the skin, in focus and in even light.</p>
      </>
    );
  if (data.answer === "unsure")
    return (
      <>
        <h2>Not sure</h2>
        <p>Dawn could not match this photo to eczema, hives or breakouts with enough confidence. It may be something Dawn does not know, so this does not mean nothing is there.</p>
        <p>A closer photo in soft daylight may help.</p>
      </>
    );
  const [name, about] = NAMES[data.answer];
  const tenths = Math.round(data.right_rate * 10);
  return (
    <>
      <p className="lead">Looks most like</p>
      <h2>{name}</h2>
      <p>{about}</p>
      <div className="tenths" role="img" aria-label={`Right about ${tenths} times in 10 in testing`}>
        {Array.from({ length: 10 }, (_, i) => <i key={i} className={i < tenths ? "on" : ""} />)}
      </div>
      <p>
        In testing, this answer was right about <strong>{tenths} times in 10</strong>. Most of the misses were other
        conditions that look similar, so treat it as a starting point for a conversation, not a diagnosis.
      </p>
    </>
  );
}

export default function Analyse() {
  const [file, setFile] = useState(null);
  const [show, setShow] = useState(false);
  const request = useRequest();
  const { busy, data, error, run, reset } = request;
  const change = (f) => {
    setFile(f);
    setShow(false);
    reset();
  };
  const submit = () => {
    const body = new FormData();
    body.append("photo", file);
    run("analyse", body);
  };
  return (
    <>
      <div className="head">
        <h1>What does this look like?</h1>
        <p>Dawn knows only eczema or dermatitis, hives and breakouts. Anything else may be missed or mislabelled.</p>
      </div>
      <div className="work">
        <PhotoInput file={file} onFile={change} label="Show Dawn your skin" hint="A clear close-up, in even light">
          {(url) => <Looked url={url} looked={data?.looked} on={show} />}
        </PhotoInput>
        <Panel stage={stageOf(request)}>
          {busy && <Busy>Looking at your photo. The first one can take a little longer.</Busy>}
          {data && (
            <>
              <Result data={data} />
              {data.looked && (
                <>
                  <label className="check">
                    <input type="checkbox" checked={show} onChange={(e) => setShow(e.target.checked)} />
                    <span>Show what Dawn looked at</span>
                  </label>
                  {show && <p className="fine">The bright areas counted most. Dawn sees only the middle square of a photo, so the edges are dark. It is a rough guide. If they are off the skin you are asking about, do not trust the answer.</p>}
                </>
              )}
              <button className="second" onClick={() => change(null)}>Check another photo</button>
            </>
          )}
          {!busy && !data && (
            <>
              <h2>For a useful answer</h2>
              <ul className="tips">
                <li>Fill most of the photo with the area you are asking about.</li>
                <li>Use soft daylight, without flash.</li>
                <li>Keep it sharp, and leave out your face if you can.</li>
              </ul>
              <Problem>{error}</Problem>
              <button className="main" disabled={!file} onClick={submit}>Analyse photo</button>
              <p className="fine">Your photo is checked by this app and is not saved.</p>
            </>
          )}
        </Panel>
      </div>
      {data && data.answer !== "not_recognised" && (
        <section className="next">
          {data.answer !== "unsure" && <p className="note">Dawn may have named the wrong thing. These steps are gentle, but if this does not sound like your skin, <a href="#/care">choose another concern</a>.</p>}
          <Routine concern={data.answer === "unsure" ? "basics" : data.answer} />
        </section>
      )}
      <SeeSomeone />
    </>
  );
}
