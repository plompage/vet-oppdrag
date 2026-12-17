# Tester at appen kan startes og brukes uten nett, med det ekte Supabase-biblioteket mot en liten etterligning av serveren.
# Bare oppdiktede data. Kjør: python3 tests/uten_nett.py (krever playwright og Chrome)
import asyncio, json, os, time, base64, shutil, threading, functools, http.server, urllib.parse as U
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); FEIL=[]
def sjekk(n,ok,info=''):
    print(('OK   ' if ok else 'FEIL ')+n, '' if ok else info)
    if not ok: FEIL.append(n)
BYTT={}   # sti -> innhold, for å etterligne ny versjon
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
    def end_headers(self): self.send_header('Cache-Control','max-age=600'); super().end_headers()
    def do_GET(self):
        sti=self.path.split('?')[0]
        if sti in BYTT:
            b=BYTT[sti]; self.send_response(200); self.send_header('Content-Type','text/html' if sti=='/' else 'text/javascript'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b); return
        super().do_GET()
srv=http.server.ThreadingHTTPServer(('127.0.0.1',8124),functools.partial(H,directory=ROOT)); threading.Thread(target=srv.serve_forever,daemon=True).start()
ADR='http://127.0.0.1:8124/'; UID='11111111-1111-1111-1111-111111111111'; PID='22222222-2222-2222-2222-222222222222'
b64=lambda o: base64.urlsafe_b64encode(json.dumps(o).encode()).decode().rstrip('=')
def okt(sek): 
    t=int(time.time())+sek
    return dict(access_token=b64({'alg':'HS256','typ':'JWT'})+'.'+b64(dict(sub=UID,aal='aal2',exp=t,role='authenticated'))+'.c2ln',refresh_token='r%d'%t,token_type='bearer',expires_in=sek,expires_at=t,user=dict(id=UID,email='test@example.com',aud='authenticated',app_metadata={},user_metadata={},created_at='2026-01-01T00:00:00Z',factors=[dict(id='f1',factor_type='totp',status='verified')]))
KEY={'medlemmer':['user_id'],'kunder':['praksis_id','nr'],'varer':['praksis_id','nr'],'journal':['oppdrag_id'],'nokler':['praksis_id'],'brukerinnstillinger':['user_id'],'praksisinnstillinger':['praksis_id']}
DB={}; NETT={'m':'ok'}; LOGG=[]
def ny_db():
    DB.clear(); DB.update(praksiser=[dict(id=PID,navn='Testpraksis',live=True,status='aktiv',nullstilt='2026-11-29T08:33:00+00:00')], medlemmer=[dict(user_id=UID,praksis_id=PID,rolle='veterinaer',navn='Test',eier=True,aktiv=True,testbruker=False)],
      kunder=[dict(praksis_id=PID,nr=10001+i,navn=f'Testgård {i}',dvp=None) for i in range(3)], varer=[dict(praksis_id=PID,nr=1,navn='Besøk',pris=100,konto=3020,type='Normal',aktiv=True)],
      legemidler=[dict(praksis_id=PID,id='l1',navn='Testmedisin',pris=10,enhet='ml',aktiv=True,enheter=[])], maler=[dict(praksis_id=PID,id='m1',deleted=False,data=dict(navn='Mal',tjenester=[],diagnose='',behandling='',notat='',medisiner=[]))],
      nokler=[dict(praksis_id=PID,pass_salt='x',pass_iter=1,pass_iv='x',pass_ct='x',gjen_salt='x',gjen_iter=1,gjen_iv='x',gjen_ct='x',opprettet='2026-11-28T10:00:00+00:00')])
async def server(r):
    q=r.request; u=U.urlparse(q.url); CORS={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'*','access-control-expose-headers':'*'}
    if NETT['m']=='nede': return await r.abort('internetdisconnected')
    if NETT['m']=='henger': return   # svarer aldri
    LOGG.append((q.method,u.path,q.headers.get('authorization','')))
    async def svar(d,s=200): await r.fulfill(status=s,headers={**CORS,'content-type':'application/json'},body=json.dumps(d))
    if q.method=='OPTIONS': return await svar({})
    if u.path.endswith('/token'):
        if NETT.get('utlopt'): return await svar(dict(code='refresh_token_not_found',message='Invalid Refresh Token'),400)
        return await svar(okt(3600))
    if '/rpc/' in u.path: return await svar(dict(code='PGRST202',message='could not find the function'),404)
    t=u.path.split('/')[-1]; qs=U.parse_qsl(u.query); rows=DB.setdefault(t,[]); k=KEY.get(t,['id'])
    if 'Bearer ey' not in q.headers.get('authorization',''): return await svar(dict(code='42501',message='permission denied'),401)
    treff=lambda x: all(str(x.get(a))==(v[3:] if v[3:] not in('true','false') else v[3:].capitalize()) for a,v in qs if v.startswith('eq.'))
    if q.method=='POST':
        d=q.post_data_json; d=d if isinstance(d,list) else [d]
        for n in d:
            g=next((x for x in rows if all(x.get(a)==n.get(a) for a in k)),None)
            g.update(n) if g else rows.append(dict(n))
        return await svar([],201)
    if q.method=='PATCH': [x.update(q.post_data_json) for x in rows if treff(x)]; return await svar([])
    if q.method=='DELETE': DB[t]=[x for x in rows if not treff(x)]; return await svar([])
    ut=[x for x in rows if treff(x)]; d=dict(qs); a=int(d.get('offset',0)); ut=ut[a:a+int(d.get('limit',1000))]
    if 'vnd.pgrst.object' in q.headers.get('accept',''): return await svar(ut[0]) if ut else await svar(dict(code='PGRST116',message='0 rows',details='The result contains 0 rows'),406)
    return await svar(ut)
LOKALT="(typeof S_EIER!=='undefined'&&!!S_EIER&&document.getElementById('login').style.display==='none')"
VENT="async()=>{for(let i=0;i<80;i++){ if(!SYNC.running&&!SYNC.again&&!LOKAL_START&&SYNC.state==='ok') return true; await new Promise(r=>setTimeout(r,100)); } return SYNC.state+' '+SYNC.feil+' '+LOKAL_START}"
async def enhet(b):
    c=await b.new_context(); await c.route('**://*.supabase.co/**',server); p=await c.new_page(); p.errs=[]; p.on('pageerror',lambda e:p.errs.append(str(e)[:200]))
    return c,p
async def klar(b, sek=3600):
    """En enhet som har vært logget inn, låst opp og synkronisert, og som har appen lagret"""
    ny_db(); NETT.update(m='ok',utlopt=False); c,p=await enhet(b); await p.goto(ADR)
    await p.evaluate("""async([o,uid,pid])=>{ localStorage.setItem('sb-mmfgmayxrgaqtzkhtovu-auth-token',JSON.stringify(o));
      const k=await crypto.subtle.importKey('raw',new Uint8Array(32).fill(7),{name:'AES-GCM'},false,['encrypt','decrypt']); await NOKKELLAGER.lagre('jn-'+uid+'-'+pid,{k,id:'2026-11-28T10:00:00+00:00'}); }""",[okt(3600),UID,PID])
    await p.reload(); v=await p.evaluate(VENT)
    if v is not True: sjekk('klargjøring',False,(v,p.errs))
    await p.evaluate("""async()=>{ S.oppdrag.push({id:'o1',kundenr:10001,dato:TODAY,tid:'',status:'bestilt',fakturer:true,fakturert:false,henvendelseTs:nowTs(),vakt:null,linjer:[],henvendelse:'Halt ku',flokk:[],dyr:[{id:'d1',art:'Storfe',individ:'1',diagnose:'',behandling:'',notat:'Fra kontoret',medisiner:[]}]}); save(); await sync(); }"""); await p.evaluate(VENT)
    await p.evaluate("navigator.serviceWorker.ready.then(()=>1)"); await p.wait_for_function("!!navigator.serviceWorker.controller")
    if sek!=3600: await p.evaluate("o=>localStorage.setItem('sb-mmfgmayxrgaqtzkhtovu-auth-token',JSON.stringify(o))",okt(sek))
    return c,p
async def lukk_og_apne(c,p,ventsek=8):
    await p.close(run_before_unload=False); p=await c.new_page(); p.errs=[]; p.on('pageerror',lambda e:p.errs.append(str(e)[:200])); t=time.time()
    await p.goto(ADR,timeout=15000)
    try: await p.wait_for_function(LOKALT,timeout=ventsek*1000)
    except Exception: pass
    p.tid=time.time()-t; return p
async def main():
    async with async_playwright() as pw:
        b=await pw.chromium.launch(executable_path=shutil.which('google-chrome') or None)
        for navn,sek in [('innlogging fortsatt gyldig',3600),('innlogging utløpt for tre døgn siden',-3*86400)]:
            c,p=await klar(b,sek); NETT['m']='nede'; await c.set_offline(True); p=await lukk_og_apne(c,p)
            sjekk(f'starter uten nett ({navn})', await p.evaluate(LOKALT) and await p.evaluate("S.oppdrag.length===1&&S.kunder.length===3&&S.oppdrag[0].dyr[0].notat==='Fra kontoret'"), (p.tid,p.errs)); sjekk('  raskt', p.tid<3, p.tid)
            t=await p.inner_text('body'); sjekk('  sier at det ikke er kontakt','Uten kontakt med serveren' in t, t[:200])
            if os.environ.get('BILDER') and sek<0: await p.set_viewport_size({'width':390,'height':760}); await p.screenshot(path=os.environ['BILDER']+'/utennett.png')
            await p.evaluate("()=>{ S.oppdrag[0].dyr[0].notat='Skrevet i fjøset'; save(); S.oppdrag.push(Object.assign(structuredClone(S.oppdrag[0]),{id:'o2',henvendelse:'Ny uten nett'})); save(); }"); await p.wait_for_timeout(1600)
            p=await lukk_og_apne(c,p); sjekk('  det som er skrevet, overlever at appen lukkes', await p.evaluate("S.oppdrag.length===2&&S.oppdrag.find(o=>o.id==='o1').dyr[0].notat==='Skrevet i fjøset'"), p.errs)
            NETT['m']='ok'; LOGG.clear(); await c.set_offline(False); v=await p.evaluate("async()=>{ window.dispatchEvent(new Event('online')); return await ("+VENT+")() }")
            j={x['oppdrag_id']:x for x in DB['journal']}; n=await p.evaluate("async s=>(await KRYPTO.dekrypter(JN,s)).dyr[0].notat",j['o1']['kryptert'])
            sjekk('  sendes når nettet er tilbake, uten å logge inn på nytt', v is True and n=='Skrevet i fjøset' and 'o2' in j and len(DB['oppdrag'])==2, (v,n,list(j))); sjekk('  ingen forespørsel uten innlogging', not [x for x in LOGG if '/rest/' in x[1] and x[0]!='OPTIONS' and 'rpc' not in x[1] and 'Bearer ey' not in x[2]], LOGG[:3])
            sjekk('  ingen feil på siden', not p.errs, p.errs); await c.close()
        # Dekning på skjermen, men ingen svar
        c,p=await klar(b,-3600); NETT['m']='henger'; p=await lukk_og_apne(c,p,9); sjekk('åpnes selv om serveren aldri svarer', await p.evaluate(LOKALT+"&&LOKAL_START") and p.tid<8, p.tid)
        await p.evaluate("()=>{ apne('o1','behandling'); S.oppdrag[0].dyr[0].notat='Skrevet mens det hang'; save(); }"); sjekk('  ingenting sendt før serveren har svart', 'Skrevet' not in json.dumps(DB.get('journal'))); await c.close()
        # Tregt, men det virker: svaret kommer etter at appen er åpnet lokalt, og det som skrives, beholdes
        c,p=await klar(b,-3600); orig=server
        await c.unroute('**://*.supabase.co/**'); forst={'x':True}
        async def treg(r):
            if forst['x'] and '/token' in r.request.url and r.request.method=='POST': forst['x']=False; await asyncio.sleep(6)
            await orig(r)
        await c.route('**://*.supabase.co/**',treg); p=await lukk_og_apne(c,p,9); lok=await p.evaluate('LOKAL_START'); await p.evaluate("()=>{ apne('o1','behandling'); S.oppdrag[0].dyr[0].notat='Skrevet i mellomtiden'; save(); }")
        v=await p.evaluate(VENT); sjekk('tregt nett: går over til vanlig drift uten å miste det som er skrevet', lok and v is True and await p.evaluate("UI.view==='detalj'&&S.oppdrag[0].dyr[0].notat==='Skrevet i mellomtiden'") , (lok,v,p.errs)); await c.close()
        # Innloggingen er trukket tilbake mens enheten var uten nett
        c,p=await klar(b,-3600); NETT['m']='nede'; await c.set_offline(True); p=await lukk_og_apne(c,p); await p.evaluate("()=>{ S.oppdrag[0].dyr[0].notat='Usendt'; save(); }"); NETT.update(m='ok',utlopt=True); await c.set_offline(False)
        await p.evaluate("window.dispatchEvent(new Event('online'))"); await p.wait_for_timeout(2500); sjekk('trukket innlogging: må logge inn på nytt, og det usendte ligger igjen', not await p.evaluate(LOKALT) and 'Usendt' in await p.evaluate("localStorage.getItem('vet5-cache-"+UID+"')") and 'Usendt' not in json.dumps(DB['journal'])); NETT['utlopt']=False; await c.close()
        # Deaktivert bruker og blank start
        c,p=await klar(b,-3600); NETT['m']='nede'; await c.set_offline(True); p=await lukk_og_apne(c,p); DB['medlemmer'][0]['aktiv']=False; NETT['m']='ok'; await c.set_offline(False); await p.evaluate("window.dispatchEvent(new Event('online'))"); await p.wait_for_timeout(2000)
        sjekk('deaktivert bruker stenges ute når nettet er tilbake', 'deaktivert' in await p.inner_text('#login')); await c.close()
        c,p=await klar(b,-3600); NETT['m']='nede'; await c.set_offline(True); p=await lukk_og_apne(c,p); await p.evaluate("()=>{ S.oppdrag[0].henvendelse='GAMMEL'; save(); }"); DB['praksiser'][0]['nullstilt']='2027-01-01T00:00:00+00:00'; DB['oppdrag']=[]; DB['journal']=[]; NETT['m']='ok'; await c.set_offline(False); await p.evaluate("window.dispatchEvent(new Event('online'))"); await p.wait_for_timeout(3500)
        sjekk('etter blank start sendes ikke gamle data tilbake', DB['oppdrag']==[] and await p.evaluate('S.oppdrag.length')==0, DB['oppdrag']); await c.close()
        # Aldri logget inn, eller journalen ikke låst opp: ingen snarvei
        ny_db(); NETT['m']='ok'; c,p=await enhet(b); await p.goto(ADR); await p.evaluate("navigator.serviceWorker.ready.then(()=>1)"); await p.wait_for_function("!!navigator.serviceWorker.controller"); NETT['m']='nede'; await c.set_offline(True); p=await lukk_og_apne(c,p,1); sjekk('uten tidligere innlogging vises innloggingen', not await p.evaluate(LOKALT) and 'Passord' in await p.inner_text('#login')); await c.close()
        c,p=await klar(b,-3600); await p.evaluate("async()=>{await NOKKELLAGER.slett('jn-"+UID+"-"+PID+"')}"); NETT['m']='nede'; await c.set_offline(True); p=await lukk_og_apne(c,p,1); sjekk('uten opplåst journal åpnes ikke appen', not await p.evaluate(LOKALT)); await c.close()
        # Ny versjon
        html=open(ROOT+'/index.html',encoding='utf-8').read(); import re; ny=re.sub(r"const APP_VERSJON = '[^']+'","const APP_VERSJON = 'NY'",html).replace('lib/xlsx-0.18.5.full.min.js','lib/xlsx-9.js')
        c,p=await klar(b); BYTT['/']=ny.encode(); await p.reload(); sjekk('ny versjon brukes med en gang når det er nett', await p.evaluate('APP_VERSJON')=='NY'); await p.wait_for_timeout(800); await c.set_offline(True); NETT['m']='nede'; p=await lukk_og_apne(c,p); sjekk('  mangler en fil i den nye, brukes forrige hele versjon uten nett', await p.evaluate('APP_VERSJON')!='NY' and await p.evaluate('typeof XLSX')=='object')
        await c.set_offline(False); NETT['m']='ok'; BYTT['/lib/xlsx-9.js']=open(ROOT+'/lib/xlsx-0.18.5.full.min.js','rb').read(); await p.reload(); await p.wait_for_timeout(1500); await c.set_offline(True); NETT['m']='nede'; p=await lukk_og_apne(c,p); sjekk('  når alt er på plass, brukes den nye uten nett', await p.evaluate('APP_VERSJON')=='NY' and await p.evaluate('typeof XLSX')=='object')
        k=await p.evaluate("async()=>(await (await caches.open('vet-oppdrag-app-1')).keys()).map(x=>x.url)"); sjekk('  gamle filer ryddes bort, og ingen kundedata lagres', not any('0.18.5' in x for x in k) and all(x.startswith(ADR) for x in k) and len(k)>8, k); BYTT.clear()
        BYTT['/']=b'<html><body>Logg inn paa hotellets nett</body></html>'; await c.set_offline(False); p=await lukk_og_apne(c,p,2); sjekk('innloggingsside til et åpent nett erstatter ikke appen', await p.evaluate("typeof APP_VERSJON")=='string'); BYTT.clear()
        a=await c.new_page(); await c.set_offline(False); await a.goto(ADR+'admin.html'); sjekk('adminsiden hentes rett fra nettet', 'Administrasjon' in await a.inner_text('body')); await c.close()
        await b.close()
    print('\nAlt i orden' if not FEIL else f'\n{len(FEIL)} FEIL'); raise SystemExit(1 if FEIL else 0)
asyncio.run(main())
