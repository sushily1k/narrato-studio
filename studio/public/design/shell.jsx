// shell.jsx — Sidebar + topbar
const ROUTES = [
  { id: 'dashboard', label: 'Dashboard', section: 'PROJECT', icon: 'layout' },
  { id: 'ingest',    label: 'Ingest',         section: 'PIPELINE', n: 1, icon: 'upload' },
  { id: 'editor',    label: 'Script Editor',  section: 'PIPELINE', n: 2, icon: 'edit' },
  { id: 'generate',  label: 'Generate',       section: 'PIPELINE', n: 3, icon: 'wave' },
  { id: 'repair',    label: 'Repair Studio',  section: 'PIPELINE', n: 4, icon: 'wrench' },
  { id: 'export',    label: 'Export',         section: 'PIPELINE', n: 5, icon: 'download' },
  { id: 'voices',    label: 'Voice Library',  section: 'LIBRARY',  icon: 'mic' },
  { id: 'docs',      label: 'Help & Docs',    section: 'BOTTOM',   icon: 'book' },
];

function Sidebar({ route, setRoute, projectActive, apiOnline, pipelineState }) {
  const I_ = window.I;
  const groups = {};
  ROUTES.forEach(r => { (groups[r.section] = groups[r.section] || []).push(r); });

  const item = (r) => {
    const Icon = I_[r.icon];
    const state = r.section === 'PIPELINE' ? (pipelineState[r.id] || 'available') : 'available';
    const locked = state === 'locked';
    const complete = state === 'complete';
    const active = route === r.id;
    return (
      <div key={r.id}
           className={`sb-item ${active ? 'active' : ''} ${complete ? 'complete' : ''} ${locked ? 'locked' : ''}`}
           onClick={() => !locked && setRoute(r.id)}>
        {r.n != null ? <span className="num">{r.n}</span> : <Icon size={15} />}
        <span>{r.label}</span>
        {locked && <I_.lock size={12} className="lock" />}
        {complete && <I_.check size={13} className="chk" />}
      </div>
    );
  };

  return (
    <aside className="sb">
      <div className="sb-brand">
        <div className="sb-logo">N</div>
        <div className="sb-word">narrato</div>
      </div>

      {['PROJECT','PIPELINE','LIBRARY'].map(sec => (
        <React.Fragment key={sec}>
          <div className="sb-section">{sec}</div>
          {groups[sec].map(item)}
        </React.Fragment>
      ))}

      <div className="sb-bottom">
        <div className="sb-item" onClick={() => alert('Settings — not in prototype')}>
          <I_.gear size={15} />
          <span>Settings</span>
        </div>
        {groups['BOTTOM'].map(item)}
        <div className={`api-pill ${apiOnline ? '' : 'offline'}`} style={{ marginTop: 8 }}>
          <span className="api-dot"></span>
          <span>{apiOnline ? 'API connected' : 'API offline'}</span>
          <span className="mono" style={{ marginLeft: 'auto', fontSize: 10, color: 'var(--tm)' }}>:8765</span>
        </div>
      </div>
    </aside>
  );
}

function Topbar({ crumb, right }) {
  return (
    <div className="topbar">
      <div className="crumb">
        {crumb.map((c, i) => (
          <React.Fragment key={i}>
            {i > 0 && <span className="sep">/</span>}
            {i === crumb.length - 1 ? <b>{c}</b> : c}
          </React.Fragment>
        ))}
      </div>
      <div className="top-right">{right}</div>
    </div>
  );
}

window.Sidebar = Sidebar;
window.Topbar = Topbar;
window.ROUTES = ROUTES;
