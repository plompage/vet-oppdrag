# Tester fanen Henvendelser på adminsiden: meldinger fra kontaktskjemaet på nettsiden.
# Bruker bare oppdiktede data og en falsk database, aldri Supabase.
# Kjør: python3 tests/henvendelser.py (krever playwright og Chrome)
import asyncio, functools, threading, http.server, sys
from playwright.async_api import async_playwright
import os
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); FEIL=[]
def sjekk(n, ok, info=''):
    print(('OK   ' if ok else 'FEIL ')+n, '' if ok else info)
    if not ok: FEIL.append(n)
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
srv=http.server.ThreadingHTTPServer(('127.0.0.1',8125),functools.partial(H,directory=ROOT)); threading.Thread(target=srv.serve_forever,daemon=True).start()
MOCK=r'''
window.__kall=[];
const DB={henv:[
 {id:'h1',opprettet:new Date(Date.now()-600e3).toISOString(),endret:null,status:'ny',tema:'Personvern og data',navn:'Kari Nordmann',epost:'kari@eksempel.no',telefon:'900 00 000',praksis:null,melding:'Hei!\nHvor lagres dataene?',kilde:'viavet.no/kontakt',notat:null,lest:null},
 {id:'h2',opprettet:new Date(Date.now()-86400e3).toISOString(),endret:null,status:'lukket',tema:'Annet',navn:'<img src=x onerror=window.__xss=1>',epost:'ola@eksempel.no',telefon:null,praksis:null,melding:'<b>x</b>',kilde:null,notat:null,lest:'2026-12-14T10:00:00Z'}], praksiser:[], brukere:[], logg:[], best:[
 {id:'b1',opprettet:new Date(Date.now()-3600e3).toISOString(),endret:null,status:'ny',navn:'Kari Nordmann',epost:'kari@eksempel.no',mobil:'900 00 000',praksis:'Nordmann Veterinær',vet:'Bare meg',dyr:'Storfe, Sau',regnskap:'Duett',kundeliste:'Ja, jeg har en liste',kilde:'viavet.no/bli-kunde',notat:null,lest:null,praksis_id:null},
 {id:'b2',opprettet:new Date(Date.now()-86400e3*3).toISOString(),endret:null,status:'avvist',navn:'<img src=x onerror=window.__xss=1>',epost:'ola@eksempel.no',mobil:null,praksis:null,vet:'2 til 4',dyr:null,regnskap:null,kundeliste:null,kilde:null,notat:null,lest:'2026-12-14T10:00:00Z',praksis_id:null}]};
const RPC={
 er_admin:()=>true, admin_praksiser:()=>DB.praksiser, admin_brukere:()=>DB.brukere, admin_avtaler:()=>({versjoner:[{id:'v1',versjon:'1',tittel:'Avtale',publisert:'2026-11-29T10:00:00Z'}],aksept:[]}),
 admin_logg_liste:()=>DB.logg, admin_support_liste:()=>[], support_svartid:()=>null,
 admin_bestillinger:()=>DB.best.map(b=>Object.assign({},b,{praksis_navn:(DB.praksiser.find(p=>p.id===b.praksis_id)||{}).navn||null})),
 admin_bestilling_sett:({p_id,d})=>{ const b=DB.best.find(x=>x.id===p_id); if(!b) throw new Error('Fant ikke bestillingen'); if('status' in d) b.status=d.status; if('notat' in d) b.notat=d.notat||null; if('praksis_id' in d) b.praksis_id=d.praksis_id; if(d.lest && !b.lest) b.lest=new Date().toISOString(); return null; },
 admin_henvendelser:()=>DB.henv,
 admin_henvendelse_sett:({p_id,d})=>{ const h=DB.henv.find(x=>x.id===p_id); if(!h) throw new Error('Fant ikke'); if('status' in d) h.status=d.status; if('notat' in d) h.notat=d.notat||null; if(d.lest && !h.lest) h.lest=new Date().toISOString(); return null; },
 admin_slett_henvendelse:({p_id})=>{ DB.henv=DB.henv.filter(x=>x.id!==p_id); return null; },
 admin_slett_bestilling:({p_id})=>{ DB.best=DB.best.filter(x=>x.id!==p_id); return null; },
 admin_lagre_praksis:({d})=>{ const p=Object.assign({id:'p'+(DB.praksiser.length+1),status:'aktiv',live:false,brukere:0,kunder:12,oppdrag:30,avtale:null,har_nokkel:false,opprettet:new Date().toISOString(),pris_mnd:null},d); if(p.pris_mnd==='') p.pris_mnd=null; DB.praksiser.push(p); return p.id; }
};
window.__DB=DB;
window.supabase={createClient(){ return {
 auth:{ getSession:async()=>({data:{session:{user:{id:'u1',email:'admin@example.com'}}}}), signOut:async()=>({}), mfa:{getAuthenticatorAssuranceLevel:async()=>({data:{currentLevel:'aal2',nextLevel:'aal2'}})} },
 rpc:async(n,a)=>{ window.__kall.push([n,a]); if(!RPC[n]) return {data:null,error:{message:'Could not find the function '+n}}; try{ return {data:JSON.parse(JSON.stringify(RPC[n](a||{})??null)),error:null}; }catch(e){ return {data:null,error:{message:e.message}}; } },
 functions:{ invoke:async(n,{body})=>{ window.__kall.push([n,body]); if(body.handling==='inviter'){ DB.brukere.push({user_id:'u'+(DB.brukere.length+2),epost:body.epost,navn:body.navn,praksis_id:body.praksis_id,praksis_navn:'',rolle:body.rolle,eier:body.eier,aktiv:true,to_trinn:false,bekreftet:false,invitert:new Date().toISOString(),sist_innlogget:null}); const p=DB.praksiser.find(x=>x.id===body.praksis_id); if(p) p.brukere++; } return {data:{ok:true},error:null}; } }
};}};
'''
async def main():
    async with async_playwright() as pw:
        b=await pw.chromium.launch()
        for navn,w,h in (('pc',1280,900),('mobil',390,800)):
            c=await b.new_context(viewport={'width':w,'height':h}); feil=[]
            async def rute(r):
                u=r.request.url
                if 'lib/supabase-js' in u: return await r.fulfill(body=MOCK, content_type='application/javascript')
                if '127.0.0.1' in u: return await r.continue_()
                await r.abort()
            await c.route('**/*',rute)
            p=await c.new_page(); p.on('pageerror',lambda e: feil.append(str(e))); p.on('console',lambda m: feil.append(m.text) if m.type=='error' and 'ERR_FAILED' not in m.text else None)
            await p.goto('http://127.0.0.1:8125/admin.html'); await p.wait_for_timeout(500)
            faner=(await p.inner_text('#faner')).replace('\n',' ')
            sjekk(navn+': fanen finnes med teller', 'Henvendelser 1' in faner, faner)
            await p.click("#faner button:has-text('Henvendelser')"); await p.wait_for_timeout(300)
            t=await p.inner_text('#main'); sjekk(navn+': listen viser den nye', 'Kari Nordmann' in t and 'Nye (1)' in t and 'Personvern og data' in t and 'Hvor lagres' in t, t[:300])
            await p.click("button.chip:has-text('Alle')"); await p.wait_for_timeout(100)
            sjekk(navn+': skadelig tekst vises som tekst', await p.evaluate("window.__xss")!=1 and '<img' in await p.inner_text('#main'))
            await p.click("button.chip:has-text('Nye')"); await p.click("tr.klikk"); await p.wait_for_timeout(300)
            t=await p.inner_text('#main'); sjekk(navn+': detalj med melding og avsender', 'Hvor lagres dataene?' in t and '900 00 000' in t and 'Svar på e-post' in t, t[:300])
            sjekk(navn+': merket som lest', await p.evaluate("__DB.henv[0].lest!==null"))
            href=__import__('urllib.parse').parse.unquote(await p.get_attribute("a:has-text('Svar på e-post')",'href'))
            sjekk(navn+': svarutkast med sitat', href.startswith('mailto:kari@eksempel.no?subject=Re: Personvern og data') and '> Hvor lagres dataene?' in href, href[:120])
            await p.click("button:has-text('Merk som besvart')"); await p.wait_for_timeout(300)
            sjekk(navn+': besvart, teller borte', await p.evaluate("__DB.henv[0].status")=='besvart' and 'Henvendelser 1' not in (await p.inner_text('#faner')).replace('\n',' '))
            await p.fill('#hn-notat','Svart om Sverige'); await p.click("button:has-text('Lagre notat')"); await p.wait_for_timeout(300)
            sjekk(navn+': notat lagret', await p.evaluate("__DB.henv[0].notat")=='Svart om Sverige')
            ov=await p.evaluate("document.documentElement.scrollWidth-window.innerWidth"); sjekk(navn+': ingen sideveis rulling', ov<=0, str(ov))
            await p.click("button:has-text('Slett henvendelsen')"); await p.click(".modal button:has-text('Slett')"); await p.wait_for_timeout(400)
            sjekk(navn+': slettet og tilbake til listen', await p.evaluate("__DB.henv.length")==1 and 'Alle henvendelser' not in await p.inner_text('#main'))
            await p.evaluate("(async()=>{ A.henv.db=false; A.fane='henvendelser'; A.henv.valgt=null; render(); })()")
            sjekk(navn+': melding når SQL ikke er kjørt', 'henvendelser_v1.sql' in await p.inner_text('#main'))
            await p.click("#faner button:has-text('Bestillinger')"); await p.wait_for_timeout(300)
            sjekk(navn+': Bestillinger virker som før', 'Kari Nordmann' in await p.inner_text('#main'))
            sjekk(navn+': ingen feil i konsollen', not feil, str(feil[:3]))
            await c.close()
        await b.close()
asyncio.run(main()); print('\n'+('%d FEIL'%len(FEIL) if FEIL else 'Alt OK')); sys.exit(1 if FEIL else 0)
