"""Test de bout en bout : un hôte et une télécommande dans Chrome, relais MQTT local."""
import struct, math, wave, io, sys, time
from playwright.sync_api import sync_playwright

BASE = "http://localhost:8080/?broker=ws://localhost:1884"
CDN = {}
errors = []

def serve(body):
    return lambda route: route.fulfill(status=200, content_type="text/javascript", body=body)

def wire(page, tag):
    page.on("pageerror", lambda e: errors.append(f"{tag}: {e}"))
    page.on("console", lambda m: errors.append(f"{tag} console: {m.text}") if m.type == "error" else None)
    for src, dst in CDN.items():
        page.route(src, serve(dst))

def wav_bytes():
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
        w.writeframes(b"".join(struct.pack("<h", int(12000 * math.sin(i * 0.2))) for i in range(6000)))
    return buf.getvalue()

def check(label, cond):
    print(("OK   " if cond else "FAIL ") + label)
    if not cond: errors.append("FAIL " + label)

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox", "--no-proxy-server"])
    phone = dict(viewport={"width": 390, "height": 800}, has_touch=True, is_mobile=True)
    host = browser.new_context(**phone).new_page(); wire(host, "host")
    host.goto(BASE)
    host.click("#goHost")
    host.wait_for_selector("#hostGrid .pad")
    check("6 pads intégrés + 2 de la bibliothèque", host.locator("#hostGrid .pad").count() == 8)
    host.wait_for_function("document.querySelector('#hostChip').classList.contains('ok')", timeout=8000)
    check("hôte connecté au relais", True)
    room = host.evaluate("window.__pp.room")
    check("code de salle à 5 caractères", len(room) == 5)

    check("nom de pad tiré du nom de fichier", host.locator("#hostGrid .pad").nth(6).inner_text() == "Été test"
          and host.locator("#hostGrid .pad").nth(7).inner_text() == "Second son")
    host.locator("#hostGrid .pad").nth(6).click()
    host.wait_for_function("window.__pp.stats.played === 1")
    check("son de bibliothèque joué", True)
    host.evaluate("window.__pp.stats.played = 0")

    # lecture locale
    host.locator("#hostGrid .pad").nth(2).click()
    host.wait_for_function("window.__pp.stats.played === 1")
    check("appui local -> son joué", True)

    # import d'un fichier audio
    host.set_input_files("#fileIn", {"name": "Mon jingle.wav", "mimeType": "audio/wav", "buffer": wav_bytes()})
    host.wait_for_function("window.__pp.pads.length === 9")
    check("import d'un .wav -> 7e pad", host.locator("#hostGrid .pad").nth(8).inner_text() == "Mon jingle")

    # panneau d'invitation
    host.click("#inviteBtn")
    check("QR code affiché", host.locator(".qr svg").count() == 1)
    check("lien d'invitation", f"?room={room}" in host.locator(".link").inner_text())
    host.click("text=Fermer")

    # télécommande via le lien
    remote = browser.new_context(**phone).new_page(); wire(remote, "remote")
    remote.goto(f"{BASE}&room={room}")
    remote.wait_for_function("window.__pp.remotePads.length === 9", timeout=8000)
    check("télécommande reçoit les 7 pads", remote.locator("#remoteGrid .pad").count() == 9)
    remote.wait_for_function("document.querySelector('#remoteChip').classList.contains('ok')")
    check("télécommande voit l'hôte en ligne", True)
    remote.locator("#remoteGrid .pad").nth(8).click()
    host.wait_for_function("window.__pp.stats.remote === 1 && window.__pp.stats.played === 2", timeout=5000)
    check("appui distant -> son joué chez l'hôte", True)
    check("activité affichée", "Mon jingle" in host.locator("#activity").inner_text())
    host.wait_for_function("document.querySelector('#hostChip').textContent.includes('1 télécommande')", timeout=5000)
    check("compteur de télécommandes", True)

    # anti-spam de la télécommande (250 ms par pad)
    pad = remote.locator("#remoteGrid .pad").nth(0)
    pad.click(); pad.click(no_wait_after=True)
    time.sleep(0.6)
    check("double appui rapide filtré", host.evaluate("window.__pp.stats.remote") == 2)

    # renommage propagé
    host.click("#editBtn"); host.locator("#hostGrid .pad").nth(0).click()
    host.fill(".sheet input.field", "Pouet"); host.click("text=Enregistrer"); host.click("#editBtn")
    remote.wait_for_function("window.__pp.remotePads[0].name === 'Pouet'", timeout=5000)
    check("renommage visible sur la télécommande", True)

    # télécommandes désactivées
    host.click("#inviteBtn"); host.locator(".switch input").uncheck(); host.click("text=Fermer")
    time.sleep(0.4); remote.locator("#remoteGrid .pad").nth(1).click(); time.sleep(0.6)
    check("télécommandes désactivées -> ignoré", host.evaluate("window.__pp.stats.remote") == 2)

    # persistance après rechargement
    host.reload(); host.click("#goHost"); host.wait_for_selector("#hostGrid .pad")
    check("pads conservés après rechargement", host.locator("#hostGrid .pad").count() == 9
          and host.locator("#hostGrid .pad").nth(0).inner_text() == "Pouet")
    check("même code de salle après rechargement", host.evaluate("window.__pp.room") == room)
    host.locator("#hostGrid .pad").nth(8).click()
    host.wait_for_function("window.__pp.stats.played === 1")
    check("fichier importé rejouable après rechargement", True)

    # hôte fermé -> la télécommande le voit
    host.close()
    remote.wait_for_function("document.querySelector('#remoteChip').textContent.includes('Hôte absent')", timeout=8000)
    check("hôte parti -> « Hôte absent »", True)

    shot = browser.new_context(**phone, device_scale_factor=2).new_page(); wire(shot, "shot")
    shot.goto(BASE); shot.click("#goHost"); shot.wait_for_selector("#hostGrid .pad"); time.sleep(0.5)
    shot.screenshot(path=sys.argv[1] + "/host.png")
    shot.click("#inviteBtn"); time.sleep(0.3); shot.screenshot(path=sys.argv[1] + "/invite.png")
    browser.close()

print("\nErreurs:", errors or "aucune")
sys.exit(1 if errors else 0)
