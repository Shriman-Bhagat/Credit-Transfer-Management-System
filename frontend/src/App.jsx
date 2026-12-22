import {useEffect,useState} from 'react';
import {api,clearToken,getToken,setToken,downloadDocument} from './api';

const requestType = {TRANSFER_ADMISSION:'Transfer admission',EXCHANGE:'Exchange semester',ELECTIVE:'Inter-department elective'};
const statusLabel = s => ({SUBMITTED:'Submitted',COORDINATOR_APPROVED:'Coordinator approved',COORDINATOR_REJECTED:'Coordinator rejected',FINAL_APPROVED:'Final approved',FINAL_REJECTED:'Final rejected',DRAFT:'Draft',WITHDRAWN:'Withdrawn'}[s] || s);
const dateLabel = d => d ? new Intl.DateTimeFormat('en-IN',{day:'2-digit',month:'short',year:'numeric'}).format(new Date(d)) : '—';


function Login({ onLogin }) {
  const [mode, setMode] = useState('login');
  const [registration,setRegistration]=useState(false);
  useEffect(()=>{api('/auth/config').then(c=>setRegistration(c.allow_registration)).catch(()=>{})},[]);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [department, setDepartment] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);

  function switchMode(nextMode) {
    setMode(nextMode);
    setError('');
    setMessage('');
  }

  async function submit(e) {
    e.preventDefault();
    setError('');
    setMessage('');
    setBusy(true);

    try {
      if (mode === 'register') {
        await api('/auth/register', {
          method: 'POST',
          body: JSON.stringify({
            name: name.trim(),
            email: email.trim().toLowerCase(),
            password,
            department: department.trim() || null,
          }),
        });

        setMode('login');
        setPassword('');
        setMessage('Account created successfully. Please sign in.');
      } else {
        const result = await api('/auth/login', {
          method: 'POST',
          body: JSON.stringify({
            email: email.trim().toLowerCase(),
            password,
          }),
        });

        setToken(result.access_token);
        onLogin(result.user);
      }
    } catch (err) {
      setError(err.message || 'Something went wrong. Please try again.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="login">
      <section className="login-side">
        <div className="brand">
          <span className="mark">C</span>
          <span>CTMS<small>ACADEMIC SERVICES</small></span>
        </div>

        <div className="hero">
          <p className="eyebrow">CREDIT TRANSFER MANAGEMENT SYSTEM</p>
          <h1>Your academic journey,<br />connected.</h1>
          <p>A transparent place to submit credit transfer requests and follow every decision.</p>
          <div className="hero-note">
            ✓ Secure role-based access<br />
            ✓ Clear request status<br />
            ✓ Centralized academic records
          </div>
        </div>

        <small className="footer-brand">
          THE LNM INSTITUTE OF INFORMATION TECHNOLOGY · JAIPUR
        </small>
      </section>

      <section className="login-main">
        <form className="login-card" onSubmit={submit}>
          <p className="eyebrow">
            {mode === 'login' ? 'WELCOME BACK' : 'GET STARTED'}
          </p>

          <h2>
            {mode === 'login' ? 'Sign in to CTMS' : 'Create student account'}
          </h2>

          <p className="muted">
            {mode === 'login'
              ? 'Use your registered account to continue.'
              : 'Register to submit and track your credit transfer requests.'}
          </p>

          {mode === 'register' && (
            <>
              <label>
                Full name
                <input
                  required
                  minLength={2}
                  maxLength={120}
                  value={name}
                  onChange={e => setName(e.target.value)}
                  autoComplete="name"
                />
              </label>

              <label>
                Department
                <input
                  maxLength={120}
                  value={department}
                  onChange={e => setDepartment(e.target.value)}
                  required placeholder="e.g. CSE"
                />
              </label>
            </>
          )}

          <label>
            Email address
            <input
              type="email"
              required
              value={email}
              onChange={e => setEmail(e.target.value)}
              autoComplete="email"
            />
          </label>

          <label>
            Password
            <input
              type="password"
              required
              minLength={mode === 'register' ? 8 : undefined}
              maxLength={128}
              value={password}
              onChange={e => setPassword(e.target.value)}
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
            />
            {mode === 'register' && (
              <span className="muted tiny">Use at least 8 characters.</span>
            )}
          </label>

          {error && <p className="error">{error}</p>}
          {message && <p className="hint">{message}</p>}

          <button className="primary" disabled={busy}>
            {busy
              ? 'Please wait…'
              : mode === 'login'
                ? 'Sign in →'
                : 'Create account →'}
          </button>

          {registration&&<p className="muted tiny">
            {mode === 'login'
              ? "Don't have an account? "
              : 'Already registered? '}
            <button
              type="button"
              className="link"
              onClick={() => switchMode(mode === 'login' ? 'register' : 'login')}
            >
              {mode === 'login' ? 'Create a student account' : 'Sign in'}
            </button>
          </p>}
        </form>
      </section>
    </main>
  );
}


const PAGE = 50;
const types = Object.keys(requestType);
const statuses = ['SUBMITTED','COORDINATOR_APPROVED','COORDINATOR_REJECTED','FINAL_APPROVED','FINAL_REJECTED','WITHDRAWN','DRAFT'];
const roles = ['STUDENT','COORDINATOR','HOD_DEAN','ACADEMIC_OFFICE','ADMIN'];
const post = (path, body={}) => api(path,{method:'POST',body:JSON.stringify(body)});
const patch = (path, body) => api(path,{method:'PATCH',body:JSON.stringify(body)});

function Pager({offset, size, setOffset}) {
  return <div className="modal-actions"><button className="secondary" disabled={!offset} onClick={()=>setOffset(Math.max(0,offset-PAGE))}>Previous</button><span className="muted">Page {Math.floor(offset/PAGE)+1}</span><button className="secondary" disabled={size<PAGE} onClick={()=>setOffset(offset+PAGE)}>Next</button></div>;
}
function Frame({user,logout,title,children,refresh}) {
  return <div className="app"><aside className="sidebar"><div className="brand dark"><span className="mark">C</span><span>CTMS<small>ACADEMIC SERVICES</small></span></div><p className="nav-caption">WORKSPACE</p><div className="nav active">{title}</div><div className="help"><strong>Credit transfer</strong><p>For questions contact the Academic Office.</p></div><div className="profile"><span className="avatar">{user.name[0]}</span><div><strong>{user.name}</strong><small>{user.role.replaceAll('_',' ')}</small></div><button onClick={logout} title="Sign out">↗</button></div></aside>
    <main className="workspace"><header className="topbar"><span>CTMS / <strong>{title}</strong></span><span>{user.name}</span></header><div className="content"><div className="welcome"><div><p className="eyebrow">{user.role.replaceAll('_',' ')} WORKSPACE</p><h1>{title}</h1></div><button className="secondary" onClick={refresh}>Refresh</button></div>{children}</div><footer>CTMS · Team T019 <span>Credit Transfer Management System</span></footer></main></div>;
}
function Panel({title,action,children}) {
  return <section className="table-card"><div className="table-head"><h2>{title}</h2>{action}</div>{children}</section>;
}
function Status({value}) { return <span className={'status '+value.toLowerCase()}>{statusLabel(value)}</span> }
function Table({headers,rows}) {
  return rows.length ? <div className="table-scroll"><table><thead><tr>{headers.map(h=><th key={h}>{h}</th>)}</tr></thead><tbody>{rows}</tbody></table></div> : <p className="empty">No matching records.</p>;
}
function Notices({setError,version}) {
  const [items,setItems]=useState([]),[offset,setOffset]=useState(0);
  const load=()=>api('/notifications?limit='+PAGE+'&offset='+offset).then(setItems).catch(e=>setError(e.message));
  useEffect(()=>{load()},[offset,version]);
  return <Panel title="Notifications">{items.length===0?<p className="empty">No notifications yet.</p>:items.map(n=><div className="notice-row" key={n.id}><span>{n.is_read?'○':'●'}</span><div>{n.message}<small>{dateLabel(n.created_at)}</small></div>{!n.is_read&&<button className="link" onClick={async()=>{try{await post('/notifications/'+n.id+'/read');load()}catch(e){setError(e.message)}}}>Mark read</button>}</div>)}<Pager offset={offset} size={items.length} setOffset={setOffset}/></Panel>;
}
function RequestModal({initial,close,created}) {
  const [form,setForm]=useState(initial?{source_institution:initial.source_institution,source_course_code:initial.source_course_code,source_course_title:initial.source_course_title,source_credits:initial.source_credits||'',request_type:initial.request_type,target_course_code:initial.target_course_code||''}:{source_institution:'',source_course_code:'',source_course_title:'',source_credits:'',request_type:'EXCHANGE',target_course_code:''});
  const [existing,setExisting]=useState(initial?.documents||[]),[docs,setDocs]=useState([]),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  const change=(k,v)=>setForm(f=>({...f,[k]:v}));
  async function save(draft) {
    setBusy(true);setError('');
    const body=new FormData();Object.entries(form).forEach(([k,v])=>{if(v!=='')body.append(k,v)});docs.forEach(f=>body.append('documents',f));
    try{const r=await api('/requests?draft='+draft+(initial?'&draft_id='+initial.id:''),{method:'POST',body});created(r)}catch(e){setError(e.message)}finally{setBusy(false)}
  }
  return <div className="overlay"><form className="modal" onSubmit={e=>{e.preventDefault();save(false)}}><div className="modal-head"><h2>{initial?'Edit draft':'New transfer request'}</h2><button type="button" className="close" onClick={close}>×</button></div>
  <div className="form-grid">{[['source_institution','Source institution'],['source_course_code','Source course code'],['source_course_title','Source course title'],['target_course_code','Target LNMIIT course (optional)']].map(([k,label])=><label key={k}>{label}<input required={k!=='target_course_code'} maxLength={k.includes('code')?80:200} value={form[k]} onChange={e=>change(k,e.target.value)}/></label>)}
  <label>Source credits<input type="number" min="1" max="60" required value={form.source_credits} onChange={e=>change('source_credits',e.target.value)}/></label><label>Request type<select value={form.request_type} onChange={e=>change('request_type',e.target.value)}>{types.map(t=><option key={t} value={t}>{requestType[t]}</option>)}</select></label></div>
  <label className="upload">Supporting documents<span>PDF, JPG, PNG · up to 3 files, 10 MB each</span><input type="file" accept=".pdf,.jpg,.jpeg,.png" multiple onChange={e=>setDocs(Array.from(e.target.files||[]))}/></label>
  {existing.map(d=><p key={d.id}>{d.name} <button type="button" className="link" disabled={busy} onClick={async()=>{try{await api('/requests/'+initial.id+'/documents/'+d.id,{method:'DELETE'});setExisting(x=>x.filter(a=>a.id!==d.id))}catch(e){setError(e.message)}}}>Remove</button></p>)}
  {docs.map(d=><p key={d.name}>{d.name}</p>)}{error&&<p className="error">{error}</p>}<div className="modal-actions"><button type="button" className="secondary" disabled={busy} onClick={close}>Cancel</button><button type="button" className="secondary" disabled={busy} onClick={()=>save(true)}>Save draft</button><button className="primary" disabled={busy}>Submit request</button></div></form></div>;
}
function Detail({data,close,children,setError}) {
  return <div className="overlay"><div className="modal"><div className="modal-head"><div><h2>{data.request_number}</h2><Status value={data.current_status}/></div><button className="close" onClick={close}>×</button></div>
    <div className="detail-grid"><div><small>Source course</small><strong>{data.source_course_code} · {data.source_course_title}</strong></div><div><small>Institution</small><strong>{data.source_institution}</strong></div><div><small>Credits</small><strong>{data.source_credits}</strong></div><div><small>Request type</small><strong>{requestType[data.request_type]}</strong></div>{data.student_name&&<div><small>Student</small><strong>{data.student_name}</strong></div>}</div>
    <h3>Supporting documents</h3>{data.documents?.map(d=><p key={d.id}><button className="link" onClick={()=>downloadDocument(d).catch(e=>setError(e.message))}>{d.name}</button></p>)}
    <h3>Course mapping</h3>{data.mappings?.length?data.mappings.map(m=><p key={m.course_code}>{m.course_code} · {m.course_title} · {m.target_credits} credits<br/>{m.comparison_note}</p>):<p className="muted">Not mapped yet.</p>}
    {data.coordinator_comment&&<p>Coordinator: {data.coordinator_comment}</p>}{data.final_comment&&<p>Final reviewer: {data.final_comment}</p>}
    <h3>Activity history</h3>{data.history?.map((h,i)=><p className="history-row" key={i}><strong>{h.action.replaceAll('_',' ')}</strong><small>{h.actor} · {dateLabel(h.created_at)} · {h.details}</small></p>)}
    {children}
  </div></div>;
}
function Records({records,office,onConfirm,onEdit}) {
 return <Table headers={['Course','Accepted course','Credits','Confirmation',...(office?['Actions']:[])]} rows={records.map(r=><tr key={r.id}><td>{r.source_course_title}<small>{r.source_course_code} · {r.source_institution}</small></td><td>{r.accepted_course_code}</td><td>{r.accepted_credits}</td><td>{r.confirmed?'Confirmed':'Pending confirmation'}</td>{office&&<td><button className="secondary" onClick={()=>r.confirmed?onEdit(r):onConfirm(r)}>{r.confirmed?'Edit':'Confirm'}</button></td>}</tr>)}/>;
}
function Dashboard({user,logout}) {
 const [items,setItems]=useState([]),[summary,setSummary]=useState({}),[records,setRecords]=useState([]),[error,setError]=useState(''),[selected,setSelected]=useState(null),[form,setForm]=useState(null),[offset,setOffset]=useState(0),[recordOffset,setRecordOffset]=useState(0),[version,setVersion]=useState(0);
 async function refresh(){setError('');try{const [a,b,c]=await Promise.all([api('/requests?offset='+offset),api('/requests/summary'),api('/academic-records?offset='+recordOffset)]);setItems(a);setSummary(b);setRecords(c);setVersion(v=>v+1)}catch(e){setError(e.message)}}
 useEffect(()=>{refresh()},[offset,recordOffset]);
 async function detail(r){try{setSelected(await api('/requests/'+r.id))}catch(e){setError(e.message)}}
 return <Frame user={user} logout={logout} title="Student dashboard" refresh={refresh}>{error&&<p className="error">{error}</p>}
 <section className="stats">{[['Total requests',summary.total],['Under review',(summary.submitted||0)+(summary.coordinator_approved||0)],['Approved',summary.final_approved],['Rejected',summary.rejected]].map(([label,n])=><div key={label}><span>{label}</span><strong>{n??'—'}</strong></div>)}</section>
 <Panel title="My requests" action={<button className="primary" onClick={()=>setForm({})}>New transfer request</button>}><Table headers={['Request','Source course','Submitted','Status','Action']} rows={items.map(r=><tr key={r.id}><td>{r.request_number}</td><td>{r.source_course_title||'Untitled draft'}</td><td>{dateLabel(r.submitted_at)}</td><td><Status value={r.current_status}/></td><td><button className="secondary" onClick={()=>detail(r)}>Details</button></td></tr>)}/><Pager offset={offset} size={items.length} setOffset={setOffset}/></Panel>
 <Panel title="Academic profile: transferred credits"><Records records={records}/><Pager offset={recordOffset} size={records.length} setOffset={setRecordOffset}/></Panel>
 <Notices version={version} setError={setError}/>
 {selected&&<Detail data={selected} close={()=>setSelected(null)} setError={setError}>{selected.current_status==='DRAFT'&&<button className="primary" onClick={()=>{setForm(selected);setSelected(null)}}>Edit draft</button>}{['SUBMITTED','COORDINATOR_APPROVED'].includes(selected.current_status)&&<button className="danger" onClick={async()=>{if(!window.confirm('Withdraw this pending request? This cannot be undone.'))return;try{await post('/requests/'+selected.id+'/withdraw');setSelected(null);refresh()}catch(e){setError(e.message)}}}>Withdraw request</button>}</Detail>}
 {form&&<RequestModal initial={form.id?form:null} close={()=>setForm(null)} created={()=>{setForm(null);refresh()}}/>}</Frame>;
}
function Review({user,setError,version,refresh}) {
 const [items,setItems]=useState([]),[courses,setCourses]=useState([]),[selected,setSelected]=useState(null),[offset,setOffset]=useState(0),[history,setHistory]=useState(false),[course,setCourse]=useState(''),[note,setNote]=useState(''),[comment,setComment]=useState(''),[busy,setBusy]=useState(false),[error,setLocalError]=useState('');
 const coordinator=user.role==='COORDINATOR';
 useEffect(()=>{api('/staff/requests?history='+history+'&offset='+offset).then(setItems).catch(e=>setError(e.message));if(coordinator)api('/staff/courses').then(setCourses).catch(e=>setError(e.message))},[version,history,offset]);
 async function open(r){try{setSelected(await api('/staff/requests/'+r.id));setCourse('');setNote('');setComment('');setLocalError('')}catch(e){setError(e.message)}}
 async function action(suffix,body){setBusy(true);setLocalError('');try{await post('/staff/requests/'+selected.id+'/'+suffix,body);if(suffix==='mapping'){setSelected(await api('/staff/requests/'+selected.id));}else setSelected(null);refresh()}catch(e){setLocalError(e.message)}finally{setBusy(false)}}
 const actionable=selected&&(coordinator?selected.current_stage==='COORDINATOR_REVIEW':selected.current_stage==='HOD_REVIEW');
 return <Panel title={history?'My decision history':'Pending reviews'} action={<button className="secondary" onClick={()=>{setHistory(!history);setOffset(0)}}>{history?'Pending reviews':'Decision history'}</button>}>
 <Table headers={['Request','Student','Course','Status','Action']} rows={items.map(r=><tr key={r.id}><td>{r.request_number}</td><td>{r.student_name}</td><td>{r.source_course_title}</td><td><Status value={r.current_status}/></td><td><button className="secondary" onClick={()=>open(r)}>Review</button></td></tr>)}/><Pager offset={offset} size={items.length} setOffset={setOffset}/>
 {selected&&<Detail data={selected} close={()=>setSelected(null)} setError={setLocalError}>{error&&<p className="error">{error}</p>}{actionable&&<>{coordinator&&<><label className="field-label">LNMIIT equivalent course<select value={course} onChange={e=>setCourse(e.target.value)}><option value="">Select course</option>{courses.map(c=><option key={c.id} value={c.id}>{c.code} · {c.title} ({c.credits} credits)</option>)}</select></label><label className="field-label">Credit comparison note<textarea value={note} onChange={e=>setNote(e.target.value)}/></label><button className="secondary" disabled={!course||busy} onClick={()=>action('mapping',{course_id:course,comparison_note:note})}>Save mapping</button></>}
 <label className="field-label">Decision comment<textarea value={comment} onChange={e=>setComment(e.target.value)}/></label><div className="modal-actions"><button className="danger" disabled={busy||!comment.trim()} onClick={()=>action(coordinator?'coordinator-decision':'final-decision',{decision:'REJECT',comment})}>Reject</button><button className="primary" disabled={busy||(coordinator&&!selected.mappings.length)} onClick={()=>action(coordinator?'coordinator-decision':'final-decision',{decision:'APPROVE',comment})}>Approve</button></div></>}</Detail>}</Panel>;
}
function Reports({setError,version,office}) {
 const [report,setReport]=useState(null),[start,setStart]=useState(''),[end,setEnd]=useState(''),[items,setItems]=useState([]),[q,setQ]=useState(''),[status,setStatus]=useState(''),[department,setDepartment]=useState(''),[offset,setOffset]=useState(0),[selected,setSelected]=useState(null);
 const params=(p)=>new URLSearchParams(Object.entries(p).filter(([,v])=>v!=='')).toString();
 async function loadReport(){try{setReport(await api('/staff/reports?'+params({start_date:start,end_date:end})))}catch(e){setError(e.message)}}
 async function search(n=offset){try{setItems(await api('/staff/search?'+params({q,status,department,start_date:start,end_date:end,offset:n})));setOffset(n)}catch(e){setError(e.message)}}
 useEffect(()=>{loadReport();if(office)search(0)},[version]);
 function download(){const lines=['Status,Count',...Object.entries(report.by_status).map(([s,n])=>s+','+n),'TOTAL,'+report.total];const link=document.createElement('a');const url=URL.createObjectURL(new Blob([lines.join('\n')],{type:'text/csv'}));link.href=url;link.download='ctms-report.csv';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
 return <><Panel title="Workflow summary and processed-request report"><div className="admin-course-form"><label>From (IST)<input type="date" value={start} onChange={e=>setStart(e.target.value)}/></label><label>Through (IST)<input type="date" value={end} onChange={e=>setEnd(e.target.value)}/></label><button className="primary" onClick={loadReport}>Generate</button><button className="secondary" disabled={!report} onClick={download}>Export CSV</button></div>{report&&<section className="stats">{[['Total',report.total],['Approved',report.approved],['Rejected',report.rejected],['Pending',report.pending_coordinator+report.pending_final]].map(([l,n])=><div key={l}><span>{l}</span><strong>{n}</strong></div>)}</section>}</Panel>
 {office&&<Panel title="Search finalized requests (submission date)"><div className="admin-course-form"><input placeholder="Name, email, course or request ID" value={q} onChange={e=>setQ(e.target.value)}/><input placeholder="Department" value={department} onChange={e=>setDepartment(e.target.value)}/><select value={status} onChange={e=>setStatus(e.target.value)}><option value="">All finalized statuses</option>{statuses.filter(s=>s.includes('REJECTED')||s==='FINAL_APPROVED').map(s=><option key={s} value={s}>{statusLabel(s)}</option>)}</select><button className="primary" onClick={()=>search(0)}>Search</button></div>
 <Table headers={['Request','Student','Course','Status','Action']} rows={items.map(r=><tr key={r.id}><td>{r.request_number}</td><td>{r.student}</td><td>{r.source_course}</td><td><Status value={r.status}/></td><td><button className="secondary" onClick={async()=>{try{setSelected(await api('/staff/requests/'+r.id))}catch(e){setError(e.message)}}}>Details</button></td></tr>)}/><Pager offset={offset} size={items.length} setOffset={search}/>{selected&&<Detail data={selected} close={()=>setSelected(null)} setError={setError}/>}</Panel>}</>;
}
function Office({version,setError,refresh}) {
 const [records,setRecords]=useState([]),[offset,setOffset]=useState(0),[editing,setEditing]=useState(null),[code,setCode]=useState(''),[credits,setCredits]=useState(''),[note,setNote]=useState('');
 useEffect(()=>{api('/academic-records?offset='+offset).then(setRecords).catch(e=>setError(e.message))},[offset,version]);
 async function confirm(r){try{await post('/academic-records/'+r.id+'/confirm');refresh()}catch(e){setError(e.message)}}
 function edit(r){setEditing(r);setCode(r.accepted_course_code||'');setCredits(r.accepted_credits);setNote('')}
 return <><Panel title="Academic records"><Records records={records} office onConfirm={confirm} onEdit={edit}/><Pager offset={offset} size={records.length} setOffset={setOffset}/></Panel><Reports office version={version} setError={setError}/>
 {editing&&<div className="overlay"><form className="modal" onSubmit={async e=>{e.preventDefault();try{await patch('/academic-records/'+editing.id,{accepted_course_code:code,accepted_credits:Number(credits),confirmation_note:note});setEditing(null);refresh()}catch(e){setError(e.message)}}}><h2>Authorized record correction</h2><label className="field-label">Course code<input required value={code} onChange={e=>setCode(e.target.value)}/></label><label className="field-label">Credits<input required min="1" max="60" type="number" value={credits} onChange={e=>setCredits(e.target.value)}/></label><label className="field-label">Reason<textarea required value={note} onChange={e=>setNote(e.target.value)}/></label><div className="modal-actions"><button type="button" className="secondary" onClick={()=>setEditing(null)}>Cancel</button><button className="primary">Save correction</button></div></form></div>}</>;
}
function AdminUser({u,save}) {
 const [role,setRole]=useState(u.role),[department,setDepartment]=useState(u.department||''),[active,setActive]=useState(u.is_active);
 return <tr><td>{u.name}<small>{u.email}</small></td><td><select value={role} onChange={e=>setRole(e.target.value)}>{roles.map(r=><option key={r}>{r}</option>)}</select></td><td><input value={department} onChange={e=>setDepartment(e.target.value)}/></td><td><input type="checkbox" checked={active} onChange={e=>setActive(e.target.checked)}/></td><td><button className="secondary" onClick={()=>save(u.id,{role,department,is_active:active})}>Save</button></td></tr>;
}
function Admin({setError,version,refresh}) {
 const emptyCourse={code:'',title:'',credits:4,department:'CSE',is_active:true};
 const [courses,setCourses]=useState([]),[users,setUsers]=useState([]),[audit,setAudit]=useState([]),[offset,setOffset]=useState(0),[course,setCourse]=useState(emptyCourse),[account,setAccount]=useState({name:'',email:'',password:'',department:'CSE'});
 useEffect(()=>{Promise.all([api('/staff/courses').then(setCourses),api('/admin/users?offset='+offset).then(setUsers),api('/staff/audit').then(setAudit)]).catch(e=>setError(e.message))},[version,offset]);
 const perform=async(fn)=>{try{await fn();refresh()}catch(e){setError(e.message)}};
 return <><Panel title="Course reference"><form className="admin-course-form" onSubmit={e=>{e.preventDefault();perform(async()=>{const data={title:course.title,credits:Number(course.credits),department:course.department,is_active:course.is_active};if(course.id)await patch('/admin/courses/'+course.id,data);else await post('/admin/courses',{...data,code:course.code});setCourse(emptyCourse)})}}><input required placeholder="Code" disabled={!!course.id} value={course.code} onChange={e=>setCourse({...course,code:e.target.value})}/><input required placeholder="Title" value={course.title} onChange={e=>setCourse({...course,title:e.target.value})}/><input required type="number" min="1" max="60" value={course.credits} onChange={e=>setCourse({...course,credits:e.target.value})}/><input required placeholder="Department" value={course.department} onChange={e=>setCourse({...course,department:e.target.value})}/>{course.id&&<label>Active <input type="checkbox" checked={course.is_active} onChange={e=>setCourse({...course,is_active:e.target.checked})}/></label>}<button className="primary">{course.id?'Update':'Add course'}</button>{course.id&&<button type="button" className="secondary" onClick={()=>setCourse(emptyCourse)}>Cancel</button>}</form><Table headers={['Code','Title','Credits','Department','Active','Action']} rows={courses.map(c=><tr key={c.id}><td>{c.code}</td><td>{c.title}</td><td>{c.credits}</td><td>{c.department}</td><td>{c.is_active?'Yes':'No'}</td><td><button className="secondary" onClick={()=>setCourse(c)}>Edit</button></td></tr>)}/></Panel>
 <Panel title="User accounts and roles"><form className="admin-course-form" onSubmit={e=>{e.preventDefault();perform(async()=>{await post('/admin/users',account);setAccount({name:'',email:'',password:'',department:'CSE'})})}}>{Object.keys(account).map(k=><input key={k} required placeholder={k} type={k==='password'?'password':k==='email'?'email':'text'} minLength={k==='password'?8:undefined} value={account[k]} onChange={e=>setAccount({...account,[k]:e.target.value})}/>)}<button className="primary">Create account</button></form><Table headers={['User','Role','Department','Active','Action']} rows={users.map(u=><AdminUser key={u.id+u.role+u.department+u.is_active} u={u} save={(id,data)=>perform(()=>patch('/admin/users/'+id,data))}/>)}/><Pager offset={offset} size={users.length} setOffset={setOffset}/></Panel>
 <Reports setError={setError} version={version}/><Panel title="Recent audit activity"><Table headers={['Action','Timestamp','Details']} rows={audit.map(a=><tr key={a.id}><td>{a.action}</td><td>{dateLabel(a.created_at)}</td><td>{a.details}</td></tr>)}/></Panel></>;
}
function StaffWorkspace({user,logout}) {
 const [version,setVersion]=useState(0),[error,setError]=useState('');
 const refresh=()=>{setError('');setVersion(v=>v+1)};
 return <Frame user={user} logout={logout} refresh={refresh} title={{COORDINATOR:'Coordinator review',HOD_DEAN:'Final review',ACADEMIC_OFFICE:'Academic Office',ADMIN:'Administration'}[user.role]}>{error&&<p className="error">{error}</p>}{['COORDINATOR','HOD_DEAN'].includes(user.role)?<Review user={user} version={version} setError={setError} refresh={refresh}/>:user.role==='ACADEMIC_OFFICE'?<Office version={version} setError={setError} refresh={refresh}/>:<Admin version={version} setError={setError} refresh={refresh}/>}<Notices version={version} setError={setError}/></Frame>;
}
export default function App(){
 const [user,setUser]=useState(null),[checking,setChecking]=useState(Boolean(getToken()));
 useEffect(()=>{if(!getToken()){setChecking(false);return}api('/auth/me').then(setUser).catch(()=>clearToken()).finally(()=>setChecking(false))},[]);
 async function logout(){try{await post('/auth/logout')}catch(e){if(!window.confirm('The server did not confirm logout. Clear this browser session anyway?'))return}clearToken();setUser(null)}
 if(checking)return <div className="loading">Restoring secure session…</div>;
 if(!user)return <Login onLogin={setUser}/>;
 return user.role==='STUDENT'?<Dashboard user={user} logout={logout}/>:<StaffWorkspace user={user} logout={logout}/>;
}
