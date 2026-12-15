// Tiny markdown renderer (headings, bold, bullets) — no external dependency.
export default function Markdown({ text }) {
  const lines = (text || "").split("\n");
  const out = [];
  let bullets = [];
  const flush = (key) => {
    if (bullets.length) {
      out.push(
        <ul key={`ul-${key}`} className="my-2 list-disc space-y-1 pl-5 text-slate-600">
          {bullets.map((b, i) => (
            <li key={i} dangerouslySetInnerHTML={{ __html: inline(b) }} />
          ))}
        </ul>
      );
      bullets = [];
    }
  };
  const inline = (s) =>
    s.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/\*(.+?)\*/g, "<em>$1</em>");

  lines.forEach((raw, i) => {
    const s = raw.trim();
    if (!s) return flush(i);
    if (s.startsWith("### ")) { flush(i); out.push(<h3 key={i} className="mt-3 font-semibold text-slate-700">{s.slice(4)}</h3>); }
    else if (s.startsWith("## ")) { flush(i); out.push(<h2 key={i} className="mt-4 text-lg font-bold text-slate-800">{s.slice(3)}</h2>); }
    else if (s.startsWith("# ")) { flush(i); out.push(<h1 key={i} className="mt-2 text-xl font-bold text-slate-900">{s.slice(2)}</h1>); }
    else if (s.startsWith("- ")) bullets.push(s.slice(2));
    else if (s.startsWith("---")) { flush(i); out.push(<hr key={i} className="my-3 border-slate-200" />); }
    else { flush(i); out.push(<p key={i} className="my-1 text-slate-600" dangerouslySetInnerHTML={{ __html: inline(s) }} />); }
  });
  flush("end");
  return <div>{out}</div>;
}
