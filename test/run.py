"""Test de bout en bout : un hôte et une télécommande dans Chrome, relais MQTT local."""
import struct, math, wave, io, sys, time
from playwright.sync_api import sync_playwright

BASE = "http://localhost:8080/?broker=ws://localhost:1884"
CDN = {}
import json, os
N = len(json.load(open(os.path.join(os.path.dirname(__file__), "..", "dist", "sons", "index.json"))))  # sons de la bibliothèque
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
    check("pads = sons de la bibliothèque, sans sons de base", N >= 3 and host.locator("#hostGrid .pad").count() == N)
    host.wait_for_function("document.querySelector('#hostChip').classList.contains('ok')", timeout=8000)
    check("hôte connecté au relais", True)
    room = host.evaluate("window.__pp.room")
    check("code de salle à 5 caractères", len(room) == 5)

    # lecture locale
    host.locator("#hostGrid .pad").nth(2).click()
    host.wait_for_function("window.__pp.stats.played === 1")
    check("appui local -> son joué", True)

    # import d'un fichier audio
    host.set_input_files("#fileIn", {"name": "Mon jingle.wav", "mimeType": "audio/wav", "buffer": wav_bytes()})
    host.wait_for_function(f"window.__pp.pads.length === {N + 1}")
    check("import d'un .wav -> nouveau pad", host.locator("#hostGrid .pad").nth(N).inner_text() == "Mon jingle")

    # panneau d'invitation
    host.click("#inviteBtn")
    check("QR code affiché", host.locator(".qr svg").count() == 1)
    check("lien d'invitation", f"?room={room}" in host.locator(".link").inner_text())
    host.click("text=Fermer")

    # télécommande via le lien
    remote = browser.new_context(**phone).new_page(); wire(remote, "remote")
    remote.goto(f"{BASE}&room={room}")
    remote.wait_for_function(f"window.__pp.remotePads.length === {N + 1}", timeout=8000)
    check("télécommande reçoit tous les pads", remote.locator("#remoteGrid .pad").count() == N + 1)
    remote.wait_for_function("document.querySelector('#remoteChip').classList.contains('ok')")
    check("télécommande voit l'hôte en ligne", True)
    remote.locator("#remoteGrid .pad").nth(N).click()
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
    host.click("#inviteBtn"); host.locator(".sheet .switch input").uncheck(); host.click("text=Fermer")
    time.sleep(0.4); remote.locator("#remoteGrid .pad").nth(1).click(); time.sleep(0.6)
    check("télécommandes désactivées -> ignoré", host.evaluate("window.__pp.stats.remote") == 2)

    # persistance après rechargement
    host.reload(); host.click("#goHost"); host.wait_for_selector("#hostGrid .pad")
    check("pads conservés après rechargement", host.locator("#hostGrid .pad").count() == N + 1
          and host.locator("#hostGrid .pad").nth(0).inner_text() == "Pouet")
    check("même code de salle après rechargement", host.evaluate("window.__pp.room") == room)
    host.locator("#hostGrid .pad").nth(N).click()
    host.wait_for_function("window.__pp.stats.played === 1")
    check("fichier importé rejouable après rechargement", True)

    # quiz : deux joueurs, premier arrivé premier servi
    host.click('#hostTabs [data-v="quiz"]'); host.check("#quizOn")
    remote.wait_for_selector("#buzzView .teamPick")
    remote.click("text=Équipe Ketchup")
    p2 = browser.new_context(**phone).new_page(); wire(p2, "joueur2")
    p2.goto(f"{BASE}&room={room}"); p2.wait_for_selector("#buzzView .teamPick"); p2.fill("#buzzName", "Léa"); p2.click("text=Équipe Mayo")
    played = host.evaluate("window.__pp.stats.played")
    p2.click("#buzzView .buzzer")
    host.wait_for_function("window.__pp.stats.buzz === 1 && window.__pp.quiz.locked")
    check("buzz Mayo -> son joué et buzzers bloqués", host.evaluate("window.__pp.stats.played") == played + 1
          and host.evaluate("window.__pp.quiz.winner.t") == "m")
    check("hôte affiche le prénom et l'équipe", "Mayo" in host.locator("#quizStatus").inner_text() and "Léa" in host.locator("#quizStatus").inner_text())
    remote.wait_for_function("document.querySelector('#buzzView .buzzer.off')")
    check("l'autre joueur voit qui a buzzé", "Léa (Mayo) a buzzé" in remote.locator("#buzzView .buzzMsg").inner_text())
    check("le gagnant voit qu'il a la main", "Tu as la main" in p2.locator("#buzzView .buzzMsg").inner_text())
    remote.click("#buzzView .buzzer"); time.sleep(0.5)
    check("buzz tardif ignoré", host.evaluate("window.__pp.stats.buzz") == 1)
    host.click('[data-s="m"][data-d="1"]'); host.click("#rearmBtn")
    remote.wait_for_function("!document.querySelector('#buzzView .buzzer.off')")
    check("score transmis aux joueurs", "Mayo 1" in remote.locator("#buzzView .scoreline").inner_text())
    remote.click("#buzzView .buzzer")
    host.wait_for_function("window.__pp.stats.buzz === 2 && window.__pp.quiz.winner.t === 'k'")
    check("après réarmement, Ketchup peut buzzer", True)
    remote.click('#remoteTabs [data-v="pads"]')
    check("les pads restent accessibles pendant le quiz", remote.locator("#remoteGrid .pad").count() == N + 1)
    host.uncheck("#quizOn")
    p2.wait_for_function("document.querySelector('#buzzView').hidden")
    check("quiz coupé -> retour aux pads", True)
    p2.close()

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
