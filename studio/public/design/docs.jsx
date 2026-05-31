// docs.jsx — Help & Docs
const DOC_SECTIONS = [
  { group: 'Getting started', items: ['What is Narrato?', 'System requirements', 'Install in 60 seconds', 'Your first audiobook'] },
  { group: 'The pipeline',    items: ['Stage 1 · Manuscript prep', 'Stage 2 · Reviewing scripts', 'Stage 3 · Generating audio', 'Stage 4 · Repair & export'] },
  { group: 'Voice library',   items: ['Recording a reference', 'File requirements', 'Perth watermark'] },
  { group: 'CLI reference',   items: ['Command index', 'Common workflows', '--json output'] },
  { group: 'FAQ',             items: ['Why is generation slow?', 'Using a third-party voice', 'ACX & Findaway requirements', 'Reporting a bug'] },
  { group: 'Troubleshooting', items: ['API server won\'t start', 'MPS out of memory', 'Audio artifacts', 'DOCX formatting'] },
];

function Docs() {
  const I_ = window.I;
  const [active, setActive] = React.useState('Install in 60 seconds');
  const [q, setQ] = React.useState('');

  return (
    <div style={{ height: '100%', display: 'flex', minHeight: 0 }}>
      <aside style={{ width: 260, borderRight: '1px solid var(--border)', background: 'var(--surface)', padding: '18px 12px', overflow: 'auto' }}>
        <div style={{ position: 'relative', marginBottom: 18, padding: '0 4px' }}>
          <I_.search size={13} style={{ position: 'absolute', left: 14, top: 9, color: 'var(--tm)' }} />
          <input className="input" placeholder="Search docs…" value={q} onChange={e => setQ(e.target.value)} style={{ paddingLeft: 32, height: 32 }} />
        </div>
        {DOC_SECTIONS.map(s => (
          <div key={s.group} style={{ marginBottom: 12 }}>
            <div className="sb-section">{s.group}</div>
            {s.items.filter(i => i.toLowerCase().includes(q.toLowerCase())).map(i => (
              <div key={i} className={`sb-item ${i === active ? 'active' : ''}`}
                   onClick={() => setActive(i)}
                   style={{ paddingLeft: 14, fontSize: 12.5 }}>
                <span>{i}</span>
              </div>
            ))}
          </div>
        ))}
      </aside>

      <div style={{ flex: 1, overflow: 'auto' }}>
        <div style={{ maxWidth: 760, margin: '0 auto', padding: '48px 48px 80px' }}>
          {active === 'Install in 60 seconds' ? <DocsInstall />
            : active === 'CLI reference' ? <DocsCLI />
            : active === 'Command index' ? <DocsCLI />
            : active === 'Stage 3 · Generating audio' ? <DocsStage3 />
            : active === 'Perth watermark' ? <DocsWatermark />
            : <DocsGeneric title={active} />}
        </div>
      </div>
    </div>
  );
}

function DocsInstall() {
  const I_ = window.I;
  return (
    <article>
      <div className="row" style={{ marginBottom: 8 }}>
        <span className="mono" style={{ fontSize: 11, color: 'var(--tm)', letterSpacing: '0.08em' }}>GETTING STARTED · 3 MIN READ</span>
      </div>
      <h1 style={{ fontSize: 32, fontWeight: 600, letterSpacing: '-0.02em', margin: '0 0 14px' }}>Install in 60 seconds.</h1>
      <p style={{ fontSize: 16, color: 'var(--ts)', lineHeight: 1.6, margin: '0 0 28px' }}>
        A single shell command pulls the CLI, the FastAPI server, and the studio web UI. Apple Silicon and CUDA are both first-class. Nothing leaves your machine.
      </p>

      <h2 style={{ fontSize: 18, fontWeight: 600, margin: '32px 0 12px' }}>One-line install</h2>
      <CodeBlock lang="bash" lines={[
        ['$', 'curl -fsSL https://narrato.studio/install.sh | sh'],
      ]} />
      <p style={{ fontSize: 14, color: 'var(--ts)', lineHeight: 1.6 }}>
        That script verifies your platform, downloads the right binary (M-series, x86_64, CUDA), and registers <span className="mono" style={{ color: 'var(--tp)' }}>narrato</span> on your <span className="mono" style={{ color: 'var(--tp)' }}>$PATH</span>.
      </p>

      <h2 style={{ fontSize: 18, fontWeight: 600, margin: '32px 0 12px' }}>Verify the install</h2>
      <CodeBlock lang="bash" lines={[
        ['$', 'narrato status'],
        ['', 'Narrato 1.0.0  (build a4f7c2)'],
        ['', 'API server          ● running on :8765'],
        ['', 'Backend             ● Chatterbox Turbo · MPS · 16 GB'],
        ['', 'Voices              3 registered · default Sushil Sharma'],
        ['', 'Current project     (none) — run `narrato new` to start'],
      ]} />

      <h2 style={{ fontSize: 18, fontWeight: 600, margin: '32px 0 12px' }}>Open the studio</h2>
      <CodeBlock lang="bash" lines={[
        ['$', 'narrato studio'],
        ['', '→ Opening http://127.0.0.1:8765/ in your default browser…'],
      ]} />

      <div className="card card-pad" style={{ marginTop: 28, background: 'rgba(16,185,129,0.04)', borderColor: 'rgba(16,185,129,0.22)' }}>
        <div className="row gap-3" style={{ alignItems: 'flex-start' }}>
          <I_.check size={15} style={{ color: 'var(--accent)', marginTop: 1 }} />
          <div style={{ fontSize: 13, color: 'var(--ts)', lineHeight: 1.6 }}>
            That's it. From here, jump to <a style={{ color: 'var(--primary-2)', textDecoration: 'none' }} href="#">Your first audiobook</a> for a 5-step quickstart.
          </div>
        </div>
      </div>
    </article>
  );
}

function DocsCLI() {
  const cmds = [
    { c: 'narrato new',                                      d: 'interactive project setup wizard' },
    { c: 'narrato ingest <file> [--numbers expand]',          d: 'process manuscript with cleanup options' },
    { c: 'narrato scripts list',                              d: 'list chapters with approval status' },
    { c: 'narrato scripts edit <chapter>',                    d: 'open chapter in $EDITOR' },
    { c: 'narrato scripts approve <chapter|all>',             d: 'mark chapters approved' },
    { c: 'narrato generate --voice <name> --only 1,3,5-8',    d: 'batch TTS with range, --resume to continue' },
    { c: 'narrato repair clip "text" --voice <name>',         d: 'render a replacement clip' },
    { c: 'narrato repair patch ch08 --find … --replace …',     d: 'whisper-align + ffmpeg-splice into existing audio' },
    { c: 'narrato repair regen ch08',                          d: 'regenerate a full chapter' },
    { c: 'narrato export --format mp3 --merge',                d: 'export final files; --output to override path' },
    { c: 'narrato voices add <file> --name "Sushil"',          d: 'register a reference voice' },
    { c: 'narrato watermark check <file>',                     d: 'detect Perth watermark' },
    { c: 'narrato studio',                                     d: 'open the web UI in your browser' },
  ];
  return (
    <article>
      <div className="row" style={{ marginBottom: 8 }}>
        <span className="mono" style={{ fontSize: 11, color: 'var(--tm)', letterSpacing: '0.08em' }}>CLI REFERENCE</span>
      </div>
      <h1 style={{ fontSize: 32, fontWeight: 600, letterSpacing: '-0.02em', margin: '0 0 14px' }}>Command index.</h1>
      <p style={{ fontSize: 16, color: 'var(--ts)', lineHeight: 1.6, margin: '0 0 28px' }}>
        One binary, plain-text by default, <span className="mono" style={{ color: 'var(--tp)' }}>--json</span> on every command for scripting. Every error suggests the next action.
      </p>

      <div className="card" style={{ overflow: 'hidden' }}>
        {cmds.map((cm, i) => (
          <div key={i} className="row" style={{ padding: '13px 18px', borderTop: i > 0 ? '1px solid var(--border-soft)' : 'none', alignItems: 'flex-start' }}>
            <div className="mono" style={{ fontSize: 12.5, color: 'var(--tp)', flex: 1, lineHeight: 1.6 }}>{cm.c}</div>
            <div style={{ width: 320, fontSize: 12, color: 'var(--ts)', lineHeight: 1.6 }}>{cm.d}</div>
          </div>
        ))}
      </div>

      <h2 style={{ fontSize: 18, fontWeight: 600, margin: '36px 0 12px' }}>Live progress in the terminal</h2>
      <CodeBlock lang="bash" lines={[
        ['$', 'narrato generate --voice "Sushil Sharma"'],
        ['', ''],
        ['', 'Generating audiobook · The Wealth Decade'],
        ['', '  Chapter 02/14 · The Psychology of Money'],
        ['', '  ████████████░░░░░░░░░░░░░  48%  · chunk 201/428 · ETA 1h 47m'],
        ['', ''],
        ['', '  ✓ Chapter 01 · The Wealth Assessment    32m 14s'],
        ['', '  ⚡ Chapter 02 · The Psychology of Money  generating…'],
        ['', '  ○ Chapter 03 · The Wealth Stages         queued'],
        ['', '  ○ Chapter 04 · Your Decade Advantage     queued'],
      ]} />

      <h2 style={{ fontSize: 18, fontWeight: 600, margin: '36px 0 12px' }}>JSON output for scripting</h2>
      <CodeBlock lang="json" lines={[
        ['', '{'],
        ['', '  "event": "chunk_complete",'],
        ['', '  "chapter_id": 2,'],
        ['', '  "chunk": 201,'],
        ['', '  "total_chunks": 428,'],
        ['', '  "eta_seconds": 6420'],
        ['', '}'],
      ]} />
    </article>
  );
}

function DocsStage3() {
  return (
    <article>
      <div className="row" style={{ marginBottom: 8 }}>
        <span className="mono" style={{ fontSize: 11, color: 'var(--tm)', letterSpacing: '0.08em' }}>THE PIPELINE · STAGE 3</span>
      </div>
      <h1 style={{ fontSize: 32, fontWeight: 600, letterSpacing: '-0.02em', margin: '0 0 14px' }}>Generating audio.</h1>
      <p style={{ fontSize: 16, color: 'var(--ts)', lineHeight: 1.6, margin: '0 0 28px' }}>
        Chatterbox Turbo runs locally and produces speech in your chosen voice. The studio chunks each chapter, generates in parallel where it can, and streams progress over WebSocket.
      </p>
      <h2 style={{ fontSize: 18, fontWeight: 600, margin: '28px 0 10px' }}>Pick a voice</h2>
      <p style={{ fontSize: 14, color: 'var(--ts)', lineHeight: 1.6 }}>Use a 30s–2min reference. Clean room, no music, single speaker. Phone recordings work but produce phone-y output.</p>
      <h2 style={{ fontSize: 18, fontWeight: 600, margin: '28px 0 10px' }}>What the temperature slider does</h2>
      <p style={{ fontSize: 14, color: 'var(--ts)', lineHeight: 1.6 }}>Lower (0.3–0.5) sounds steadier — good for instructional non-fiction. Higher (0.7–0.9) lets the model breathe more, which fiction often benefits from. Above 0.9 risks audible drift; try a 5-minute test before committing the whole book.</p>
      <h2 style={{ fontSize: 18, fontWeight: 600, margin: '28px 0 10px' }}>Resuming an interrupted run</h2>
      <p style={{ fontSize: 14, color: 'var(--ts)', lineHeight: 1.6 }}>Hit cancel or close the window — chunks already on disk are kept. Re-running with <span className="mono" style={{ color: 'var(--tp)' }}>--resume</span> picks up where you left off.</p>
    </article>
  );
}

function DocsWatermark() {
  return (
    <article>
      <div className="row" style={{ marginBottom: 8 }}>
        <span className="mono" style={{ fontSize: 11, color: 'var(--tm)', letterSpacing: '0.08em' }}>VOICE LIBRARY</span>
      </div>
      <h1 style={{ fontSize: 32, fontWeight: 600, letterSpacing: '-0.02em', margin: '0 0 14px' }}>Perth watermark.</h1>
      <p style={{ fontSize: 16, color: 'var(--ts)', lineHeight: 1.6, margin: '0 0 28px' }}>
        Chatterbox Turbo embeds an inaudible Perth watermark in every output. It does not affect listening, but it does identify generated speech to a verifier. Narrato detects it on every reference clip you upload so you know which voices were AI-generated upstream.
      </p>
      <h2 style={{ fontSize: 18, fontWeight: 600, margin: '28px 0 10px' }}>Disclosure</h2>
      <p style={{ fontSize: 14, color: 'var(--ts)', lineHeight: 1.6 }}>ACX requires that AI-narrated audiobooks be disclosed. We recommend a single line in your audiobook description: "Narrated using an AI voice trained on the author's own recordings."</p>
    </article>
  );
}

function DocsGeneric({ title }) {
  return (
    <article>
      <h1 style={{ fontSize: 32, fontWeight: 600, letterSpacing: '-0.02em', margin: '0 0 14px' }}>{title}</h1>
      <p style={{ fontSize: 16, color: 'var(--ts)', lineHeight: 1.6, margin: '0 0 28px' }}>This section of the docs is part of the v1 information architecture. Tap a different section in the sidebar to read installed pages.</p>
      <div className="card card-pad">
        <div style={{ fontSize: 13, color: 'var(--ts)', lineHeight: 1.6 }}>
          The full docs cover six groups: getting started, the pipeline, voice library, CLI reference, FAQ, and troubleshooting — mirroring the sidebar on your left.
        </div>
      </div>
    </article>
  );
}

function CodeBlock({ lang, lines }) {
  const Copy = window.I.copy;
  return (
    <div className="card" style={{ overflow: 'hidden', marginBottom: 14 }}>
      <div className="row" style={{ padding: '8px 14px', borderBottom: '1px solid var(--border)', background: 'var(--surface)' }}>
        <span className="mono" style={{ fontSize: 11, color: 'var(--tm)' }}>{lang}</span>
        <button className="btn btn-ghost btn-sm" style={{ marginLeft: 'auto', height: 24, padding: '0 8px', fontSize: 11 }}><Copy size={11} /> Copy</button>
      </div>
      <div className="mono" style={{ fontSize: 12.5, lineHeight: 1.75, padding: '14px 18px', background: 'var(--bg)' }}>
        {lines.map(([p, t], i) => (
          <div key={i} style={{ display: 'flex' }}>
            {p && <span style={{ color: 'var(--primary-2)', width: 18 }}>{p}</span>}
            <span style={{ color: t.startsWith('  ✓') ? 'var(--accent)' : t.startsWith('  ⚡') ? 'var(--primary-2)' : t.startsWith('  ○') ? 'var(--tm)' : 'var(--tp)' }}>{t}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

window.Docs = Docs;
