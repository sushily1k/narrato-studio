// generate.jsx — Setup + Live progress
function Generate({ phase, setPhase, setPipelineState }) {
  return phase === 'setup' ? <GenerateSetup onStart={() => setPhase('running')} />
                           : <GenerateLive onCancel={() => setPhase('setup')} onDone={() => { setPhase('complete'); setPipelineState(s => ({ ...s, generate: 'complete', repair: 'available', export: 'available' })); }} />;
}

const VOICES = [
  { name: 'Sushil Sharma',   initials: 'SS', default: true,  added: '3 days ago', tone: 'Warm, mid-tone' },
  { name: 'Ana Lima',         initials: 'AL', default: false, added: '1 week ago',  tone: 'Bright, fast' },
  { name: 'Reader Reference', initials: 'RR', default: false, added: '2 weeks ago', tone: 'Reference clip' },
];

function GenerateSetup({ onStart }) {
  const I_ = window.I;
  const [voice, setVoice] = React.useState('Sushil Sharma');
  const [temp, setTemp] = React.useState(0.7);
  const [silence, setSilence] = React.useState(0.5);
  const [scope, setScope] = React.useState('all');

  return (
    <div style={{ padding: '32px 40px 60px', maxWidth: 1100, margin: '0 auto' }}>
      <div className="row" style={{ marginBottom: 6 }}>
        <span className="mono" style={{ fontSize: 11, color: 'var(--tm)', letterSpacing: '0.08em' }}>STAGE 03 · GENERATE</span>
      </div>
      <h1 className="h-title" style={{ margin: '0 0 6px' }}>Set the voice. Set the dials. Press go.</h1>
      <p className="h-sub" style={{ margin: '0 0 28px' }}>Generation runs locally with Chatterbox Turbo. Around 6× realtime on M2 Pro; expect ~90 minutes for an 8-hour book.</p>

      {/* Voice picker */}
      <div className="card" style={{ marginBottom: 18 }}>
        <div className="row" style={{ padding: '16px 20px', borderBottom: '1px solid var(--border)' }}>
          <div>
            <div style={{ fontSize: 14, fontWeight: 600 }}>Voice</div>
            <div style={{ fontSize: 12, color: 'var(--ts)', marginTop: 2 }}>Pick the cloned voice that will read this book.</div>
          </div>
          <button className="btn btn-ghost btn-sm" style={{ marginLeft: 'auto' }}><I_.plus size={12} /> Add voice</button>
        </div>
        <div style={{ padding: 20, display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12 }}>
          {VOICES.map(v => {
            const on = v.name === voice;
            return (
              <div key={v.name} onClick={() => setVoice(v.name)}
                style={{ padding: 16, borderRadius: 8, border: `1px solid ${on ? 'var(--primary)' : 'var(--border)'}`, background: on ? 'var(--primary-glow)' : 'var(--surface)', cursor: 'pointer', position: 'relative', boxShadow: on ? '0 0 0 4px var(--primary-glow), 0 8px 24px rgba(124,106,247,0.25)' : 'none', transition: 'all 200ms var(--ease)' }}>
                <div className="row gap-3" style={{ marginBottom: 12 }}>
                  <div style={{ width: 36, height: 36, borderRadius: 999, background: 'linear-gradient(135deg, #8e7df9, #6c58f0)', display: 'grid', placeItems: 'center', fontSize: 12, fontWeight: 600, letterSpacing: '0.04em' }}>
                    {v.initials}
                  </div>
                  {v.default && <span className="badge muted" style={{ marginLeft: 'auto' }}><I_.star size={10} style={{ color: 'var(--warning)', fill: 'currentColor' }} /> default</span>}
                  {on && !v.default && <I_.check size={14} style={{ color: 'var(--primary-2)', marginLeft: 'auto' }} />}
                </div>
                <div style={{ fontSize: 13, fontWeight: 500 }}>{v.name}</div>
                <div style={{ fontSize: 11, color: 'var(--ts)', marginTop: 2 }}>{v.tone}</div>
                <div className="row gap-2" style={{ marginTop: 10 }}>
                  <button className="btn btn-ghost btn-sm" style={{ height: 24, padding: '0 8px' }} onClick={(e) => e.stopPropagation()}><I_.play size={10} /> Preview</button>
                  <span className="mono" style={{ marginLeft: 'auto', fontSize: 10, color: 'var(--tm)' }}>{v.added}</span>
                </div>
              </div>
            );
          })}
          <div onClick={() => alert('Add voice modal')} style={{ padding: 16, borderRadius: 8, border: '1.5px dashed var(--border)', cursor: 'pointer', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', minHeight: 132, color: 'var(--ts)' }}>
            <I_.plus size={18} />
            <div style={{ fontSize: 12, marginTop: 8 }}>Add voice</div>
          </div>
        </div>
      </div>

      {/* Settings */}
      <div className="card card-pad" style={{ marginBottom: 18 }}>
        <div className="row" style={{ marginBottom: 16 }}>
          <div style={{ fontSize: 14, fontWeight: 600 }}>Generation settings</div>
          <span className="badge muted" style={{ marginLeft: 'auto' }}><I_.gear size={11} /> Advanced</span>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 24 }}>
          <Slider label="Temperature" min={0.1} max={1.0} step={0.05} value={temp} onChange={setTemp}
                  hint="Lower = consistent, higher = expressive" />
          <Slider label="Silence between sentences" min={0.2} max={1.0} step={0.05} value={silence} onChange={setSilence} unit="s"
                  hint="Long pauses for chapter breaks, short for prose" />
          <div>
            <label className="label">Chunk size</label>
            <div className="seg" style={{ width: '100%', display: 'grid', gridTemplateColumns: '1fr 1fr', opacity: 0.55 }}>
              <button className="on">Auto</button>
              <button disabled>Manual</button>
            </div>
            <div className="mono" style={{ fontSize: 11, color: 'var(--tm)', marginTop: 8 }}>Locked for v1 · sentence-aware splitter</div>
          </div>
        </div>
      </div>

      {/* Scope */}
      <div className="card card-pad" style={{ marginBottom: 22 }}>
        <div className="row" style={{ marginBottom: 14 }}>
          <div>
            <div style={{ fontSize: 14, fontWeight: 600 }}>What should we generate?</div>
            <div style={{ fontSize: 12, color: 'var(--ts)', marginTop: 2 }}>Approved chapters only — pending chapters are skipped automatically.</div>
          </div>
          <div className="seg" style={{ marginLeft: 'auto' }}>
            <button className={scope === 'all' ? 'on' : ''} onClick={() => setScope('all')}>All approved</button>
            <button className={scope === 'range' ? 'on' : ''} onClick={() => setScope('range')}>Pick range</button>
          </div>
        </div>
        {scope === 'all' ? (
          <div className="row gap-4" style={{ padding: '4px 0' }}>
            <Stat k="Chapters" v="14" />
            <Stat k="Approved" v="14" tone="emerald" />
            <Stat k="Chunks (estimated)" v="2,391" />
            <Stat k="ETA (M2 Pro)" v="~1h 32m" tone="violet" />
            <Stat k="Output size" v="~480 MB" />
          </div>
        ) : (
          <div className="row gap-3">
            <input className="input mono" placeholder="1, 3, 5-8" style={{ maxWidth: 240 }} />
            <span className="mono" style={{ fontSize: 12, color: 'var(--ts)' }}>e.g. <span style={{ color: 'var(--tp)' }}>1, 3, 5-8</span> — generates chapters 1, 3, and 5 through 8.</span>
          </div>
        )}
      </div>

      <button className="btn btn-primary" style={{ width: '100%', height: 52, fontSize: 15, justifyContent: 'center', borderRadius: 10 }} onClick={onStart}>
        <I_.zap size={16} /> Start generation
      </button>
      <div className="mono" style={{ marginTop: 10, fontSize: 11, color: 'var(--tm)', textAlign: 'center' }}>
        Generation runs in the background. You can leave this page; we'll keep going.
      </div>
    </div>
  );
}

function Slider({ label, min, max, step, value, onChange, unit = '', hint }) {
  const pct = ((value - min) / (max - min)) * 100;
  return (
    <div>
      <div className="row" style={{ marginBottom: 8 }}>
        <label className="label" style={{ margin: 0 }}>{label}</label>
        <span className="mono" style={{ marginLeft: 'auto', fontSize: 12, color: 'var(--tp)' }}>{value.toFixed(2)}{unit}</span>
      </div>
      <div style={{ position: 'relative', height: 18, display: 'flex', alignItems: 'center' }}>
        <div style={{ position: 'absolute', inset: '8px 0', borderRadius: 3, background: 'var(--raised)' }}></div>
        <div style={{ position: 'absolute', top: 8, left: 0, height: 4, width: `${pct}%`, borderRadius: 3, background: 'var(--primary)' }}></div>
        <input type="range" min={min} max={max} step={step} value={value} onChange={e => onChange(parseFloat(e.target.value))}
               style={{ position: 'absolute', inset: 0, width: '100%', opacity: 0, cursor: 'pointer' }} />
        <div style={{ position: 'absolute', left: `calc(${pct}% - 7px)`, width: 14, height: 14, borderRadius: '50%', background: 'white', boxShadow: '0 0 0 1px rgba(0,0,0,0.2), 0 4px 12px var(--primary-glow-strong)', pointerEvents: 'none' }}></div>
      </div>
      {hint && <div className="mono" style={{ marginTop: 8, fontSize: 11, color: 'var(--tm)' }}>{hint}</div>}
    </div>
  );
}

function Stat({ k, v, tone }) {
  const color = tone === 'emerald' ? 'var(--accent)' : tone === 'violet' ? 'var(--primary-2)' : 'var(--tp)';
  return (
    <div style={{ flex: 1, padding: '6px 0' }}>
      <div style={{ fontSize: 11, color: 'var(--tm)', textTransform: 'uppercase', letterSpacing: '0.06em', fontWeight: 500 }}>{k}</div>
      <div className="mono" style={{ fontSize: 18, fontWeight: 600, marginTop: 4, color }}>{v}</div>
    </div>
  );
}

/* ─── Live progress ─────────────────────────────── */

function GenerateLive({ onCancel, onDone }) {
  const I_ = window.I;
  const [tick, setTick] = React.useState(0);
  React.useEffect(() => { const id = setInterval(() => setTick(t => t + 1), 250); return () => clearInterval(id); }, []);

  const chapters = [
    { n: 1, t: 'The Wealth Assessment',     state: 'complete', pct: 100, chunks: '168/168' },
    { n: 2, t: 'The Psychology of Money',   state: 'complete', pct: 100, chunks: '212/212' },
    { n: 3, t: 'The Wealth Stages',         state: 'complete', pct: 100, chunks: '184/184' },
    { n: 4, t: 'Your Decade Advantage',     state: 'running',  pct: 47 + (tick % 20) / 20 * 3, chunks: '201/428' },
    { n: 5, t: 'Risk in Your Twenties',     state: 'queued',   pct: 0,   chunks: '—' },
    { n: 6, t: 'Compounding Belief',        state: 'queued',   pct: 0,   chunks: '—' },
    { n: 7, t: 'The Six Month Buffer',      state: 'queued',   pct: 0,   chunks: '—' },
    { n: 8, t: 'Debt as a Decision',        state: 'failed',   pct: 32,  chunks: '94/284', err: 'MPS OOM at chunk 95' },
    { n: 9, t: 'Skills That Compound',      state: 'queued',   pct: 0,   chunks: '—' },
    { n: 10, t: 'The Three Income Engines', state: 'queued',  pct: 0,   chunks: '—' },
  ];
  const overall = 32 + (tick % 40) / 40 * 0.6;

  return (
    <div style={{ height: '100%', display: 'flex', flexDirection: 'column', minHeight: 0 }}>
      {/* Hero progress */}
      <div style={{ padding: '24px 40px 22px', borderBottom: '1px solid var(--border)', background: 'linear-gradient(180deg, rgba(124,106,247,0.05), transparent)' }}>
        <div className="row" style={{ marginBottom: 14 }}>
          <span className="mono" style={{ fontSize: 11, color: 'var(--primary-2)', letterSpacing: '0.08em' }}>● GENERATING</span>
          <span style={{ fontSize: 13, color: 'var(--ts)', marginLeft: 14 }}>The Wealth Decade · narrated by <b style={{ color: 'var(--tp)', fontWeight: 500 }}>Sushil Sharma</b></span>
          <div className="row gap-2" style={{ marginLeft: 'auto' }}>
            <button className="btn btn-ghost btn-sm"><I_.pause size={12} /> Pause all</button>
            <button className="btn btn-danger btn-sm" onClick={onCancel}><I_.x size={12} /> Cancel</button>
          </div>
        </div>
        <div className="row" style={{ alignItems: 'baseline', marginBottom: 10 }}>
          <span className="mono" style={{ fontSize: 48, fontWeight: 700, letterSpacing: '-0.03em', lineHeight: 1 }}>{overall.toFixed(1)}<span style={{ color: 'var(--ts)' }}>%</span></span>
          <div className="row gap-4" style={{ marginLeft: 24, color: 'var(--ts)', fontSize: 13 }}>
            <span>Chapters <span className="mono" style={{ color: 'var(--tp)' }}>3/14</span></span>
            <span style={{ color: 'var(--tx)' }}>·</span>
            <span>Chunks <span className="mono" style={{ color: 'var(--tp)' }}>765/2,391</span></span>
            <span style={{ color: 'var(--tx)' }}>·</span>
            <span>ETA <span className="mono" style={{ color: 'var(--tp)' }}>1h 12m</span></span>
            <span style={{ color: 'var(--tx)' }}>·</span>
            <span>Elapsed <span className="mono" style={{ color: 'var(--tp)' }}>21m 04s</span></span>
          </div>
          <button className="btn btn-primary btn-sm" style={{ marginLeft: 'auto' }} onClick={onDone}>Skip to complete</button>
        </div>
        <div style={{ height: 6, background: 'var(--raised)', borderRadius: 999, overflow: 'hidden' }}>
          <div style={{ width: `${overall}%`, height: '100%', background: 'linear-gradient(90deg, #7C6AF7 0%, #9486FA 60%, #10B981 120%)', transition: 'width 200ms linear', boxShadow: '0 0 16px var(--primary-glow-strong)' }}></div>
        </div>
      </div>

      {/* Queue table */}
      <div style={{ flex: 1, overflow: 'auto', padding: '20px 40px 24px' }}>
        <div className="row" style={{ marginBottom: 12 }}>
          <div style={{ fontSize: 13, fontWeight: 600 }}>Chapter queue</div>
          <span className="badge muted" style={{ marginLeft: 10 }}>auto-scrolls to active</span>
        </div>
        <div className="card" style={{ overflow: 'hidden' }}>
          <div className="row" style={{ padding: '10px 16px', borderBottom: '1px solid var(--border-soft)', fontSize: 11, color: 'var(--tm)', textTransform: 'uppercase', letterSpacing: '0.06em', fontWeight: 500 }}>
            <span style={{ width: 28 }}>#</span>
            <span style={{ width: 280 }}>Chapter</span>
            <span style={{ width: 110 }}>Status</span>
            <span style={{ flex: 1 }}>Progress</span>
            <span style={{ width: 90 }}>Chunks</span>
            <span style={{ width: 140 }}>Action</span>
          </div>
          {chapters.map(c => <QueueRow key={c.n} c={c} />)}
        </div>

        {/* Now-playing player */}
        <div className="card" style={{ marginTop: 20, padding: 18 }}>
          <div className="row gap-3" style={{ marginBottom: 12 }}>
            <I_.check size={14} style={{ color: 'var(--accent)' }} />
            <span style={{ fontSize: 13, fontWeight: 500 }}>Chapter 03 · The Wealth Stages</span>
            <span className="badge emerald">36m 14s · rendered</span>
            <div className="row gap-2" style={{ marginLeft: 'auto' }}>
              <button className="btn btn-ghost btn-sm"><I_.flag size={12} /> Flag for repair</button>
              <button className="btn btn-ghost btn-sm"><I_.download size={12} /> WAV</button>
            </div>
          </div>
          <Waveform progress={0.34} />
          <div className="row" style={{ marginTop: 10 }}>
            <button className="btn btn-icon btn-ghost" style={{ width: 36, height: 36, borderRadius: 999 }}><I_.play size={13} /></button>
            <span className="mono" style={{ marginLeft: 12, fontSize: 12, color: 'var(--tp)' }}>12:18 <span style={{ color: 'var(--tm)' }}> / 36:14</span></span>
            <span className="mono" style={{ marginLeft: 'auto', fontSize: 11, color: 'var(--tm)' }}>narrato_03_wealth-stages.wav</span>
          </div>
        </div>
      </div>
    </div>
  );
}

function QueueRow({ c }) {
  const I_ = window.I;
  const tone = c.state === 'complete' ? 'emerald' : c.state === 'running' ? 'violet' : c.state === 'failed' ? 'danger' : 'muted';
  const label = c.state === 'complete' ? 'Complete' : c.state === 'running' ? 'Generating' : c.state === 'failed' ? 'Failed' : 'Queued';
  const dot = tone === 'emerald' ? 'var(--accent)' : tone === 'violet' ? 'var(--primary)' : tone === 'danger' ? 'var(--danger)' : 'var(--tm)';
  return (
    <div className="row" style={{ padding: '12px 16px', borderTop: '1px solid var(--border-soft)', fontSize: 13, background: c.state === 'running' ? 'rgba(124,106,247,0.05)' : 'transparent' }}>
      <span className="mono" style={{ width: 28, color: 'var(--tm)' }}>{String(c.n).padStart(2,'0')}</span>
      <span style={{ width: 280, color: 'var(--tp)' }}>{c.t}</span>
      <span style={{ width: 110, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
        <span style={{ width: 7, height: 7, borderRadius: '50%', background: dot, animation: c.state === 'running' ? 'pulse 1.4s infinite' : 'none' }}></span>
        <span style={{ color: dot, fontWeight: 500, fontSize: 12 }}>{label}</span>
      </span>
      <span style={{ flex: 1, paddingRight: 24 }}>
        {c.state === 'queued' ? (
          <span className="mono" style={{ color: 'var(--tx)' }}>—</span>
        ) : (
          <div style={{ height: 4, background: 'var(--raised)', borderRadius: 999, overflow: 'hidden' }}>
            <div style={{ width: `${c.pct}%`, height: '100%', background: c.state === 'failed' ? 'var(--danger)' : c.state === 'complete' ? 'var(--accent)' : 'var(--primary)', transition: 'width 300ms linear' }}></div>
          </div>
        )}
        {c.err && <div className="mono" style={{ fontSize: 11, color: 'var(--danger)', marginTop: 4 }}>{c.err}</div>}
      </span>
      <span className="mono" style={{ width: 90, fontSize: 12, color: 'var(--ts)' }}>{c.chunks}</span>
      <span style={{ width: 140 }}>
        {c.state === 'complete' && <button className="btn btn-ghost btn-sm" style={{ height: 26 }}><I_.play size={11} /> Play</button>}
        {c.state === 'running' && <span className="mono" style={{ fontSize: 11, color: 'var(--primary-2)' }}>chunk 201/428</span>}
        {c.state === 'failed' && <button className="btn btn-ghost btn-sm" style={{ height: 26, color: 'var(--danger)', borderColor: 'rgba(239,68,68,0.3)' }}>Retry</button>}
        {c.state === 'queued' && <span className="mono" style={{ fontSize: 11, color: 'var(--tx)' }}>—</span>}
      </span>
    </div>
  );
}

function Waveform({ progress = 0.3 }) {
  // CSS-only bars
  const bars = React.useMemo(() => Array.from({ length: 100 }, (_, i) => {
    const a = Math.sin(i * 0.5) * 0.5 + Math.cos(i * 0.13) * 0.4 + Math.sin(i * 0.31) * 0.3;
    return 12 + Math.abs(a) * 22 + (i % 3 === 0 ? 6 : 0);
  }), []);
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 2, height: 44 }}>
      {bars.map((h, i) => {
        const played = i / bars.length < progress;
        return <div key={i} style={{ width: 2, height: h, borderRadius: 1, background: played ? 'var(--primary)' : 'var(--tx)', flex: 'none' }}></div>;
      })}
    </div>
  );
}

window.Generate = Generate;
window.Waveform = Waveform;
