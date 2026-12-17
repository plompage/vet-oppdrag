# Tester at journaldata ikke går tapt. Bruker bare oppdiktede data og en falsk database, aldri Supabase.
# Kjør: python3 tests/robusthet.py (krever playwright og Chrome)
import asyncio, json, functools, threading, http.server, time
from playwright.async_api import async_playwright
import os, shutil
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FEIL=[]
def sjekk(navn, ok, info=''):
    print(('OK   ' if ok else 'FEIL ')+navn, info if not ok else ''); 
    if not ok: FEIL.append(navn)
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
    def end_headers(self):
        self.send_header('Cache-Control','max-age=%d'%MAXAGE); super().end_headers()
MAXAGE=1
srv=http.server.ThreadingHTTPServer(('127.0.0.1',8123),functools.partial(H,directory=ROOT)); threading.Thread(target=srv.serve_forever,daemon=True).start()
DB={}
KEY={'medlemmer':['user_id'],'kunder':['praksis_id','nr'],'varer':['praksis_id','nr'],'journal':['oppdrag_id'],'praksiser':['id'],'nokler':['praksis_id'],'brukerinnstillinger':['user_id'],'praksisinnstillinger':['praksis_id']}
def call(q):
    t=q['t']; rows=DB.setdefault(t,[]); k=KEY.get(t,['id'])
    m=lambda r: all(r.get(a)==b for a,b in q['eq'])
    if q['op']=='upsert':
        for n in q['data']:
            for r in rows:
                if all(r.get(x)==n.get(x) for x in k): r.update(n); break
            else: rows.append(dict(n))
        return {'data':None,'error':None}
    if q['op']=='update':
        for r in rows:
            if m(r): r.update(q['data'])
        return {'data':None,'error':None}
    if q['op']=='delete':
        DB[t]=[r for r in rows if not m(r)]; return {'data':[],'error':None}
    out=[r for r in rows if m(r)]
    if q.get('range'): out=out[q['range'][0]:q['range'][1]+1]
    if q.get('one'): out=out[0] if out else None
    return {'data':out,'error':None}
MOCK='''
window.supabase={createClient(){
 const U={id:'u1',email:'test@example.com'};
 const from=t=>{const q={t,op:'select',eq:[],data:null}; const b={
  select(){return b},eq(a,v){q.eq.push([a,v]);return b},order(){return b},limit(){return b},gte(){return b},is(){return b},in(){return b},neq(){return b},gt(){return b},
  range(a,z){q.range=[a,z];return b},maybeSingle(){q.one=true;return b},single(){q.one=true;return b},
  upsert(d){q.op='upsert';q.data=[].concat(d);return b},insert(d){q.op='upsert';q.data=[].concat(d);return b},update(d){q.op='update';q.data=d;return b},delete(){q.op='delete';return b},
  then(ok,fe){ if(window.__nede) return Promise.resolve({data:null,error:{message:'Failed to fetch'}}).then(ok,fe); return window.__db(JSON.parse(JSON.stringify(q))).then(ok,fe)}}; return b;};
 return {from, rpc(){return Promise.resolve({data:null,error:{message:'could not find the function',code:'PGRST202'}})},
  auth:{getSession:async()=>({data:{session:{user:U}}}),onAuthStateChange(){},signOut:async()=>({}),mfa:{getAuthenticatorAssuranceLevel:async()=>({data:{currentLevel:'aal2',nextLevel:'aal2'}})}},
  storage:{from(){return {}}}};
}};
'''
BOOT='''async raw=>{ JN=await crypto.subtle.importKey('raw',Uint8Array.from(raw),{name:'AES-GCM'},false,['encrypt','decrypt']);
 ME.user={id:'u1',email:'x'}; ME.medlem={praksis_id:'p1',rolle:'veterinaer',live:true,status:'aktiv'}; ME.praksis='Test'; UI.role='mia';
 avtaleSjekk=async()=>{AVTALE_TID=Date.now();return true}; AVTALE_TID=Date.now(); cacheLoad(); await sync(); await new Promise(r=>setTimeout(r,200)); }'''
RAW=list(range(32)); RAW2=list(range(1,33))
async def ctx(b, boot=True, raw=RAW, ekte=False):
    c=await b.new_context(service_workers='block'); 
    async def h(r):
        u=r.request.url
        if 'supabase-js' in u and ekte is False: await r.fulfill(body=MOCK,content_type='text/javascript')
        elif '127.0.0.1' in u: await r.continue_()
        else: await r.fulfill(body='',content_type='text/javascript')
    await c.route('**/*',h); await c.expose_function('__db',call)
    p=await c.new_page(); errs=[]; p.on('pageerror',lambda e:errs.append(str(e)[:160])); p.errs=errs
    await p.goto('http://127.0.0.1:8123/index.html'); await p.wait_for_timeout(500)
    if boot: await p.evaluate(BOOT,raw)
    return c,p
def seed(n=1):
    DB.clear()
    DB['kunder']=[dict(praksis_id='p1',nr=i,navn=f'Testgård {i}',adresse='Testveien 1',postnr='2656',sted='Follebu',tlf='99999999') for i in range(10001,10001+307)]
    DB['varer']=[dict(praksis_id='p1',nr=1,navn='Besøk',pris=100,konto=3020,type='Normal',aktiv=True)]
    DB['legemidler']=[dict(praksis_id='p1',id='l1',navn='Testmedisin',pris=10,enhet='ml',aktiv=True,enheter=[])]
    DB['maler']=[dict(praksis_id='p1',id='m1',deleted=False,data=dict(navn='Mal',tjenester=[],diagnose='',behandling='',notat='',medisiner=[]))]
OPP='''i=>({id:'o'+i,kundenr:10001+i%300,dato:'2026-12-15',tid:'',status:'fullfort',fakturer:true,fakturert:false,ferdigTs:'2026-12-15T10:00:00.000Z',henvendelseTs:'2026-12-15T08:00:00.000Z',vakt:null,dhpTs:null,
 linjer:[{id:'x1'+i,nr:1,navn:'Grunnhonorar',antall:1,pris:800},{id:'x2'+i,nr:2,navn:'Kjøring',antall:1,pris:400}],henvendelse:'Ku med nedsatt matlyst, kalvet for tre dager siden',flokk:[],journalTs:null,
 dyr:[{id:'d'+i,art:'Storfe',individ:'0512 1234 '+i,diagnose:'Mjølkefeber/eklampsi',diagKode:'386',behandling:'Kalsium intravenøst, oppfølging i morgen hvis ikke bedring',notat:'Temperatur 38,1. Liggende ved ankomst, reiste seg etter behandling.',medisiner:[{id:'a'+i,navn:'Testmedisin',antall:2,pris:170,enhet:'flaske',tid:'2026-12-15T09:30:00.000Z'}]}]})'''

async def main():
    async with async_playwright() as pw:
        b=await pw.chromium.launch(executable_path=shutil.which('google-chrome') or None)
        ny="async()=>{ S.oppdrag.push(("+OPP+")(1)); await sync(); }"
        # 1. Ekte biblioteker lastes fra lib/, ingenting fra andre nettsteder
        for side in ['index.html','admin.html']:
            c=await b.new_context(timezone_id='Europe/Oslo',service_workers='block'); p=await c.new_page(); ute=[]; feil=[]
            p.on('request',lambda r:ute.append(r.url) if '127.0.0.1' not in r.url and '.supabase.co' not in r.url and not r.url.startswith(('data:','blob:')) else None); p.on('pageerror',lambda e:feil.append(str(e)))
            await c.route('**/*',lambda r: r.continue_() if '127.0.0.1' in r.request.url else r.abort())
            await p.goto('http://127.0.0.1:8123/'+side); await p.wait_for_timeout(800)
            sjekk(side+': starter med egne biblioteker', not feil and not ute and await p.evaluate("typeof window.supabase.createClient==='function' && typeof XLSX.read==='function'"), (feil,ute))
            if side=='admin.html':
                sjekk('admin.html: dato etter midnatt norsk tid', await p.evaluate("fmtD('2026-12-15T23:40:00+00:00')+' '+fmtD('2026-12-15')+' '+fmtD(null)")=='16.12.2026 15.12.2026 ')
                sjekk('admin.html: zip virker', await p.evaluate("async()=>{const z=new JSZip();z.file('a.txt','a');return (await z.generateAsync({type:'blob'})).size>0}"))
            else: sjekk('Excel-fil kan lages og leses', await p.evaluate("()=>{const w=XLSX.utils.book_new();XLSX.utils.book_append_sheet(w,XLSX.utils.aoa_to_sheet([['Kundenr','Navn'],[1,'Ærlig Østgård']]),'A');const d=XLSX.write(w,{bookType:'xlsx',type:'array'});const r=XLSX.read(d);return XLSX.utils.sheet_to_json(r.Sheets.A,{header:1})[1][1]==='Ærlig Østgård'}"))
            await c.close()
        # Miljø: bare den ekte adressen når den ekte databasen
        for adr,test in [('https://plompage.github.io/vet-oppdrag/',False),('https://forhandsvisning.example.workers.dev/',True),('http://127.0.0.1:8123/',True)]:
            for side in ['index.html','admin.html']:
                c=await b.new_context(); p=await c.new_page()
                async def vis(r):
                    f=os.path.join(ROOT,r.request.url[len(adr):].split('?')[0]) if r.request.url.startswith(adr) else ''
                    if os.path.isfile(f): await r.fulfill(path=f)
                    else: await r.abort()
                await c.route('**/*',vis); await p.goto(adr+side); await p.wait_for_timeout(300)
                u=await p.evaluate('SB_URL'); merke=await p.locator('.testmiljo').count()
                sjekk(f'{side} på {adr.split("/")[2]}: '+('testdatabase og testmerke' if test else 'ekte database uten testmerke'), ('mmfgmay' in u and merke>0) if test else ('tqevdx' in u and merke==0), (u,merke))
                if test and side=='index.html' and 'example' in adr and os.environ.get('BILDER'): await p.set_viewport_size({'width':390,'height':700}); await p.evaluate("visLogin&&visLogin()"); await p.screenshot(path=os.environ['BILDER']+'/login.png')
                await c.close()
        # 2. Vanlig lagring virker, og åpnes på en annen enhet
        seed(); c,p=await ctx(b); await p.evaluate(ny); await c.close()
        c,p=await ctx(b); sjekk('vanlig journal lagres og leses på ny enhet', (await p.evaluate("S.oppdrag[0].dyr[0].diagKode"))=='386')
        await p.evaluate("async()=>{ S.oppdrag[0].dyr[0].notat='Endret notat'; await sync(); }"); await c.close()
        c,p=await ctx(b); sjekk('endret journal lagres', (await p.evaluate("S.oppdrag[0].dyr[0].notat"))=='Endret notat'); await c.close()
        # 3. Journal som ikke kan dekrypteres
        o=DB['oppdrag'][0]; medsum,spek,god=o['med_sum'],json.dumps(o['med_spek']),DB['journal'][0]['kryptert']; skadet=god[:-6]+'AAAAA='; DB['journal'][0]['kryptert']=skadet
        c,p=await ctx(b)
        sjekk('ulest journal er merket', await p.evaluate("S.oppdrag[0].ulest===true"))
        sjekk('medisinsummen på fakturaen beholdes', (await p.evaluate("medSum(S.oppdrag[0])"))==medsum==340, medsum)
        await p.evaluate("()=>{ UI.role='mia'; document.getElementById('login').style.display='none'; apne('o1','behandling'); }")
        t=await p.inner_text('#main'); sjekk('oppdraget er låst', 'Journalen kan ikke åpnes' in t and 'Fullfør' not in t.replace('Fullført',''), t[:200]); sjekk('ingen handlingsknapp', await p.locator('#handling').count()==0)
        if os.environ.get('BILDER'):
            for w in (390,1280): await p.set_viewport_size({'width':w,'height':760}); await p.evaluate('render()'); await p.screenshot(path=os.environ['BILDER']+f'/ulest{w}.png')
        await p.evaluate("()=>{ slettOppdragDialog(); bekreftSlettOppdrag(); }"); sjekk('kan ikke slettes', await p.evaluate('S.oppdrag.length')==1)
        await p.evaluate("()=>{ UI.dhp.fra='2026-12-01'; UI.dhp.til='2026-12-31'; go('dhp','idag'); }"); sjekk('rapporten varsler', 'ikke med i rapporten' in await p.inner_text('#main'))
        await p.evaluate("async()=>{ S.oppdrag[0].fakturert=true; S.oppdrag[0].fakturertTs=nowTs(); await sync(); }")
        o=DB['oppdrag'][0]; sjekk('endring av oppdraget lagres', o['fakturert'] is True, await p.evaluate('SYNC.feil'))
        sjekk('journalen er ikke skrevet over', DB['journal'][0]['kryptert']==skadet); sjekk('medisinsum og spesifikasjon er ikke nullet', o['med_sum']==medsum and json.dumps(o['med_spek'])==spek)
        DB['journal'][0]['kryptert']=god; await p.evaluate("async()=>{ await sync(); }")
        sjekk('låses opp når journalen kan leses igjen', await p.evaluate("!S.oppdrag[0].ulest && S.oppdrag[0].dyr[0].notat==='Endret notat' && S.oppdrag[0].fakturert")); await c.close()
        # 4. Lokal kopi fra eldre versjon med umerket, ulest journal og en endring som ikke er sendt
        seed(); c,p=await ctx(b); await p.evaluate(ny); god=DB['journal'][0]['kryptert']
        await p.evaluate("()=>{ window.__nede=true; const o=S.oppdrag[0]; o.henvendelse=ULEST_TEKST; o.dyr=[]; delete o.ulest; SYNC.base['o:o1']=JSON.stringify(o); o.status='avlyst'; cacheSave(); window.__nede=false; cacheLoad(); }")
        sjekk('eldre lokal kopi merkes', await p.evaluate("S.oppdrag[0].ulest===true")); await p.evaluate("async()=>{ await sync(); }")
        sjekk('eldre lokal kopi overskriver ikke', DB['journal'][0]['kryptert']==god and DB['oppdrag'][0]['status']=='avlyst' and await p.evaluate("S.oppdrag[0].dyr.length===1")); await c.close()
        # 5. Enheten er full
        seed(); c,p=await ctx(b)
        await p.evaluate("""()=>{ const lag="""+OPP+"""; while(S.oppdrag.length<3200) S.oppdrag.push(lag(S.oppdrag.length+1)); const m=nokler(); for(const k in m) SYNC.base[k]=JSON.stringify(m[k]); window.__nede=true; document.getElementById('login').style.display='none'; S.oppdrag[0].dyr[0].notat='SKREVET UTEN NETT'; save(); }""")
        lok=json.loads(await p.evaluate("localStorage.getItem('vet5-cache-u1')"))
        sjekk('full enhet: det usendte er lagret', len(lok['S']['oppdrag'])==1 and lok['S']['oppdrag'][0]['dyr'][0]['notat']=='SKREVET UTEN NETT'); t=await p.inner_text('#syncbar'); sjekk('full enhet: varsel vises','Lite plass på enheten' in t, t)
        if os.environ.get('BILDER'): await p.set_viewport_size({'width':390,'height':760}); await p.evaluate("()=>{go('mer')}"); await p.screenshot(path=os.environ['BILDER']+'/full390.png')
        DB['oppdrag']=[]; await p.evaluate("async raw=>{ S=TOM(); SYNC.base={}; cacheLoad(); render(); window.__nede=false; await sync(); }",RAW)
        sjekk('full enhet: sendes etter omstart', len(DB['oppdrag'])==1 and len(DB['kunder'])==307 and not p.errs, p.errs)
        await p.evaluate("()=>{ Storage.prototype.setItem=function(){ throw new DOMException('full','QuotaExceededError') }; S.oppdrag[0].dyr[0].notat='x'; window.__nede=true; save(); }")
        t=await p.inner_text('#syncbar'); sjekk('ingen plass i det hele tatt: tydelig varsel','Enheten er full' in t and 'La appen stå åpen' in t, t); await c.close()
        await b.close()
    print('\nAlt i orden' if not FEIL else f'\n{len(FEIL)} FEIL'); raise SystemExit(1 if FEIL else 0)
asyncio.run(main())
