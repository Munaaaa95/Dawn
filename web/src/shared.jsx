import { useEffect, useId, useRef, useState } from "react";

export async function send(path, body) {
  const json = !(body instanceof FormData);
  let r;
  try {
    r = await fetch(`/api/${path}`, {
      method: "POST",
      body: json ? JSON.stringify(body) : body,
      headers: json ? { "Content-Type": "application/json" } : undefined,
    });
  } catch {
    throw new Error("Could not reach the app. Check that it is running, then try again.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Something went wrong. Please try again.");
  return data;
}

/** One request at a time; an answer for an earlier photo is ignored. */
export function useRequest() {
  const [state, setState] = useState({});
  const latest = useRef(0);
  const reset = () => {
    latest.current += 1;
    setState({});
  };
  const run = async (path, body) => {
    const id = ++latest.current;
    setState({ busy: true });
    try {
      const data = await send(path, body);
      if (id === latest.current) setState({ data });
    } catch (e) {
      if (id === latest.current) setState({ error: e.message });
    }
  };
  return { ...state, run, reset };
}

export function usePreview(file) {
  const [url, setUrl] = useState(null);
  useEffect(() => {
    if (!file) return setUrl(null);
    const u = URL.createObjectURL(file);
    setUrl(u);
    return () => URL.revokeObjectURL(u);
  }, [file]);
  return url;
}

export function PhotoInput({ file, onFile, label, hint, children }) {
  const id = useId();
  const [over, setOver] = useState(false);
  const url = usePreview(file);
  const pick = (f) => f && onFile(f);
  return (
    <div
      className={`photo ${file ? "has" : ""} ${over ? "over" : ""}`}
      onDragOver={(e) => {
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        pick(e.dataTransfer.files[0]);
      }}
    >
      {url && (children ? children(url) : <img src={url} alt="Your photo" />)}
      <input
        id={id}
        className="hidden-input"
        type="file"
        accept="image/jpeg,image/png,image/webp"
        onChange={(e) => {
          pick(e.target.files[0]);
          e.target.value = "";
        }}
      />
      <label htmlFor={id} className={file ? "change" : "empty"}>
        {file ? (
          "Choose another photo"
        ) : (
          <>
            <span className="pick">{label}</span>
            <span>{hint}</span>
          </>
        )}
      </label>
    </div>
  );
}

export const Problem = ({ children }) => (children ? <p className="problem" role="alert">{children}</p> : null);

export const Busy = ({ children }) => (
  <p className="busy">
    <span aria-hidden="true"><i /><i /><i /></span>
    {children}
  </p>
);

export const SeeSomeone = () => (
  <aside className="care">
    <h3>When to see someone</h3>
    <p>
      See a doctor if it is painful, spreading, bleeding, looks infected, is not improving, or is a mole or spot that is
      changing.
    </p>
    <p>
      <strong>Get emergency help</strong> for swelling of the face, lips or tongue, or trouble breathing.
    </p>
  </aside>
);
