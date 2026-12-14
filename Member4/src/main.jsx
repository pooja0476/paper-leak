import React, { useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import EvidenceManagement from './EvidenceManagement.jsx';
import ExaminationManagement from './ExaminationManagement.jsx';
import { LayoutDashboard, AlertTriangle, FolderSearch, MapPinned, ChartNoAxesCombined, ShieldCheck, Settings, Search, Bell, ChevronDown, Menu, X, ExternalLink, FileText, Image as ImageIcon, UserRound, Plus, Filter, ArrowUpRight, Activity, LogOut, CheckCircle2, CircleHelp, Eye } from 'lucide-react';
import './style.css';


const nav = [
 {id:'dashboard',label:'Overview',icon:LayoutDashboard},{id:'alerts',label:'Leak Alerts',icon:AlertTriangle},{id:'cases',label:'Investigations',icon:FolderSearch},
 {id:'evidence',label:'Evidence Management',icon:FileText},{id:'examinations',label:'Examination Management',icon:FileText},{id:'centers',label:'Center Analysis',icon:MapPinned},{id:'history',label:'Historical Data',icon:ChartNoAxesCombined},{id:'settings',label:'Admin Settings',icon:Settings}
];
const statusList=['Pending','Under Review','Verified','Dismissed','Closed'];
function Badge({children,kind=''}) { return <span className={`badge ${kind||String(children).toLowerCase().replaceAll(' ','-')}`}>{children}</span>; }
function App() {
 const [page,setPage]=useState('dashboard');
 const [alerts,setAlerts]=useState([]);
 const [investigations,setInvestigations]=useState([]);
 const [centerRows,setCenterRows]=useState([]);
 const [historyRows,setHistoryRows]=useState([]);
 const [apiStatus,setApiStatus]=useState('Connecting...');
 const [processedCounts,setProcessedCounts]=useState({telegram:0,integrated:0});
 const [cases,setCases]=useState({});
 const [active,setActive]=useState(null); const [search,setSearch]=useState(''); const [riskFilter,setRiskFilter]=useState('All risks'); const [statusFilter,setStatusFilter]=useState('All statuses'); const [note,setNote]=useState(''); const [toast,setToast]=useState(''); const [logged,setLogged]=useState(false); const [currentUser,setCurrentUser]=useState(null); const [authLoading,setAuthLoading]=useState(true); const [loginError,setLoginError]=useState(''); const [loginUser,setLoginUser]=useState(''); const [loginPass,setLoginPass]=useState(''); const [sidebarOpen,setSidebarOpen]=useState(false);
 const persistAlerts=(arr)=>{setAlerts(arr);localStorage.setItem('pls-alerts',JSON.stringify(arr));};

 useEffect(()=>{
  let cancelled=false;
  async function restoreSession(){
   try{
    const response=await fetch('/api/auth/me',{credentials:'include'});
    if(!response.ok)return;
    const data=await response.json();
    if(!cancelled){setCurrentUser(data.user);setLogged(true);}
   }catch(error){console.error('Session restoration failed:',error);}
   finally{if(!cancelled)setAuthLoading(false);}
  }
  restoreSession();
  return ()=>{cancelled=true;};
 },[]);

 useEffect(()=>{
  if(!logged)return;
  let cancelled=false;

  async function loadProjectData(){
   try{
    const [aResponse,cResponse,iResponse]=await Promise.all([
     fetch('/api/alerts',{credentials:'include'}),
     fetch('/api/centers',{credentials:'include'})
    ,
     fetch('/api/investigations',{credentials:'include'})
    ]);

    if(!aResponse.ok || !cResponse.ok || !iResponse.ok) throw new Error('API request failed');

    const alertData=await aResponse.json();
    const centerData=await cResponse.json();
    const investigationData=await iResponse.json();

    const realAlerts=(alertData.alerts||[]).map(item=>{
     const score=item.similarity_score===null?null:Number(item.similarity_score);
     const risk=String(item.risk_level||'Low').toLowerCase();
     const status=String(item.status||'pending').replaceAll('_',' ');
     return {
      id:item.alert_code||`Alert-${item.id}`,
      databaseId:item.id,
      investigationId:item.investigation_id,
      caseCode:item.case_code,
      exam:item.exam||'Examination not linked',
      source:[item.source_type,item.source_name].filter(Boolean).join(' ? ')||'Unknown source',
      date:item.collected_at?new Date(item.collected_at).toLocaleString():'Date unavailable',
      risk:risk.charAt(0).toUpperCase()+risk.slice(1),
      score:score===null?'?':score,
      status:status.replace(/\\b\\w/g,c=>c.toUpperCase()),
      center:item.channel_name||item.source_identifier||'Not assigned',
      reason:item.reason||'No detection reason recorded.',
      evidence:[item.source_identifier||`Evidence #${item.evidence_id}`],
      link:item.message_link||'',
      investigationStatus:item.investigation_status
     };
    });

    const anomaly=centerData.anomaly_results||[];
    const metrics=centerData.centre_metrics||[];
    const history=centerData.historical_comparison||[];

    const realCenters=anomaly.map(a=>{
     const id=a.centre_id;
     const metric=metrics.find(m=>m.centre_id===id)||{};
     const past=history.find(h=>h.centre_id===id)||{};
     const flagged=a.anomaly_flag===true||String(a.anomaly_flag).toLowerCase()==='true';
     const current=Number(metric.average_score??a.average_score??0);
     const previous=Number(past.historical_average??current);
     const change=Number(past.score_change??0);

     return {
      id,
      name:`Centre ${id}`,
      exam:'Member 3 analysis',
      risk:flagged?'High':'Low',
      flagged,
      score:flagged?100:0,
      anomalyScore:Number(a.anomaly_score??0),
      avg:`${previous.toFixed(2)} vs ${current.toFixed(2)}`,
      top:`${Number(metric.top_scorer_percentage??0).toFixed(1)}%`,
      note:flagged
       ? `Flagged for review. Average score changed by ${change.toFixed(2)} points. Small sample; human review required.`
       : 'No anomaly flagged in the current analysis. This is not proof that no irregularity occurred.'
     };
    });

    const realHistory=history.map(h=>({
     center:`Centre ${h.centre_id}`,
     exam:'Member 3 analysis',
     year:'Historical vs current',
     avg:Number(h.current_average??0),
     top:0,
     historicalAverage:Number(h.historical_average??0),
     currentAverage:Number(h.current_average??0),
     scoreChange:Number(h.score_change??0)
    }));

    if(cancelled)return;

    setAlerts(realAlerts);
    setInvestigations(investigationData.investigations||[]);
    setCenterRows(realCenters);
    setHistoryRows(realHistory);
    setProcessedCounts({
     telegram:(alertData.telegram_results||[]).length,
     integrated:(alertData.integrated_results||[]).length
    });
    setApiStatus('Connected');
   }catch(error){
    if(!cancelled)setApiStatus('API unavailable');
    console.error('Paper Leak Sentinel API:',error);
   }
  }

  loadProjectData();
  return ()=>{cancelled=true;};
 },[logged]);

 const filtered=useMemo(()=>alerts.filter(a=>`${a.id} ${a.exam} ${a.source} ${a.center} ${a.status}`.toLowerCase().includes(search.toLowerCase())&&(riskFilter==='All risks'||a.risk===riskFilter)&&(statusFilter==='All statuses'||a.status===statusFilter)),[alerts,search,riskFilter,statusFilter]);
 const stats={total:alerts.length,high:alerts.filter(a=>a.risk==='High').length,centers:centerRows.filter(c=>c.risk==='High').length,open:investigations.filter(item=>['open','in_progress','under_review'].includes(String(item.status||'').toLowerCase())).length};
 const notify=(msg)=>{setToast(msg);setTimeout(()=>setToast(''),2800);};
 const refreshInvestigationDetails=async(item)=>{
  if(!item?.investigationId)return;
  const response=await fetch(`/api/investigations/${item.investigationId}`,{credentials:'include'});
  const data=await response.json();
  if(!response.ok)throw new Error(data.error||'Could not load investigation details.');
  const detail=data.investigation||{};
  setCases(previous=>({...previous,[item.id]:{notes:detail.notes||[],history:detail.history||[]}}));
 };
 const changeStatus=async(id,newStatus)=>{
  if(!active?.investigationId){notify('This alert has no investigation yet. Start one first.');return;}
  const values={
   'Pending':{status:'open',decision:'pending'},
   'Under Review':{status:'under_review',decision:'pending'},
   'Verified':{status:'closed',decision:'verified'},
   'Dismissed':{status:'closed',decision:'dismissed'},
   'Closed':{status:'closed'}
  };
  try{
   const response=await fetch(`/api/investigations/${active.investigationId}`,{method:'PATCH',credentials:'include',headers:{'Content-Type':'application/json'},body:JSON.stringify(values[newStatus])});
   const data=await response.json();
   if(!response.ok)throw new Error(data.error||'Status update failed.');
   const updatedActive={...active,status:newStatus};
   setActive(updatedActive);
   const listResponse=await fetch('/api/investigations',{credentials:'include'});
   const listData=await listResponse.json();
   if(!listResponse.ok)throw new Error(listData.error||'Could not refresh cases.');
   setInvestigations(listData.investigations||[]);
   await refreshInvestigationDetails(updatedActive);
   notify('Investigation status saved.');
  }catch(error){notify(error.message);}
 };
 const addNote=async(id)=>{
  if(!active?.investigationId){notify('Start an investigation before adding notes.');return;}
  if(!note.trim())return;
  try{
   const response=await fetch(`/api/investigations/${active.investigationId}/notes`,{method:'POST',credentials:'include',headers:{'Content-Type':'application/json'},body:JSON.stringify({note:note.trim()})});
   const data=await response.json();
   if(!response.ok)throw new Error(data.error||'Note could not be saved.');
   await refreshInvestigationDetails(active);
   setNote('');
   notify('Investigation note saved to the database.');
  }catch(error){notify(error.message);}
 };
 const openCase=async(item)=>{
  setActive(item);setNote('');
  try{await refreshInvestigationDetails(item);}
  catch(error){notify(error.message);}
 };
 const handleLogin=async(e)=>{
  e.preventDefault();setLoginError('');
  if(!loginUser.trim()||!loginPass){setLoginError('Enter your username and password.');return;}
  try{
   const response=await fetch('/api/auth/login',{
    method:'POST',credentials:'include',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify({username:loginUser.trim(),password:loginPass})
   });
   const data=await response.json();
   if(!response.ok)throw new Error(data.error||'Sign-in failed.');
   setCurrentUser(data.user);setLogged(true);setLoginPass('');
   notify('Signed in successfully.');
  }catch(error){setLoginError(error.message||'Unable to sign in.');}
 };
 const handleLogout=async()=>{
  try{
   const response=await fetch('/api/auth/logout',{method:'POST',credentials:'include'});
   if(!response.ok)throw new Error('Sign-out failed.');
   setLogged(false);setCurrentUser(null);setAlerts([]);setCenterRows([]);
   setHistoryRows([]);setPage('dashboard');setActive(null);
   notify('Signed out successfully.');
  }catch(error){notify(error.message||'Unable to sign out.');}
 };
 if(authLoading) return <div className="login-shell"><div className="login-card"><p>Checking your sign-in session...</p></div></div>;
 if(!logged) return <div className="login-shell"><div className="login-card"><div className="brand-mark"><ShieldCheck size={30}/></div><div className="eyebrow">EXAM INTEGRITY PLATFORM</div><h1>Paper Leak<br/>Sentinel</h1><p className="muted">Secure administration and investigation workspace</p><form onSubmit={handleLogin}><label>Admin username<input value={loginUser} onChange={e=>setLoginUser(e.target.value)} placeholder="Enter username" autoComplete="username"/></label><label>Password<input type="password" value={loginPass} onChange={e=>setLoginPass(e.target.value)} placeholder="Enter password" autoComplete="current-password"/></label><button className="primary full">Sign in <ArrowUpRight size={17}/></button></form>{loginError&&<p role="alert" className="login-hint">{loginError}</p>}<div className="login-footer">AUTHENTICATED ACCESS - PAPER LEAK SENTINEL</div></div></div>;
 const title=nav.find(n=>n.id===page)?.label||'Overview';
 return <div className="app">
  <aside className={`sidebar ${sidebarOpen?'open':''}`}><div className="brand"><div className="brand-mark"><ShieldCheck size={23}/></div><div><b>Paper Leak</b><span>Sentinel</span></div><button className="mobile-close" onClick={()=>setSidebarOpen(false)}><X/></button></div><div className="workspace-label">WORKSPACE</div><nav>{nav.map(n=>{const Icon=n.icon;return <button key={n.id} className={`nav-item ${page===n.id?'active':''}`} onClick={()=>{setPage(n.id);setSidebarOpen(false);}}><Icon size={18}/><span>{n.label}</span>{n.id==='alerts'&&stats.open>0&&<small>{stats.open}</small>}</button>;})}</nav><div className="sidebar-bottom"><div className="secure-label"><span className="pulse-dot"/> Authenticated workspace</div><div className="user-box"><div className="avatar">DA</div><div><b>{currentUser?.username||'User'}</b><small>{currentUser?.role||'Authenticated user'}</small></div><button title="Sign out" onClick={handleLogout}><LogOut size={16}/></button></div></div></aside>
  <main className="main"><header className="topbar"><button className="mobile-menu" onClick={()=>setSidebarOpen(true)}><Menu/></button><div className="crumb"><span>Paper Leak Sentinel</span><span className="slash">/</span><b>{title}</b></div><div className="top-actions"><span className="demo-pill">{apiStatus}</span><button className="icon-button" title="Notifications"><Bell size={18}/><i/></button><div className="top-user"><div className="avatar small">DA</div><span>{currentUser?.username||'User'}</span><ChevronDown size={15}/></div></div></header>
  <div className="content">
   {page==='dashboard'&&<><div className="page-heading"><div><div className="eyebrow">COMMAND CENTER</div><h1>Good afternoon, {currentUser?.username||'User'}</h1><p>Here is an overview of current alerts and investigations.</p></div><button className="outline" onClick={()=>setPage('alerts')}><Eye size={16}/> Review alerts</button></div><div className="stat-grid"><Stat icon={AlertTriangle} label="Total possible leaks" value={stats.total} color="blue" sub="All recorded alerts"/><Stat icon={Activity} label="High-risk alerts" value={stats.high} color="red" sub="Prioritise verification"/><Stat icon={MapPinned} label="Centers flagged" value={stats.centers} color="amber" sub="Needs human review"/><Stat icon={FolderSearch} label="Open investigations" value={stats.open} color="green" sub="Pending or under review"/></div><div className="dashboard-grid"><div className="panel"><div className="panel-head"><div><h2>Recent leak alerts</h2><p>Possible matches from the connected evidence workflows</p></div><button className="text-button" onClick={()=>setPage('alerts')}>View all <ArrowUpRight size={15}/></button></div><AlertTable items={alerts.slice(0,4)} onOpen={openCase}/></div><div className="panel"><div className="panel-head"><div><h2>Center risk overview</h2><p>Centre-level anomaly analysis from Member 3</p></div><button className="text-button" onClick={()=>setPage('centers')}>Details <ArrowUpRight size={15}/></button></div><div className="risk-bars">{centerRows.map(c=><div className="risk-row" key={c.id}><div className="risk-row-label"><b>{c.name.split(' · ')[0]}</b><Badge kind={c.risk}>{c.risk}</Badge></div><div className="bar-bg"><div className={`bar ${c.risk.toLowerCase()}`} style={{width:c.flagged?"100%":"0%"}}/></div><span className="risk-number">{c.flagged?"Review":"No flag"}</span></div>)}</div><div className="notice"><ShieldCheck size={17}/><span>Risk scores are leads for review—not proof of wrongdoing.</span></div></div></div><div className="panel activity-panel"><div className="panel-head"><div><h2>Recent activity</h2><p>Latest case updates</p></div></div><ActivityList alerts={alerts.slice(0,5)}/></div></>}
   {page==='alerts'&&<><div className="page-heading"><div><div className="eyebrow">DETECTION FEED</div><h1>Leak Alerts</h1><p>Review suspicious posts and evidence submitted by detection modules.</p></div><div className="heading-actions"><button className="outline" onClick={()=>{setSearch('');setRiskFilter('All risks');setStatusFilter('All statuses');}}><Filter size={16}/> Reset filters</button></div></div><div className="panel"><div className="filters"><div className="searchbox"><Search size={17}/><input value={search} onChange={e=>setSearch(e.target.value)} placeholder="Search alert, exam, source or center…"/></div><select value={riskFilter} onChange={e=>setRiskFilter(e.target.value)}><option>All risks</option><option>High</option><option>Medium</option><option>Low</option></select><select value={statusFilter} onChange={e=>setStatusFilter(e.target.value)}><option>All statuses</option>{statusList.map(s=><option key={s}>{s}</option>)}</select></div><AlertTable items={filtered} onOpen={openCase}/><div className="table-foot">Showing {filtered.length} of {alerts.length} alerts · Connected records</div></div></>}
   {page==='cases'&&<><div className="page-heading"><div><div className="eyebrow">CASE WORKSPACE</div><h1>Investigations</h1><p>Database-backed investigations and review status.</p></div></div><div className="panel"><div className="filters"><div className="searchbox"><Search size={17}/><input value={search} onChange={e=>setSearch(e.target.value)} placeholder="Search case ID, alert or status?"/></div><select value={statusFilter} onChange={e=>setStatusFilter(e.target.value)}><option>All statuses</option>{statusList.map(s=><option key={s}>{s}</option>)}</select></div><div className="data-table-wrap"><table><thead><tr><th>Case ID</th><th>Alert</th><th>Risk</th><th>Status</th><th>Decision</th><th>Action</th></tr></thead><tbody>{investigations.filter(item=>{const q=search.toLowerCase();const text=[item.case_code,item.alert_code,item.risk_level,item.status,item.decision].join(' ').toLowerCase();const status=String(item.status||'open');const display=status==='under_review'||status==='in_progress'?'Under Review':status==='closed'?(item.decision==='verified'?'Verified':item.decision==='dismissed'?'Dismissed':'Closed'):'Pending';return (!q||text.includes(q))&&(statusFilter==='All statuses'||statusFilter===display);}).map(item=>{const raw=String(item.status||'open');const display=raw==='under_review'||raw==='in_progress'?'Under Review':raw==='closed'?(item.decision==='verified'?'Verified':item.decision==='dismissed'?'Dismissed':'Closed'):'Pending';return <tr key={item.id}><td>{item.case_code}</td><td>{item.alert_code||`Alert #${item.alert_id}`}</td><td>{item.risk_level||'Unknown'}</td><td><Badge kind={display}>{display}</Badge></td><td>{item.decision||'pending'}</td><td><button className="outline" onClick={()=>openCase({id:item.case_code,caseCode:item.case_code,investigationId:item.id,databaseId:item.alert_id,exam:item.alert_code||'Linked alert',source:'Database investigation',date:item.created_at?new Date(item.created_at).toLocaleString():'Date unavailable',risk:item.risk_level||'Unknown',score:(item.similarity_score??String(item.alert_reason||'').match(/similarity score:\s*([\d.]+)/i)?.[1]??null),status:display,center:item.assigned_to||'Unassigned',reason:item.alert_reason||'No alert reason recorded.',evidence:[item.alert_code||`Alert #${item.alert_id}`],link:''})}>Open</button></td></tr>;})}</tbody></table></div>{investigations.length===0&&<p className="empty-small">No investigations have been created from database alerts yet.</p>}</div></>}
   {page==='centers'&&<><div className="page-heading"><div><div className="eyebrow">MODEL OUTPUTS</div><h1>Exam Center Analysis</h1><p>Centers flagged by the analysis module for further review.</p></div></div><div className="stat-grid"><Stat icon={MapPinned} label="Centers analyzed" value={centerRows.length} color="blue" sub="Member 3 output records"/><Stat icon={AlertTriangle} label="High risk" value={centerRows.filter(c=>c.risk==='High').length} color="red" sub="Review first"/><Stat icon={Activity} label="Medium risk" value={centerRows.filter(c=>c.risk==='Medium').length} color="amber" sub="Review context"/><Stat icon={CheckCircle2} label="Low risk" value={centerRows.filter(c=>c.risk==='Low').length} color="green" sub="No immediate signal"/></div><div className="panel"><div className="panel-head"><div><h2>Flagged centers</h2><p>Actual Isolation Forest outputs from Member 3</p></div></div><div className="center-list">{centerRows.map(c=><div className="center-card" key={c.id}><div className="center-main"><div className="center-icon"><MapPinned size={19}/></div><div><b>{c.name}</b><small>{c.id} · {c.exam}</small></div></div><div className="center-metrics"><div><small>Anomaly score</small><b>{Number(c.anomalyScore).toFixed(4)}</b></div><div><small>Avg marks (historical vs current)</small><b>{c.avg}</b></div><div><small>Top scorers</small><b>{c.top}</b></div><Badge kind={c.risk}>{c.risk}</Badge></div><p className="center-note">{c.note}</p></div>)}</div><div className="notice"><CircleHelp size={17}/> Center flags are statistical signals only. They must not be treated as findings or proof.</div></div></>}
   {page==='history'&&<>
   <div className="page-heading">
    <div>
     <div className="eyebrow">PERFORMANCE TRENDS</div>
     <h1>Historical Data</h1>
     <p>Compare historical and current centre performance using Member 3 analysis outputs.</p>
    </div>
   </div>
   <div className="panel">
    <div className="panel-head">
     <div>
      <h2>Average marks comparison</h2>
      <p>Historical and current averages by examination centre</p>
     </div>
    </div>
    {historyRows.length > 0 ? <>
     <div className="chart-area">
      <div className="chart-grid">
       <span>100</span><span>75</span><span>50</span><span>25</span><span>0</span>
      </div>
      <div className="bars">
       {historyRows.map((r,i)=><div className="bar-group" key={i}>
        <div className="bar-pair">
         <div className="chart-bar previous"
          style={{height:`${Math.min(100,Math.max(0,r.historicalAverage))}%`}}
          title={`Historical average ${r.historicalAverage.toFixed(2)}`}/>
         <div className="chart-bar current"
          style={{height:`${Math.min(100,Math.max(0,r.currentAverage))}%`}}
          title={`Current average ${r.currentAverage.toFixed(2)}`}/>
        </div>
        <span className="bar-caption">{r.center}</span>
       </div>)}
      </div>
     </div>
     <div className="chart-legend">
      <span><i className="legend previous"/> Historical average marks</span>
      <span><i className="legend current"/> Current average marks</span>
     </div>
     <div className="data-table-wrap">
      <table>
       <thead><tr>
        <th>Centre</th><th>Historical average</th>
        <th>Current average</th><th>Score change</th>
       </tr></thead>
       <tbody>{historyRows.map((r,i)=><tr key={i}>
        <td>{r.center}</td>
        <td>{r.historicalAverage.toFixed(2)}</td>
        <td>{r.currentAverage.toFixed(2)}</td>
        <td>{r.scoreChange>0?'+':''}{r.scoreChange.toFixed(2)} points</td>
       </tr>)}</tbody>
      </table>
     </div>
    </> : <p className="empty-small">No historical comparison records are available from Member 3.</p>}
   </div>
   <div className="notice">
    <CircleHelp size={17}/> Historical comparisons are loaded from Member 3 analysis outputs. Unusual score changes are statistical signals for human review, not proof of irregularities.
   </div>
  </>}
   {page==='evidence'&&<EvidenceManagement onNotify={message=>setToast(message)}/>}
   {page==='examinations'&&<ExaminationManagement onNotify={message=>setToast(message)}/>}
   {page==='settings'&&<><div className="page-heading"><div><div className="eyebrow">ADMINISTRATION</div><h1>Admin Settings</h1><p>Authentication and connected service status.</p></div></div><div className="settings-grid"><div className="panel"><h2>Access and security</h2><SettingRow title="Admin sign-in" desc="Sign-in is checked by the Flask backend using a server session." status="Connected"/><SettingRow title="Role-based access" desc="User roles are displayed; role-specific authorization still needs implementation." status="Partial"/><SettingRow title="Audit history" desc="Investigation notes and status changes are stored in the backend database." status="Database-backed"/><SettingRow title="Data protection" desc="Do not put real student or sensitive evidence into this demo." status="Demo guidance"/></div><div className="panel"><h2>Integration status</h2><SettingRow title="Member 1 ? Telegram monitor" desc="Telegram evidence results loaded from the backend." status={`Loaded: ${processedCounts.telegram} records`}/><SettingRow title="Member 2 ? OCR / leak detector" desc="OCR workflow results loaded from the backend." status={`Loaded: ${processedCounts.integrated} records`}/><SettingRow title="Member 3 ? ML analysis" desc="Centre anomaly and historical analysis outputs." status={`Loaded: ${centerRows.length} centres`}/><SettingRow title="Flask API" desc="Local backend serving alert and centre analysis data." status={apiStatus}/></div></div><div className="panel about-panel"><h2>About this prototype</h2><p>This dashboard receives alert and centre analysis data from the local Flask API. Investigation notes and case status are stored in the backend database, and login uses the Flask session authentication endpoint. Detection results are indicators for human review, not proof of a paper leak.</p></div></>}
  </div>
  </main>
  {active&&<div className="modal-back" onClick={()=>setActive(null)}><div className="case-modal" onClick={e=>e.stopPropagation()}><div className="modal-head"><div><div className="eyebrow">CASE DETAILS</div><h2>{active.id}</h2><p>{active.exam}</p></div><button className="icon-button" onClick={()=>setActive(null)}><X/></button></div><div className="case-overview"><div><small>Risk</small><Badge kind={active.risk}>{active.risk}</Badge></div><div><small>OCR match</small><b>{active.score!==null&&active.score!==undefined&&active.score!==''?`${active.score}%`:'Unavailable'}</b></div><div><small>Current status</small><Badge kind={active.status}>{active.status}</Badge></div></div><div className="case-section"><h3>Source information</h3><p><b>Source:</b> {active.source}</p><p><b>Collected:</b> {active.date}</p><p><b>Center:</b> {active.center}</p>{active.link&&<p><b>Source link:</b> <a href={active.link} target="_blank" rel="noreferrer">Open source <ExternalLink size={13}/></a></p>}</div><div className="case-section"><h3>Detection reason</h3><p className="reason-box">{active.reason}</p></div><div className="case-section"><h3>Evidence references</h3><div className="evidence-list">{active.evidence.map((f,i)=><div className="evidence-item" key={i}>{f.endsWith('.txt')?<FileText size={17}/>:<ImageIcon size={17}/>}<span>{f}</span><small>Sample reference</small></div>)}</div></div><div className="case-section"><h3>Update investigation status</h3><div className="status-options">{statusList.map(s=><button key={s} className={`status-choice ${active.status===s?'selected':''}`} onClick={()=>changeStatus(active.id,s)}>{s}</button>)}</div></div><div className="case-section"><h3>Investigation notes</h3><textarea className="note-input" placeholder="Add observations or review notes…" value={note} onChange={e=>setNote(e.target.value)}/><button className="primary note-save" onClick={()=>addNote(active.id)}><Plus size={16}/> Save note</button>{(cases[active.id]?.notes||[]).length>0&&<div className="notes-list">{cases[active.id].notes.map((n,i)=><div className="note-card" key={i}><p>{n.note}</p><small>{n.author||"Unknown user"} · {n.created_at?new Date(n.created_at).toLocaleString():"Date unavailable"}</small></div>)}</div>}</div><div className="case-section"><h3>Case history</h3>{(cases[active.id]?.history||[]).length?cases[active.id].history.map((h,i)=><div className="history-entry" key={i}><div className="history-dot"/><div><b>{h.action?.replaceAll("_"," ")||"Investigation event"}</b><small>{h.details} ? {h.author||"System"} · {h.created_at?new Date(h.created_at).toLocaleString():"Date unavailable"}</small></div></div>):<p className="empty-small">No status changes recorded yet.</p>}</div><div className="modal-foot"><span>Connected records · Investigation data stored in the database</span><button className="outline" onClick={()=>setActive(null)}>Done</button></div></div></div>}
  {toast&&<div className="toast"><CheckCircle2 size={17}/>{toast}</div>}
 </div>;
}
function Stat({icon:Icon,label,value,color,sub}) { return <div className="stat-card"><div className={`stat-icon ${color}`}><Icon size={18}/></div><div className="stat-label">{label}</div><div className="stat-value">{value}</div><div className="stat-sub">{sub}</div></div>; }
function AlertTable({ items, onOpen }) {
  return (
    <div className="data-table-wrap">
      <table>
        <thead>
          <tr>
            <th>Alert</th>
            <th>Exam / source</th>
            <th>Risk</th>
            <th>Match</th>
            <th>Status</th>
            <th></th>
          </tr>
        </thead>

        <tbody>
          {items.length === 0 ? (
            <tr>
              <td colSpan="6" className="empty-row">
                No matching alerts. Try changing your search or filters.
              </td>
            </tr>
          ) : (
            items.map((a) => (
              <tr key={a.id}>
                <td>
                  <b className="alert-id">{a.id}</b>
                  <small className="date-cell">{a.date}</small>
                </td>

                <td>
                  <b>{a.exam}</b>
                  <small>{a.source}</small>
                </td>

                <td>
                  <Badge kind={a.risk}>{a.risk}</Badge>
                </td>

                <td>
                  <span className="match-score">{a.score}%</span>
                </td>

                <td>
                  <Badge kind={a.status}>{a.status}</Badge>
                </td>

                <td>
                  <button
                    className="row-action"
                    onClick={() => onOpen(a)}
                    title="Open case"
                  >
                    <Eye size={16} />
                  </button>
                </td>
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}
function ActivityList({alerts}) { return <div className="activity-list">{alerts.map((a,i)=><div className="activity-item" key={a.id}><div className={`activity-icon ${a.risk.toLowerCase()}`}><AlertTriangle size={16}/></div><div><b>{a.id} · {a.exam}</b><small>{a.status} · {a.source}</small></div><span className="activity-time">{i===0?'Recently':`${i+1} entries ago`}</span></div>)}</div>; }
function SettingRow({title,desc,status}) { return <div className="setting-row"><div><b>{title}</b><small>{desc}</small></div><span className="setting-status">{status}</span></div>; }
createRoot(document.getElementById('root')).render(<App/>);


