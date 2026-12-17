# Tester flyttingen til app.viavet.no: riktig database på hver adresse, og flyttemeldingen på den gamle adressen.
# Bare oppdiktede data, og ingen ekte nettforbindelse. Kjør: python3 tests/ny_adresse.py (krever playwright og Chrome)
import shutil
import asyncio, os
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); FEIL = []
def sjekk(n, ok, info=''):
    print(('OK   ' if ok else 'FEIL ') + n, '' if ok else info)
    if not ok: FEIL.append(n)

def fil(navn):
    with open(os.path.join(ROOT, navn), 'rb') as f: return f.read()
TYPER = {'html': 'text/html', 'js': 'text/javascript', 'webmanifest': 'application/manifest+json', 'png': 'image/png', 'woff2': 'font/woff2', 'css': 'text/css'}

def lag_ruter(ny_virker):
    async def rute(r):
        u = r.request.url.split('?')[0]
        if '.supabase.co/' in u:   # ingen innlogget bruker: alt avvises pent
            return await r.fulfill(status=401, headers={'access-control-allow-origin': '*', 'content-type': 'application/json'}, body='{"message":"ikke innlogget"}')
        if u.startswith('https://app.viavet.no/') and 'sjekk' in r.request.url and not ny_virker:
            return await r.abort('namenotresolved')
        for start in ('https://plompage.github.io/vet-oppdrag/', 'https://app.viavet.no/', 'https://viavet-test.example.workers.dev/'):
            if u.startswith(start):
                sti = u[len(start):] or 'index.html'
                if not os.path.isfile(os.path.join(ROOT, sti)): return await r.fulfill(status=404, body='')
                return await r.fulfill(status=200, headers={'content-type': TYPER.get(sti.rsplit('.', 1)[-1], 'application/octet-stream'), 'access-control-allow-origin': '*'}, body=fil(sti))
        return await r.abort('blockedbyclient')
    return rute

async def apne(b, adresse, ny_virker):
    c = await b.new_context(service_workers='block'); await c.route('**/*', lag_ruter(ny_virker))
    p = await c.new_page(); p.errs = []; p.on('pageerror', lambda e: p.errs.append(str(e)[:200]))
    await p.goto(adresse); await p.wait_for_timeout(2500)
    return c, p

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=shutil.which('google-chrome') or None)
        c, p = await apne(b, 'https://app.viavet.no/', True)
        sjekk('app.viavet.no bruker den ekte databasen', await p.evaluate('!ER_TEST && SB_URL.includes("tqevdxcoiotqxascdbxj")'))
        sjekk('app.viavet.no viser ingen flyttemelding', await p.locator('.flytt').count() == 0)
        sjekk('tittelen er ViaVet', await p.title() == 'ViaVet', await p.title())
        sjekk('ingen feil i konsollen', not p.errs, p.errs); await c.close()

        c, p = await apne(b, 'https://plompage.github.io/vet-oppdrag/', False)
        sjekk('gammel adresse bruker fortsatt den ekte databasen', await p.evaluate('!ER_TEST'))
        sjekk('ingen flyttemelding før app.viavet.no virker', await p.locator('.flytt').count() == 0)
        await c.close()

        c, p = await apne(b, 'https://plompage.github.io/vet-oppdrag/', True)
        sjekk('flyttemelding når app.viavet.no virker', await p.locator('.flytt').count() == 1)
        sjekk('knappen går til app.viavet.no', await p.locator('.flytt a').get_attribute('href') == 'https://app.viavet.no/')
        sjekk('knappen har fokus', await p.evaluate('document.activeElement && document.activeElement.textContent.includes("app.viavet.no")'))
        await p.locator('.flytt button').click()
        sjekk('«Ikke nå» lukker meldingen', await p.locator('.flytt').count() == 0)
        sjekk('ingen feil i konsollen (gammel adresse)', not p.errs, p.errs); await c.close()

        c, p = await apne(b, 'https://viavet-test.example.workers.dev/', True)
        sjekk('testadressen bruker testdatabasen', await p.evaluate('ER_TEST && SB_URL.includes("mmfgmayxrgaqtzkhtovu")'))
        sjekk('testadressen viser ingen flyttemelding', await p.locator('.flytt').count() == 0)
        await c.close()

        c, p = await apne(b, 'https://app.viavet.no/admin.html', True)
        sjekk('adminsiden på app.viavet.no bruker den ekte databasen', await p.evaluate('!ER_TEST && APP_URL === "https://app.viavet.no/"'))
        await c.close()
        await b.close()
    print('\nAlt i orden' if not FEIL else '\n%d feil' % len(FEIL)); raise SystemExit(1 if FEIL else 0)
asyncio.run(main())
