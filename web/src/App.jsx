import { useEffect, useRef, useState } from "react";
import Account from "./Account.jsx";
import Analyse from "./Analyse.jsx";
import Care from "./Care.jsx";
import Home from "./Home.jsx";
import Product from "./Product.jsx";
import Track from "./Track.jsx";
import { send } from "./shared.jsx";

// each tool is its own section: a name, a page and a colour
const SECTIONS = {
  analyse: ["Skin check", Analyse, "rose"],
  product: ["Product check", Product, "peach"],
  track: ["Mark tracker", Track, "lilac"],
  care: ["Care routines", Care, "peach"],
  account: ["Your account", Account, "lilac"],
};
const current = () => window.location.hash.replace(/^#\/?/, "").split("/");

export default function App() {
  const [[page, view], setPlace] = useState(current);
  const [account, setAccount] = useState(undefined); // undefined while asking, null when signed out
  const main = useRef(null);
  useEffect(() => {
    send("account", null, "GET").then((a) => setAccount(a.name)).catch(() => setAccount(null));
  }, []);
  useEffect(() => {
    const go = () => {
      setPlace(current());
      window.scrollTo(0, 0);
      main.current?.focus({ preventScroll: true });
    };
    window.addEventListener("hashchange", go);
    return () => window.removeEventListener("hashchange", go);
  }, []);

  const [name, Page, tone] = SECTIONS[page] || [null, Home];
  useEffect(() => {
    document.title = name ? `${name} | Dawn` : "Dawn";
  }, [name]);

  return (
    <div className={`page ${name ? `tool ${tone}` : "home"}`}>
      <main ref={main} tabIndex={-1}>
        {name && (
          <a className="leave" href="#/">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19 12H5m6-6-6 6 6 6" /></svg>
            All tools
          </a>
        )}
        <Page view={view} account={account} onAccount={setAccount} />
      </main>
      <footer>
        <strong>Not medical advice.</strong> Dawn is a research and learning project. It cannot diagnose anything and has
        not been clinically tested. If something worries you, see a doctor or pharmacist.{" "}
        <a href="#/account">{account ? "Your account" : "Sign in"}</a>
      </footer>
    </div>
  );
}
