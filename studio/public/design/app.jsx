// app.jsx — main App: routing, state, tweaks, mount
const TWEAK_DEFAULTS = /*EDITMODE-BEGIN*/{
  "projectActive": true,
  "apiOnline": true,
  "ingestStep": 1,
  "generatePhase": "running",
  "showTweaks": false
}/*EDITMODE-END*/;

function App() {
  const [t, setTweak] = useTweaks(TWEAK_DEFAULTS);

  // Routing
  const [route, setRoute] = React.useState('dashboard');

  // Local state per screen
  const [ingestStep, setIngestStep] = React.useState(t.ingestStep);
  const [generatePhase, setGeneratePhase] = React.useState(t.generatePhase);
  const [editorActive, setEditorActive] = React.useState(11);
  const [approved, setApproved] = React.useState(new Set([1,2,3,4,5,6,7,8,9,10]));
  const [repairTab, setRepairTab] = React.useState('regen');

  // Project active state
  const [projectActive, setProjectActive] = React.useState(t.projectActive);
  React.useEffect(() => { setProjectActive(t.projectActive); }, [t.projectActive]);

  // Sync tweaks to local state
  React.useEffect(() => { setIngestStep(t.ingestStep); }, [t.ingestStep]);
  React.useEffect(() => { setGeneratePhase(t.generatePhase); }, [t.generatePhase]);

  // Pipeline state (locked / available / complete)
  const [pipelineState, setPipelineState] = React.useState({
    ingest:   'complete',
    editor:   'available',
    generate: 'available',
    repair:   'available',
    export:   'available',
  });

  const setRouteSafe = (r) => {
    setRoute(r);
  };

  const I_ = window.I;

  // Top right widget per route
  const topRight = (() => {
    if (route === 'generate' && generatePhase === 'running') {
      return <span className="live-pill"><span className="dot"></span>WebSocket live</span>;
    }
    if (route === 'editor') {
      return (
        <div className="row gap-2">
          <kbd style={{ fontFamily: 'inherit', fontSize: 11, padding: '2px 6px', borderRadius: 4, background: 'var(--raised-2)', border: '1px solid var(--border)', color: 'var(--ts)' }}>⌘K</kbd>
          <span style={{ fontSize: 12, color: 'var(--ts)' }}>command palette</span>
        </div>
      );
    }
    if (route === 'dashboard' && projectActive) {
      return <button className="btn btn-ghost btn-sm"><I_.plus size={12} /> New project</button>;
    }
    return null;
  })();

  // Breadcrumb
  const crumb = (() => {
    const m = {
      dashboard: ['Dashboard', projectActive ? 'The Wealth Decade' : 'No project'],
      ingest:    ['Pipeline', `Ingest · step ${ingestStep} of 2`],
      editor:    ['Pipeline', `Script editor · Ch ${editorActive}`],
      generate:  ['Pipeline', `Generate · ${generatePhase === 'setup' ? 'setup' : generatePhase === 'running' ? 'running' : 'complete'}`],
      repair:    ['Pipeline', 'Repair studio'],
      export:    ['Pipeline', 'Export'],
      voices:    ['Library', 'Voices'],
      docs:      ['Help', 'Docs'],
    };
    return m[route] || ['Narrato'];
  })();

  return (
    <>
      <Sidebar route={route} setRoute={setRouteSafe}
               projectActive={projectActive}
               apiOnline={t.apiOnline}
               pipelineState={pipelineState} />
      <div className="main">
        <Topbar crumb={crumb} right={topRight} />
        <div className="content" key={route}>
          {route === 'dashboard' && <Dashboard projectActive={projectActive} setRoute={setRouteSafe} setProjectActive={(v) => { setProjectActive(v); setTweak('projectActive', v); }} />}
          {route === 'ingest' && <Ingest step={ingestStep} setStep={(s) => { setIngestStep(s); setTweak('ingestStep', s); }} setRoute={setRouteSafe} setPipelineState={setPipelineState} />}
          {route === 'editor' && <Editor active={editorActive} setActive={setEditorActive} approved={approved} setApproved={setApproved} />}
          {route === 'generate' && <Generate phase={generatePhase} setPhase={(p) => { setGeneratePhase(p); setTweak('generatePhase', p); }} setPipelineState={setPipelineState} />}
          {route === 'repair' && <Repair tab={repairTab} setTab={setRepairTab} />}
          {route === 'export' && <ExportScreen />}
          {route === 'voices' && <Voices />}
          {route === 'docs' && <Docs />}
        </div>
      </div>

      <TweaksPanel>
        <TweakSection label="Project state" />
        <TweakRadio label="Project" value={projectActive ? 'active' : 'empty'}
                    options={['empty', 'active']}
                    onChange={(v) => { const a = v === 'active'; setProjectActive(a); setTweak('projectActive', a); }} />
        <TweakToggle label="API connected" value={t.apiOnline}
                     onChange={(v) => setTweak('apiOnline', v)} />

        <TweakSection label="Screen states" />
        <TweakRadio label="Ingest step" value={String(ingestStep)}
                    options={['1', '2']}
                    onChange={(v) => { const s = parseInt(v, 10); setIngestStep(s); setTweak('ingestStep', s); }} />
        <TweakSelect label="Generate phase" value={generatePhase}
                     options={['setup', 'running', 'complete']}
                     onChange={(v) => { setGeneratePhase(v); setTweak('generatePhase', v); }} />
        <TweakSelect label="Repair tab" value={repairTab}
                     options={['regen', 'clip', 'patch']}
                     onChange={setRepairTab} />

        <TweakSection label="Quick nav" />
        <TweakSelect label="Go to screen" value={route}
                     options={['dashboard','ingest','editor','generate','repair','export','voices','docs']}
                     onChange={setRouteSafe} />
      </TweaksPanel>
    </>
  );
}

ReactDOM.createRoot(document.getElementById('root')).render(<App />);
