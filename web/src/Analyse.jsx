import { useState } from "react";
import { Busy, Panel, PhotoInput, Problem, SeeSomeone, stageOf, useRequest } from "./shared.jsx";

const NAMES = {
  eczema_dermatitis: ["Eczema or dermatitis", "Often dry, itchy or irritated patches."],
  urticaria: ["Hives (urticaria)", "Often raised, itchy welts that come and go."],
  breakouts: ["Breakouts", "Spots such as acne, or inflamed hair follicles."],
};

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
  const request = useRequest();
  const { busy, data, error, run, reset } = request;
  const change = (f) => {
    setFile(f);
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
        <PhotoInput file={file} onFile={change} label="Show Dawn your skin" hint="A clear close-up, in even light" />
        <Panel stage={stageOf(request)}>
          {busy && <Busy>Looking at your photo. The first one can take a little longer.</Busy>}
          {data && (
            <>
              <Result data={data} />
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
      <SeeSomeone />
    </>
  );
}
