import ROUTINES from "./routines.json";

export const AVOID = "dawn.avoid";
const avoided = () => (localStorage.getItem(AVOID) || "").toLowerCase().split(",").map((s) => s.trim().replace(/s$/, "")).filter((s) => s.length > 2);

function Step({ step, avoid }) {
  // "fragrance-free cleanser" is fine for someone who avoids fragrance
  const clash = (l) => avoid.some((a) => l.toLowerCase().includes(a) && !l.toLowerCase().includes(`${a}-free`));
  const look = step.look.filter((l) => !clash(l));
  if (step.look.length && !look.length)
    return <li><h4>{step.do}</h4><p>Everything Dawn would suggest here is on your avoid list. Ask a pharmacist for another option.</p></li>;
  return (
    <li>
      <h4>{step.do}</h4>
      <p>{step.how}</p>
      {look.length > 0 && <p className="look"><span>Look for</span> {look.join(look.length > 1 && step.active ? " or " : ", ")}</p>}
      {step.active && <p className="fine">Pregnant, breastfeeding, or using another treatment? Ask a pharmacist before you start.</p>}
    </li>
  );
}

/** One routine. It suggests kinds of product, never brands, and must be safe to follow even if Dawn named the wrong concern. */
export function Routine({ concern }) {
  const r = ROUTINES[concern];
  const avoid = avoided();
  return (
    <div className="routine">
      <h2>{r.title}</h2>
      <p>{r.intro}</p>
      {r.warning && <p className="note">{r.warning}</p>}
      <div className="times">
        {r.groups.map(([when, steps]) => (
          <section key={when}>
            <h3>{when}</h3>
            <ol>{steps.map((s, i) => <Step key={i} step={s} avoid={avoid} />)}</ol>
          </section>
        ))}
      </div>
      <div className="advice">
        <section><h3>Leave out</h3><ul>{r.skip.map((s) => <li key={s}>{s}</li>)}</ul></section>
        <section><h3>Ask a pharmacist</h3><p>{r.pharmacist}</p></section>
        <section><h3>See a doctor</h3><p>{r.doctor}</p></section>
      </div>
      <p>
        Try a new product on a small patch of skin first. Before you buy it, <a href="#/product">check its label with Dawn</a>.
      </p>
      <p className="fine">
        General advice, not a prescription, and not yet reviewed by a dermatologist. Based on{" "}
        {r.sources.map(([name, url], i) => <span key={url}>{i > 0 && ", "}<a href={url} target="_blank" rel="noreferrer">{name}</a></span>)}.
      </p>
    </div>
  );
}

const DO_NOW = {
  mercury: {
    title: "If you have used it: mercury",
    steps: ["Stop using it now.", "Wash your hands and anywhere it touched.", "Seal it in a plastic bag and keep it away from children. Ask a pharmacist how to get rid of it.", "Speak to a doctor, even if you feel well. Go soon if you are pregnant or breastfeeding, or have shaking, numbness, memory problems, or changes in mood, sight or hearing."],
    source: ["FDA: mercury in skin products", "https://www.fda.gov/consumers/consumer-updates/mercury-poisoning-linked-skin-products"],
  },
  steroid: {
    title: "If you have used it: steroids",
    steps: ["If a doctor prescribed it, keep following their advice and ask them about it.", "If nobody prescribed it, do not start using it.", "If you have already used it for weeks or longer, speak to a doctor about how to stop. Skin can burn, peel or change colour after stopping a strong steroid."],
    source: ["UK medicines regulator: steroid creams", "https://www.gov.uk/guidance/topical-corticosteroids-and-withdrawal-reactions"],
  },
  other: {
    title: "What to do now",
    steps: ["Stop using it, unless a doctor prescribed it for you.", "Take it to a pharmacist or doctor and ask what to use instead.", "See a doctor if your skin is sore, or has become lighter or darker in patches."],
  },
};
const kind = (h) => (h.flag === "mercury" ? "mercury" : /steroid/i.test(h.reason) ? "steroid" : "other");

/** What to do about a flagged product, and what to look for instead. */
export function AfterProduct({ hits }) {
  const kinds = [...new Set(hits.map(kind))];
  return (
    <div className="after">
      {Object.keys(DO_NOW).filter((k) => kinds.includes(k)).map((k) => {
        const { title, steps, source } = DO_NOW[k];
        return (
          <section key={k}>
            <h3>{title}</h3>
            <ul className="tips">{steps.map((s) => <li key={s}>{s}</li>)}</ul>
            {source && <p className="fine">Based on <a href={source[1]} target="_blank" rel="noreferrer">{source[0]}</a>.</p>}
          </section>
        );
      })}
      <p><a href="#/care/marks">See a gentler routine for dark marks</a>, or <a href="#/care">find one for another concern</a>.</p>
    </div>
  );
}

const ORDER = ["eczema_dermatitis", "urticaria", "breakouts", "marks", "basics"];

export default function Care({ view }) {
  const concern = ORDER.includes(view) ? view : null;
  return (
    <>
      <div className="head">
        <h1>What could help your skin?</h1>
        <p>Choose a concern to see a simple routine and the kinds of product to look for.</p>
      </div>
      <nav className="marks" aria-label="Choose a concern">
        {ORDER.map((k) => <a key={k} href={`#/care/${k}`} aria-current={k === concern ? "page" : undefined}>{ROUTINES[k].tab}</a>)}
      </nav>
      {concern ? <Routine key={concern} concern={concern} /> : <p>Not sure which one it is? <a href="#/analyse">Check a photo first</a>, or start with “Not sure”.</p>}
    </>
  );
}
