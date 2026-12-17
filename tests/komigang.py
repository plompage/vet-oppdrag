# Tester «Kom i gang» som én linje med panel, avkryssing for hånd, «Sikre kontoen», tomme sider og velkomst etter registrering.
# Bare oppdiktede data og en falsk database, aldri Supabase. Kjør: python3 tests/komigang.py (krever playwright og Chrome)
import asyncio, os, sys, shutil
sys.argv = [sys.argv[0]]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, 'tests', 'robusthet.py'), encoding='utf-8').read()
src = src.split('async def main():')[0].replace("8123", "8131").replace("os.path.dirname(os.path.dirname(os.path.abspath(__file__)))", repr(ROOT))
exec(src)

async def ny_praksis(b, **k):
    seed(); DB['kunder'] = []; DB['legemidler'] = []
    c, p = await ctx(b)
    await p.evaluate("()=>{ loginEl().style.display='none'; S.kunder.length=0; S.medisiner.length=0; S.oppdrag.length=0; INN.b.veiledning='mye'; UI.view='idag'; render(); }")
    return c, p

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=shutil.which('google-chrome') or None)
        c, p = await ny_praksis(b)
        sjekk('Arbeidsdagen har én linje «Kom i gang», ikke et stort kort', await p.locator('.kglinje').count() == 1 and await p.locator('section.komigang').count() == 0)
        st = await p.evaluate("komIGangSteg().map(x=>({id:x.id,ok:x.ok}))"); n=len(st); g=sum(1 for x in st if x['ok'])
        sjekk('linjen viser fremdriften', f'{g} av {n} er gjort' in await p.inner_text('.kglinje'), (await p.inner_text('.kglinje'), st))
        sjekk('tom Arbeidsdagen sier hva som kommer her', await p.locator('.tomside >> text=Her kommer dagens besøk').count() == 1)
        await p.click('.kglinje'); await p.wait_for_selector('#modal .kgliste')
        sjekk('panelet viser stegene med «Gjør det»', await p.locator('#modal .kgsteg').count() == n and await p.locator('#modal >> text=Gjør det').count() == n-g)
        await p.click('#modal [role=checkbox][aria-label^="Legg inn medisinlisten"]')
        sjekk('et steg kan krysses av for hånd', await p.get_attribute('#modal [role=checkbox][aria-label^="Legg inn medisinlisten"]', 'aria-checked') == 'true' and 'Krysset av' in await p.inner_text('#modal'))
        sjekk('avkryssingen lagres på brukeren', await p.evaluate("(INN.b.kgGjort||[]).includes('medisiner')"))
        sjekk('linjen oppdateres', f'{g+1} av {n}' in await p.inner_text('.kglinje'))
        await p.click('#modal [role=checkbox][aria-label^="Legg inn medisinlisten"]')
        sjekk('krysset kan fjernes igjen', await p.evaluate("!(INN.b.kgGjort||[]).includes('medisiner')"))
        await p.click('#modal >> text=Gjør det >> nth=0'); await p.wait_for_timeout(300)
        sjekk('«Gjør det» åpner stedet', await p.evaluate("UI.view") == 'kunder' and await p.locator('#modal .kgliste').count() == 0)
        await p.evaluate("()=>{ UI.view='idag'; render(); komIGangPanel(); }")
        await p.click('#modal >> text=Skjul «Kom i gang»'); await p.wait_for_timeout(200)
        sjekk('«Skjul» fjerner linjen', await p.locator('.kglinje').count() == 0)
        await p.evaluate("()=>{ settBruker(b=>{ b.komIGangLukket=false; }); S.kunder.push({nr:1,navn:'A',produsentnr:''}); S.medisiner.push({id:'m',navn:'M',pris:1}); S.oppdrag.push({id:'o1',kundenr:1,dato:TODAY,status:'ny',dyr:[],linjer:[]}); render(); }")
        await p.evaluate("()=>{ render(); }")
        sjekk('linjen forsvinner når alt er gjort', await p.locator('.kglinje').count() == 0)
        sjekk('ingen feil i konsollen (Kom i gang)', not p.errs, p.errs); await c.close()

        # Kontoen er ikke sikret
        c, p = await ny_praksis(b)
        await p.evaluate("()=>{ ME.utenToTrinn=true; render(); }")
        t = await p.inner_text('.kglinje')
        sjekk('«Sikre kontoen» er merket på linjen med rød prikk', await p.locator('.kglinje .kgprikk').count() == 1 and 'sikre kontoen' in t.lower(), t)
        sjekk('ingen stor gul stripe på Arbeidsdagen', await p.locator('.sikrebar').count() == 0)
        await p.click('.kglinje'); await p.wait_for_selector('#modal .kgliste')
        sjekk('«Sikre kontoen» står først og kan ikke krysses av', 'Sikre kontoen' in await p.inner_text('#modal .kgsteg >> nth=0') and await p.locator('#modal .viktig [role=checkbox]').count() == 0)
        await p.click('#modal >> text=Skjul «Kom i gang»'); await p.wait_for_timeout(200)
        sjekk('skjult: linjen står fortsatt for «Sikre kontoen»', await p.locator('.kglinje').count() == 1 and 'Sikre kontoen' in await p.inner_text('.kglinje'))
        await p.evaluate("go('kunder')"); await p.wait_for_timeout(200)
        sjekk('andre sider: smal stripe på én linje', await p.locator('.sikrebar').count() == 1 and (await p.locator('.sikrebar').bounding_box())['height'] < 60, await p.locator('.sikrebar').bounding_box())
        await c.close()

        # Tomme sider
        c, p = await ny_praksis(b)
        await p.evaluate("go('medisiner','meny')"); await p.wait_for_timeout(200)
        sjekk('tom medisinliste forklarer og har «+ Ny medisin» og hjelp', await p.locator('.tomside >> text=Ingen medisiner ennå').count() == 1 and await p.locator('.tomside >> text=Få hjelp med medisinlisten').count() == 1)
        await p.evaluate("MSG.db=true;VEDL.ok=true"); await p.click('.tomside >> text=Få hjelp med medisinlisten')
        sjekk('hjelp med medisinlisten bruker samme vindu', await p.locator('#modal >> text=Få hjelp med medisinlisten').count() == 1)
        await p.evaluate("closeModal(); go('kalender')"); await p.wait_for_timeout(200)
        sjekk('tom kalender foreslår å legge inn vakt', await p.locator('.tomside >> text=Ingen vakter ennå').count() == 1)
        await c.close()

        # Velkomst én gang etter registrering
        c, p = await ny_praksis(b)
        await p.evaluate("()=>{ sessionStorage.setItem('vv-velkommen','Kari'); velkomst(); }")
        sjekk('velkomsten hilser med fornavn og gir tre valg', await p.locator('#modal >> text=Velkommen, Kari').count() == 1 and await p.locator('#modal .velkvalg .btn').count() == 3)
        await p.click('#modal >> text=Legg inn kundene'); await p.wait_for_timeout(200)
        sjekk('valget åpner stedet', await p.evaluate("UI.view") == 'kunder')
        await p.evaluate("velkomst()")
        sjekk('velkomsten vises bare én gang', await p.locator('#modal >> text=Velkommen').count() == 0)
        sjekk('ingen feil i konsollen', not p.errs, p.errs); await c.close()
        await b.close()
    print('\nAlt i orden' if not FEIL else '\n%d feil' % len(FEIL)); raise SystemExit(1 if FEIL else 0)
asyncio.run(main())
