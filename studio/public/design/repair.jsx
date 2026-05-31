// repair.jsx — Repair Studio (3 tabs)
function Repair({ tab, setTab }) {
  const tabs = [
    { id: 'regen', label: 'Regenerate chapter' },
    { id: 'clip',  label: 'Generate clip' },
    { id: 'patch', label: 'Auto-patch' },
  ];
  return (
    <div style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      <div style={{ padding: '24px 40px 0', borderBottom: '1px solid var(--border)' }}>
        <div className="row" style={{ marginBottom: 4 }}>
          <span className="mono" style={{ fontSize: 11, color: 'var(--tm)', letterSpacing: '0.08em' }}>STAGE 04 · REPAIR STUDIO</span>
        </div>
        <h1 className="h-title" style={{ margin: '4px 0 6px' }}>Fix the bits the model fluffed.</h1>
        <p className="h-sub" style={{ margin: '0 0 16px' }}>Three flows: regenerate a whole chapter, render a quick clip, or auto-splice a correction into existing audio.</p>
        <div style={{ display: 'flex', gap: 4, marginTop: 8 }}>
          {tabs.map(t => (
            <button key={t.id} onClick={() => setTab(t.id)}
              style={{
                background: 'transparent', border: 0, fontFamily: 'inherit', fontSize: 13, fontWeight: 500,
                padding: '10px 14px', cursor: 'pointer', color: tab === t.id ? 'var(--tp)' : 'var(--ts)',
                borderBottom: `2px solid ${tab === t.id ? 'var(--primary)' : 'transparent'}`,
                marginBottom: -1, transition: 'all 120ms var(--ease)',
              }}>
              {t.label}
            </button>
          ))}
        </div>
      </div>

      <div style={{ flex: 1, overflow: 'auto' }}>
        {tab === 'regen' && <RegenChapter />}
        {tab === 'clip' && <GenerateClip />}
        {tab === 'patch' && <AutoPatch />}
      </div>
    </div>
  );
}

function RegenChapter() {
  const I_ = window.I;
  return (
    <div style={{ padding: '24px 40px', maxWidth: 1100, margin: '0 auto' }}>
      <div className="row gap-3" style={{ marginBottom: 18 }}>
        <div style={{ flex: 1, position: 'relative' }}>
          <label className="label">Chapter to regenerate</label>
          <div style={{ position: 'relative' }}>
            <I_.search size={13} style={{ position: 'absolute', left: 12, top: 11, color: 'var(--tm)' }} />
            <input className="input" defaultValue="Chapter 08 · Debt as a Decision" style={{ paddingLeft: 34 }} />
          </div>
        </div>
        <div style={{ width: 180 }}>
          <label className="label">Voice</label>
          <select className="input" defaultValue="Sushil Sharma" style={{ appearance: 'none', backgroundImage: 'linear-gradient(45deg, transparent 50%, var(--ts) 50%), linear-gradient(135deg, var(--ts) 50%, transparent 50%)', backgroundPosition: 'calc(100% - 16px) 14px, calc(100% - 11px) 14px', backgroundSize: '5px 5px, 5px 5px', backgroundRepeat: 'no-repeat' }}>
            <option>Sushil Sharma</option>
            <option>Ana Lima</option>
          </select>
        </div>
        <div>
          <label className="label">View</label>
          <div className="seg">
            <button className="on">Script</button>
            <button>Diff</button>
          </div>
        </div>
      </div>

      {/* Editor */}
      <div className="card" style={{ overflow: 'hidden' }}>
        <div className="row" style={{ padding: '10px 16px', borderBottom: '1px solid var(--border)', background: 'var(--surface)' }}>
          <span className="mono" style={{ fontSize: 11, color: 'var(--tm)' }}>~/Narrato/projects/wealth-decade/scripts/ch08.md</span>
          <div className="row gap-2" style={{ marginLeft: 'auto' }}>
            <button className="btn btn-ghost btn-sm"><I_.reset size={12} /> Reset</button>
            <button className="btn btn-ghost btn-sm"><I_.diff size={12} /> Diff vs original</button>
          </div>
        </div>
        <div style={{ padding: '24px 28px', minHeight: 280, background: 'var(--bg)' }}>
          <div className="mono" style={{ fontSize: 13.5, lineHeight: 1.85, color: 'var(--tp)' }}>
            <p style={{ marginTop: 0 }}>Debt is rarely a math problem. It is a story you tell yourself about who you are and what you can afford. The interest rate is the cost of believing that story.</p>
            <p>If you carry a credit-card balance at twenty-two percent, the rest of this chapter will not save you. Pay it off. Sell the car. Move home for six months. Then come back.</p>
            <p style={{ background: 'rgba(124,106,247,0.10)', borderLeft: '2px solid var(--primary)', paddingLeft: 12, marginLeft: -14 }}>
              <span style={{ color: 'var(--primary-2)', fontWeight: 500 }}>Edited:</span> Pay it off first. Sell the car if you have to. Move home for six months if that's what it takes. Then come back to this chapter and we'll talk about <span style={{ background: 'rgba(245,158,11,0.18)', padding: '0 3px', borderRadius: 3 }}>good debt</span>.
            </p>
            <p>… continues for 6,431 words.</p>
          </div>
        </div>
        <div className="row" style={{ padding: '12px 16px', borderTop: '1px solid var(--border)', background: 'var(--surface)' }}>
          <span className="mono" style={{ fontSize: 11, color: 'var(--ts)' }}>3 edits since last render · 6,431 words · est. 42m audio</span>
          <button className="btn btn-primary" style={{ marginLeft: 'auto' }}><I_.zap size={13} /> Regenerate this chapter</button>
        </div>
      </div>

      <div className="card card-pad" style={{ marginTop: 18 }}>
        <div className="row" style={{ marginBottom: 10 }}>
          <span style={{ fontSize: 13, fontWeight: 500 }}>Last render</span>
          <span className="badge emerald" style={{ marginLeft: 10 }}>Complete · 42m 09s</span>
          <span className="mono" style={{ marginLeft: 'auto', fontSize: 11, color: 'var(--tm)' }}>narrato_08_debt.wav</span>
        </div>
        <Waveform progress={0.0} />
        <div className="row gap-2" style={{ marginTop: 10 }}>
          <button className="btn btn-ghost btn-icon" style={{ width: 32, height: 32, borderRadius: 999 }}><I_.play size={12} /></button>
          <span className="mono" style={{ fontSize: 12, color: 'var(--ts)' }}>0:00 / 42:09</span>
          <button className="btn btn-ghost btn-sm" style={{ marginLeft: 'auto' }}><I_.download size={12} /> WAV</button>
        </div>
      </div>
    </div>
  );
}

function GenerateClip() {
  const I_ = window.I;
  const [text, setText] = React.useState('The interest rate is the cost of believing the story you tell yourself about money.');
  return (
    <div style={{ padding: '24px 40px', maxWidth: 900, margin: '0 auto' }}>
      <div className="card" style={{ overflow: 'hidden' }}>
        <div className="row" style={{ padding: '12px 16px', borderBottom: '1px solid var(--border)', background: 'var(--surface)' }}>
          <span style={{ fontSize: 13, fontWeight: 500 }}>Replacement text</span>
          <span className="mono" style={{ marginLeft: 'auto', fontSize: 11, color: 'var(--tm)' }}>{text.split(/\s+/).filter(Boolean).length} words · ~{(text.length / 1000).toFixed(1)}s estimated</span>
        </div>
        <textarea value={text} onChange={e => setText(e.target.value)}
          style={{ width: '100%', minHeight: 160, padding: '16px 20px', border: 0, outline: 'none', background: 'var(--bg)', color: 'var(--tp)', fontFamily: 'JetBrains Mono, monospace', fontSize: 13, lineHeight: 1.7, resize: 'vertical' }} />
        <div className="row" style={{ padding: '12px 16px', borderTop: '1px solid var(--border)', background: 'var(--surface)' }}>
          <span style={{ fontSize: 12, color: 'var(--ts)' }}>Voice</span>
          <select className="input" defaultValue="Sushil Sharma" style={{ width: 180, marginLeft: 10 }}>
            <option>Sushil Sharma</option>
            <option>Ana Lima</option>
          </select>
          <button className="btn btn-primary" style={{ marginLeft: 'auto' }}><I_.zap size={13} /> Generate clip</button>
        </div>
      </div>

      <div className="card card-pad" style={{ marginTop: 18 }}>
        <div className="row" style={{ marginBottom: 14 }}>
          <span style={{ fontSize: 13, fontWeight: 500 }}>Clip preview</span>
          <span className="badge emerald" style={{ marginLeft: 10 }}>Rendered · 7.2s</span>
          <button className="btn btn-ghost btn-sm" style={{ marginLeft: 'auto' }}><I_.download size={12} /> Download WAV</button>
        </div>
        <Waveform progress={0.42} />
        <div className="row" style={{ marginTop: 10 }}>
          <button className="btn btn-icon btn-ghost" style={{ width: 36, height: 36, borderRadius: 999 }}><I_.play size={12} /></button>
          <span className="mono" style={{ marginLeft: 10, fontSize: 12, color: 'var(--ts)' }}>0:03 / 0:07</span>
          <span className="mono" style={{ marginLeft: 'auto', fontSize: 11, color: 'var(--tm)' }}>repair_clip_2026-05-25_142103.wav</span>
        </div>
      </div>

      <div className="card card-pad" style={{ marginTop: 14, background: 'rgba(245,158,11,0.04)', borderColor: 'rgba(245,158,11,0.18)' }}>
        <div className="row gap-3" style={{ alignItems: 'flex-start' }}>
          <I_.alert size={15} style={{ color: 'var(--warning)', marginTop: 1 }} />
          <div style={{ fontSize: 12.5, color: 'var(--ts)', lineHeight: 1.6 }}>
            Use this clip to manually splice in <b style={{ color: 'var(--tp)' }}>GarageBand</b>, <b style={{ color: 'var(--tp)' }}>Audacity</b>, or <b style={{ color: 'var(--tp)' }}>Descript</b>.
            For automated splicing into an existing chapter, switch to <span style={{ color: 'var(--primary-2)' }}>Auto-patch</span>.
          </div>
        </div>
      </div>
    </div>
  );
}

function AutoPatch() {
  const I_ = window.I;
  return (
    <div style={{ padding: '24px 40px', maxWidth: 1100, margin: '0 auto' }}>
      <div className="row gap-3" style={{ marginBottom: 18 }}>
        <div style={{ flex: 1 }}>
          <label className="label">Target chapter</label>
          <select className="input" defaultValue="Chapter 08 · Debt as a Decision">
            <option>Chapter 08 · Debt as a Decision</option>
            <option>Chapter 04 · Your Decade Advantage</option>
          </select>
        </div>
        <div style={{ width: 220, alignSelf: 'flex-end' }}>
          <button className="btn btn-ghost" style={{ width: '100%', justifyContent: 'center' }}><I_.search size={12} /> Find in script</button>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 18 }}>
        <PatchField title="Original phrase (as spoken)" hint="What's in the existing audio" placeholder="Paste the line that needs fixing…"
                    defaultValue="A credit card balance at twenty-two percent will eat your decade alive." tone="muted" />
        <PatchField title="Replacement text" hint="What it should say" placeholder="Type the corrected version…"
                    defaultValue="A credit-card balance at twenty-two percent compounds against you faster than any salary raise can keep up." tone="violet" />
      </div>

      <div className="card card-pad" style={{ marginTop: 18 }}>
        <div className="row" style={{ marginBottom: 14 }}>
          <div>
            <div style={{ fontSize: 13, fontWeight: 500 }}>Auto-patch plan</div>
            <div className="mono" style={{ fontSize: 11, color: 'var(--ts)', marginTop: 3 }}>Whisper alignment → ffmpeg splice · no full re-render needed</div>
          </div>
          <button className="btn btn-primary" style={{ marginLeft: 'auto' }}><I_.zap size={13} /> Auto-patch</button>
        </div>

        <div style={{ position: 'relative', padding: '14px 12px', background: 'var(--bg)', borderRadius: 6, border: '1px solid var(--border-soft)' }}>
          {/* Stub waveform with splice region */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 1.5, height: 38 }}>
            {Array.from({ length: 140 }, (_, i) => {
              const inRegion = i > 56 && i < 80;
              const h = 8 + Math.abs(Math.sin(i * 0.42) * 22 + Math.cos(i * 0.17) * 16);
              return <div key={i} style={{ width: 2, height: h, background: inRegion ? 'var(--primary)' : 'var(--tx)', borderRadius: 1 }}></div>;
            })}
          </div>
          <div style={{ position: 'absolute', left: '40%', right: '43%', top: 6, bottom: 6, border: '1px dashed var(--primary)', borderRadius: 4, background: 'var(--primary-glow)', pointerEvents: 'none' }}></div>
          <div className="row mono" style={{ marginTop: 10, fontSize: 11, color: 'var(--ts)', gap: 14 }}>
            <span>splice region: <span style={{ color: 'var(--primary-2)' }}>00:14:32 → 00:14:39</span></span>
            <span style={{ color: 'var(--tx)' }}>·</span>
            <span>confidence <span style={{ color: 'var(--accent)' }}>0.94</span></span>
            <span style={{ color: 'var(--tx)' }}>·</span>
            <span>fades 200ms in / 200ms out</span>
          </div>
        </div>

        <div className="row gap-3" style={{ marginTop: 14, fontSize: 12, color: 'var(--ts)' }}>
          <span className="badge"><I_.file size={11} /> narrato_08_debt.wav</span>
          <span style={{ color: 'var(--tx)' }}>→</span>
          <span className="badge violet"><I_.zap size={11} /> narrato_08_debt_patched.wav</span>
          <button className="btn btn-ghost btn-sm" style={{ marginLeft: 'auto' }}><I_.download size={12} /> Download patched WAV</button>
        </div>
      </div>
    </div>
  );
}

function PatchField({ title, hint, placeholder, defaultValue, tone }) {
  const accent = tone === 'violet' ? 'var(--primary)' : 'var(--border)';
  return (
    <div className="card" style={{ overflow: 'hidden', borderColor: accent }}>
      <div className="row" style={{ padding: '10px 14px', borderBottom: `1px solid var(--border)`, background: 'var(--surface)' }}>
        <span style={{ fontSize: 12, fontWeight: 500 }}>{title}</span>
        <span style={{ marginLeft: 'auto', fontSize: 11, color: 'var(--tm)' }}>{hint}</span>
      </div>
      <textarea defaultValue={defaultValue} placeholder={placeholder}
        style={{ width: '100%', minHeight: 130, padding: '14px 16px', border: 0, outline: 'none', background: 'var(--bg)', color: 'var(--tp)', fontFamily: 'JetBrains Mono, monospace', fontSize: 13, lineHeight: 1.65, resize: 'vertical' }} />
    </div>
  );
}

window.Repair = Repair;
