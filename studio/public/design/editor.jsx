// editor.jsx — Script editor (chapter sidebar + monaco-style editor)
const CHAPTERS = [
  { n: 1,  title: 'The Wealth Assessment',     words: 4821, status: 'Approved', mins: 32 },
  { n: 2,  title: 'The Psychology of Money',   words: 6204, status: 'Approved', mins: 41 },
  { n: 3,  title: 'The Wealth Stages',         words: 5380, status: 'Approved', mins: 36 },
  { n: 4,  title: 'Your Decade Advantage',     words: 5912, status: 'Approved', mins: 39 },
  { n: 5,  title: 'Risk in Your Twenties',     words: 4674, status: 'Approved', mins: 31 },
  { n: 6,  title: 'Compounding Belief',        words: 5298, status: 'Approved', mins: 35 },
  { n: 7,  title: 'The Six Month Buffer',      words: 4982, status: 'Approved', mins: 33 },
  { n: 8,  title: 'Debt as a Decision',        words: 6431, status: 'Approved', mins: 42 },
  { n: 9,  title: 'Skills That Compound',      words: 5527, status: 'Approved', mins: 36 },
  { n: 10, title: 'The Three Income Engines',  words: 6098, status: 'Approved', mins: 40 },
  { n: 11, title: 'Family & Inheritance',      words: 5612, status: 'Pending',  mins: 37 },
  { n: 12, title: 'The Decade Advantage Plan', words: 5849, status: 'Pending',  mins: 38 },
  { n: 13, title: 'Year by Year Worksheet',    words: 4318, status: 'Pending',  mins: 28 },
  { n: 14, title: 'Closing Letter',            words: 1736, status: 'Pending',  mins: 11 },
];

function Editor({ active, setActive, approved, setApproved }) {
  const I_ = window.I;
  const [q, setQ] = React.useState('');
  const [selected, setSelected] = React.useState(new Set());
  const filtered = CHAPTERS.filter(c => c.title.toLowerCase().includes(q.toLowerCase()) || String(c.n).includes(q));
  const ch = CHAPTERS.find(c => c.n === active) || CHAPTERS[0];
  const isApproved = approved.has(ch.n);
  const pendingCount = CHAPTERS.length - approved.size;

  return (
    <div style={{ height: '100%', display: 'flex', minHeight: 0 }}>
      {/* LEFT — chapter sidebar */}
      <div style={{ width: 300, borderRight: '1px solid var(--border)', display: 'flex', flexDirection: 'column', background: 'var(--surface)' }}>
        <div style={{ padding: '14px 14px 10px' }}>
          <div className="row" style={{ marginBottom: 10 }}>
            <span style={{ fontSize: 12, color: 'var(--ts)', fontWeight: 500 }}>{approved.size}/{CHAPTERS.length} approved</span>
            <button className="btn btn-ghost btn-sm" style={{ marginLeft: 'auto' }}
                    onClick={() => setApproved(new Set(CHAPTERS.map(c => c.n)))}>
              Approve all
            </button>
          </div>
          <div style={{ position: 'relative' }}>
            <I_.search size={13} style={{ position: 'absolute', left: 10, top: 9, color: 'var(--tm)' }} />
            <input className="input" placeholder="Search chapters…" value={q} onChange={e => setQ(e.target.value)} style={{ paddingLeft: 30, height: 32 }} />
          </div>
        </div>
        <div style={{ flex: 1, overflow: 'auto', padding: '0 8px 12px' }}>
          {filtered.map(c => {
            const isOn = (approved.has(c.n) ? true : false);
            const isActive = c.n === active;
            return (
              <div key={c.n}
                   onClick={() => setActive(c.n)}
                   style={{
                     padding: '10px 10px', borderRadius: 6, marginBottom: 2, cursor: 'pointer',
                     background: isActive ? 'var(--raised)' : 'transparent',
                     boxShadow: isActive ? 'inset 2px 0 0 var(--primary)' : 'none',
                     transition: 'background 120ms var(--ease)',
                   }}>
                <div className="row gap-2">
                  <span className="mono" style={{ fontSize: 11, color: isActive ? 'var(--primary-2)' : 'var(--tm)', minWidth: 22 }}>
                    {String(c.n).padStart(2,'0')}
                  </span>
                  <span style={{ fontSize: 13, color: 'var(--tp)', fontWeight: isActive ? 500 : 400, flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {c.title}
                  </span>
                  {isOn ? <I_.check size={13} style={{ color: 'var(--accent)' }} /> : <span style={{ width: 6, height: 6, borderRadius: '50%', background: 'var(--warning)' }} />}
                </div>
                <div className="mono" style={{ fontSize: 10.5, color: 'var(--tm)', marginTop: 3, marginLeft: 30 }}>
                  {c.words.toLocaleString()} words · {c.mins} min
                </div>
              </div>
            );
          })}
        </div>
        <div style={{ borderTop: '1px solid var(--border-soft)', padding: 10, fontSize: 11, color: 'var(--tm)' }}>
          <div className="row">
            <span><b style={{ color: 'var(--warning)' }}>{pendingCount}</b> pending</span>
            <span style={{ marginLeft: 'auto' }} className="mono">{ch ? `Ch ${ch.n}/${CHAPTERS.length}` : ''}</span>
          </div>
        </div>
      </div>

      {/* RIGHT — editor */}
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minHeight: 0 }}>
        <div style={{ padding: '18px 28px 12px', borderBottom: '1px solid var(--border)' }}>
          <div className="row" style={{ marginBottom: 4 }}>
            <span className="mono" style={{ fontSize: 11, color: 'var(--tm)', letterSpacing: '0.08em' }}>CHAPTER {String(ch.n).padStart(2,'0')}</span>
            <div className="row gap-2" style={{ marginLeft: 'auto' }}>
              <button className="btn btn-ghost btn-icon btn-sm" onClick={() => setActive(Math.max(1, ch.n - 1))}><I_.arrL size={13} /></button>
              <button className="btn btn-ghost btn-icon btn-sm" onClick={() => setActive(Math.min(CHAPTERS.length, ch.n + 1))}><I_.arrR size={13} /></button>
            </div>
          </div>
          <div className="row gap-3" style={{ alignItems: 'baseline' }}>
            <h1 style={{ margin: 0, fontSize: 24, fontWeight: 600, letterSpacing: '-0.02em' }} contentEditable suppressContentEditableWarning>{ch.title}</h1>
            <button className="btn btn-ghost btn-sm" style={{ height: 24, padding: '0 8px' }}><I_.edit size={11} /> Rename</button>
          </div>
          <div className="row gap-4" style={{ marginTop: 8, fontSize: 12, color: 'var(--ts)' }}>
            <span className="mono" style={{ color: 'var(--tp)' }}>{ch.words.toLocaleString()}</span> words
            <span style={{ color: 'var(--tx)' }}>·</span>
            <span>~<span className="mono" style={{ color: 'var(--tp)' }}>{ch.mins}</span> min</span>
            <span style={{ color: 'var(--tx)' }}>·</span>
            <span className={`badge ${isApproved ? 'emerald' : 'amber'}`} style={{ padding: '2px 7px' }}>
              {isApproved ? <I_.check size={10} /> : null} {isApproved ? 'Approved' : 'Pending review'}
            </span>
          </div>
        </div>

        {/* Toolbar */}
        <div className="row" style={{ padding: '8px 16px', borderBottom: '1px solid var(--border)', gap: 4, background: 'var(--surface)' }}>
          {[['undo','Undo'],['redo','Redo']].map(([i,t]) => {
            const Ic = I_[i];
            return <button key={i} className="btn btn-ghost btn-icon btn-sm" title={t}><Ic size={13} /></button>;
          })}
          <div style={{ width: 1, height: 18, background: 'var(--border-soft)', margin: '0 4px' }}></div>
          <button className="btn btn-ghost btn-sm"><I_.search size={12} /> Find & replace</button>
          <button className="btn btn-ghost btn-sm"><I_.reset size={12} /> Reset to original</button>
          <button className="btn btn-ghost btn-sm"><I_.diff size={12} /> Diff vs raw</button>
          <span className="mono" style={{ marginLeft: 'auto', fontSize: 11, color: 'var(--tm)' }}>
            JetBrains Mono · 14px · soft wrap
          </span>
        </div>

        {/* Editor body */}
        <div style={{ flex: 1, overflow: 'auto', padding: '28px 0 60px', background: 'var(--bg)', position: 'relative' }}>
          <div style={{ maxWidth: 760, margin: '0 auto', padding: '0 32px' }}>
            <ScriptText n={ch.n} />
          </div>
        </div>

        {/* Bottom bar */}
        <div className="row" style={{ padding: '12px 24px', borderTop: '1px solid var(--border)', background: 'var(--surface)' }}>
          <div className="row gap-2" style={{ fontSize: 12, color: 'var(--ts)' }}>
            <span className="mono">Saved 12s ago</span>
            <span style={{ color: 'var(--tx)' }}>·</span>
            <kbd style={{ fontFamily: 'inherit', fontSize: 11, padding: '2px 6px', borderRadius: 4, background: 'var(--raised-2)', border: '1px solid var(--border)' }}>⌘ ↵</kbd>
            <span>approve & next</span>
          </div>
          <div className="row gap-2" style={{ marginLeft: 'auto' }}>
            <button className="btn btn-ghost btn-sm"><I_.flag size={12} /> Flag for repair</button>
            {isApproved ? (
              <button className="btn btn-ghost" onClick={() => setApproved(s => { const n = new Set(s); n.delete(ch.n); return n; })}>
                <I_.check size={13} style={{ color: 'var(--accent)' }} /> Approved · undo
              </button>
            ) : (
              <button className="btn btn-primary"
                      onClick={() => { setApproved(s => new Set([...s, ch.n])); if (ch.n < CHAPTERS.length) setActive(ch.n + 1); }}>
                Approve chapter <I_.arrR size={13} />
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

function ScriptText({ n }) {
  // Slightly varied prose by chapter index
  const intro = "There are decades when nothing happens, and there are weeks when decades happen. Your twenties are the second kind.";
  const ps = [
    "The most common money mistake in your twenties isn't spending too much — it's failing to start. By thirty, the gap between the saver who began at twenty-two and the saver who waits until twenty-eight has widened to fifty thousand dollars in compounded value. The difference is not income. The difference is time.",
    "First, build a six-month buffer. Second, eliminate high-interest debt. Third, automate retirement contributions. Do these in order, and the rest of this decade will feel less like a scramble and more like a plan.",
    "If you remember nothing else from this chapter, remember the order: protect, eliminate, automate. Everything that follows builds on those three habits — the dull, the quiet, the boring habits that compound while you sleep.",
    "By age twenty-five, savings of ten percent. By thirty, fifteen percent. By thirty-five, twenty percent of gross income. These are not aspirational numbers. They are the numbers required to retire on your own terms by sixty.",
    "And yet — and this is the part most personal finance books skip — none of it matters if you spend the decade in a job you hate. Money buys options. Hating your job costs you the option to choose what to do with the money you make.",
  ];
  return (
    <div className="mono" style={{ fontSize: 14, lineHeight: 1.85, color: 'var(--tp)' }}>
      <p style={{ marginTop: 0 }}>{intro}</p>
      {ps.map((p, i) => <p key={i}>{p}</p>)}
      <p style={{ color: 'var(--ts)' }}>… continues for {(3200 + n * 80).toLocaleString()} more words.</p>
    </div>
  );
}

window.Editor = Editor;
