#!/usr/bin/env python3
"""Two-stage blind MOS and speaker/accent similarity listening test."""
import argparse, csv, hashlib, io, json, random, secrets, sqlite3, threading
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from flask import Flask, abort, jsonify, render_template_string, request, send_file, Response

ROOT = Path(__file__).resolve().parent
DATA = Path("/home/xintong/Speech-Backbones/Grad-TTS/retained_samples_10.json")
DB = ROOT / "listening_test.sqlite3"
SYSTEMS = ("diffusion_TTS", "accentbox", "dart", "ours")
PAGE = r'''<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Joycent Listening Test</title><style>
:root{--bg:#f3f1ec;--card:#fff;--ink:#17211e;--muted:#68736f;--line:#ddd9d0;--green:#087565}*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,"Noto Sans SC",sans-serif}header{background:#fff;border-bottom:1px solid var(--line);padding:18px 24px}h1{font:27px Georgia,serif;margin:0}.sub{color:var(--muted)}main{max-width:1050px;margin:22px auto;padding:0 18px}.panel,.stimulus{background:var(--card);border:1px solid var(--line);border-radius:13px;padding:17px;margin:12px 0}.login{max-width:520px;margin:70px auto}.login input{width:100%;padding:11px;margin:12px 0}.top{display:flex;justify-content:space-between;gap:15px}.tag{background:#e7f2ef;border-radius:99px;padding:3px 9px;font-size:12px}.progress{height:7px;background:#ddd;border-radius:9px;overflow:hidden;margin:12px 0}.bar{height:100%;background:var(--green)}audio{width:100%;height:36px;margin:7px 0}.refs{display:grid;grid-template-columns:1fr 1fr;gap:12px}.stimulus h3{margin:0 0 5px}.ratings{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}.group{display:flex;gap:5px;align-items:center;margin-right:20px}.group b{margin-right:4px}.rate{width:42px;height:38px;border:1px solid var(--line);background:#fff;border-radius:8px;cursor:pointer}.rate.active{background:var(--green);color:#fff;border-color:var(--green)}button.nav{padding:10px 17px;border:0;border-radius:9px;background:var(--green);color:#fff;cursor:pointer}.actions{display:flex;justify-content:space-between;align-items:center;margin:18px 0}.error{color:#b33838}.done{text-align:center;padding:50px}.hidden{display:none}@media(max-width:650px){.refs{grid-template-columns:1fr}.top{display:block}}
</style></head><body><header><h1>Speech Quality Listening Test</h1><div class="sub">Please use headphones in a quiet environment. Listen to every clip before rating.</div></header><main><div id="login" class="panel login"><h2>Anonymous listening test</h2><p>The system will assign an anonymous listener ID automatically. This browser will resume the saved progress.</p><button class="nav" onclick="start()">Start / Resume</button><p id="assigned"></p><p id="loginError" class="error"></p></div><div id="test" class="hidden"><div class="panel"><div class="top"><div><span class="tag" id="phase"></span><h2 id="heading"></h2></div><div id="counter"></div></div><div class="progress"><div class="bar" id="bar"></div></div><p id="instruction"></p></div><div id="content"></div><div class="actions"><button class="nav" onclick="previous()">Previous</button><span id="saveStatus"></span><button class="nav" onclick="next()">Save & Next</button></div></div><div id="done" class="panel done hidden"><h2>Thank you</h2><p>All ratings have been saved.</p></div></main><script>
let listener='',phase='mos',index=0,total=10,current=null,values={};const MOS_RULES='<b>MOS — naturalness &amp; audio quality (1–5).</b> Listen to each whole clip and judge only how natural and clean the speech sounds — ignore the accent, the speaker identity, and the wording. 5 = Excellent (completely natural, no artifacts). 4 = Good (minor artifacts). 3 = Fair (clearly audible artifacts but acceptable). 2 = Poor (unnatural, distracting). 1 = Bad (very unnatural or hard to understand).';const SMOS_RULES='<b>Similarity (1–4).</b> <b>Speaker:</b> compare each stimulus with the <i>Speaker reference</i> — same voice / timbre / identity? Ignore accent and wording. <b>Accent:</b> compare with the <i>Accent reference</i> — same accent and pronunciation style? Ignore the voice identity. 4 = Same, 3 = Probably same, 2 = Probably different, 1 = Different.';const $=x=>document.getElementById(x);function buttons(key,n){let out=`<div class="group"><b>${key==='mos'?'MOS':key==='speaker'?'Speaker':'Accent'}</b>`;for(let i=1;i<=n;i++)out+=`<button class="rate ${values[key]===i?'active':''}" onclick="setRate('${key}',${i})">${i}</button>`;return out+'</div>'}function setRate(k,v){values[k]=v;renderRatings()}function audio(url){return `<audio controls preload="metadata" src="${url}"></audio>`}
async function start(){listener=localStorage.getItem('joycent-listener-id')||'';let r=await fetch('/api/start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({listener})});if(!r.ok){$('loginError').textContent='Could not create listener ID';return}let d=await r.json();listener=d.listener;localStorage.setItem('joycent-listener-id',listener);$('assigned').textContent='Listener ID: '+listener;phase=d.phase;index=d.index;total=d.total||total;if(phase==='done'){$('login').classList.add('hidden');$('done').classList.remove('hidden');return}$('login').classList.add('hidden');$('test').classList.remove('hidden');load()}
async function load(){let r=await fetch(`/api/sample?listener=${encodeURIComponent(listener)}&phase=${phase}&index=${index}`);if(!r.ok){$('test').classList.add('hidden');$('done').classList.remove('hidden');return}current=await r.json();values={};current.stimuli.forEach((s,i)=>{values[phase==='mos'?`${i}:mos`:`${i}:both`]=s.rating||{}});$('phase').textContent=phase==='mos'?'Stage 1 · MOS':'Stage 2 · Similarity';$('heading').textContent=phase==='mos'?'Naturalness / quality':'Speaker and accent similarity';$('counter').textContent=`${index+1} / ${total}`;$('bar').style.width=`${100*(index+(phase==='similarity'?total:0))/(2*total)}%`;$('instruction').innerHTML=phase==='mos'?MOS_RULES:SMOS_RULES;render()}
function render(){let h='';if(phase==='similarity')h=`<div class="panel refs"><div><h3>Speaker reference</h3>${audio(current.speaker_ref)}</div><div><h3>Accent reference${current.accent?' — '+current.accent+' accent':''}</h3>${audio(current.accent_ref)}</div></div>`;h+=current.stimuli.map((s,i)=>`<div class="stimulus"><h3>${s.label}</h3>${audio(s.audio)}<div class="ratings" id="rating-${i}"></div></div>`).join('');$('content').innerHTML=h;renderRatings()}
function renderRatings(){current.stimuli.forEach((s,i)=>{let key=phase==='mos'?`${i}:mos`:`${i}:both`,el=$(`rating-${i}`),old=values[key]||{};if(phase==='mos')el.innerHTML=buttonsFor(i,'mos',5,old.mos);else el.innerHTML=buttonsFor(i,'speaker',4,old.speaker)+buttonsFor(i,'accent',4,old.accent)})}function buttonsFor(i,k,n,val){let o=`<div class="group"><b>${k==='mos'?'MOS':k==='speaker'?'Speaker':'Accent'}</b>`;for(let v=1;v<=n;v++)o+=`<button class="rate ${val===v?'active':''}" onclick="pick(${i},'${k}',${v})">${v}</button>`;return o+'</div>'}function pick(i,k,v){let key=phase==='mos'?`${i}:mos`:`${i}:both`;values[key]=values[key]||{};values[key][k]=v;renderRatings()}
async function save(){let ratings=current.stimuli.map((s,i)=>{let v=values[phase==='mos'?`${i}:mos`:`${i}:both`]||{};return {token:s.token,mos:v.mos,speaker:v.speaker,accent:v.accent}});let complete=ratings.every(x=>phase==='mos'?x.mos:x.speaker&&x.accent);let r=await fetch('/api/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({listener,phase,index,ratings})});$('saveStatus').textContent=r.ok?(complete?'Saved':'Saved (partial)'):'Save failed';return r.ok}async function next(){if(!await save())return;if(index+1<total){index++;load()}else if(phase==='mos'){phase='similarity';index=0;load()}else{$('test').classList.add('hidden');$('done').classList.remove('hidden')}}function previous(){if(index>0){index--;load()}else if(phase==='similarity'){phase='mos';index=total-1;load()}}
</script></body></html>'''

def seed(*parts): return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:16], 16)
def ordered_items(items, listener):
    result=list(items); random.Random(seed(listener,"samples")).shuffle(result); return result
def ordered_systems(listener,sample_id):
    result=list(SYSTEMS); random.Random(seed(listener,sample_id,"systems")).shuffle(result); return result
def ordered_mos(listener,sample_id):
    result=['GT',*SYSTEMS];random.Random(seed(listener,sample_id,"mos")).shuffle(result);return result
def init_db(path):
    db=sqlite3.connect(path);db.execute("PRAGMA journal_mode=WAL");db.execute("""CREATE TABLE IF NOT EXISTS ratings(listener TEXT,sample_id TEXT,phase TEXT,system TEXT,mos INTEGER,speaker INTEGER,accent INTEGER,updated_at TEXT,PRIMARY KEY(listener,sample_id,phase,system))""");db.commit();db.close()

def create_app(data_path=DATA, db_path=DB):
    app=Flask(__name__);items=json.loads(Path(data_path).read_text());by_id={x['id']:x for x in items};lock=threading.Lock();init_db(db_path)
    def connect():db=sqlite3.connect(db_path);db.row_factory=sqlite3.Row;return db
    def sample(listener,index):return ordered_items(items,listener)[index]
    @app.get('/')
    def page():return render_template_string(PAGE)
    @app.post('/api/start')
    def start():
        listener=str((request.get_json() or {}).get('listener','')).strip()
        if not listener:listener='L-'+secrets.token_hex(6)
        if len(listener)>80:abort(400)
        db=connect();counts={(r['sample_id'],r['phase']):r['n'] for r in db.execute("SELECT sample_id,phase,COUNT(*) n FROM ratings WHERE listener=? GROUP BY sample_id,phase",(listener,))};db.close()
        for phase in ('mos','similarity'):
            for index,x in enumerate(ordered_items(items,listener)):
                if counts.get((x['id'],phase),0) < (5 if phase=='mos' else 4):return jsonify(listener=listener,phase=phase,index=index,total=len(items))
        return jsonify(listener=listener,phase='done',index=0,total=len(items))
    @app.get('/api/sample')
    def api_sample():
        listener=request.args.get('listener','');phase=request.args.get('phase');index=request.args.get('index',type=int)
        if not listener or phase not in {'mos','similarity'} or index is None or not 0<=index<len(items):abort(400)
        x=sample(listener,index);systems=ordered_mos(listener,x['id']) if phase=='mos' else ordered_systems(listener,x['id']);db=connect();saved={r['system']:dict(r) for r in db.execute("SELECT * FROM ratings WHERE listener=? AND sample_id=? AND phase=?",(listener,x['id'],phase))};db.close();stim=[]
        for i,system in enumerate(systems):stim.append({'label':f'Stimulus {chr(65+i)}','token':system,'audio':f'/audio/{listener}/{index}/{phase}/{i}','rating':saved.get(system,{})})
        return jsonify(id=x['id'],accent=x.get('target_accent',''),speaker_ref=f'/audio/{listener}/{index}/ref/speaker',accent_ref=f'/audio/{listener}/{index}/ref/accent',stimuli=stim)
    @app.get('/audio/<listener>/<int:index>/<phase>/<kind>')
    def audio(listener,index,phase,kind):
        if not 0<=index<len(items):abort(404)
        x=sample(listener,index)
        if phase=='ref' and kind in {'speaker','accent'}:path=ROOT/x[f'{kind}_reference']
        elif phase=='mos' and kind.isdigit() and int(kind)<5:
            system=ordered_mos(listener,x['id'])[int(kind)];path=ROOT/(x['accent_reference'] if system=='GT' else x['systems'][system])
        elif phase=='similarity' and kind.isdigit() and int(kind)<4:path=ROOT/x['systems'][ordered_systems(listener,x['id'])[int(kind)]]
        else:abort(404)
        if not path.is_file():abort(404)
        return send_file(path,mimetype='audio/wav',conditional=True)
    @app.post('/api/save')
    def save():
        p=request.get_json() or {};listener=str(p.get('listener','')).strip();phase=p.get('phase');index=p.get('index');ratings=p.get('ratings',[])
        if not listener or phase not in {'mos','similarity'} or not isinstance(index,int) or not 0<=index<len(items):abort(400)
        x=sample(listener,index);expected=(5 if phase=='mos' else 4)
        if len(ratings)!=expected:abort(400)
        now=datetime.now(timezone.utc).isoformat();rows=[]
        for r in ratings:
            system=r.get('token');mos=r.get('mos');spk=r.get('speaker');acc=r.get('accent')
            if system not in {*SYSTEMS,'GT'}:abort(400)
            if phase=='mos':
                if mos is None:continue
                if not isinstance(mos,int) or not 1<=mos<=5:abort(400)
            else:
                if spk is None or acc is None:continue
                if not isinstance(spk,int) or not 1<=spk<=4 or not isinstance(acc,int) or not 1<=acc<=4:abort(400)
            rows.append((listener,x['id'],phase,system,mos,spk,acc,now))
        with lock:
            db=connect()
            if rows:db.executemany("INSERT OR REPLACE INTO ratings VALUES(?,?,?,?,?,?,?,?)",rows)
            db.commit();db.close()
        return jsonify(ok=True)
    @app.get('/export.csv')
    def export():
        db=connect();rows=db.execute("SELECT * FROM ratings ORDER BY listener,sample_id,phase,system").fetchall();db.close();out=io.StringIO();w=csv.writer(out);w.writerow(rows[0].keys() if rows else ['listener','sample_id','phase','system','mos','speaker','accent','updated_at']);w.writerows([tuple(r) for r in rows]);return Response(out.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=listening_test_ratings.csv'})
    SET_PREFIX=[('seen-inherent','seen_in_accent__'),('unseen-inherent','unseen_in_accent__'),('unseen-cross','unseen_cross_accent__')]
    def _setting(sid):
        for n,p in SET_PREFIX:
            if sid.startswith(p):return n
        return 'other'
    def _mean(xs):
        xs=[x for x in xs if x not in (None,'')];return round(sum(xs)/len(xs),3) if xs else ''
    @app.get('/summary.csv')
    def summary():
        db=connect();rows=db.execute("SELECT sample_id,phase,system,mos,speaker,accent FROM ratings").fetchall();db.close()
        b=defaultdict(list)
        for r in rows:
            s=_setting(r['sample_id'])
            if r['phase']=='mos' and r['mos'] is not None:b[('MOS',r['system'],s)].append(r['mos'])
            if r['phase']=='similarity':
                if r['speaker'] is not None:b[('SMOS-speaker',r['system'],s)].append(r['speaker'])
                if r['accent'] is not None:b[('SMOS-accent',r['system'],s)].append(r['accent'])
        sets=[n for n,_ in SET_PREFIX]
        plan=[('MOS',['GT',*SYSTEMS]),('SMOS-speaker',list(SYSTEMS)),('SMOS-accent',list(SYSTEMS))]
        out=io.StringIO();w=csv.writer(out);w.writerow(['metric','system',*sets,'avg_settings','overall','n'])
        for metric,syslist in plan:
            for sys in syslist:
                per=[b[(metric,sys,n)] for n in sets];percell=[_mean(x) for x in per];allv=[v for x in per for v in x]
                w.writerow([metric,sys,*percell,_mean(percell),_mean(allv),len(allv)])
        return Response(out.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=listening_test_summary.csv'})
    return app

def main():
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,default=DATA);p.add_argument('--db',type=Path,default=DB);p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=9877);a=p.parse_args();create_app(a.data,a.db).run(host=a.host,port=a.port,threaded=True)
if __name__=='__main__':main()
