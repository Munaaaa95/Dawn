import { useState } from "react";
import { Problem, send } from "./shared.jsx";

const KEPT = "Photos and scores stay in Dawn's folder on the computer it runs on. They are not encrypted, so anyone who can open that computer's files could see them.";

function SignIn({ onAccount }) {
  const [joining, setJoining] = useState(false);
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onAccount((await send(joining ? "account/join" : "account/login", { name, password })).name);
      window.location.hash = "#/track/progress";
    } catch (e) {
      setError(e.message);
      setBusy(false);
    }
  };
  return (
    <>
      <div className="head">
        <h1>{joining ? "Create your account" : "Sign in"}</h1>
        <p>An account keeps the photos of your marks, so you can put an old one next to a new one.</p>
      </div>
      <div className="work">
        <form className="panel" onSubmit={submit}>
          <label className="field">
            Name
            <input required minLength={2} maxLength={40} autoComplete="username" autoCapitalize="none" value={name} onChange={(e) => setName(e.target.value)} />
          </label>
          <label className="field">
            Password
            <input required type="password" minLength={8} maxLength={200} autoComplete={joining ? "new-password" : "current-password"} value={password} onChange={(e) => setPassword(e.target.value)} />
            {joining && <span className="fine">At least 8 characters. Write it down somewhere safe: a forgotten password cannot be reset.</span>}
          </label>
          <Problem>{error}</Problem>
          <button className="main" disabled={busy}>{busy ? "One moment" : joining ? "Create account" : "Sign in"}</button>
          <p>
            {joining ? "Already have an account? " : "New here? "}
            <button type="button" className="text" onClick={() => { setJoining(!joining); setError(null); }}>{joining ? "Sign in" : "Create an account"}</button>
          </p>
        </form>
        <section className="note">
          <h2>You choose what is kept</h2>
          <ul>
            <li>You do not need an account to use Dawn.</li>
            <li>Only mark photos you save are kept. Skin check and product photos never are.</li>
            <li>You can download or delete everything at any time.</li>
          </ul>
          <p className="fine">{KEPT}</p>
        </section>
      </div>
    </>
  );
}

function Mine({ account, onAccount }) {
  const [password, setPassword] = useState("");
  const [error, setError] = useState(null);
  const act = async (path, body) => {
    setError(null);
    try {
      onAccount((await send(path, body)).name);
    } catch (e) {
      setError(e.message);
    }
  };
  return (
    <>
      <div className="head">
        <h1>{account}</h1>
        <p>{KEPT}</p>
      </div>
      <div className="work">
        <section className="panel">
          <h2>Your photos and scores</h2>
          <p>Download a copy of everything Dawn has kept for you.</p>
          <div className="row">
            <a className="button" href="/api/account/download" download>Download everything</a>
            <button className="second" onClick={() => act("account/logout", {})}>Sign out</button>
          </div>
        </section>
        <form className="panel" onSubmit={(e) => { e.preventDefault(); act("account/delete", { password }); }}>
          <h2>Delete account</h2>
          <p>This removes your account, photos and scores for good.</p>
          <label className="field">
            Password
            <input required type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
          </label>
          <Problem>{error}</Problem>
          <button className="second danger">Delete my account and photos</button>
        </form>
      </div>
    </>
  );
}

export default function Account({ account, onAccount }) {
  if (account === undefined) return null;
  return account ? <Mine account={account} onAccount={onAccount} /> : <SignIn onAccount={onAccount} />;
}
