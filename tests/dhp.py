# Tester tilbakehold, siste behandling og varenummer under Behandling og i medisinlisten, rapporten til Dyrehelseportalen,
# og direkte innsending (bak bryteren dhpApi) mot en falsk serverfunksjon. Innholdet som sendes, kontrolleres mot kravene
# i Animalias dokumentasjon (DHP API 2.4.5). Bare oppdiktede data og en falsk database, aldri Supabase eller Animalia.
# Kjør: python3 tests/dhp.py (krever playwright og Chrome)
import asyncio, os, sys, shutil, re, json
sys.argv = [sys.argv[0]]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, 'tests', 'robusthet.py'), encoding='utf-8').read()
src = src.split('async def main():')[0].replace("8123", "8133").replace("os.path.dirname(os.path.dirname(os.path.abspath(__file__)))", repr(ROOT))
exec(src)

FEST = 'ID_0A1B2C3D-1111-4222-8333-444455556666'
OPPDRAG = """()=>{ loginEl().style.display='none'; UI.role='mia'; INN.b.veiledning='lite';
  S.oppdrag.push({id:'o1',kundenr:10001,dato:TODAY,tid:'',status:'bestilt',fakturer:true,fakturert:false,henvendelseTs:nowTs(),vakt:null,linjer:[],henvendelse:'Ku som ligger',flokk:[],
    dyr:[{id:'d1',art:'Storfe',individ:'NO 12345 0417',diagnose:'Mjølkefeber',diagKode:'386',behandling:'Kalsium',notat:'',medisiner:[]}]});
  apne('o1','behandling'); UI.dyrApen='d1'; render(); }"""
# Falsk serverfunksjon: husker kallene og svarer det testen har bestemt
FUNK = """()=>{ window.__kall=[]; window.__svar=b=>({koblet:true});
  sb.functions={invoke:async(navn,arg)=>{ window.__kall.push(JSON.parse(JSON.stringify(arg.body))); return {data:window.__svar(arg.body), error:null}; }}; }"""

async def klar(b, bredde=390, api=False):
    seed(); DB['kunder'][0]['produsentnr'] = '0501 123 456'
    c, p = await ctx(b)
    await p.set_viewport_size({'width': bredde, 'height': 844})
    await p.evaluate(OPPDRAG); await p.evaluate(FUNK)
    if api: await p.evaluate("()=>{ INN.p.dhpApi=true; }")
    return c, p

def gyldig(besok):
    """Kontroll mot kravene i openapi.json for POST /besok (felt, mønstre og grenser)."""
    f = []
    for k in ('godkjent', 'besoksdato', 'kilde', 'journaler'):
        if k not in besok: f.append('mangler ' + k)
    if besok.get('godkjent') is not True: f.append('godkjent må være true')
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', besok.get('besoksdato') or ''): f.append('besoksdato')
    if not (isinstance(besok.get('kilde'), str) and len(besok['kilde']) <= 255): f.append('kilde')
    if besok.get('produsent-nr') is not None and not re.fullmatch(r'\d{10}', besok['produsent-nr']): f.append('produsent-nr')
    ukjent = set(besok) - {'godkjent','person-id','produsent-nr','resept-id','besoksdato','navn','adresse','postnummer','poststed','kilde','journaler','veterinaer-nr','id'}
    if ukjent: f.append('ukjente felt %s' % ukjent)
    for j in besok.get('journaler') or []:
        if not j.get('dyreslag'): f.append('dyreslag')
        if not isinstance(j.get('diagnoser'), list) or not all(isinstance(d.get('diagnosekode'), str) for d in j['diagnoser']): f.append('diagnoser')
        if j.get('antall') is not None and j['antall'] < 2: f.append('antall')
        if j.get('dyre-id') is not None and len(j['dyre-id']) > 50: f.append('dyre-id')
        uj = set(j) - {'antall','flokk','flokkbeskrivelse','dyre-id','dyreslag','produksjonskategori','produksjonskategori-dyreslag','journalnotat','diagnoser','medisiner','id'}
        if uj: f.append('ukjente felt i journal %s' % uj)
        for m in j.get('medisiner') or []:
            if not re.fullmatch(r'(?i)ID_[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}|00000000-0000-0000-0000-000000000000', m.get('medisin-merke-id') or ''): f.append('medisin-merke-id')
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', m.get('siste-behandling') or ''): f.append('siste-behandling')
            if m.get('dose') is not None and m['dose'] > 10000: f.append('dose')
            for t in ('tilbakeholdsfrist-kjott', 'tilbakeholdsfrist-melk-egg'):
                if m.get(t) is not None and not (isinstance(m[t], int) and -1 <= m[t] <= 999): f.append(t)
            um = set(m) - {'medisin-merke-id','dose','enhet','tilbakeholdsfrist-kjott','tilbakeholdsfrist-melk-egg','tilbakeholdsfrist-startnekt','tilfort-av','bruksomraade','siste-behandling'}
            if um: f.append('ukjente felt i medisin %s' % um)
    return f

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=shutil.which('google-chrome') or None)

        # ---- Tilbakehold og siste behandling under Behandling ----
        c, p = await klar(b)
        sjekk('dyret er åpent for redigering', await p.locator('.dyr.aapen').count() == 1)
        await p.evaluate("leggTilMed('0','l1')")
        sjekk('ny medisin uten forslag viser «Tilbakehold er ikke satt» på én linje', await p.locator('.tblenke.mangler').count() == 1 and (await p.locator('.tblenke').bounding_box())['height'] < 44, await p.locator('.tblenke').bounding_box())
        sjekk('feltene er ikke åpne før brukeren trykker', await p.locator('.tbgrid').count() == 0)
        await p.click('.tblenke'); await p.wait_for_selector('.tbgrid')
        sjekk('storfe har slakt, melk og siste behandling', await p.locator('.tbgrid input').count() == 3)
        await p.fill('#tbs-0-0', '6'); await p.fill('.tbgrid input >> nth=1', '4')
        sjekk('tallene lagres på medisinlinjen', await p.evaluate("(()=>{ const m=cur().dyr[0].medisiner[0]; return m.tbS===6 && m.tbM===4; })()"))
        sjekk('skjemaet tegnes ikke på nytt mens brukeren skriver', await p.locator('#tbs-0-0').count() == 1 and await p.input_value('#tbs-0-0') == '6')
        await p.evaluate("dyrFerdig('d1')"); await p.evaluate("()=>{ UI.dyrApen='d1'; render(); }")
        t = await p.inner_text('.tblenke')
        sjekk('linjen viser tilbakeholdet etterpå', 'slakt 6 døgn' in t and 'melk 4 døgn' in t and 'siste behandling' not in t, t)
        await p.evaluate("()=>{ tbApne(0,0); }"); await p.wait_for_selector('.tbgrid')
        om2 = await p.evaluate("addDays(2)")
        await p.fill('.tbgrid input[type=date]', om2); await p.dispatch_event('.tbgrid input[type=date]', 'change')
        sjekk('siste behandling lagres når den er senere enn dagen medisinen ble gitt', await p.evaluate("cur().dyr[0].medisiner[0].siste") == om2)
        await p.evaluate("medTbLive(0,0,'tbS','abc')")
        sjekk('ugyldig tall gir tomt felt, ikke feil verdi', await p.evaluate("cur().dyr[0].medisiner[0].tbS===undefined"))
        await p.evaluate("medTbLive(0,0,'tbS','6')")
        # Samme medisin i annen enhet arver tallene
        await p.evaluate("leggTilMedEnhet(0,0)")
        sjekk('«også i annen enhet» tar med tilbakehold og siste behandling', await p.evaluate("(()=>{ const m=cur().dyr[0].medisiner[1]; return m.tbS===6 && m.tbM===4 && !!m.siste; })()"))
        await p.evaluate("()=>{ cur().dyr[0].medisiner.splice(1,1); save(); render(); }")
        # Appen husker hva som ble brukt sist for samme dyreart
        await p.evaluate("()=>{ nyttDyr(); }"); await p.evaluate("leggTilMed('1','l1')")
        sjekk('neste storfe får forslaget fra sist', await p.evaluate("(()=>{ const m=cur().dyr[1].medisiner[0]; return m.tbS===6 && m.tbM===4 && !m.siste; })()"))
        await p.evaluate("()=>{ const o=cur(); o.dyr.push({id:'d3',art:'Gris',individ:'',diagnose:'Halthet',behandling:'',notat:'',medisiner:[]},{id:'d4',art:'Hund',individ:'Fido',diagnose:'Sår',behandling:'',notat:'',medisiner:[]}); leggTilMed('2','l1'); leggTilMed('3','l1'); UI.dyrApen='d3'; render(); tbApne(2,0); }")
        sjekk('gris har bare slakt og siste behandling', await p.locator('.tbgrid input').count() == 2)
        sjekk('gris arver ikke tallene til storfe', await p.evaluate("cur().dyr[2].medisiner[0].tbS===undefined"))
        await p.evaluate("()=>{ UI.tbApen=null; UI.dyrApen='d4'; render(); }")
        sjekk('hund har ingen linje for tilbakehold', await p.locator('.dyr.aapen .tblenke').count() == 0 and await p.locator('.dyr.aapen .medrad').count() == 1)
        sjekk('ingen sidelengs rulling på 390 px', await p.evaluate("document.documentElement.scrollWidth<=window.innerWidth"))

        # ---- Journalutdrag, lesevisning og journallogg ----
        await p.evaluate("()=>{ UI.dyrApen=null; render(); journalUtdrag(10001); }")
        ju = await p.evaluate("UI._ju")
        sjekk('journalutdraget har tilbakehold og siste behandling', 'tilbakehold slakt 6 døgn, melk 4 døgn' in ju and 'siste behandling' in ju, ju)
        d = await p.evaluate("(()=>{ const a={dyr:[{id:'x',art:'Storfe',individ:'1',medisiner:[{id:'m',navn:'Testmedisin',antall:1,tid:nowTs()}]}]}, b=JSON.parse(JSON.stringify(a)); b.dyr[0].medisiner[0].tbS=6; return jlDiff(a,b); })()")
        sjekk('journalloggen viser at tilbakeholdet ble endret', any('tilbakehold endret til slakt 6 døgn' in x for x in d), d)
        await p.evaluate("closeModal()")

        # ---- Medisinlisten: varenummer, vanlig tilbakehold og «ikke legemiddel» ----
        await p.evaluate("()=>{ lagreNa(); go('medisiner','meny'); medDialog('l1'); }")
        sjekk('medisinvinduet har «Tilbakehold og varenummer» sammenfoldet', await p.locator('#modal details.mddhp').count() == 1 and not await p.evaluate("document.querySelector('#modal details.mddhp').open"))
        sjekk('FEST-feltet vises ikke før direkte innsending er slått på', await p.locator('#md-fest').count() == 0)
        await p.click('#modal details.mddhp summary')
        await p.fill('#md-vnr', '123680'); await p.fill('#modal [aria-label="Storfe, tilbakehold slakt i døgn"]', '8'); await p.fill('#modal [aria-label="Storfe, tilbakehold melk i døgn"]', '5')
        await p.evaluate("()=>{ UI.md.k.innkjop=100; lagreMed(); }"); await p.wait_for_timeout(300)
        sjekk('lagres i praksisens innstillinger, uten databaseendring', await p.evaluate("JSON.stringify(INN.p.medDhp.l1)") == '{"varenr":"123680","tb":{"Storfe":{"s":8,"m":5}}}', await p.evaluate("JSON.stringify(INN.p.medDhp)"))
        sjekk('innstillingene er sendt til databasen', any((r.get('data') or {}).get('medDhp', {}).get('l1') for r in DB.get('praksisinnstillinger', [])), DB.get('praksisinnstillinger'))
        await p.evaluate("()=>{ apne('o1','behandling'); cur().dyr.push({id:'d5',art:'Storfe',individ:'NO 12345 0500',diagnose:'Mastitt',diagKode:'301',behandling:'',notat:'',medisiner:[]}); leggTilMed('4','l1'); }")
        sjekk('medisinlisten går foran «som sist», og varenummeret følger med', await p.evaluate("(()=>{ const m=cur().dyr[4].medisiner[0]; return m.tbS===8 && m.tbM===5 && m.varenr==='123680'; })()"), await p.evaluate("JSON.stringify(cur().dyr[4].medisiner[0])"))
        await p.evaluate("journalUtdrag(10001)")
        sjekk('journalutdraget har varenummer', '(varenr. 123680)' in await p.evaluate("UI._ju"))
        await p.evaluate("closeModal()")

        # ---- Rapporten til Dyrehelseportalen (som før, med nye kolonner) ----
        await p.evaluate("()=>{ const o=cur(); o.status='fullfort'; o.ferdigTs=nowTs(); save(); apneDhp(TODAY); }")
        rad = await p.evaluate("dhpRader().rader")
        sjekk('én rad per legemiddel per dyr, som før', len(rad) == 5, len(rad))
        sjekk('raden har tilbakehold og siste behandling', rad[0]['tbS'] == 6 and rad[0]['tbM'] == 4 and rad[0]['siste'] == om2, rad[0])
        kol = await p.evaluate("DHP_KOL.map(c=>c[1])")
        sjekk('de nye kolonnene står sist, så rekkefølgen ellers er uendret', kol[:13] == ['Dato','Kl.','Produsentnr.','Dyreeier','Dyreart','Individnr.','Diagnosekode','Diagnose','Legemiddel','Mengde','Enhet','På vakt','Oppdrag'] and kol[13:] == ['Siste behandling','Tilbakehold slakt (døgn)','Tilbakehold melk (døgn)'], kol)
        sjekk('varsel om rader uten tilbakehold', 'mangler tilbakehold' in await p.inner_text('main, body'))
        sjekk('ingen innsending vises når bryteren er av', await p.locator('text=Send').count() == 0 and await p.locator('text=Koble til Dyrehelseportalen').count() == 0 and await p.evaluate("window.__kall.length") == 0)
        sjekk('ingen sidelengs rulling i rapporten på 390 px', await p.evaluate("document.documentElement.scrollWidth<=window.innerWidth"))
        # Produkt som ikke er legemiddel
        await p.evaluate("()=>{ S.medisiner.push({id:'l2',navn:'Navlespray',pris:50,enhet:'stk',aktiv:true}); settPraksis(x=>{ x.medDhp=Object.assign({}, x.medDhp, {l2:{ikke:true}}); }); const o=S.oppdrag.find(x=>x.id==='o1'); o.dyr[0].medisiner.push({id:'ms',navn:'Navlespray',antall:1,pris:50,enhet:'stk',tid:nowTs()}); save(); render(); }")
        sjekk('«ikke legemiddel» er ikke med i rapporten', len(await p.evaluate("dhpRader().rader")) == 5 and await p.evaluate("dhpUrap(S.oppdrag.find(x=>x.id==='o1')).every(m=>m.navn!=='Navlespray')"))
        await p.evaluate("()=>{ apne('o1','behandling'); S.oppdrag.find(x=>x.id==='o1').status='bestilt'; UI.dyrApen='d1'; render(); }")
        sjekk('«ikke legemiddel» har ingen linje for tilbakehold', await p.locator('.dyr.aapen .medrad').count() == 2 and await p.locator('.dyr.aapen .tblenke').count() == 1)

        # ---- Opplysningene overlever lagring og ny åpning (kryptert journal) ----
        await p.evaluate("async()=>{ S.oppdrag.find(x=>x.id==='o1').status='fullfort'; lagreNa(); await sync(); }"); await p.wait_for_timeout(400)
        sjekk('journalen i databasen er kryptert', 'tbS' not in json.dumps(DB.get('journal')) and 'kryptert' in json.dumps(DB.get('journal')))
        sjekk('ingen feil i konsollen (felt og rapport)', not p.errs, p.errs); await c.close()
        c2, p2 = await ctx(b)
        sjekk('tilbakehold, siste behandling og varenummer er med når appen åpnes på nytt', await p2.evaluate("(()=>{ const o=S.oppdrag.find(x=>x.id==='o1'), m=o&&o.dyr[0].medisiner[0], n=o&&o.dyr[4].medisiner[0]; return !!m && m.tbS===6 && m.tbM===4 && !!m.siste && n.varenr==='123680' && INN.p.medDhp.l1.tb.Storfe.s===8; })()"))
        await c2.close()

        # ---- Direkte innsending (bak bryteren) ----
        c, p = await klar(b, 1280, api=True)
        await p.evaluate("""()=>{ const o=cur(); o.status='fullfort'; o.ferdigTs=nowTs(); o.dyr[0].medisiner.push({id:'m1',navn:'Testmedisin',antall:20,pris:10,enhet:'ml',tid:nowTs(),tbS:6,tbM:4});
          o.dyr.push({id:'d2',art:'Storfe',individ:'NO 12345 0418',diagnose:'Ingen sykdom påvist',diagKode:'001',behandling:'',notat:'',medisiner:[]},
                     {id:'d3',art:'Sau',gruppe:true,antall:40,individ:'',diagnose:'Parasitter',diagKode:'283',behandling:'',notat:'',medisiner:[{id:'m3',navn:'Testmedisin',antall:300,pris:10,enhet:'ml',tid:nowTs(),tbS:10}]},
                     {id:'d4',art:'Hund',individ:'Fido',diagnose:'Sår',behandling:'',notat:'',medisiner:[{id:'m4',navn:'Testmedisin',antall:1,pris:10,enhet:'ml',tid:nowTs()}]});
          save(); window.__svar=b=>b.handling==='status'?{koblet:false}:{}; apneDhp(TODAY); }""")
        await p.wait_for_selector('text=Koble til Dyrehelseportalen')
        sjekk('ikke koblet: appen tilbyr å koble til, og rapporten kan fortsatt kopieres', await p.locator('.dhphandling >> text=Kopier rapport').count() == 1 and await p.locator('.dhphandling >> text=Send').count() == 0)
        await p.evaluate("()=>{ window.__svar=b=>b.handling==='koble'?{url:'https://ondsinnet.example/authorize'}:{}; dhpKoble(); }"); await p.wait_for_timeout(200)
        sjekk('en adresse utenfor animalia.no åpnes ikke', '127.0.0.1' in p.url)
        await p.evaluate("()=>{ window.__svar=b=>b.handling==='status'?{koblet:true}:{}; UI.dhpKobl=null; render(); }"); await p.wait_for_selector('text=kan ikke sendes ennå')
        t = await p.inner_text('.banner >> nth=0') if await p.locator('.banner').count() else ''
        alle = await p.inner_text('body')
        sjekk('kontrollen sier hva som mangler før sending', 'Ikke koblet til legemiddelregisteret: Testmedisin' in alle and await p.locator('.dhphandling button >> nth=0').is_disabled(), alle[:600])
        sjekk('dyr med diagnosekode uten legemiddel er med når innsending er på', any(r.get('utenMed') for r in await p.evaluate("dhpRader().rader")))
        await p.evaluate(f"()=>{{ settPraksis(x=>{{ x.medDhp={{l1:{{fest:'{FEST}',varenr:'123680'}}}}; }}); render(); }}")
        sjekk('med FEST-kobling er oppdraget klart', await p.evaluate("dhpKontroll(S.oppdrag[0]).length") == 0 and 'Send 1 oppdrag til Dyrehelseportalen' in await p.inner_text('.dhphandling'), await p.evaluate("dhpKontroll(S.oppdrag[0])"))
        besok = await p.evaluate("dhpBesok(S.oppdrag[0])")
        sjekk('innholdet følger kravene i Animalias dokumentasjon', not gyldig(besok), (gyldig(besok), besok))
        j = besok['journaler']
        sjekk('ett besøk med én journal per dyr eller flokk, uten hund', len(j) == 3 and besok['produsent-nr'] == '0501123456' and j[0]['dyre-id'] == 'NO 12345 0417' and j[2]['flokk'] is True and j[2]['antall'] == 40, besok)
        sjekk('legemiddel med FEST-ID, mengde, tilbakehold og siste behandling', j[0]['medisiner'] == [{'medisin-merke-id': FEST, 'dose': 20, 'enhet': 'ml', 'tilbakeholdsfrist-kjott': 6, 'tilbakeholdsfrist-melk-egg': 4, 'siste-behandling': besok['besoksdato']}], j[0]['medisiner'])
        sjekk('diagnose uten legemiddel sendes som «ingen medisinering»', j[1]['diagnoser'] == [{'diagnosekode': '001'}] and j[1]['medisiner'][0]['medisin-merke-id'] == '00000000-0000-0000-0000-000000000000', j[1])
        sjekk('ingen fritekst fra journalen sendes', 'journalnotat' not in json.dumps(besok) and 'Ku som ligger' not in json.dumps(besok) and 'Kalsium' not in json.dumps(besok))
        # Kontrollen fanger det API-et vil avvise
        feil = await p.evaluate("""(()=>{ const o=JSON.parse(JSON.stringify(S.oppdrag[0])); o.id='x'; o.kundenr=10002; o.dyr[0].individ='NO 12345'; o.dyr[0].diagEkstra=[{id:'e',diagnose:'Frisk',diagKode:'001'}]; o.dyr[2].antall=1; delete o.dyr[1].diagKode; o.dyr[1].medisiner=[{id:'q',navn:'Testmedisin',antall:20000,tid:nowTs()}]; return dhpKontroll(o); })()""")
        sjekk('kontrollen fanger produsentnummer, øremerke, antall, diagnosekode, 001 og for stor mengde', len(feil) == 6, feil)

        # Sending
        await p.evaluate("()=>{ window.__kall=[]; window.__svar=b=>b.handling==='besok'?{ok:true,status:201,data:{id:777}}:{koblet:true}; }")
        await p.click('.dhphandling >> text=Send 1 oppdrag'); await p.wait_for_function("!UI.dhpSender && !!S.oppdrag[0].dhpInn")
        k = await p.evaluate("window.__kall.filter(x=>x.handling==='besok')")
        sjekk('nytt besøk sendes med POST og uten id', len(k) == 1 and k[0]['metode'] == 'POST' and 'id' not in k[0]['besok'] and not gyldig(k[0]['besok']), k)
        sjekk('id-en fra Dyrehelseportalen lagres, og oppdraget er rapportert', await p.evaluate("(()=>{ const o=S.oppdrag[0]; return o.dhpInn.id===777 && !!o.dhpTs && dhpStatus(o)==='sendt' && !dhpGjenstar(o); })()"))
        sjekk('sendte oppdrag forsvinner fra listen', await p.evaluate("dhpRader().rader.length") == 0)
        # Endring etter sending
        await p.evaluate("()=>{ S.oppdrag[0].dyr[0].medisiner[0].antall=25; save(); render(); }")
        sjekk('endring etter sending vises som «Endret etter sending»', await p.evaluate("dhpStatus(S.oppdrag[0])") == 'endret' and await p.locator('text=Endret etter sending').count() >= 1)
        await p.evaluate("()=>{ window.__kall=[]; window.__svar=b=>b.handling==='besok'?{ok:true,status:200,data:null}:{koblet:true}; }")
        await p.click('.dhphandling >> text=Send 1 oppdrag'); await p.wait_for_function("!UI.dhpSender && dhpStatus(S.oppdrag[0])==='sendt'")
        k = await p.evaluate("window.__kall.filter(x=>x.handling==='besok')")
        sjekk('rettelsen sendes med PUT og id-en fra første sending', len(k) == 1 and k[0]['metode'] == 'PUT' and k[0]['besok']['id'] == 777 and k[0]['besok']['journaler'][0]['medisiner'][0]['dose'] == 25, k)
        # Avvist av Dyrehelseportalen
        await p.evaluate("()=>{ S.oppdrag[0].dyr[0].medisiner[0].antall=26; save(); window.__kall=[]; window.__svar=b=>b.handling==='besok'?{ok:false,status:422,data:{error:'Én eller flere av parameterne mangler eller inneholder feil',parameters:{journaler:[{'dyre-id':['Ukjent individ hos produsenten']}]},requested:{}}}:{koblet:true}; render(); }")
        await p.click('.dhphandling >> text=Send 1 oppdrag'); await p.wait_for_function("!UI.dhpSender && dhpStatus(S.oppdrag[0])==='avvist'")
        sjekk('avvist besøk viser Animalias feilmelding og kan sendes på nytt', 'Ukjent individ hos produsenten' in await p.inner_text('.banner[role=alert]') and await p.evaluate("S.oppdrag[0].dhpInn.id") == 777 and 'Send 1 oppdrag' in await p.inner_text('.dhphandling'))
        # Innloggingen hos Animalia er utløpt
        await p.evaluate("()=>{ window.__svar=b=>b.handling==='besok'?{ok:false,kode:'ikke_koblet'}:{koblet:true}; }")
        await p.click('.dhphandling >> text=Send 1 oppdrag'); await p.wait_for_selector('text=Koble til Dyrehelseportalen')
        sjekk('utløpt kobling: appen ber om ny kobling og mister ingenting', await p.evaluate("S.oppdrag[0].dhpInn.id") == 777)
        # Status overlever lagring
        await p.evaluate("()=>{ window.__svar=b=>b.handling==='besok'?{ok:true,status:200}:{koblet:true}; UI.dhpKobl={koblet:true}; render(); }")
        await p.click('.dhphandling >> text=Send 1 oppdrag'); await p.wait_for_function("!UI.dhpSender && dhpStatus(S.oppdrag[0])==='sendt'")
        await p.evaluate("async()=>{ lagreNa(); await sync(); }"); await p.wait_for_timeout(400)
        sjekk('ingen feil i konsollen (innsending)', not p.errs, p.errs); await c.close()
        c2, p2 = await ctx(b)
        sjekk('id og status fra Dyrehelseportalen er med når appen åpnes på nytt', await p2.evaluate("(()=>{ const o=S.oppdrag.find(x=>x.id==='o1'); return !!o && o.dhpInn && o.dhpInn.id===777 && dhpStatus(o)==='sendt'; })()"))
        # Tilbake fra innlogging hos Animalia
        await p2.evaluate("()=>{ loginEl().style.display='none'; history.replaceState(null,'','?dhp=tilkoblet'); window.__r=dhpRetur(); }"); await p2.wait_for_timeout(700)
        sjekk('retur fra Animalia åpner rapporten og rydder adressen', await p2.evaluate("window.__r===true && UI.view==='dhp' && !location.search"))
        await c2.close()

        # ---- Søk i legemiddelregisteret fra medisinlisten ----
        c, p = await klar(b, 390, api=True)
        treff = [{'navn': 'Testmedisin vet inj', 'medisin-merke-id': FEST, 'varenumre': ['123680'], 'pakninger': [{'varenummer': '123680', 'utlopt': False}, {'varenummer': '999999', 'utlopt': True}],
                  'tilbakeholdsfrister': [{'type': 'Slakt', 'dyreslag': [{'dyreslagkode': 'Storfe', 'antall-dager': 6}, {'dyreslagkode': 'Gris', 'antall-dager': 3}, {'dyreslagkode': 'Fjørfe', 'antall-dager': 1}]},
                                          {'type': 'Produkt', 'dyreslag': [{'dyreslagkode': 'Storfe', 'antall-dager': 4}]}]},
                 {'navn': 'Ingen medisinering', 'medisin-merke-id': '00000000-0000-0000-0000-000000000000', 'varenumre': []}]
        await p.evaluate("t=>{ window.__svar=b=>b.handling==='oppslag'?{ok:true,status:200,data:t}:{koblet:true}; go('medisiner','meny'); medDialog('l1'); }", treff)
        await p.click('#modal details.mddhp summary'); await p.click('#modal >> text=Søk'); await p.wait_for_selector('#md-festres button')
        sjekk('søket viser treff fra legemiddelregisteret, uten «ingen medisinering»', await p.locator('#md-festres button').count() == 1)
        await p.click('#md-festres button'); await p.wait_for_timeout(200)
        sjekk('valget fyller ut ID, varenummer og tilbakehold per dyreart', await p.evaluate("JSON.stringify(UI.md.dhp)") == json.dumps({'varenr': '123680', 'fest': FEST, 'ikke': False, 'tb': {'Storfe': {'s': 6, 'm': 4}, 'Gris': {'s': 3}}}, separators=(',', ':')), await p.evaluate("JSON.stringify(UI.md.dhp)"))
        sjekk('vinduet står åpent med tallene, så de kan sjekkes', await p.evaluate("document.querySelector('#modal details.mddhp').open") and await p.input_value('#md-fest') == FEST)
        await p.evaluate("()=>{ UI.md.dhp.fest='tull'; UI.md.k.innkjop=100; lagreMed(); }")
        sjekk('ID med feil format lagres ikke', await p.evaluate("!!UI.md && !(INN.p.medDhp||{}).l1"))
        sjekk('ingen sidelengs rulling i medisinvinduet på 390 px', await p.evaluate("document.documentElement.scrollWidth<=window.innerWidth"))
        # Alle medisiner med varenummer kobles i én omgang
        await p.evaluate("""t=>{ UI.md=null; closeModal(); S.medisiner.push({id:'l2',navn:'Uten varenummer',pris:1,enhet:'ml',aktiv:true},{id:'l3',navn:'Navlespray',pris:1,enhet:'stk',aktiv:true});
          settPraksis(x=>{ x.medDhp={l1:{varenr:'999999, 123680'},l3:{ikke:true}}; }); window.__svar=b=>b.handling==='oppslag'&&b.hva==='fest-vet'?{ok:true,status:200,data:t}:{koblet:true}; render(); }""", treff)
        sjekk('medisinlisten merker medisiner som ikke er koblet, men ikke «ikke legemiddel»', await p.locator('.merke.varsel >> text=Ikke koblet').count() == 2, await p.inner_text('body'))
        await p.click('text=Koble medisinene til legemiddelregisteret'); await p.wait_for_function("!!(INN.p.medDhp.l1||{}).fest")
        sjekk('medisin med varenummer kobles og får veiledende tilbakehold', await p.evaluate("JSON.stringify(INN.p.medDhp.l1)") == json.dumps({'varenr': '999999, 123680', 'fest': FEST, 'tb': {'Storfe': {'s': 6, 'm': 4}, 'Gris': {'s': 3}}}, separators=(',', ':')) and await p.evaluate("!INN.p.medDhp.l2 && !INN.p.medDhp.l3.fest"), await p.evaluate("JSON.stringify(INN.p.medDhp)"))
        sjekk('bare medisinen uten varenummer står igjen som ikke koblet', await p.locator('.merke.varsel >> text=Ikke koblet').count() == 1, await p.inner_text('body'))
        # Et sendt besøk trekkes tilbake før oppdraget kan slettes
        await p.evaluate("""()=>{ const o=S.oppdrag.find(x=>x.id==='o1'); o.dyr=[]; o.dhpInn={id:555,ts:nowTs(),hash:'x'}; save(); window.__kall=[]; window.__svar=b=>b.handling==='besok'?{ok:true,status:200}:{koblet:true}; apne('o1','info'); bekreftSlettOppdrag(); }""")
        sjekk('sendt oppdrag slettes ikke uten å trekkes tilbake', await p.evaluate("S.oppdrag.some(x=>x.id==='o1')"))
        await p.evaluate("slettOppdragDialog()"); await p.click('#modal >> text=Trekk tilbake og slett'); await p.wait_for_function("!S.oppdrag.some(x=>x.id==='o1')")
        k = await p.evaluate("window.__kall.filter(x=>x.handling==='besok')")
        sjekk('besøket slettes hos Dyrehelseportalen med id-en, og så i appen', len(k) == 1 and k[0]['metode'] == 'DELETE' and k[0]['id'] == 555, k)
        sjekk('ingen feil i konsollen (medisinliste)', not p.errs, p.errs); await c.close()
        await b.close()
    print('\nAlt i orden' if not FEIL else '\n%d feil' % len(FEIL)); raise SystemExit(1 if FEIL else 0)
asyncio.run(main())
