// voices.jsx — Voice Library
function Voices() {
  const I_ = window.I;
  const voices = [
    { name: 'Sushil Sharma',   initials: 'SS', added: '3 days ago',  default: true,  watermark: 'present', dur: '1:42', tone: 'Warm, mid-tone' },
    { name: 'Ana Lima',         initials: 'AL', added: '1 week ago',  default: false, watermark: 'none',    dur: '0:48', tone: 'Bright, fast' },
    { name: 'Reader Reference', initials: 'RR', added: '2 weeks ago', default: false, watermark: 'present', dur: '0:32', tone: 'Reference clip' },
    { name: 'Maya Okafor',      initials: 'MO', added: '1 month ago', default: false, watermark: 'none',    dur: '2:14', tone: 'Calm, low register' },
    { name: 'Practice Voice',   initials: 'PV', added: 'today',       default: false, watermark: 'checking',dur: '0:11', tone: 'Phone recording' },
  ];

  return (
    <div style={{ padding: '32px 40px 60px', maxWidth: 1180, margin: '0 auto' }}>
      <div className="row" style={{ alignItems: 'flex-end', marginBottom: 24 }}>
        <div>
          <div className="row" style={{ marginBottom: 6 }}>
            <span className="mono" style={{ fontSize: 11, color: 'var(--tm)', letterSpacing: '0.08em' }}>LIBRARY</span>
          </div>
          <h1 className="h-title" style={{ margin: 0 }}>Voices</h1>
          <p className="h-sub" style={{ margin: '4px 0 0' }}>Reference recordings live under <span className="mono" style={{ color: 'var(--ts)' }}>~/Narrato/voices/</span>. Keep clips clean, 30s to 2min, single speaker, no music.</p>
        </div>
        <div className="row gap-2" style={{ marginLeft: 'auto' }}>
          <div style={{ position: 'relative' }}>
            <I_.search size={13} style={{ position: 'absolute', left: 10, top: 9, color: 'var(--tm)' }} />
            <input className="input" placeholder="Search voices…" style={{ paddingLeft: 30, width: 220 }} />
          </div>
          <button className="btn btn-primary"><I_.plus size={13} /> Add voice</button>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 14 }}>
        {voices.map(v => <VoiceCard key={v.name} v={v} />)}
        <AddVoiceCard />
      </div>
    </div>
  );
}

function VoiceCard({ v }) {
  const I_ = window.I;
  const wm = v.watermark === 'present'
    ? { label: 'Perth watermark', tone: 'amber' }
    : v.watermark === 'checking'
    ? { label: 'Checking watermark…', tone: 'muted' }
    : { label: 'No watermark', tone: 'muted' };

  return (
    <div className="card" style={{ padding: 20, position: 'relative', transition: 'all 200ms var(--ease)' }}>
      {v.default && (
        <div style={{ position: 'absolute', top: 14, right: 14 }}>
          <span className="badge amber"><I_.star size={10} style={{ fill: 'currentColor' }} /> default</span>
        </div>
      )}
      <div className="row gap-3" style={{ marginBottom: 14 }}>
        <div style={{ width: 48, height: 48, borderRadius: 999, background: 'linear-gradient(135deg, #8e7df9 0%, #6c58f0 100%)', display: 'grid', placeItems: 'center', fontWeight: 600, fontSize: 14, letterSpacing: '0.04em', boxShadow: '0 6px 20px var(--primary-glow)' }}>
          {v.initials}
        </div>
        <div style={{ flex: 1, minWidth: 0 }}>
          <div style={{ fontSize: 14, fontWeight: 500 }}>{v.name}</div>
          <div style={{ fontSize: 11, color: 'var(--ts)', marginTop: 2 }}>{v.tone} · <span className="mono">{v.dur}</span></div>
        </div>
      </div>

      <div style={{ marginBottom: 14 }}>
        <MiniWave />
      </div>

      <div className="row gap-2" style={{ marginBottom: 12 }}>
        <button className="btn btn-ghost btn-sm" style={{ flex: 1, justifyContent: 'center' }}><I_.play size={11} /> Preview</button>
        <button className="btn btn-ghost btn-icon btn-sm"><I_.more size={13} /></button>
      </div>

      <div className="row" style={{ paddingTop: 12, borderTop: '1px solid var(--border-soft)' }}>
        <span className={`badge ${wm.tone}`} style={{ fontSize: 10 }}>
          {v.watermark === 'checking' ? <span className="api-dot" style={{ background: 'var(--ts)', boxShadow: 'none', animation: 'pulse 1s infinite' }}></span> : v.watermark === 'present' ? '✓' : null} {wm.label}
        </span>
        <span className="mono" style={{ marginLeft: 'auto', fontSize: 10, color: 'var(--tm)' }}>{v.added}</span>
      </div>
    </div>
  );
}

function MiniWave() {
  const bars = React.useMemo(() => Array.from({ length: 56 }, (_, i) => 4 + Math.abs(Math.sin(i * 0.45) * 14 + Math.cos(i * 0.21) * 10) + (i % 5 === 0 ? 3 : 0)), []);
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 2, height: 28 }}>
      {bars.map((h, i) => <div key={i} style={{ width: 2, height: h, borderRadius: 1, background: i < bars.length * 0.3 ? 'var(--primary-2)' : i < bars.length * 0.6 ? 'var(--primary)' : 'var(--tx)' }}></div>)}
    </div>
  );
}

function AddVoiceCard() {
  const I_ = window.I;
  return (
    <div style={{ padding: 20, borderRadius: 8, border: '1.5px dashed var(--border)', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', minHeight: 220, color: 'var(--ts)', cursor: 'pointer', transition: 'all 200ms var(--ease)' }}
         onMouseEnter={(e) => { e.currentTarget.style.borderColor = '#7C6AF7'; e.currentTarget.style.background = 'rgba(124,106,247,0.04)'; }}
         onMouseLeave={(e) => { e.currentTarget.style.borderColor = ''; e.currentTarget.style.background = ''; }}>
      <div style={{ width: 44, height: 44, borderRadius: 999, background: 'var(--raised)', display: 'grid', placeItems: 'center', color: 'var(--primary-2)', marginBottom: 14 }}>
        <I_.mic size={18} />
      </div>
      <div style={{ fontSize: 14, fontWeight: 500, color: 'var(--tp)' }}>Add voice</div>
      <div style={{ fontSize: 11, color: 'var(--tm)', marginTop: 4, textAlign: 'center', maxWidth: 200 }}>Drop a .mp3 or .wav · 10s minimum · 30s to 2min ideal</div>
      <button className="btn btn-ghost btn-sm" style={{ marginTop: 14 }}><I_.upload size={11} /> Upload reference</button>
    </div>
  );
}

window.Voices = Voices;
