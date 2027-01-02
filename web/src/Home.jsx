import { useRef, useState } from "react";
import Dots from "./Dots.jsx";
import { useLiquid } from "./liquid.js";

const Corners = () => <span className="corners" aria-hidden="true" />;

// drawn examples, not real photos
const SkinArt = () => (
  <div className="art skin" aria-hidden="true">
    <i className="mark" />
    <span className="spot"><Corners />Area to check</span>
  </div>
);
const LabelArt = () => (
  <div className="art label" aria-hidden="true">
    <div className="tube">
      <b>Ingredients</b>
      <span>Aqua, Glycerin,</span>
      <span>Cetearyl Alcohol,</span>
      <span><mark>Hydroquinone,</mark></span>
      <span>Dimethicone, Parfum</span>
    </div>
  </div>
);
const FadeArt = () => (
  <div className="art fade" aria-hidden="true">
    {[["Week 1", 0.85], ["Week 4", 0.55], ["Week 8", 0.28]].map(([w, o]) => (
      <div key={w}><span><i style={{ opacity: o }} /></span>{w}</div>
    ))}
  </div>
);

const AnswerArt = () => (
  <div className="art skin" aria-hidden="true">
    <div className="answer">
      <b>Not sure</b>
      <span>Dawn could not match this photo with enough confidence. A closer photo in soft daylight may help.</span>
    </div>
  </div>
);

const TOOLS = [
  ["analyse", SkinArt, "Skin check", "Compare a photo with eczema or dermatitis, hives and breakouts."],
  ["product", LabelArt, "Product check", "Look for mercury, hydroquinone and strong steroids on a label."],
  ["track", FadeArt, "Mark tracker", "Measure a dark mark over time and see whether it is fading."],
];

const STEPS = [
  ["Photo", "Take a photo with your camera, or upload one you already have.", SkinArt],
  ["Check", "Dawn looks at the skin, reads the label, or measures the mark.", LabelArt],
  ["Answer", "You get a plain answer. When Dawn is not sure, it tells you.", AnswerArt],
];

function How() {
  const [step, setStep] = useState(0);
  const Art = STEPS[step][2];
  return (
    <section className="how">
      <div>
        <h2>How Dawn works</h2>
        <div className="steps" role="group" aria-label="Steps">
          {STEPS.map(([name], i) => (
            <button key={name} aria-pressed={i === step} onClick={() => setStep(i)}>{name}</button>
          ))}
        </div>
        <p aria-live="polite">{STEPS[step][1]}</p>
      </div>
      <Art />
    </section>
  );
}

export default function Home() {
  const plain = useRef(null);
  useLiquid(plain, { rim: 14, strength: 30, blur: 2 });
  return (
    <>
      <section className="hero">
        <Dots />
        <div className="brand"><img src="/icon.svg" alt="" width="36" height="36" />Dawn</div>
        <h1>Understand your skin, one photo at a time</h1>
        <p>Check a skin concern, see what is in a product, and follow a mark as it changes.</p>
        <div className="row">
          <a className="button" href="#/analyse">Check your skin</a>
          <a ref={plain} className="button plain" href="#/product">Check a product</a>
        </div>
      </section>
      <section className="tools">
        <h2>Choose a tool</h2>
        <div className="cards">
          {TOOLS.map(([href, Art, title, text]) => (
            <a key={href} href={`#/${href}`}>
              <div>
                <h3>{title}</h3>
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 16 16 8M9 8h7v7" /></svg>
                <p>{text}</p>
              </div>
              <Art />
            </a>
          ))}
        </div>
        <p className="also">Already know your concern? <a href="#/care">See care routines</a></p>
      </section>
      <How />
      <section className="limits">
        <h2>Clear about its limits</h2>
        <p>
          Dawn is a learning project and often gets things wrong. It knows three skin concerns and looks for a
          short list of harmful substances. A result is a starting point for a conversation with a doctor or pharmacist, never a
          replacement for one.
        </p>
      </section>
    </>
  );
}
