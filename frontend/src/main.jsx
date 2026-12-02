import React, {useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';
import './styles.css';
import './map.css';

const API=import.meta.env.VITE_API_URL||(import.meta.env.PROD?'':'http://127.0.0.1:8000');
const example='Hamare area mein pichle 5 din se pani nahi aa raha hai. Authorities ko kai baar complain kiya but koi action nahi hua.';
const CATEGORY_COLORS={'Water Supply':'#1677c8','Electricity':'#e59a16','Healthcare':'#c1426d','Sanitation':'#6a8f2a','Roads/Transport':'#8b5a2b','Ration/Aadhaar':'#744bb7','Needs human review':'#61757a'};
const markerColor=category=>CATEGORY_COLORS[category]||'#087c78';
const conciseEnglishTitle=analysis=>{const subject=analysis.category&&analysis.category!=='Needs human review'?`${analysis.category} issue`:'Civic service issue';return analysis.reported_duration?`${subject} — ${analysis.reported_duration}`:subject};
function expireSession(){localStorage.removeItem('cp_token');window.dispatchEvent(new Event('cp:auth-expired'))}
async function call(path, options={}, token='') { const response=await fetch(API+path,{headers:{'Content-Type':'application/json',...(token?{Authorization:`Bearer ${token}`}:{})},...options}); const data=await response.json().catch(()=>({detail:'Unexpected server response'})); if(response.status===401&&token)expireSession(); if(!response.ok) throw new Error(Array.isArray(data.detail)?data.detail.map(x=>x.msg).join('; '):data.detail||'Request failed'); return data; }
function Card({title,children,className=''}) { return <section className={`card ${className}`}><h2>{title}</h2>{children}</section> }
function Badge({children,tone=''}){return <span className={`badge ${tone}`}>{children}</span>}
function Field({label,value}){return <div className="field"><span>{label}</span><strong>{Array.isArray(value)?value.join(', '):value||'Not mentioned'}</strong></div>}
function mapPopupContent(item,category,color){
  const popup=document.createElement('div'),heading=document.createElement('strong');
  heading.style.color=color;
  heading.textContent=category;
  popup.append(heading);
  const addLine=(label,value)=>{
    const line=document.createElement('p'),name=document.createElement('b');
    name.textContent=`${label}: `;
    line.append(name,document.createTextNode(value||'Not specified'));
    popup.append(line);
  };
  addLine('Reference',item.reference);
  addLine('Status',item.status);
  addLine('Summary',item.summary);
  addLine('Report',item.short_description||'No description provided.');
  if(item.priority&&item.priority!=='Normal')addLine('Priority',item.priority);
  addLine('Locality',item.locality);
  return popup;
}
function AnalysisReport({result}){
  const [technical,setTechnical]=useState(false),[raw,setRaw]=useState(false);
  const info=result.extracted_information;
  return <div className="report">
    <section className="finding">
      <p className="eyebrow">COMPLAINT INTELLIGENCE REPORT</p>
      <h1>{result.main_finding}</h1>
      <p>Model-generated guidance based only on the submitted text. An administrator must verify it.</p>
      {result.analysis_provider==='openai'&&<p className="notice">This analysis sent the complaint text to OpenAI.</p>}
      <div className="badges"><Badge>{result.category}</Badge><Badge tone={result.sentiment==='Negative'?'negative':''}>{result.sentiment} sentiment</Badge><Badge tone="soft">{result.detected_language}</Badge></div>
    </section>
    <div className="metric-grid">
      <Field label="Reported duration" value={result.reported_duration}/>
      <Field label="Duration evidence" value={result.reported_duration_evidence}/>
      <Field label="Prediction confidence" value={result.category_confidence==null?'Needs human review':`${Math.round(result.category_confidence*100)}% (baseline score)`}/>
      <Field label="Current concern" value={result.current_unresolved_concern}/>
      <Field label="Concern evidence" value={result.current_concern_evidence}/>
    </div>
    <div className="report-grid">
      <Card title="Important information">
        <Field label="Issue" value={info.issue}/>
        <Field label="Affected service" value={info.affected_service}/>
        <Field label="Previous complaint/action" value={info.previous_action}/>
        <Field label="Named locations or organisations" value={info.named_locations_or_organisations}/>
      </Card>
      <Card title="Summary">
        <p className="summary">{result.summary}</p>
        <small>{result.summary_method}. The original wording is preserved; no translation has been generated.</small>
      </Card>
    </div>
    <Card title="Sentiment evidence">
      <p>{result.sentiment_explanation}</p>
      <p><b>Text evidence:</b> {result.sentiment_evidence||'No clear evidence identified.'}</p>
      <small>{result.sentiment_method}</small>
    </Card>
    <Card title="Recommended next step" className="recommendation">
      <p>{result.recommended_next_step}</p>
      <small>This is a recommendation, not a completed action or official decision.</small>
    </Card>
    <Card title="Similar complaints">
      <p className="muted">Potentially related reports from the existing database. They are not automatically treated as duplicates.</p>
      {result.similar_complaints?.length?<div className="similar-list">{result.similar_complaints.map(x=><article key={x.reference}><b>{x.reference}</b><span>{x.category} · {x.status} · {Math.round(x.similarity_score*100)}% lexical similarity</span><p>{x.short_description}</p></article>)}</div>:<div className="empty">No sufficiently similar complaints were found in the database.</div>}
    </Card>
    <Card title="Important limitations"><ul>{result.warnings.map((x,i)=><li key={i}>{x}</li>)}</ul></Card>
    <details open={technical} onToggle={e=>setTechnical(e.currentTarget.open)}>
      <summary>Technical details</summary>
      <div className="technical">
        <Field label="Model" value={`${result.model_metadata.name} · ${result.model_metadata.version}`}/>
        <Field label="Processing time" value={`${result.technical_details.processing_time_ms} ms`}/>
        <Field label="Normalised text" value={result.technical_details.normalised}/>
        <Field label="Tokens" value={result.technical_details.tokens.join(', ')}/>
        <Field label="Removed stop words" value={result.technical_details.removed_stop_words.join(', ')||'None'}/>
        <Field label="Processed terms" value={result.technical_details.processed_tokens.join(', ')}/>
      </div>
    </details>
    <details open={raw} onToggle={e=>setRaw(e.currentTarget.open)}>
      <summary>View raw response</summary>
      <pre>{JSON.stringify(result,null,2)}</pre>
    </details>
  </div>
}
function Intelligence({text,setText,token,onSubmit}){const [result,setResult]=useState(null),[loading,setLoading]=useState(false),[error,setError]=useState('');const analyse=async()=>{setLoading(true);setError('');try{setResult(await call('/nlp/analyse',{method:'POST',body:JSON.stringify({description:text})},token))}catch(e){setError(e.message)}finally{setLoading(false)}};return <main><div className="page-intro"><p className="eyebrow">INTELLIGENCE WORKSPACE</p><h1>Understand a complaint, clearly.</h1><p>When configured, complaint text is sent to OpenAI for multilingual analysis; local rules remain the fallback.</p></div><Card title="Analyse a complaint" className="composer"><label>Complaint description<textarea value={text} onChange={e=>setText(e.target.value)} minLength="10"/></label><div className="actions"><button onClick={analyse} disabled={loading}>{loading?'Analysing…':'Analyse complaint'}</button><button className="soft" onClick={()=>setText(example)}>Use sample</button>{token&&<button className="ghost" onClick={onSubmit}>Submit as a complaint</button>}</div>{error&&<p className="error">{error}</p>}</Card>{result&&<AnalysisReport result={result}/>}</main>}
function Submit({text,setText,token,onDone}) {
  const [title,setTitle]=useState(''),[titleEdited,setTitleEdited]=useState(false),[titleLoading,setTitleLoading]=useState(false),[location,setLocation]=useState(''),[locality,setLocality]=useState(''),[latitude,setLatitude]=useState(''),[longitude,setLongitude]=useState(''),[files,setFiles]=useState([]),[message,setMessage]=useState(''),[busy,setBusy]=useState(false),[locationSearch,setLocationSearch]=useState(''),[searching,setSearching]=useState(false);
  const pickerHolder=React.useRef(null),pickerMap=React.useRef(null),pickerMarker=React.useRef(null);
  const generateEnglishTitle=async()=>{if(titleEdited||text.trim().length<10)return;setTitleLoading(true);try{const analysis=await call('/nlp/analyse',{method:'POST',body:JSON.stringify({description:text})},token);setTitle(conciseEnglishTitle(analysis))}catch{setTitle('Civic service issue')}finally{setTitleLoading(false)}};
  const reverseGeocode=async(lat,lng)=>{try{const response=await fetch(`https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${lat}&lon=${lng}`);if(!response.ok)return;const result=await response.json(),address=result.address||{};setLocation(result.display_name||'');setLocality(address.suburb||address.neighbourhood||address.village||address.town||address.city_district||address.city||address.county||'')}catch{/* The selected coordinates remain usable if reverse geocoding is unavailable. */}};
  const fillAddressFromCoordinates=()=>{const lat=Number(latitude),lng=Number(longitude);if(Number.isFinite(lat)&&lat>=-90&&lat<=90&&Number.isFinite(lng)&&lng>=-180&&lng<=180)reverseGeocode(lat,lng)};
  const setPinnedLocation=(lat,lng)=>{setLatitude(lat.toFixed(6));setLongitude(lng.toFixed(6));setMessage('Location pinned on the map. You can move the pin by clicking another point.');reverseGeocode(lat,lng);if(pickerMarker.current){pickerMarker.current.setLatLng([lat,lng])}else if(pickerMap.current){pickerMarker.current=window.L.marker([lat,lng],{draggable:true}).addTo(pickerMap.current);pickerMarker.current.on('dragend',event=>{const point=event.target.getLatLng();setPinnedLocation(point.lat,point.lng)})}};
  useEffect(()=>{if(!pickerHolder.current||!window.L||pickerMap.current)return;const map=window.L.map(pickerHolder.current).setView([20.5937,78.9629],5);pickerMap.current=map;window.L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',{attribution:'© OpenStreetMap contributors'}).addTo(map);map.on('click',event=>setPinnedLocation(event.latlng.lat,event.latlng.lng));return()=>{map.remove();pickerMap.current=null;pickerMarker.current=null}},[]);
  const choose=e=>setFiles(Array.from(e.target.files||[]).filter(f=>['image/jpeg','image/png','image/webp'].includes(f.type)&&f.size<=5242880));
  const locate=()=>navigator.geolocation?.getCurrentPosition(p=>{const {latitude:lat,longitude:lng}=p.coords;setPinnedLocation(lat,lng);pickerMap.current?.setView([lat,lng],16)},()=>setMessage('GPS was unavailable. You can enter coordinates or pin the location on the map.'));
  const searchLocation=async()=>{const query=locationSearch.trim();if(!query)return;setSearching(true);setMessage('');try{const response=await fetch(`https://nominatim.openstreetmap.org/search?format=jsonv2&addressdetails=1&limit=1&q=${encodeURIComponent(query)}`);if(!response.ok)throw new Error('Location search is unavailable right now.');const results=await response.json();if(!results.length){setMessage('No matching location was found. Try a more specific address, area, or landmark.');return}const result=results[0],lat=Number(result.lat),lng=Number(result.lon),address=result.address||{};setPinnedLocation(lat,lng);pickerMap.current?.setView([lat,lng],16);setLocation(result.display_name);setLocality(address.suburb||address.neighbourhood||address.village||address.town||address.city_district||address.city||address.county||'');setMessage('Location found and pinned on the map.')}catch(error){setMessage(error.message||'Location search is unavailable right now.')}finally{setSearching(false)}};
  const submit=async e=>{e.preventDefault();setBusy(true);try{const body={title,description:text,location,locality,latitude:latitude?Number(latitude):null,longitude:longitude?Number(longitude):null};const c=await call('/complaints',{method:'POST',body:JSON.stringify(body)},token);for(const file of files){const form=new FormData();form.append('file',file);const r=await fetch(`${API}/complaints/${c.id}/attachments`,{method:'POST',headers:{Authorization:`Bearer ${token}`},body:form});if(r.status===401)expireSession();if(!r.ok)throw new Error((await r.json()).detail||'Image upload failed')}setMessage(`Submitted successfully. Your reference is ${c.reference||'#'+c.id}.`);setFiles([]);onDone()}catch(err){setMessage(err.message)}finally{setBusy(false)}};
  return <main><div className="page-intro"><p className="eyebrow">COMPLAINTS</p><h1>Submit a civic complaint</h1><p>Search for a place, use GPS, enter coordinates, or pin the exact location directly on the map.</p></div><Card title="Your report"><form onSubmit={submit}><label>Title <input value={title} onChange={e=>{setTitle(e.target.value);setTitleEdited(true)}} maxLength="80"/><small>{titleLoading?'Generating English title…':'A short English overview is generated from the complaint description.'}</small></label><label>Complaint description<textarea value={text} onChange={e=>{setText(e.target.value);setTitleEdited(false)}} onBlur={generateEnglishTitle} required minLength="10"/></label><label>Location <input value={location} onChange={e=>setLocation(e.target.value)} placeholder="Address or area"/></label><label>Locality <input value={locality} onChange={e=>setLocality(e.target.value)}/></label><div className="grid"><label>Latitude <input value={latitude} onChange={e=>setLatitude(e.target.value)} onBlur={fillAddressFromCoordinates} type="number" step="any" min="-90" max="90"/></label><label>Longitude <input value={longitude} onChange={e=>setLongitude(e.target.value)} onBlur={fillAddressFromCoordinates} type="number" step="any" min="-180" max="180"/></label></div><div className="location-picker"><p><b>Find and pin the complaint location</b><br/><small>Search for an address, area, or landmark, then click or drag the pin to refine it. Location and locality fill automatically from the pin.</small></p><div className="location-search"><input value={locationSearch} onChange={e=>setLocationSearch(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'){e.preventDefault();searchLocation()}}} placeholder="Search address, area, or landmark"/><button type="button" className="soft" onClick={searchLocation} disabled={searching}>{searching?'Searching…':'Search map'}</button></div><div ref={pickerHolder} className="map picker-map"/></div><button type="button" className="soft" onClick={locate}>Use my GPS location</button><label>Photos <input type="file" accept="image/jpeg,image/png,image/webp" multiple onChange={choose}/></label>{files.length>0&&<p className="muted">{files.map(f=>f.name).join(', ')}</p>}<button disabled={busy}>{busy?'Submitting…':'Submit complaint'}</button></form>{message&&<p className="notice">{message}</p>}</Card></main>
}
function Portal({token,admin}) {
  const [items,setItems]=useState([]),[error,setError]=useState('');
  const load=async()=>{
    setError('');
    try{
      setItems(await call(admin?'/admin/complaints':'/complaints/me',{},token));
    }catch(e){setError(e.message)}
  };
  useEffect(()=>{load()},[]);
  return <main>
    <div className="page-intro">
      <p className="eyebrow">{admin?'ADMINISTRATION':'COMPLAINTS'}</p>
      <h1>{admin?'Active review queue':'My submitted complaints'}</h1>
      <p>{admin?'Resolved reports are removed from this queue and the map. The colored dot beside each category matches its marker color on the map. Nearby report volume determines priority.':''}</p>
    </div>
    <Card title={admin?'Active review queue':'Complaint history'}>
      <button className="soft" onClick={load}>Refresh</button>
      {error&&<p className="error">{error}</p>}
      <div className="table">
        {items.map(c=>{
          const category=c.category||'Needs human review';
          return <article key={c.id}>
            <div>
              <b>{c.reference||`#${c.id}`}</b>{' '}
              <Badge tone={c.priority==='Critical'?'negative':'soft'}>{c.priority==='Critical'?'Very high — Critical':c.priority==='High'?'High priority':c.status}</Badge>
              {c.priority!=='Normal'&&<Badge tone="soft">{c.status}</Badge>}
            </div>
            <span>
              <i className="queue-category-dot" style={{backgroundColor:markerColor(category)}}/>
              {category} · {c.sentiment||'No sentiment estimate'} · {new Date(c.created_at).toLocaleDateString()}
            </span>
            <p><b>{c.title}</b><br/>{c.description}</p>
            {c.admin_note&&<small className="muted">{c.admin_note}</small>}
            {admin&&<AdminUpdate c={c} token={token} done={load}/>}
          </article>
        })}
        {!items.length&&!error&&<div className="empty">No active complaints are available in the review queue.</div>}
      </div>
    </Card>
  </main>
}
function AdminUpdate({c,token,done}){const [status,setStatus]=useState(c.status);const save=async()=>{await call(`/admin/complaints/${c.id}`,{method:'PATCH',body:JSON.stringify({status})},token);done()};return <div className="inline"><select value={status} onChange={e=>setStatus(e.target.value)}>{['Submitted','Under Review','Assigned','In Progress','Resolved','Rejected'].map(s=><option key={s}>{s}</option>)}</select><button className="soft" onClick={save}>Update status</button></div>}
function Dashboard({token,role,setPage}){const [data,setData]=useState(null);useEffect(()=>{call('/dashboard',{},token).then(setData).catch(()=>{})},[token]);const status=(label)=>data?.by_status?.[label]||0;return <main><div className="page-intro dashboard-heading"><div><p className="eyebrow">{role==='admin'?'ADMINISTRATOR OVERVIEW':'CIVICPULSE OVERVIEW'}</p><h1>{role==='admin'?'Manage reports with human oversight.':'Your civic reports, in one place.'}</h1><p>{role==='admin'?'Predictions guide review; they are not official decisions.':'Track your submissions and understand the guidance behind them.'}</p></div><button onClick={()=>setPage(role==='admin'?'records':'submit')}>{role==='admin'?'Open review queue':'Submit a complaint'}</button></div><div className="stat-grid"><Card title="Total complaints"><strong className="stat">{data?.total??'—'}</strong><small>{data?.scope||'Loading live data…'}</small></Card><Card title="Awaiting review"><strong className="stat">{status('Submitted')+status('Under Review')}</strong><small>Needs attention</small></Card><Card title="In progress"><strong className="stat">{status('In Progress')+status('Assigned')}</strong><small>Being handled</small></Card><Card title="Resolved"><strong className="stat">{status('Resolved')}</strong><small>Recorded outcomes</small></Card></div><div className="report-grid"><Card title="Complaint categories"><Distribution values={data?.by_category}/></Card><Card title="Sentiment estimates"><Distribution values={data?.by_sentiment}/></Card></div></main>}
function Distribution({values}){if(!values)return <p className="muted">Loading live data…</p>;return <div className="distribution">{Object.entries(values).map(([name,count])=><div key={name}><span>{name}</span><b>{count}</b></div>)}</div>}
function Geographic({token}){const [markers,setMarkers]=useState([]),[heat,setHeat]=useState(null),[error,setError]=useState('');const holder=React.useRef(null),map=React.useRef(null);useEffect(()=>{Promise.all([call('/admin/geography/complaints',{},token),call('/admin/geography/heatmap',{},token)]).then(([m,h])=>{setMarkers(m);setHeat(h)}).catch(e=>setError(e.message))},[token]);useEffect(()=>{if(!holder.current||!window.L||map.current)return;map.current=window.L.map(holder.current).setView([20.5937,78.9629],5);window.L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',{attribution:'© OpenStreetMap contributors'}).addTo(map.current);return()=>{map.current?.remove();map.current=null}},[]);useEffect(()=>{if(!map.current)return;markers.forEach(x=>{const category=x.category||'Needs human review',color=markerColor(category);window.L.circleMarker([x.latitude,x.longitude],{radius:10,color,fillColor:color,fillOpacity:.9,weight:3}).addTo(map.current).bindPopup(mapPopupContent(x,category,color))});if(markers.length)map.current.fitBounds(markers.map(x=>[x.latitude,x.longitude]),{padding:[30,30],maxZoom:14});heat?.points?.forEach(x=>window.L.circle([x.latitude,x.longitude],{radius:Math.min(900,x.weight*180),color:'#e8b950',fillColor:'#e8b950',fillOpacity:.25}).addTo(map.current))},[markers,heat]);const categories=Object.keys(CATEGORY_COLORS);return <main><div className="page-intro"><p className="eyebrow">GEOGRAPHIC INTELLIGENCE</p><h1>Active reports on the map.</h1><p>Tap or click any colored marker to read that complaint’s short description.</p></div><Card title="Active complaint map"><div ref={holder} className="map"/><div className="map-legend">{categories.map(category=><span key={category}><i style={{backgroundColor:markerColor(category)}}/>{category}</span>)}</div>{error&&<p className="error">{error}</p>}{!error&&!markers.length&&<div className="empty">No active complaints with confirmed coordinates are available yet.</div>}<p className="muted">{heat?.privacy}</p></Card></main>}
function Research({text,setText,token}) {const [embedding,setEmbedding]=useState(null),[attention,setAttention]=useState(null),[summary,setSummary]=useState(null),[error,setError]=useState('');const run=async(path,setter)=>{try{setError('');setter(await call(path,{method:'POST',body:JSON.stringify({description:text})},token));}catch(e){setError(e.message)}};return <main><div className="page-intro"><p className="eyebrow">RESEARCH LAB</p><h1>Experiment with local language methods.</h1><p>Educational and evaluation tools are separated from civic decision support.</p></div><Card title="Text processing and summarisation"><textarea value={text} onChange={e=>setText(e.target.value)}/><div className="actions"><button onClick={()=>run('/nlp/preprocess',setSummary)}>Inspect text processing</button><button className="soft" onClick={()=>run('/research/summarise',setSummary)}>Run extractive summary</button></div>{summary&&<pre>{JSON.stringify(summary,null,2)}</pre>}{error&&<p className="error">{error}</p>}</Card><div className="grid"><Card title="Word representations"><p>Train a small local CBOW or Skip-gram demonstration on the supplied civic corpus.</p><button onClick={async()=>setEmbedding(await call('/research/embeddings?mode=skipgram&epochs=4',{method:'POST'},token))}>Train Skip-gram</button>{embedding&&<pre>{JSON.stringify(embedding,null,2)}</pre>}</Card><Card title="Attention mechanisms"><p>Inspect a deterministic scaled dot-product attention demonstration.</p><button onClick={()=>run('/research/attention',setAttention)}>Inspect attention</button>{attention&&<pre>{JSON.stringify(attention,null,2)}</pre>}</Card></div></main>}
function Datasets({token}){const [items,setItems]=useState([]);useEffect(()=>{call('/datasets',{},token).then(setItems)},[token]);return <main><div className="page-intro"><p className="eyebrow">DATASETS</p><h1>Dataset explorer</h1><p>Read-only inventory with provenance and limitation notes.</p></div><Card title="Available datasets"><div className="table">{items.map(x=><article key={x.path}><b>{x.name}</b><span>{x.records} records · {x.language}</span><p><code>{x.path}</code></p><small>{x.task}. {x.limitations}</small></article>)}</div></Card></main>}
function Auth({onLogin,notice,initialMode='signup'}){const [mode,setMode]=useState(initialMode),[email,setEmail]=useState(''),[password,setPassword]=useState(''),[key,setKey]=useState(''),[error,setError]=useState('');const send=async()=>{if(mode==='admin'&&!key.trim()){setError('Enter the administrator access key.');return}if(mode!=='admin'&&(!email.trim()||!password)){setError('Enter both your email address and password.');return}if(mode==='signup'&&password.length<10){setError('Choose a password with at least 10 characters.');return}try{const path=mode==='admin'?'/auth/admin-login':mode==='login'?'/auth/login':'/auth/register';const body=mode==='admin'?{access_key:key}:{email,password};const d=await call(path,{method:'POST',body:JSON.stringify(body)});onLogin(d.access_token);setError('')}catch(e){setError(e.message)}};return <main className="auth-shell"><Card title={mode==='admin'?'Administrator access':mode==='login'?'Welcome back':'Create your CivicPulse account'}><p>{mode==='admin'?'Enter the administrator access key. Administrators are not publicly registered.':'Create an account to submit and track civic complaints.'}</p>{mode!=='admin'&&<><label>Email<input type="email" value={email} onChange={e=>setEmail(e.target.value)} /></label><label>Password{mode==='signup'?' (10+ characters)':''}<input type="password" value={password} onChange={e=>setPassword(e.target.value)}/></label></>}{mode==='admin'&&<label>Administrator access key<input type="password" value={key} onChange={e=>setKey(e.target.value)}/></label>}<button onClick={send}>{mode==='signup'?'Sign up':mode==='login'?'Log in':'Enter admin portal'}</button><p className="auth-switch">{mode==='signup'?'Already registered? ':mode==='login'?'New here? ':''}{mode!=='admin'&&<button className="link" onClick={()=>setMode(mode==='signup'?'login':'signup')}>{mode==='signup'?'Log in':'Create an account'}</button>}</p><p className="auth-switch"><button className="link" onClick={()=>setMode(mode==='admin'?'signup':'admin')}>{mode==='admin'?'Citizen sign up / login':'Administrator login'}</button></p>{notice&&<p className="notice">{notice}</p>}{error&&<p className="error">{error}</p>}</Card></main>}
function tokenRole(token){try{return JSON.parse(atob(token.split('.')[1].replace(/-/g,'+').replace(/_/g,'/'))).role}catch{return 'citizen'}}
function App(){const [token,setToken]=useState(localStorage.getItem('cp_token')||''),[page,setPage]=useState(localStorage.getItem('cp_token')?'overview':'auth'),[text,setText]=useState(example),[sessionNotice,setSessionNotice]=useState(''),[authMode,setAuthMode]=useState('signup');useEffect(()=>{const handleExpired=()=>{setAuthMode(tokenRole(token)==='admin'?'admin':'login');setToken('');setPage('auth');setSessionNotice('Your session is no longer valid. Please sign in again.')};window.addEventListener('cp:auth-expired',handleExpired);return()=>window.removeEventListener('cp:auth-expired',handleExpired)},[token]);const role=tokenRole(token);const isAdmin=role==='admin';const login=t=>{localStorage.setItem('cp_token',t);setToken(t);setPage('overview');setSessionNotice('')};const logout=()=>{localStorage.removeItem('cp_token');setToken('');setPage('auth');setSessionNotice('');setAuthMode('signup')};if(!token)return <Auth onLogin={login} notice={sessionNotice} initialMode={authMode}/>;const nav=[['overview','Overview'],['submit','Complaints'],['intelligence','Intelligence'],...(isAdmin?[['records','Administration'],['geography','Map'],['research','Research Lab'],['datasets','Datasets']]:[['records','My complaints']])];return <><header><div className="brand"><strong>CivicPulse</strong><small>Civic complaint intelligence</small></div><nav>{nav.map(([id,label])=><button key={id} className={page===id?'active':''} onClick={()=>setPage(id)}>{label}</button>)}<button className="logout" onClick={logout}>Log out</button></nav></header>{page==='overview'&&<Dashboard token={token} role={role} setPage={setPage}/>} {page==='intelligence'&&<Intelligence text={text} setText={setText} token={token} onSubmit={()=>setPage('submit')}/>} {page==='research'&&isAdmin&&<Research text={text} setText={setText} token={token}/>} {page==='datasets'&&isAdmin&&<Datasets token={token}/>}{page==='submit'&&<Submit text={text} setText={setText} token={token} onDone={()=>setPage('records')}/>} {page==='records'&&<Portal token={token} admin={isAdmin}/>} {page==='geography'&&isAdmin&&<Geographic token={token}/>}</>}
createRoot(document.getElementById('root')).render(<App/>);
