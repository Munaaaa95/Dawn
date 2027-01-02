import { useState } from "react";
import Camera from "./Camera.jsx";
import { AfterProduct, AVOID } from "./Care.jsx";
import { Busy, Panel, PhotoInput, Problem, stageOf, useRequest } from "./shared.jsx";

const TITLES = {
  flagged: "Flagged ingredient found",
  no_flags_found: "No listed flagged ingredient found",
  unreadable: "Some of the list could not be read",
  no_ingredient_list: "No ingredient list in this photo",
};
const TEXT = {
  no_flags_found: "This does not mean the product is safe. Dawn checks for only a few substances, and labels can leave things out.",
  unreadable: "Please retake the photo: flat, in focus, with the whole list in view.",
  no_ingredient_list: "Please photograph the side of the pack that lists the ingredients.",
};

function Result({ data }) {
  return (
    <>
      <h2 className={data.status === "flagged" ? "alarm" : ""}>{TITLES[data.status]}</h2>
      {TEXT[data.status] && <p>{TEXT[data.status]}</p>}
      {data.hits.length > 0 && (
        <ul className="hits">
          {data.hits.map((h) => (
            <li key={h.flag}>
              <h3>{h.flag}</h3>
              <span className="tier">{h.tier === "advisory" ? "Advised against" : "Prohibited"}</span>
              <p>{h.reason}.</p>
              <p className="fine">Read as “{h.found}”. <a href={h.source} target="_blank" rel="noreferrer">See the source</a></p>
            </li>
          ))}
        </ul>
      )}
      {data.hits.length > 0 && <AfterProduct hits={data.hits} />}
      {data.avoid.length > 0 && (
        <div className="note">
          <h3>On your avoid list</h3>
          <ul>
            {[...new Set(data.avoid.map((a) => a.avoid))].map((name) => (
              <li key={name}>
                {name}: found {data.avoid.filter((a) => a.avoid === name).map((a) => `“${a.found}”`).join(", ")}
              </li>
            ))}
          </ul>
        </div>
      )}
      {[...data.packaging, ...data.notes].length > 0 && (
        <div className="note">
          <h3>Worth checking</h3>
          <ul>{[...data.packaging, ...data.notes].map((n) => <li key={n}>{n}</li>)}</ul>
        </div>
      )}
      {data.status === "no_flags_found" && <p><a href="#/care">See which routine suits your skin</a>, and whether this kind of product fits it.</p>}
      <details>
        <summary>See the text Dawn read</summary>
        <p className="read">{data.text || "Nothing"}</p>
      </details>
    </>
  );
}

export default function Product() {
  const [file, setFile] = useState(null);
  const [pack, setPack] = useState([]);
  const [packCamera, setPackCamera] = useState(false);
  const [avoid, setAvoid] = useState(() => localStorage.getItem(AVOID) || "");
  const [offline, setOffline] = useState(false);
  const request = useRequest();
  const { busy, data, error, run, reset } = request;

  const addPack = (files) => {
    setPack([...pack, ...files].slice(0, 4));
    setPackCamera(false);
    reset();
  };
  const restart = () => {
    setFile(null);
    setPack([]);
    reset();
  };
  const submit = () => {
    setPackCamera(false);
    localStorage.setItem(AVOID, avoid);
    const body = new FormData();
    body.append("photo", file);
    pack.forEach((p) => body.append("package", p));
    body.append("avoid", avoid);
    body.append("offline", offline);
    run("ingredients", body);
  };

  return (
    <>
      <div className="head">
        <h1>What is in this product?</h1>
        <p>Dawn looks for mercury, hydroquinone, strong steroids and other banned substances, plus anything you want to avoid.</p>
      </div>
      <div className="work">
        <PhotoInput
          file={file}
          onFile={(f) => {
            setFile(f);
            reset();
          }}
          label="Show Dawn the ingredient list"
          hint="Hold it flat and get close enough to read"
          mirror={false}
        />
        <Panel stage={stageOf(request)}>
          {busy && <Busy>Reading the label. This can take up to a minute when the reader is busy.</Busy>}
          {data && (
            <>
              <Result data={data} />
              <div className="row">
                <button className="second" onClick={restart}>Check another product</button>
                <button className="second" onClick={reset}>Change details</button>
              </div>
            </>
          )}
          {!busy && !data && (
            <>
              <label className="field">
                Ingredients you avoid
                <input value={avoid} maxLength={500} placeholder="fragrance, lanolin" onChange={(e) => setAvoid(e.target.value)} />
              </label>
              <div className="field" role="group" aria-label="Rest of the pack">
                Rest of the pack (optional)
                <span className="fine">Adds a check for a NAFDAC number and safety wording. Up to 4 photos.</span>
                {packCamera ? (
                  <Camera mirror={false} onPhoto={(f) => addPack([f])} onClose={() => setPackCamera(false)} />
                ) : (
                  pack.length < 4 && (
                    <div className="actions left">
                      <input
                        id="pack"
                        className="hidden-input"
                        type="file"
                        multiple
                        accept="image/jpeg,image/png,image/webp"
                        onChange={(e) => {
                          addPack([...e.target.files]);
                          e.target.value = "";
                        }}
                      />
                      <label htmlFor="pack" className="pick">Upload photos</label>
                      <button type="button" className="pick" onClick={() => setPackCamera(true)}>Use camera</button>
                    </div>
                  )
                )}
                {pack.length > 0 && (
                  <span className="fine" role="status">
                    {pack.length} of 4 added.{" "}
                    <button type="button" className="text" onClick={() => { setPack([]); reset(); }}>Remove all</button>
                  </span>
                )}
              </div>
              <label className="check">
                <input type="checkbox" checked={offline} onChange={(e) => setOffline(e.target.checked)} />
                Keep my photos in this app (slower and less accurate)
              </label>
              <Problem>{error}</Problem>
              <button className="main" disabled={!file} onClick={submit}>Check ingredients</button>
              <p className="fine">
                {offline
                  ? "Your photos stay in this app and are not saved."
                  : "To read the label, your photos are sent to OpenRouter, an outside AI service. Leave faces and personal details out of the picture."}
              </p>
            </>
          )}
        </Panel>
      </div>
    </>
  );
}
