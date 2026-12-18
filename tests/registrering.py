# Tester registrering i appen: opprett konto, spørreskjema, praksis uten krav om to-trinns, «Sikre kontoen» og sperre for sårbare handlinger.
# Det ekte Supabase-biblioteket mot en liten etterligning av serveren. Bare oppdiktede data. Kjør: python3 tests/registrering.py
import asyncio, json, os, time, base64, shutil, threading, functools, http.server, urllib.parse as U
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); FEIL = []
def sjekk(n, ok, info=''):
    print(('OK   ' if ok else 'FEIL ') + n, '' if ok else info)
    if not ok: FEIL.append(n)
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8126), functools.partial(H, directory=ROOT)); threading.Thread(target=srv.serve_forever, daemon=True).start()
ADR = 'http://127.0.0.1:8126/'; UID = '44444444-4444-4444-4444-444444444444'; PID = '55555555-5555-5555-5555-555555555555'
b64 = lambda o: base64.urlsafe_b64encode(json.dumps(o).encode()).decode().rstrip('=')
def okt(aal='aal1', faktor=False):
    t = int(time.time()) + 3600
    return dict(access_token=b64({'alg': 'HS256', 'typ': 'JWT'}) + '.' + b64(dict(sub=UID, aal=aal, exp=t, role='authenticated', amr=[{'method': 'password', 'timestamp': t - 10}])) + '.c2ln',
                refresh_token='r%d' % t, token_type='bearer', expires_in=3600, expires_at=t,
                user=dict(id=UID, email='ny@eksempel.no', aud='authenticated', app_metadata={}, user_metadata={}, created_at='2026-12-17T00:00:00Z',
                          factors=[dict(id='f1', factor_type='totp', status='verified')] if faktor else []))
ST = {}; LOGG = []
def nullstill(**k):
    ST.clear(); ST.update(dict(medlem=None, praksis=None, registrering=None, valgfritt=True, signup='ok', rolle='veterinaer')); ST.update(k); LOGG.clear()
async def server(r):
    q = r.request; u = U.urlparse(q.url); CORS = {'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-methods': '*', 'access-control-expose-headers': '*'}
    async def svar(d, s=200): await r.fulfill(status=s, headers={**CORS, 'content-type': 'application/json'}, body=json.dumps(d))
    if q.method == 'OPTIONS': return await svar({})
    sti = u.path; LOGG.append((q.method, sti, q.post_data or ''))
    if sti.endswith('/auth/v1/signup'):
        if ST['signup'] == 'finnes': return await svar(dict(code='user_already_exists', msg='User already registered', error_code='user_already_exists'), 422)
        return await svar(okt())
    if sti.endswith('/token'): return await svar(okt())
    if sti.endswith('/auth/v1/factors'): return await svar(dict(id='f9', type='totp', totp=dict(qr_code='data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg"/>', secret='ABC', uri='otpauth://x')))
    if sti.endswith('/auth/v1/logout'): return await svar({}, 204)
    if '/rpc/' in sti:
        f = sti.split('/rpc/')[1]; a = q.post_data_json or {}
        if f == 'min_tilgang': return await svar(dict(medlem=bool(ST['medlem']), to_trinn_valgfritt=ST['valgfritt'], har_faktor=False, registrering=ST['registrering']))
        if f == 'registrering_lagre': ST['registrering'] = dict(data=a['p_data'], steg=a['p_steg']); return await svar(None)
        if f == 'registrering_fullfor':
            d = a['p_data']
            if not d.get('praksis'): return await svar(dict(code='P0001', message='Skriv navnet på praksisen'), 400)
            ST['praksis'] = dict(id=PID, navn=d['praksis'], live=True, status='aktiv', selvregistrert=True, to_trinn_valgfritt=True)
            ST['medlem'] = dict(user_id=UID, praksis_id=PID, rolle=ST['rolle'], navn=d['navn'], eier=True, aktiv=True, testbruker=False)
            ST['fullfort'] = d; return await svar(PID)
        return await svar(dict(code='PGRST202', message='could not find the function'), 404)
    t = sti.split('/')[-1]
    if t == 'medlemmer':
        m = ST['medlem']; return await svar(m) if m else await svar(dict(code='PGRST116', message='0 rows', details='The result contains 0 rows'), 406)
    if t == 'praksiser': return await svar(ST['praksis']) if ST['praksis'] else await svar(dict(code='PGRST116', message='0 rows'), 406)
    if q.method == 'GET':
        return await svar(None, 406) if 'vnd.pgrst.object' in q.headers.get('accept', '') else await svar([])
    return await svar([], 201)
async def side(b, sti=''):
    c = await b.new_context(); await c.route('**://*.supabase.co/**', server)
    p = await c.new_page(); p.errs = []; p.on('pageerror', lambda e: p.errs.append(str(e)[:200]))
    await p.goto(ADR + sti); return c, p
async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=shutil.which('google-chrome') or None)
        # 1. ?registrer åpner «Opprett konto»
        nullstill(); c, p = await side(b, '?registrer=1')
        await p.wait_for_selector('#op-e', timeout=8000); sjekk('?registrer åpner «Opprett konto»', await p.locator('text=Prøv ViaVet gratis i 30 dager').count() == 1)
        await p.fill('#op-e', 'ny@eksempel.no'); await p.fill('#op-p', 'kort'); await p.click('#op-b')
        sjekk('for kort passord stoppes', 'minst 10 tegn' in await p.inner_text('#login-err'))
        sjekk('ingen konto laget med for kort passord', not any(x[1].endswith('/signup') for x in LOGG))
        await p.fill('#op-p', 'et-langt-passord-123'); await p.click('#op-b')
        await p.wait_for_selector('#rg-navn', timeout=8000)
        sjekk('etter ny konto kommer spørreskjemaet, steg 1', await p.locator('text=Steg 1 av 2').count() == 1)
        sjekk('adressefeltet er ryddet', '?registrer' not in p.url)
        await p.click('text=Neste'); sjekk('navn kreves', 'navnet ditt' in await p.inner_text('#login-err'))
        await p.fill('#rg-navn', 'Kari Nordmann'); await p.click('text=Neste'); sjekk('praksis kreves', 'praksisen' in await p.inner_text('#login-err'))
        await p.fill('#rg-praksis', 'Kari Vet'); await p.fill('#rg-mobil', '99999999'); await p.click('text=Neste')
        await p.wait_for_selector('text=Steg 2 av 2')
        sjekk('steg 1 er lagret', ST['registrering'] and ST['registrering']['steg'] == 2 and ST['registrering']['data']['praksis'] == 'Kari Vet', ST['registrering'])
        await p.click('label:has-text("Storfe")'); await p.click('label:has-text("Sau")'); await p.click('label:has-text("Ja, 2–4 veterinærer")'); await p.click('label:has-text("Duett")')
        await p.click('text=Tilbake'); await p.wait_for_selector('#rg-navn')
        sjekk('tilbake beholder svarene', await p.input_value('#rg-praksis') == 'Kari Vet')
        await p.click('text=Neste'); await p.wait_for_selector('text=Steg 2 av 2')
        sjekk('svarene i steg 2 er beholdt', await p.is_checked('input[value="Storfe"]') and await p.is_checked('input[value="Duett"]'))
        await p.click('#rg-b'); await p.wait_for_timeout(1500)
        f = ST.get('fullfort') or {}
        sjekk('praksisen opprettes med svarene', f.get('navn') == 'Kari Nordmann' and f.get('dyr') == ['Storfe', 'Sau'] and f.get('vaktlag') == 'Ja, 2–4 veterinærer' and f.get('mobil') == '99999999', f)
        sjekk('veterinæren går videre til journalpassordet, ikke til to-trinns', await p.locator('#login-body').inner_text() != '' and await p.locator('text=Sett opp to-trinns').count() == 0 and await p.locator('text=ournalpassord').count() > 0, (await p.inner_text('#login-body'))[:200])
        sjekk('ingen feil i konsollen (registrering)', not p.errs, p.errs); await c.close()

        # 2. Ny konto som avbrøt: fortsetter der den slapp
        nullstill(registrering=dict(data=dict(navn='Kari', praksis='Kari Vet'), steg=2)); c, p = await side(b, '?registrer=1')
        await p.fill('#op-e', 'ny@eksempel.no'); await p.fill('#op-p', 'et-langt-passord-123'); await p.click('#op-b')
        await p.wait_for_selector('text=Steg 2 av 2', timeout=8000); sjekk('påbegynt registrering fortsetter på steg 2', True); await c.close()

        # 3. Konto finnes fra før
        nullstill(signup='finnes'); c, p = await side(b, '?registrer=1')
        await p.fill('#op-e', 'ny@eksempel.no'); await p.fill('#op-p', 'et-langt-passord-123'); await p.click('#op-b'); await p.wait_for_timeout(800)
        sjekk('konto finnes fra før: tydelig melding', 'finnes allerede en konto' in await p.inner_text('#login-err'), await p.inner_text('#login-err')); await c.close()

        # 4. Innlogging har lenke til registrering
        nullstill(); c, p = await side(b, '')
        await p.wait_for_selector('#li-e', timeout=8000); await p.click('text=Prøv ViaVet gratis')
        sjekk('innloggingen har lenke til registrering', await p.locator('#op-e').count() == 1); await c.close()

        # 5. Selvregistrert praksis uten to-trinns: appen åpnes med «Sikre kontoen» (kontorbruker, så journalpassord ikke trengs i testen)
        nullstill(rolle='fakturering'); ST['medlem'] = dict(user_id=UID, praksis_id=PID, rolle='fakturering', navn='Kari', eier=True, aktiv=True, testbruker=False)
        ST['praksis'] = dict(id=PID, navn='Kari Vet', live=True, status='aktiv'); c, p = await side(b, '')
        await p.fill('#li-e', 'ny@eksempel.no'); await p.fill('#li-p', 'et-langt-passord-123'); await p.click('#li-b')
        await p.wait_for_selector('.sikrebar', timeout=8000)
        sjekk('appen åpnes uten to-trinns, med banner', await p.locator('.sikrebar >> text=Sikre kontoen').count() >= 1 and not await p.locator('#login').is_visible())
        await p.evaluate('lastNedKopi()'); await p.wait_for_timeout(300)
        sjekk('nedlasting av alle data krever to-trinns', await p.locator('#modal >> text=Slå på to-trinns innlogging først').count() == 1)
        await p.click('#modal >> text=Sikre kontoen'); await p.wait_for_selector('text=Sett opp to-trinns innlogging', timeout=5000)
        sjekk('«Sikre kontoen» åpner oppsettet', True)
        await p.click('text=Ikke nå'); await p.wait_for_timeout(300)
        sjekk('«Ikke nå» går tilbake til appen, banneret står', not await p.locator('#login').is_visible() and await p.locator('.sikrebar').count() == 1)
        sjekk('ingen feil i konsollen (sikre kontoen)', not p.errs, p.errs); await c.close()

        # 6. Praksis som ikke er selvregistrert: to-trinns kreves som før
        nullstill(valgfritt=False, rolle='fakturering'); ST['medlem'] = dict(user_id=UID, praksis_id=PID, rolle='fakturering', navn='Ola', eier=False, aktiv=True, testbruker=False)
        ST['praksis'] = dict(id=PID, navn='Ola Vet', live=True, status='aktiv'); c, p = await side(b, '')
        await p.fill('#li-e', 'ny@eksempel.no'); await p.fill('#li-p', 'et-langt-passord-123'); await p.click('#li-b')
        await p.wait_for_selector('text=Sett opp to-trinns innlogging', timeout=8000)
        sjekk('vanlig praksis: to-trinns kreves, ingen «Ikke nå»', await p.locator('text=Ikke nå').count() == 0); await c.close()

        # 7. Før registrering_v1.sql er kjørt: som før
        nullstill(); c, p = await side(b, '')
        await c.unroute('**://*.supabase.co/**')
        async def gammel(r):
            if '/rpc/min_tilgang' in r.request.url: return await r.fulfill(status=404, headers={'access-control-allow-origin': '*', 'content-type': 'application/json'}, body=json.dumps(dict(code='PGRST202', message='could not find the function')))
            return await server(r)
        await c.route('**://*.supabase.co/**', gammel)
        await p.fill('#li-e', 'ny@eksempel.no'); await p.fill('#li-p', 'et-langt-passord-123'); await p.click('#li-b')
        await p.wait_for_selector('text=Sett opp to-trinns innlogging', timeout=8000); sjekk('uten den nye databasefunksjonen kreves to-trinns som før', True); await c.close()
        await b.close()
    print('\nAlt i orden' if not FEIL else '\n%d feil' % len(FEIL)); raise SystemExit(1 if FEIL else 0)
asyncio.run(main())
