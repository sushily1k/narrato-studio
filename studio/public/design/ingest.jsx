// ingest.jsx — Two-step: upload then cleanup wizard
function Ingest({ step, setStep, setRoute, setPipelineState }) {
  return step === 1 ? <IngestUpload onNext={() => setStep(2)} />
                    : <IngestWizard onBack={() => setStep(1)} onProcess={() => { setPipelineState(s => ({ ...s, ingest: 'complete', editor: 'available' })); setRoute('editor'); }} />;
}

function IngestUpload({ onNext }) {
  const I_ = window.I;
  const [hover, setHover] = React.useState(false);
  const [file, setFile] = React.useState(null);
  return (
    <div style={{ padding: '40px 48px', maxWidth: 880, margin: '0 auto' }}>
      <div className="row" style={{ marginBottom: 6 }}>
        <span className="mono" style={{ fontSize: 11, color: 'var(--tm)', letterSpacing: '0.08em' }}>STEP 1 OF 2</span>
      </div>
      <h1 className="h-title" style={{ margin: '4px 0 8px' }}>Upload your manuscript</h1>
      <p className="h-sub" style={{ margin: '0 0 32px' }}>Markdown, plain text, or DOCX. Narrato will detect chapters and walk you through a cleanup pass before any audio is generated.</p>

      <div
        onDragOver={(e) => { e.preventDefault(); setHover(true); }}
        onDragLeave={() => setHover(false)}
        onDrop={(e) => { e.preventDefault(); setHover(false); setFile({ name: 'wealth-decade-final.docx', size: '482 KB' }); }}
        style={{
          height: 220, border: `1.5px dashed ${hover || file ? '#7C6AF7' : '#3a3a44'}`,
          borderRadius: 12, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
          background: hover || file ? 'var(--primary-glow)' : 'transparent',
          transition: 'all 200ms var(--ease)', position: 'relative', overflow: 'hidden',
        }}
      >
        {!file ? (
          <>
            <div style={{ width: 56, height: 56, borderRadius: 14, background: 'var(--primary-glow)', display: 'grid', placeItems: 'center', color: 'var(--primary-2)', marginBottom: 14 }}>
              <I_.upload size={22} />
            </div>
            <div style={{ fontSize: 16, fontWeight: 500, marginBottom: 4 }}>Drop your manuscript here</div>
            <div style={{ fontSize: 13, color: 'var(--ts)', marginBottom: 14 }}>or click to browse · .md · .txt · .docx · max 50 MB</div>
            <button className="btn btn-ghost btn-sm" onClick={() => setFile({ name: 'wealth-decade-final.docx', size: '482 KB' })}>Browse files</button>
          </>
        ) : (
          <FilePicked file={file} onClear={() => setFile(null)} />
        )}
      </div>

      <div className="row" style={{ marginTop: 24, gap: 10, justifyContent: 'flex-end' }}>
        <button className="btn btn-ghost" disabled={!file} style={{ opacity: file ? 1 : 0.5 }}>Skip cleanup</button>
        <button className="btn btn-primary" disabled={!file} style={{ opacity: file ? 1 : 0.5 }} onClick={() => file && onNext()}>
          Continue to cleanup <I_.arrR size={13} />
        </button>
      </div>

      <div className="card card-pad" style={{ marginTop: 32, background: 'var(--surface)' }}>
        <div className="row gap-3" style={{ alignItems: 'flex-start' }}>
          <div style={{ width: 28, height: 28, borderRadius: 6, background: 'rgba(245,158,11,0.10)', display: 'grid', placeItems: 'center', color: 'var(--warning)', flex: 'none' }}>
            <I_.alert size={14} />
          </div>
          <div>
            <div style={{ fontSize: 13, fontWeight: 500, marginBottom: 3 }}>Your manuscript stays on this machine</div>
            <div style={{ fontSize: 12, color: 'var(--ts)', lineHeight: 1.55 }}>
              Files are read into <span className="mono" style={{ color: 'var(--ts)' }}>~/Narrato/projects/&lt;name&gt;/source</span> and never leave your filesystem.
              Generation also runs locally — Apple Silicon MPS or NVIDIA CUDA, whichever you have.
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function FilePicked({ file, onClear }) {
  const I_ = window.I;
  const [progress, setProgress] = React.useState(0);
  React.useEffect(() => {
    let t = 0; const id = setInterval(() => { t += 8 + Math.random() * 12; setProgress(Math.min(100, t)); if (t >= 100) clearInterval(id); }, 120);
    return () => clearInterval(id);
  }, []);
  return (
    <div style={{ width: 'min(560px, 80%)' }}>
      <div className="row gap-3">
        <div style={{ width: 44, height: 52, borderRadius: 6, background: 'var(--raised-2)', display: 'grid', placeItems: 'center', color: 'var(--primary-2)', position: 'relative', flex: 'none' }}>
          <I_.file size={20} />
          <span className="mono" style={{ position: 'absolute', bottom: 4, fontSize: 8, color: 'var(--ts)' }}>DOCX</span>
        </div>
        <div style={{ flex: 1, minWidth: 0 }}>
          <div className="row">
            <div style={{ fontSize: 14, fontWeight: 500 }}>{file.name}</div>
            <span className="mono" style={{ marginLeft: 'auto', fontSize: 11, color: 'var(--tm)' }}>{file.size}</span>
          </div>
          <div style={{ height: 4, background: 'var(--raised)', borderRadius: 999, overflow: 'hidden', marginTop: 8 }}>
            <div style={{ width: `${progress}%`, height: '100%', background: 'linear-gradient(90deg, #7C6AF7, #10B981)', transition: 'width 120ms linear' }}></div>
          </div>
          <div className="row" style={{ marginTop: 6 }}>
            <span style={{ fontSize: 11, color: 'var(--ts)' }}>{progress < 100 ? 'Parsing chapters…' : '14 chapters detected'}</span>
            <span className="mono" style={{ marginLeft: 'auto', fontSize: 11, color: 'var(--tm)' }}>{Math.round(progress)}%</span>
          </div>
        </div>
        <button className="btn btn-ghost btn-icon btn-sm" onClick={(e) => { e.stopPropagation(); onClear(); }}>
          <I_.x size={13} />
        </button>
      </div>
    </div>
  );
}

/* ---------- Cleanup Wizard ---------- */

const WIZARD = [
  { key: 'numbers', label: 'Numbers', opts: ['Expand', 'Literal', 'Raw'], default: 'Expand',
    hint: { Expand: '$50,000 → "fifty thousand dollars"', Literal: '$50,000 → "fifty thousand dollar sign"', Raw: 'Read as written' } },
  { key: 'bullets', label: 'Bullet lists', opts: ['Prose', 'Numbered', 'Skip'], default: 'Prose',
    hint: { Prose: '• Item → "First, Item."', Numbered: '• Item → "Number one, Item."', Skip: 'Omit entirely' } },
  { key: 'headings', label: 'Headings', opts: ['Announce', 'Skip'], default: 'Announce',
    hint: { Announce: '## Chapter 3 → "Chapter Three."', Skip: 'Treated as silent breaks' } },
  { key: 'tables', label: 'Tables', opts: ['Read rows', 'Placeholder'], default: 'Read rows',
    hint: { 'Read rows': 'Narrate row-by-row with column names', Placeholder: '"Table: see ebook for details"' } },
  { key: 'urls', label: 'URLs', opts: ['Remove', 'Placeholder', 'Keep'], default: 'Remove',
    hint: { Remove: 'Strip entirely', Placeholder: '"link in the show notes"', Keep: 'Read full URL aloud' } },
  { key: 'worksheets', label: 'Worksheets', opts: ['Placeholder', 'Skip'], default: 'Placeholder',
    hint: { Placeholder: '"Worksheet: see companion PDF"', Skip: 'Omit entirely' } },
];

function IngestWizard({ onBack, onProcess }) {
  const I_ = window.I;
  const [opts, setOpts] = React.useState(() => Object.fromEntries(WIZARD.map(w => [w.key, w.default])));
  const [previewing, setPreviewing] = React.useState(false);
  React.useEffect(() => { setPreviewing(true); const t = setTimeout(() => setPreviewing(false), 380); return () => clearTimeout(t); }, [opts]);

  return (
    <div style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      <div style={{ padding: '28px 40px 20px', borderBottom: '1px solid var(--border)' }}>
        <div className="row" style={{ marginBottom: 6 }}>
          <span className="mono" style={{ fontSize: 11, color: 'var(--tm)', letterSpacing: '0.08em' }}>STEP 2 OF 2 · CLEANUP</span>
          <button className="btn btn-ghost btn-sm" style={{ marginLeft: 'auto' }} onClick={onBack}><I_.arrL size={13} /> Back</button>
        </div>
        <div className="row" style={{ alignItems: 'baseline', gap: 12 }}>
          <h1 className="h-title" style={{ margin: 0 }}>Tune the narration</h1>
          <span style={{ fontSize: 13, color: 'var(--ts)' }}>Preview updates live for chapter 1 · debounced 400ms</span>
          <span className="badge violet mono" style={{ marginLeft: 'auto' }}>14 chapters detected</span>
        </div>
      </div>

      <div style={{ flex: 1, display: 'grid', gridTemplateColumns: '40fr 60fr', minHeight: 0 }}>
        {/* LEFT: wizard */}
        <div style={{ padding: '24px 28px', overflow: 'auto', borderRight: '1px solid var(--border)' }}>
          <div className="col gap-4">
            {WIZARD.map(w => (
              <div key={w.key}>
                <div className="row" style={{ marginBottom: 6 }}>
                  <label className="label" style={{ margin: 0 }}>{w.label}</label>
                </div>
                <div className="seg" style={{ width: '100%', display: 'grid', gridTemplateColumns: `repeat(${w.opts.length}, 1fr)` }}>
                  {w.opts.map(o => (
                    <button key={o} className={opts[w.key] === o ? 'on' : ''} onClick={() => setOpts(s => ({ ...s, [w.key]: o }))}>
                      {opts[w.key] === o && <I_.check size={11} />} {o}
                    </button>
                  ))}
                </div>
                <div className="mono" style={{ marginTop: 6, fontSize: 11, color: 'var(--tm)', lineHeight: 1.6 }}>{w.hint[opts[w.key]]}</div>
              </div>
            ))}

            <div style={{ marginTop: 12, padding: 14, border: '1px dashed var(--border)', borderRadius: 8, background: 'rgba(124,106,247,0.04)' }}>
              <div className="row gap-2" style={{ marginBottom: 6 }}>
                <I_.spark size={13} style={{ color: 'var(--primary-2)' }} />
                <div style={{ fontSize: 12, fontWeight: 500 }}>Preset</div>
              </div>
              <div className="mono" style={{ fontSize: 11, color: 'var(--ts)', marginBottom: 10 }}>Save these choices for the next manuscript.</div>
              <div className="row gap-2">
                <button className="btn btn-ghost btn-sm">Load preset</button>
                <button className="btn btn-ghost btn-sm"><I_.pin size={12} /> Save as default</button>
              </div>
            </div>
          </div>
        </div>

        {/* RIGHT: preview */}
        <div style={{ display: 'flex', flexDirection: 'column', minHeight: 0 }}>
          <div className="row" style={{ padding: '14px 24px', borderBottom: '1px solid var(--border)' }}>
            <span style={{ fontSize: 13, fontWeight: 500 }}>Live preview</span>
            <span className="badge muted" style={{ marginLeft: 8 }}>Chapter 1 of 14</span>
            <div className="row gap-2" style={{ marginLeft: 'auto' }}>
              <span className="badge" style={{ background: 'rgba(245,158,11,0.10)', color: 'var(--warning)', borderColor: 'rgba(245,158,11,0.28)' }}>
                <span style={{ width: 8, height: 8, borderRadius: 2, background: 'rgba(245,158,11,0.5)' }}></span>changed
              </span>
              <span className="badge" style={{ background: 'rgba(239,68,68,0.10)', color: 'var(--danger)', borderColor: 'rgba(239,68,68,0.28)' }}>
                <span style={{ width: 8, height: 8, borderRadius: 2, background: 'rgba(239,68,68,0.4)' }}></span>removed
              </span>
              {previewing && <span className="badge muted"><span className="api-dot" style={{ background: 'var(--ts)', boxShadow: 'none', animation: 'pulse 1s infinite' }}></span>updating</span>}
            </div>
          </div>
          <div style={{ flex: 1, overflow: 'auto', padding: '20px 28px' }}>
            <PreviewBody opts={opts} />
          </div>
          <div className="row" style={{ padding: '14px 24px', borderTop: '1px solid var(--border)' }}>
            <div className="row gap-3" style={{ fontSize: 12, color: 'var(--ts)' }}>
              <ChapterList />
            </div>
            <button className="btn btn-primary" style={{ marginLeft: 'auto' }} onClick={onProcess}>
              Process manuscript <I_.arrR size={13} />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

function PreviewBody({ opts }) {
  // Show diff-styled cleaned content
  const ch = "Chapter Three.";
  const num = opts.numbers === 'Expand' ? 'fifty thousand dollars' : opts.numbers === 'Literal' ? 'fifty thousand dollar sign' : '$50,000';
  const bullet = opts.bullets === 'Prose' ? 'First, build a six-month buffer. Second, eliminate high-interest debt. Third, automate retirement contributions.'
              : opts.bullets === 'Numbered' ? 'Number one, build a six-month buffer. Number two, eliminate high-interest debt. Number three, automate retirement contributions.'
              : '';
  const url = opts.urls === 'Keep' ? 'h t t p s colon slash slash narrato dot studio'
            : opts.urls === 'Placeholder' ? 'link in the show notes'
            : '';
  return (
    <div className="mono" style={{ fontSize: 13, lineHeight: 1.85, color: 'var(--tp)', maxWidth: 720 }}>
      {opts.headings !== 'Skip' && <div><Hl>{ch}</Hl></div>}
      <p>The most common money mistake in your twenties isn't spending too much — it's failing to start. By thirty, the gap between the saver who began at twenty-two and the saver who waits until twenty-eight has widened to <Hl>{num}</Hl> in compounded value.</p>
      {opts.bullets !== 'Skip' && bullet && <p><Hl>{bullet}</Hl></p>}
      {opts.bullets === 'Skip' && <p><Rm>• Build a six-month buffer.</Rm> <Rm>• Eliminate high-interest debt.</Rm> <Rm>• Automate retirement contributions.</Rm></p>}
      <p>If you remember nothing else from this chapter, remember the order: protect, eliminate, automate. Read more {url ? <Hl>{url}</Hl> : <Rm>https://narrato.studio</Rm>}.</p>
      {opts.tables === 'Placeholder' ? <p><Hl>Table: see ebook for details.</Hl></p>
        : <p><Hl>By age twenty-five, savings of ten percent.</Hl> <Hl>By thirty, fifteen percent.</Hl> <Hl>By thirty-five, twenty percent of gross income.</Hl></p>}
      {opts.worksheets === 'Placeholder'
        ? <p><Hl>Worksheet: see companion PDF.</Hl></p>
        : <p><Rm>Worksheet 1.1 — Net Worth Snapshot</Rm></p>}
    </div>
  );
}
function Hl({ children }) { return <span style={{ background: 'rgba(245,158,11,0.14)', color: '#FCD9A0', padding: '0 3px', borderRadius: 3 }}>{children}</span>; }
function Rm({ children }) { return <span style={{ background: 'rgba(239,68,68,0.12)', color: 'rgba(239,68,68,0.85)', padding: '0 3px', borderRadius: 3, textDecoration: 'line-through' }}>{children}</span>; }

function ChapterList() {
  const I_ = window.I;
  const ch = [
    '01 · The Wealth Assessment',
    '02 · The Psychology of Money',
    '03 · The Wealth Stages',
    '04 · Your Decade Advantage',
    '05 · Risk in Your Twenties',
    '+ 9 more',
  ];
  return (
    <>
      <I_.list size={13} />
      <span>14 chapters · </span>
      {ch.slice(0, 3).map((c, i) => <span key={i} className="mono" style={{ color: 'var(--ts)' }}>{c}{i < 2 ? ',' : ''}</span>)}
      <span style={{ color: 'var(--tm)' }}>+ 11 more</span>
    </>
  );
}

window.Ingest = Ingest;
