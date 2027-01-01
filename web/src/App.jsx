import { useEffect, useRef, useState } from "react";
import Analyse from "./Analyse.jsx";
import Home from "./Home.jsx";
import Product from "./Product.jsx";
import Track from "./Track.jsx";

const PAGES = {
  analyse: ["Analyse", Analyse],
  product: ["Check a product", Product],
  track: ["Track", Track],
};
const current = () => window.location.hash.replace(/^#\/?/, "");

export default function App() {
  const [page, setPage] = useState(current);
  const main = useRef(null);
  useEffect(() => {
    const go = () => {
      setPage(current());
      window.scrollTo(0, 0);
      main.current?.focus({ preventScroll: true });
    };
    window.addEventListener("hashchange", go);
    return () => window.removeEventListener("hashchange", go);
  }, []);

  const [title, Page] = PAGES[page] || [null, Home];
  useEffect(() => {
    document.title = title ? `${title} | Dawn` : "Dawn";
  }, [title]);

  return (
    <>
      <header className="top">
        <a className="brand" href="#/" aria-label="Dawn, home">
          <img src="/icon.svg" alt="" width="30" height="30" />
          Dawn
        </a>
        <nav aria-label="Main">
          {Object.entries(PAGES).map(([key, [label]]) => (
            <a key={key} href={`#/${key}`} aria-current={page === key ? "page" : undefined}>
              {label}
            </a>
          ))}
        </nav>
      </header>
      <main ref={main} tabIndex={-1}>
        <Page />
      </main>
      <footer>
        <strong>Not medical advice.</strong> Dawn is a research and learning project. It cannot diagnose anything and has
        not been clinically tested. If something worries you, see a doctor or pharmacist.
      </footer>
    </>
  );
}
