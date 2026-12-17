# Tester kundelisten: tydelig tekst om filtype, mal til nedlasting, import av utfylt mal, og «Få hjelp med kundelisten» med vedlagt fil.
# Bare oppdiktede data og en falsk database, aldri Supabase. Kjør: python3 tests/kundeliste.py (krever playwright og Chrome)
import asyncio, os, sys, shutil
sys.argv = [sys.argv[0]]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, 'tests', 'robusthet.py'), encoding='utf-8').read()
# Gjenbruker den falske databasen og oppstarten fra robusthet.py, med egen port
src = src.split('async def main():')[0].replace("8123", "8128").replace("os.path.dirname(os.path.dirname(os.path.abspath(__file__)))", repr(ROOT))
exec(src)

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=shutil.which('google-chrome') or None)
        seed(); DB['kunder'] = []
        c, p = await ctx(b)
        await p.evaluate("go('kunder')"); await p.wait_for_timeout(300)
        tekst = await p.inner_text('#main')
        sjekk('tom kundeside sier hvilken filtype', 'Excel-fil (.xlsx) eller CSV-fil' in tekst, tekst[:300])
        sjekk('knappene for import, mal og hjelp vises', all(t in tekst for t in ['Importer kunder fra fil', 'Last ned mal (Excel)', 'Få hjelp med kundelisten']), tekst[:400])

        # Malen: fanger filen, leser den og fyller den ut
        info = await p.evaluate("""()=>{ let f=null; const g=lastNedBlob; lastNedBlob=(b,n)=>{ f={b,n}; }; lastNedKundemal(); lastNedBlob=g; window.__mal=f;
          return f.b.arrayBuffer().then(a=>{ const wb=XLSX.read(a); const r=XLSX.utils.sheet_to_json(wb.Sheets['Kunder'],{header:1,defval:''});
            return {navn:f.n, ark:wb.SheetNames, kol:r[0], rader:r.slice(1).filter(x=>x.some(v=>String(v).trim())).length}; }); }""")
        sjekk('malen har riktig filnavn og to ark', info['navn'] == 'ViaVet-kundeliste-mal.xlsx' and info['ark'] == ['Kunder', 'Slik fyller du ut'], info)
        sjekk('malen har kolonnene importen kjenner igjen', info['kol'][:2] == ['Kundenummer*', 'Kundenavn*'] and 'Produsentnummer' in info['kol'], info['kol'])
        sjekk('malen har ingen eksempelrader', info['rader'] == 0, info['rader'])
        await p.evaluate("""async()=>{ const wb=XLSX.read(await window.__mal.b.arrayBuffer()); const ark=wb.Sheets['Kunder'];
          XLSX.utils.sheet_add_aoa(ark,[[1,'Nordgård','Gardsvegen 2','150','Oslo','91234567','Ola','12345678'],[2,'Sørgård','','2656','Follebu','','',''],['','Uten nummer']],{origin:'A2'});
          const fil=new File([XLSX.write(wb,{type:'array',bookType:'xlsx'})],'kunder.xlsx'); await importerKunder(fil); }""")
        await p.wait_for_timeout(300); m = await p.inner_text('#modal')
        sjekk('utfylt mal leses: 2 kunder, 1 rad hoppet over', 'Fant 2 kunder' in m and '1 rad uten kundenummer eller navn' in m, m[:300])
        await p.evaluate('bekreftImport()'); await p.wait_for_timeout(200)
        k = await p.evaluate("S.kunder.map(k=>({nr:k.nr,navn:k.navn,postnr:k.postnr,produsentnr:k.produsentnr,tlf:k.tlf}))")
        sjekk('kundene er importert med produsentnummer og postnummer med null foran', len(k) == 2 and k[0]['produsentnr'] == '12345678' and k[0]['postnr'] == '0150' and k[0]['tlf'] == '91234567', k)

        # Fil uten kundenummer
        await p.evaluate("""async()=>{ const wb=XLSX.utils.book_new(); XLSX.utils.book_append_sheet(wb,XLSX.utils.aoa_to_sheet([['Navn','Telefon'],['Ola','1']]),'A');
          await importerKunder(new File([XLSX.write(wb,{type:'array',bookType:'xlsx'})],'feil.xlsx')); }""")
        await p.wait_for_timeout(200); m = await p.inner_text('#modal')
        sjekk('fil uten kundenummer forklarer og tilbyr malen', 'Fant ikke kundenummer' in m and 'Last ned mal' in m, m[:200])
        await p.evaluate('closeModal()')

        # Hjelp med kundelisten: fil lastes opp og legges ved en supportmelding
        await p.evaluate("""()=>{ window.__opp=[]; window.__rpc=[]; MSG.db=true; VEDL.ok=true;
          sb.storage={from:b=>({upload:async(sti,f,o)=>{ __opp.push({b,sti,type:o.contentType,str:f.size}); return {data:{path:sti},error:null}; }, remove:async()=>({}), download:async()=>({data:new Blob(['x']),error:null})})};
          sb.rpc=async(n,a)=>{ __rpc.push({n,a}); return n==='support_send'?{data:'t1',error:null}:{data:null,error:{code:'PGRST202',message:'could not find the function'}}; };
          meldHent=async()=>true; kundelisteHjelp(); }""")
        await p.wait_for_selector('#kl-f', state='attached')
        await p.set_input_files('#kl-f', files=[{'name': 'bilde.png', 'mimeType': 'image/png', 'buffer': b'x'}])
        sjekk('feil filtype avvises', 'Excel-, CSV- eller PDF' in await p.inner_text('#kl-navn'))
        await p.set_input_files('#kl-f', files=[{'name': 'for-stor.xlsx', 'mimeType': 'application/octet-stream', 'buffer': b'x' * (2 * 1024 * 1024 + 10)}])
        sjekk('for stor fil avvises', 'større enn 2 MB' in await p.inner_text('#kl-navn'))
        await p.evaluate("document.getElementById('kl-b').click()"); sjekk('ingenting sendes uten gyldig fil', await p.evaluate('__opp.length') == 0)
        await p.set_input_files('#kl-f', files=[{'name': 'Kunder fra Fiken (2026).xlsx', 'mimeType': 'application/octet-stream', 'buffer': b'PK\x03\x04data'}])
        await p.fill('#kl-t', 'Listen er fra Fiken'); await p.evaluate("document.getElementById('kl-b').click()"); await p.wait_for_timeout(400)
        o = await p.evaluate('__opp'); r = await p.evaluate("__rpc.filter(x=>x.n==='support_send')")
        sjekk('filen lastes opp i egen mappe med riktig type', len(o) == 1 and o[0]['b'] == 'support-vedlegg' and o[0]['sti'].startswith('u1/') and o[0]['sti'].endswith('.xlsx') and 'spreadsheetml' in o[0]['type'], o)
        sjekk('supportmeldingen har filen og filnavnet', len(r) == 1 and r[0]['a']['p_vedlegg'] == [o[0]['sti']] and r[0]['a']['p_info']['filnavn'] == 'Kunder fra Fiken 2026.xlsx' and 'Listen er fra Fiken' in r[0]['a']['p_tekst'], r)
        sjekk('etter sending vises meldingen', await p.evaluate("UI.view") == 'melding')
        h = await p.evaluate("vedlVis({vedlegg:['u1/abcdefgh-1234.xlsx'],info:{filnavn:'kunder.xlsx'}})")
        sjekk('tråden viser «Last ned» for filen', 'Last ned kunder.xlsx' in h, h[:200])
        sjekk('ingen feil i konsollen (appen)', not p.errs, p.errs); await c.close()

        # Adminsiden: filen kan lastes ned, og slettes sammen med bildene når saken lukkes
        c = await b.new_context(service_workers='block'); await c.route('**/*', lambda r: r.continue_() if '127.0.0.1' in r.request.url else r.abort())
        p = await c.new_page(); errs = []; p.on('pageerror', lambda e: errs.append(str(e)[:160]))
        await p.goto('http://127.0.0.1:8128/admin.html'); await p.wait_for_timeout(600)
        h = await p.evaluate("sakBilder({vedlegg:['u1/abcdefgh-1234.xlsx'],info:{filnavn:'kunder.xlsx'}})")
        sjekk('adminsiden viser «Last ned» for filen', 'Last ned kunder.xlsx' in h, h[:200])
        s = await p.evaluate("A.sup=A.sup||{}; A.sup.meldinger=[{vedlegg:['u1/abcdefgh-1234.xlsx','u1/abcdefgh-5678.jpg']}]; sakStier()")
        sjekk('filen slettes sammen med bildene når saken lukkes', len(s) == 2, s)
        sjekk('ingen feil i konsollen (adminsiden)', not errs, errs); await c.close()
        await b.close()
    print('\nAlt i orden' if not FEIL else '\n%d feil' % len(FEIL)); raise SystemExit(1 if FEIL else 0)
asyncio.run(main())
