// exportscreen.jsx
function ExportScreen() {
  const I_ = window.I;
  const [format, setFormat] = React.useState('wav');
  const [merge, setMerge] = React.useState(false);
  const [quality, setQuality] = React.useState('high');
  const [picked, setPicked] = React.useState(new Set(Array.from({length: 14}, (_, i) => i + 1)));

  const chs = Array.from({ length: 14 }, (_, i) => ({
    n: i + 1, title: ['The Wealth Assessment','The Psychology of Money','The Wealth Stages','Your Decade Advantage','Risk in Your Twenties','Compounding Belief','The Six Month Buffer','Debt as a Decision','Skills That Compound','The Three Income Engines','Family & Inheritance','The Decade Advantage Plan','Year by Year Worksheet','Closing Letter'][i],
    mins: [32,41,36,39,31,35,33,42,36,40,37,38,28,11][i],
  }));

  const toggle = (n) => setPicked(s => { const x = new Set(s); x.has(n) ? x.delete(n) : x.add(n); return x; });
  const totalMins = chs.filter(c => picked.has(c.n)).reduce((a, c) => a + c.mins, 0);
  const fmtH = `${Math.floor(totalMins / 60)}h ${totalMins % 60}m`;
  const size = merge ? Math.round(totalMins * (format === 'wav' ? 9.4 : (quality === 'high' ? 2.4 : 1.4))) :
                       Math.round(totalMins * (format === 'wav' ? 9.4 : (quality === 'high' ? 2.4 : 1.4)));

  return (
    <div style={{ padding: '32px 40px 60px', maxWidth: 1180, margin: '0 auto' }}>
      <div className="row" style={{ marginBottom: 6 }}>
        <span className="mono" style={{ fontSize: 11, color: 'var(--tm)', letterSpacing: '0.08em' }}>STAGE 04 · EXPORT</span>
      </div>
      <h1 className="h-title" style={{ margin: '0 0 6px' }}>Ship the audiobook.</h1>
      <p className="h-sub" style={{ margin: '0 0 28px' }}>WAV for ACX & Findaway. MP3 for Spotify, YouTube, and email previews. Files land in a folder you can drop straight into a distributor.</p>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 360px', gap: 24, alignItems: 'flex-start' }}>
        {/* LEFT — chapter selection */}
        <div className="card" style={{ overflow: 'hidden' }}>
          <div className="row" style={{ padding: '14px 18px', borderBottom: '1px solid var(--border)' }}>
            <div>
              <div style={{ fontSize: 13, fontWeight: 600 }}>Chapters</div>
              <div style={{ fontSize: 12, color: 'var(--ts)', marginTop: 2 }}>{picked.size} of {chs.length} selected · <span className="mono" style={{ color: 'var(--tp)' }}>{fmtH}</span></div>
            </div>
            <div className="row gap-2" style={{ marginLeft: 'auto' }}>
              <button className="btn btn-ghost btn-sm" onClick={() => setPicked(new Set(chs.map(c => c.n)))}>Select all</button>
              <button className="btn btn-ghost btn-sm" onClick={() => setPicked(new Set())}>Clear</button>
            </div>
          </div>
          <div style={{ maxHeight: 380, overflow: 'auto' }}>
            {chs.map((c, i) => {
              const on = picked.has(c.n);
              return (
                <div key={c.n} onClick={() => toggle(c.n)}
                  className="row gap-3"
                  style={{ padding: '11px 18px', borderTop: i > 0 ? '1px solid var(--border-soft)' : 'none', cursor: 'pointer', background: on ? 'rgba(124,106,247,0.04)' : 'transparent' }}>
                  <div style={{ width: 16, height: 16, borderRadius: 4, border: `1.5px solid ${on ? 'var(--primary)' : 'var(--tx)'}`, background: on ? 'var(--primary)' : 'transparent', display: 'grid', placeItems: 'center' }}>
                    {on && <I_.check size={10} style={{ color: 'white' }} stroke={3} />}
                  </div>
                  <span className="mono" style={{ fontSize: 11, color: 'var(--tm)', minWidth: 22 }}>{String(c.n).padStart(2,'0')}</span>
                  <span style={{ flex: 1, fontSize: 13 }}>{c.title}</span>
                  <span className="mono" style={{ fontSize: 11, color: 'var(--ts)' }}>{c.mins}m</span>
                  <I_.play size={11} style={{ color: 'var(--tx)' }} />
                </div>
              );
            })}
          </div>
        </div>

        {/* RIGHT — options */}
        <div className="col">
          <div className="card card-pad">
            <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 14 }}>Format</div>
            <div className="col gap-3">
              <div>
                <label className="label">Container</label>
                <div className="seg" style={{ width: '100%', display: 'grid', gridTemplateColumns: '1fr 1fr' }}>
                  <button className={format === 'wav' ? 'on' : ''} onClick={() => setFormat('wav')}>WAV · lossless</button>
                  <button className={format === 'mp3' ? 'on' : ''} onClick={() => setFormat('mp3')}>MP3 · compressed</button>
                </div>
              </div>
              <div>
                <label className="label">Output</label>
                <div className="seg" style={{ width: '100%', display: 'grid', gridTemplateColumns: '1fr 1fr' }}>
                  <button className={!merge ? 'on' : ''} onClick={() => setMerge(false)}>One file per chapter</button>
                  <button className={merge ? 'on' : ''} onClick={() => setMerge(true)}>Merge into one</button>
                </div>
              </div>
              {format === 'mp3' && (
                <div>
                  <label className="label">MP3 quality</label>
                  <div className="seg" style={{ width: '100%', display: 'grid', gridTemplateColumns: '1fr 1fr' }}>
                    <button className={quality === 'high' ? 'on' : ''} onClick={() => setQuality('high')}>High · 320kbps</button>
                    <button className={quality === 'std' ? 'on' : ''} onClick={() => setQuality('std')}>Standard · 192</button>
                  </div>
                </div>
              )}
            </div>
          </div>

          <div className="card card-pad">
            <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 12 }}>Filename preview</div>
            <div className="mono" style={{ fontSize: 12, lineHeight: 1.7, color: 'var(--ts)' }}>
              <div><I_.folder size={11} /> narrato_export_<span style={{ color: 'var(--primary-2)' }}>wealth-decade</span>_2026-05-25/</div>
              {merge ? (
                <div style={{ paddingLeft: 14, color: 'var(--tp)' }}>└─ wealth-decade.full.{format}</div>
              ) : (
                <>
                  <div style={{ paddingLeft: 14, color: 'var(--tp)' }}>├─ 01_the-wealth-assessment.{format}</div>
                  <div style={{ paddingLeft: 14, color: 'var(--tp)' }}>├─ 02_the-psychology-of-money.{format}</div>
                  <div style={{ paddingLeft: 14, color: 'var(--ts)' }}>├─ … {picked.size - 3} more</div>
                  <div style={{ paddingLeft: 14, color: 'var(--tp)' }}>└─ 14_closing-letter.{format}</div>
                </>
              )}
              <div style={{ paddingLeft: 14, color: 'var(--ts)' }}>└─ manifest.json</div>
            </div>
            <div className="row gap-3" style={{ marginTop: 14, fontSize: 12, color: 'var(--ts)' }}>
              <span><span className="mono" style={{ color: 'var(--tp)' }}>{fmtH}</span> total</span>
              <span style={{ color: 'var(--tx)' }}>·</span>
              <span><span className="mono" style={{ color: 'var(--tp)' }}>~{size} MB</span></span>
              <span style={{ color: 'var(--tx)' }}>·</span>
              <span className="mono">{format.toUpperCase()}{format === 'mp3' ? ` ${quality === 'high' ? '320' : '192'}` : ' 44.1k 16-bit'}</span>
            </div>
          </div>

          <button className="btn btn-primary" style={{ height: 44, justifyContent: 'center', fontSize: 14 }}>
            <I_.download size={14} /> Export {picked.size} chapter{picked.size === 1 ? '' : 's'}
          </button>
          <button className="btn btn-ghost" style={{ height: 36, justifyContent: 'center', fontSize: 12 }}>
            <I_.folder size={12} /> Open last export
          </button>
        </div>
      </div>

      <div className="card card-pad" style={{ marginTop: 22 }}>
        <div className="row" style={{ marginBottom: 12 }}>
          <div style={{ fontSize: 13, fontWeight: 600 }}>Distributor presets</div>
          <span className="badge muted" style={{ marginLeft: 8 }}>one-click format</span>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 12 }}>
          {[
            { name: 'ACX (Audible)',  fmt: 'WAV · per-chapter · 44.1k 16-bit', tip: 'Includes intro/outro stubs' },
            { name: 'Findaway Voices',fmt: 'WAV · per-chapter · 44.1k 16-bit', tip: 'Manifest in voices.json schema' },
            { name: 'Spotify / podcast', fmt: 'MP3 · 320kbps · merged',         tip: 'ID3 tags pre-populated' },
          ].map((p, i) => (
            <div key={i} style={{ padding: 14, borderRadius: 6, border: '1px solid var(--border)', background: 'var(--bg)' }}>
              <div style={{ fontSize: 13, fontWeight: 500 }}>{p.name}</div>
              <div className="mono" style={{ fontSize: 11, color: 'var(--ts)', marginTop: 4 }}>{p.fmt}</div>
              <div style={{ fontSize: 11, color: 'var(--tm)', marginTop: 8 }}>{p.tip}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

window.ExportScreen = ExportScreen;
