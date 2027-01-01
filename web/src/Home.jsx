const dots = [1, 0.72, 0.48, 0.28, 0.12];

const Skin = () => (
  <svg viewBox="0 0 200 120" aria-hidden="true">
    <circle cx="100" cy="60" r="46" className="a-fill" />
    <circle cx="112" cy="52" r="9" className="a-mark" />
    <circle cx="112" cy="52" r="20" className="a-line" strokeDasharray="5 5" />
  </svg>
);
const Label = () => (
  <svg viewBox="0 0 200 120" aria-hidden="true">
    <path d="M66 14h68l-7 80H73z" className="a-fill" />
    <rect x="80" y="96" width="40" height="14" rx="3" className="a-mark" />
    <path d="M82 34h36M82 46h30M82 70h24" className="a-soft" />
    <path d="M82 58h36" className="a-line" />
  </svg>
);
const Fade = () => (
  <svg viewBox="0 0 200 120" aria-hidden="true">
    {dots.map((o, i) => (
      <g key={o}>
        <circle cx={28 + i * 36} cy="60" r="16" className="a-fill" />
        <circle cx={28 + i * 36} cy="60" r="8" className="a-mark" opacity={o} />
      </g>
    ))}
  </svg>
);

const TOOLS = [
  ["analyse", "pink", Skin, "What does this look like?", "Compare a photo with three common concerns: eczema or dermatitis, hives, and breakouts.", "Analyse a photo"],
  ["product", "beige", Label, "What is in this product?", "Photograph the ingredient list to look for mercury, hydroquinone and strong steroids.", "Check a product"],
  ["track", "grey", Fade, "Is this mark fading?", "Tap a dark mark every week or so and see whether it is getting lighter.", "Track a mark"],
];

export default function Home() {
  return (
    <>
      <div className="intro">
        <h1>Get to know your skin, one photo at a time.</h1>
        <p>Three simple tools that tell you what they can see, and say so when they are not sure.</p>
      </div>
      <div className="tools">
        {TOOLS.map(([href, tone, Art, title, text, action]) => (
          <a key={href} href={`#/${href}`} className={`tool ${tone}`}>
            <Art />
            <h2>{title}</h2>
            <p>{text}</p>
            <span className="go">{action}</span>
          </a>
        ))}
      </div>
    </>
  );
}
