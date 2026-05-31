// dashboard.jsx
function Dashboard({ projectActive, setRoute, setProjectActive }) {
  const I_ = window.I;
  if (!projectActive) return <DashboardEmpty setProjectActive={setProjectActive} setRoute={setRoute} />;
  return <DashboardActive setRoute={setRoute} />;
}

function DashboardEmpty({ setProjectActive, setRoute }) {
  const I_ = window.I;
  return (
    <div style={{ padding: '80px 64px 48px', maxWidth: 1080, margin: '0 auto' }}>
      <div style={{ textAlign: 'center', marginBottom: 56 }}>
        <div style={{ display: 'inline-flex', alignItems: 'center', gap: 6, padding: '4px 10px', borderRadius: 999, background: 'var(--primary-glow)', border: '1px solid rgba(124,106,247,0.22)', fontSize: 11, color: 'var(--primary-2)', fontWeight: 500, marginBottom: 20 }}>
          <I_.bolt size={11} /> v1.0 · LOCAL-FIRST
        </div>
        <h1 style={{ fontSize: 48, fontWeight: 600, letterSpacing: '-0.03em', margin: '0 0 14px', lineHeight: 1.05 }}>
          Turn your manuscript into <span style={{ background: 'linear-gradient(120deg, #9486FA 0%, #7C6AF7 60%, #10B981 130%)', WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent' }}>an audiobook.</span>
        </h1>
        <p style={{ color: 'var(--ts)', fontSize: 16, margin: '0 0 28px', maxWidth: 580, marginLeft: 'auto', marginRight: 'auto', lineHeight: 1.5 }}>
          Your voice. Your story. On every device. Narrato runs entirely on your machine —
          no cloud, no subscription, no upload of unpublished work.
        </p>
        <div className="row" style={{ justifyContent: 'center', gap: 10 }}>
          <button className="btn btn-primary btn-lg" onClick={() => { setProjectActive(true); setRoute('ingest'); }}>
            <I_.plus size={15} /> New Project
          </button>
          <button className="btn btn-ghost btn-lg" onClick={() => setRoute('docs')}>
            <I_.book size={14} /> Read the docs
          </button>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 14, marginBottom: 48 }}>
        {[
          { icon: 'mic', title: 'Voice cloning', body: 'Drop a 30-second sample. Narrato learns your timbre and reads your manuscript in your voice.', tag: 'Chatterbox Turbo' },
          { icon: 'list', title: '4-stage pipeline', body: 'Ingest, edit, generate, repair. Every step is reviewable, every chapter is replayable.', tag: 'Reversible' },
          { icon: 'lock', title: 'Nothing leaves your laptop', body: 'No accounts, no telemetry. Audio renders on Apple Silicon MPS or NVIDIA CUDA.', tag: 'Local-first' },
        ].map((f, i) => {
          const Icon = I_[f.icon];
          return (
            <div key={i} className="card card-pad" style={{ position: 'relative' }}>
              <div style={{ width: 36, height: 36, borderRadius: 8, background: 'var(--primary-glow)', display: 'grid', placeItems: 'center', color: 'var(--primary-2)', marginBottom: 14 }}>
                <Icon size={18} />
              </div>
              <div style={{ fontSize: 14, fontWeight: 600, marginBottom: 6 }}>{f.title}</div>
              <div style={{ fontSize: 13, color: 'var(--ts)', lineHeight: 1.5, marginBottom: 14 }}>{f.body}</div>
              <span className="badge muted mono" style={{ fontSize: 10 }}>{f.tag}</span>
            </div>
          );
        })}
      </div>

      <div>
        <div className="row" style={{ marginBottom: 14 }}>
          <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--ts)', letterSpacing: '0.04em', textTransform: 'uppercase' }}>Recent Projects</div>
        </div>
        <div className="card" style={{ padding: 0 }}>
          <div className="empty" style={{ padding: '48px 24px' }}>
            <EmptyIllo />
            <h3>Your projects will appear here</h3>
            <p>Start a new project to ingest a manuscript and begin narration. Each project lives in <span className="mono" style={{ color: 'var(--ts)' }}>~/Narrato/projects/</span>.</p>
            <button className="btn btn-ghost" onClick={() => { setProjectActive(true); setRoute('ingest'); }}>
              <I_.plus size={14} /> Start a new project
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

function EmptyIllo() {
  return (
    <svg width="120" height="80" viewBox="0 0 120 80" fill="none" style={{ marginBottom: 4 }}>
      <rect x="14" y="16" width="60" height="48" rx="4" stroke="#26262C" strokeWidth="1.2" />
      <rect x="20" y="22" width="48" height="3" rx="1.5" fill="#26262C" />
      <rect x="20" y="29" width="36" height="2" rx="1" fill="#26262C" />
      <rect x="20" y="34" width="40" height="2" rx="1" fill="#26262C" />
      <rect x="20" y="39" width="30" height="2" rx="1" fill="#26262C" />
      <g opacity="0.9">
        <rect x="58" y="26" width="48" height="36" rx="4" fill="#111113" stroke="#7C6AF7" strokeWidth="1.2" />
        <path d="M64 44 L68 40 L72 46 L76 38 L80 48 L84 42 L88 50 L92 38 L96 46 L100 42" stroke="#7C6AF7" strokeWidth="1.4" fill="none" strokeLinecap="round" strokeLinejoin="round"/>
      </g>
    </svg>
  );
}

function DashboardActive({ setRoute }) {
  const I_ = window.I;
  const stages = [
    { id: 'ingest',   n: 1, label: 'Ingest',        sub: 'Manuscript cleaned',        status: 'Complete',    color: 'emerald', icon: 'upload' },
    { id: 'editor',   n: 2, label: 'Script Editor', sub: '12 of 14 chapters approved',status: 'In progress', color: 'violet',  icon: 'edit' },
    { id: 'generate', n: 3, label: 'Generate',      sub: 'Ready when scripts done',   status: 'Not started', color: 'muted',   icon: 'wave' },
    { id: 'repair',   n: 4, label: 'Repair & Export',sub: 'Available after generate', status: 'Locked',      color: 'muted',   icon: 'wrench' },
  ];

  const activity = [
    { time: '2 min ago',  text: 'Approved chapter 12 · The Decade Advantage',     icon: 'check', color: 'var(--accent)' },
    { time: '14 min ago', text: 'Edited chapter 11 · Family & Inheritance',       icon: 'edit',  color: 'var(--primary-2)' },
    { time: '38 min ago', text: 'Approved chapter 10 · Compounding Belief',       icon: 'check', color: 'var(--accent)' },
    { time: '1 hr ago',   text: 'Imported manuscript · wealth-decade-final.docx', icon: 'upload',color: 'var(--ts)' },
    { time: '1 hr ago',   text: 'Created project · The Wealth Decade',           icon: 'spark', color: 'var(--warning)' },
  ];

  return (
    <div style={{ padding: '32px 40px', maxWidth: 1280, margin: '0 auto' }}>
      <div className="row" style={{ marginBottom: 4 }}>
        <span className="badge violet"><span style={{ width: 5, height: 5, borderRadius: '50%', background: 'var(--primary)' }}></span>Active project</span>
      </div>
      <div className="row" style={{ alignItems: 'flex-end', gap: 18, marginBottom: 24 }}>
        <h1 className="h-title" style={{ margin: 0 }}>The Wealth Decade</h1>
        <div className="row gap-4" style={{ color: 'var(--ts)', fontSize: 13, marginBottom: 4 }}>
          <span><span className="mono" style={{ color: 'var(--tp)' }}>79,842</span> words</span>
          <span style={{ color: 'var(--tx)' }}>·</span>
          <span><span className="mono" style={{ color: 'var(--tp)' }}>~8h 52m</span> estimated</span>
          <span style={{ color: 'var(--tx)' }}>·</span>
          <span>14 chapters</span>
        </div>
        <div style={{ marginLeft: 'auto' }} className="row gap-2">
          <button className="btn btn-ghost btn-sm"><I_.folder size={13} /> Open folder</button>
          <button className="btn btn-ghost btn-sm"><I_.more size={14} /></button>
        </div>
      </div>

      {/* Pipeline strip */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12, marginBottom: 28 }}>
        {stages.map((s, i) => {
          const Icon = I_[s.icon];
          const cta = s.status === 'Complete' ? 'View' : s.status === 'In progress' ? 'Continue' : s.status === 'Locked' ? 'Locked' : 'Start';
          const disabled = s.status === 'Locked';
          return (
            <div key={s.id} className="card card-pad" style={{ position: 'relative', cursor: disabled ? 'not-allowed' : 'pointer', opacity: disabled ? 0.55 : 1, transition: 'all 200ms var(--ease)' }}
                 onClick={() => !disabled && setRoute(s.id === 'repair' ? 'repair' : s.id)}
                 onMouseEnter={(e) => !disabled && (e.currentTarget.style.borderColor = 'rgba(124,106,247,0.4)')}
                 onMouseLeave={(e) => !disabled && (e.currentTarget.style.borderColor = '')}>
              <div className="row" style={{ marginBottom: 14 }}>
                <span className="mono" style={{ fontSize: 11, color: 'var(--tm)' }}>STAGE 0{s.n}</span>
                <span className={`badge ${s.color}`} style={{ marginLeft: 'auto' }}>{s.status}</span>
              </div>
              <div className="row" style={{ alignItems: 'flex-start', gap: 10, marginBottom: 6 }}>
                <Icon size={18} style={{ color: s.color === 'emerald' ? 'var(--accent)' : s.color === 'violet' ? 'var(--primary-2)' : 'var(--ts)', marginTop: 2 }} />
                <div>
                  <div style={{ fontSize: 15, fontWeight: 600 }}>{s.label}</div>
                  <div style={{ fontSize: 12, color: 'var(--ts)', marginTop: 3 }}>{s.sub}</div>
                </div>
              </div>
              <div style={{ marginTop: 14, fontSize: 12, color: cta === 'Locked' ? 'var(--tx)' : 'var(--primary-2)', fontWeight: 500, display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                {cta} {cta !== 'Locked' && <I_.arrR size={12} />}
              </div>
            </div>
          );
        })}
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
        {/* Quick stats */}
        <div className="card card-pad">
          <div className="row" style={{ marginBottom: 16 }}>
            <div style={{ fontSize: 13, fontWeight: 600 }}>Project snapshot</div>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: 14 }}>
            {[
              { k: 'Chapters', v: '14' },
              { k: 'Words', v: '79,842' },
              { k: 'Est. duration', v: '8h 52m' },
              { k: 'Voice', v: 'Sushil Sharma', sub: '★ default' },
            ].map((s, i) => (
              <div key={i} style={{ borderTop: i > 1 ? '1px solid var(--border-soft)' : 'none', paddingTop: i > 1 ? 14 : 0 }}>
                <div style={{ fontSize: 11, color: 'var(--tm)', textTransform: 'uppercase', letterSpacing: '0.06em', fontWeight: 500 }}>{s.k}</div>
                <div className="mono" style={{ fontSize: 22, fontWeight: 600, marginTop: 4, color: 'var(--tp)' }}>{s.v}</div>
                {s.sub && <div style={{ fontSize: 11, color: 'var(--warning)', marginTop: 2 }}>{s.sub}</div>}
              </div>
            ))}
          </div>
        </div>

        {/* Activity */}
        <div className="card card-pad">
          <div className="row" style={{ marginBottom: 16 }}>
            <div style={{ fontSize: 13, fontWeight: 600 }}>Recent activity</div>
            <span className="badge muted" style={{ marginLeft: 'auto' }}>last 5</span>
          </div>
          <div className="col" style={{ gap: 0 }}>
            {activity.map((a, i) => {
              const Icon = I_[a.icon];
              return (
                <div key={i} className="row gap-3" style={{ padding: '10px 0', borderTop: i > 0 ? '1px solid var(--border-soft)' : 'none' }}>
                  <div style={{ width: 24, height: 24, borderRadius: 6, background: 'var(--raised)', display: 'grid', placeItems: 'center', color: a.color, flex: 'none' }}>
                    <Icon size={12} />
                  </div>
                  <div style={{ fontSize: 13, color: 'var(--tp)' }}>{a.text}</div>
                  <div className="mono" style={{ marginLeft: 'auto', fontSize: 11, color: 'var(--tm)' }}>{a.time}</div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}

window.Dashboard = Dashboard;
