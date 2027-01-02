"""Confere a leitura de tela contra capturas reais do jogo (pasta dev/)."""
import cv2
import numpy as np
import tbhbot as b

def crop(name):  # mesma área que o bot captura: a janela do jogo, a partir do topo da tela
    return cv2.imread(f"dev/{name}.png")[0:1296, 652:2107]

main, filled, settings = crop("main"), crop("filled"), crop("settings")
for t in ("cube_title", "stash_title", "btn_stash", "btn_cube", "anvil_on"):
    assert b.find(main, t), t
assert not b.find(main, "set_title")
panel = b.find(settings, "set_title"); assert panel
assert [b.is_checked(settings, panel[0] + x, panel[1] + y) for x, y in b.SET_8090] == [True] * 5 + [False] * 4
assert b.is_checked(settings, panel[0] + b.SET_EXCLUDE_UNIQUE[0], panel[1] + b.SET_EXCLUDE_UNIQUE[1])
cube = b.find(main, "cube_title")
at = lambda o: (cube[0] + o[0], cube[1] + o[1])
assert [b.slot_filled(main, *at(s)) for s in b.SLOTS] == [False] * 9
assert [b.slot_filled(filled, *at(s)) for s in b.SLOTS] == [True] * 5 + [False] * 4
assert [b.slot_grade(filled, *at(s)) for s in b.SLOTS[:5]] == ["Comum"] * 5
# filtro: as 32 combinações, montadas com caixas reais marcada e vazia
boxes = [(panel[0] + x, panel[1] + y) for x, y in b.SET_8090]
on = b.patch(settings, *boxes[0], 16).copy()
off = b.patch(settings, panel[0] - 98 + 33 * 5, panel[1] + 418, 16).copy()
for n in range(512):
    img = settings.copy()
    want = [bool(n >> i & 1) for i in range(9)]
    for (x, y), v in zip(boxes, want):
        img[y - 16:y + 16, x - 16:x + 16] = on if v else off
    assert [b.is_checked(img, *p) for p in boxes] == want, want
empty_ex = settings.copy(); x, y = panel[0] + b.SET_EXCLUDE_UNIQUE[0], panel[1] + b.SET_EXCLUDE_UNIQUE[1]
empty_ex[y - 16:y + 16, x - 16:x + 16] = off
assert not b.is_checked(empty_ex, x, y)
# graus: claro, escuro coberto pelo desenho e vermelho nunca podem virar Comum
assert b.slot_grade(main, 560, 450) is None and b.slot_grade(main, 560, 515) is None and b.slot_grade(main, 546, 668) != "Comum"
knob = b.patch(main, *at(b.CUBE_UNIQUE_KNOB_OFF), 6).mean(); assert knob >= 110, knob
assert len(b.find_chests(main)) == 1, b.find_chests(main)
assert len(b.find_chests(filled)) == 1, b.find_chests(filled)
# a trava antes de fundir tem de passar com o cubo preenchido (botão aceso)
b.Game.check_cube(b.Game(None, print), cube, filled)
# os dois balões juntos (imagem enviada pelo jogador): azul primeiro, marrom depois
two = cv2.imread("dev/two_chests.webp")
chests = b.find_chests(two)
assert len(chests) == 2 and chests[0][0] < chests[1][0], chests
for t in ("cube_title", "stash_title", "btn_stash", "btn_cube", "anvil_on"):
    assert b.find(two, t), t
for img in (main, filled, two):
    c = b.find(img, "cube_title")
    assert b.equipment_mode(img, c) and b.synthesis_shown(img, c) and b.single_mode(img, c)
c = b.find(main, "cube_title")
blank = main.copy(); x, y = c[0] + b.CUBE_AUTOFILL[0], c[1] + b.CUBE_AUTOFILL[1]
blank[y - 16:y + 16, x - 90:x + 20] = blank[y, x + 20]
assert not b.equipment_mode(blank, c)
# chave em Contínuo (quadro real): reconhecida, e o resto do cubo continua legível
continuous = cv2.imread("dev/cube_continuous.png"); c = b.find(continuous, "cube_title")
assert not b.single_mode(continuous, c) and b.synthesis_shown(continuous, c) and b.equipment_mode(continuous, c)
# balão com o jogo em inglês
import gear
for name, kind in (("Long Sword", 0), ("Wooden Arrow", 1), ("Chain Mail", 3), ("Copper Ring", 8)):
    assert gear.classify([(100, 50, name), (80, 90, "Rare Grade")], (0, 60)) == ("equip", kind, 2), name
assert gear.classify([(100, 50, "Goblin Leather"), (80, 90, "Common Grade")], (0, 60)) == ("other",)
# cores de cada grau (medidas no filtro e no baú); acima de Imortal nunca é reconhecido
cube_un = cv2.imread("dev/cube_uncommon.png")  # parada real: o desenho cobria os cantos
assert [b.slot_grade(cube_un, x, y) for y in (591, 651, 711) for x in (1151, 1211, 1271)] == ["Incomum"] * 9
cube_co = cv2.imread("dev/cube_common9.png")
assert [b.slot_grade(cube_co, x, y) for y in (549, 609, 669) for x in (1151, 1211, 1271)] == ["Comum"] * 9
inv = cv2.imread("dev/inventory_grades.png")
for point, name in (((548, 822), "Imortal"), ((728, 762), "Imortal"), ((728, 822), "Incomum"), ((608, 762), "Raro")):
    assert b.slot_grade(inv, *point) == name, (point, name, b.slot_grade(inv, *point))
def solid(h, s_, v):
    return cv2.cvtColor(np.full((60, 60, 3), (h, s_, v), np.uint8), cv2.COLOR_HSV2BGR)
for hsv, name in (((0, 0, 40), "Comum"), ((50, 192, 102), "Incomum"), ((106, 195, 115), "Raro"),
                  ((14, 247, 121), "Lendário"), ((0, 185, 105), "Imortal"), ((140, 197, 123), None),
                  ((169, 204, 136), None), ((97, 129, 228), None), ((0, 0, 255), None), ((137, 153, 30), None)):
    assert b.slot_grade(solid(*hsv), 30, 30) == name, (hsv, name, b.slot_grade(solid(*hsv), 30, 30))
# nível: os nove rótulos reais do botão, um embaixo do outro, mais o 65~80 de uma parada real
def level_of(img):
    return b.read_level(img, b.find(img, "cube_title"))
heads = cv2.imread("dev/levels.png")
for i in range(9):
    cube_at = (70 - b.CUBE_LEVEL[0], 18 - b.CUBE_LEVEL[1])
    assert b.read_level(heads[36 * i:36 * i + 36], cube_at) == i, i
assert level_of(cv2.imread("dev/level_6580.png")) == 7
# rótulo entre dois pixels (parada real: 0,93 de semelhança) e os nove deslocados meio pixel
assert b.read_level(cv2.imread("dev/level_half.png"), (70 - b.CUBE_LEVEL[0], 18 - b.CUBE_LEVEL[1])) == 8
for i in range(9):
    for dx, dy in ((0.5, 0), (0, 0.5), (0.5, 0.5)):
        moved = cv2.warpAffine(heads[36 * i:36 * i + 36], np.float32([[1, 0, dx], [0, 1, dy]]), (140, 36),
                               borderMode=cv2.BORDER_REPLICATE)
        assert b.read_level(moved, (70 - b.CUBE_LEVEL[0], 18 - b.CUBE_LEVEL[1])) == i, (i, dx, dy)
assert [level_of(x) for x in (main, filled, two)] == [8, 8, 8]
# filtro: a linha do nível escolhido
g = b.Game(None, print)
assert g.level_boxes() == b.SET_8090
g.level = 0
assert [b.is_checked(settings, panel[0] + x, panel[1] + y) for x, y in g.level_boxes()][:4] == [True, False, False, False]
# baús da peste: os quatro balões juntos, sem repetir nenhum
plague = b.find_chests(cv2.imread("dev/plague_chests.png"))
assert sorted(x // 96 for x, *_ in plague) == [0, 1, 2, 3], plague
# quantidade pelas bolinhas: capturas reais, e de 0 a 20 pintadas sobre os quatro balões
def amounts(img):
    return {name: b.chest_amount(img, x, y, name) for x, y, name in b.find_chests(img)}
for file, want in (("plague_chests.png", {"chest_stage_plague": 14, "chest_plague": 14, "chest_stage": 2, "chest": 2}),
                   ("chest_dots.png", {"chest_stage": 1, "chest": 2}), ("chest_full.png", {"chest_stage": 18, "chest": 20}),
                   ("main.png", {"chest": 1}), ("inventory_grades.png", {"chest": 19}),
                   ("two_chests.webp", {"chest_stage": 2, "chest": 2})):
    assert amounts(cv2.imread("dev/" + file)) == want, (file, amounts(cv2.imread("dev/" + file)))
balloons = cv2.imread("dev/plague_chests.png")
def painted(x, y, name, marks):
    img = balloons.copy()
    x, y = x + b.CHESTS[name][0], y + b.CHESTS[name][1]
    full = (115, 45, 0) if name == "chest_stage" else (24, 48, 66)
    for i, mark in enumerate(marks):
        left, top = x - 3 + (0, 10, 21, 31, 42)[i % 5], y - 3 + 9 * (i // 5)
        img[top:top + 6, left:left + 6] = ((215, 215, 215), full, (240, 25, 157))[mark]
    return img
for x, y, name in plague:
    for n in range(21):
        img = painted(x, y, name, [(n > i) + (n > 10 + i) for i in range(10)])
        for shade in (1, 0.5):  # cursor em cima escurece o balão
            dark = (img * shade).astype(np.uint8)
            for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1)):
                assert b.chest_amount(dark, x + dx, y + dy, name) == (n or None), (name, n, shade, dx, dy)
        assert n == 0 or amounts(img)[name] == n, (name, n)  # as bolinhas não atrapalham achar o balão
    for marks in ([0, 1] + [0] * 8, [2] + [0] * 9, [1, 2] + [1] * 8):
        assert b.chest_amount(painted(x, y, name, marks), x, y, name) is None, marks
    assert b.chest_amount(balloons[:y + 20], x, y, name) is None  # balão cortado pela borda
# equipamentos: balões reais, abas do baú e linhas do inventário
import gear
ocr = gear.Ocr()
bow = cv2.imread("dev/tooltip_bow.png")
assert gear.identify(ocr, bow, (547, 682)) == ("equip", 0, 3)  # o item apontado, não o equipado ao lado
assert gear.identify(ocr, cv2.imread("dev/tooltip_material.png"), (547, 742)) == ("other",)
assert gear.identify(ocr, cv2.imread("dev/tooltip_boots.png"), (626, 596)) == ("equip", 5, 8)  # título brilhante
assert gear.identify(ocr, np.zeros((400, 400, 3), np.uint8), (200, 200)) == ("unknown",)
tabs_img = cv2.imread("dev/stash_tabs.png")
tabs = gear.stash_tabs(tabs_img, b.find(tabs_img, "stash_title"))
assert [selected for _, selected in tabs] == [True] + [False] * 6, tabs
for name in ("inventory_top", "inventory_scrolled"):
    img = cv2.imread(f"dev/{name}.png")
    cells = b.inventory_cells(img, (543, 934))
    assert len(cells) in (14, 21) and len({y for _, y in cells}) == len(cells) // 7, (name, cells)
assert [y for _, y in b.inventory_cells(cv2.imread("dev/inventory_top.png"), (543, 934))[::7]] == [681, 741, 801]
assert [p for p in b.inventory_cells(cv2.imread("dev/inventory_end.png"), (543, 934)) if b.is_plus(cv2.imread("dev/inventory_end.png"), *p)]
# configurações: voltam como foram salvas; arquivo estragado ou valor absurdo cai no padrão
import json, os, tempfile, tkinter as tk
b.CONFIG = "dev/test_config.json"
if os.path.exists(b.CONFIG):
    os.remove(b.CONFIG)
root = tk.Tk(); root.withdraw()
app = b.App(root)
app.minutes.set("25"); app.choose(3); app.choose_level(5); app.materials.set(False); app.gear.set(True)
app.pick("editing", 2); app.flip(0, 1); app.flip(1, 7); app.count_tabs(-3)
root.destroy()
root = tk.Tk(); root.withdraw()
again = b.App(root)
assert (again.minutes.get(), again.top, again.level, again.gear_count) == ("25", 3, 5, 4)
assert not again.materials.get() and again.gear.get() and again.active_rules() == {2: ({1}, {7})}
root.destroy()
for text in ("{quebrado", "[1]", json.dumps({"top": 99, "level": True, "gear": "sim", "minutes": 5,
                                              "rules": {"9": [[0], [0]], "1": [[50], []], "2": "x"}})):
    with open(b.CONFIG, "w", encoding="utf-8") as f:
        f.write(text)
    s = b.load_settings(b.CONFIG)
    assert (s["top"], s["level"], s["gear"], s["minutes"], s["rules"]) == (2, 8, False, "10", {}), s
    assert s["problem"] and not s["synthesis"], s
# uma regra estragada: as outras voltam, a síntese fica desligada e o arquivo original fica em .bak
broken = json.dumps({"synthesis": True, "gear": True, "rules": {"1": [[0], []], "2": [[99], []]}})
with open(b.CONFIG, "w", encoding="utf-8-sig") as f:
    f.write(broken)
root = tk.Tk(); root.withdraw()
app = b.App(root)
assert not app.synthesis.get() and app.gear.get() and app.active_rules() == {1: ({0}, set())}
root.destroy()
with open(b.CONFIG + ".bak", encoding="utf-8-sig") as f:
    assert f.read() == broken
# cópia antiga nunca é sobrescrita, e o que o programa grava ele mesmo aceita de volta
for text in ("{}", '{"Synthesis": false}', "[" * 100000):
    with open(b.CONFIG, "w") as f:
        f.write(text)
    s = b.load_settings(b.CONFIG)
    assert s["problem"] and not s["synthesis"], text[:20]
root = tk.Tk(); root.withdraw()
app = b.App(root)
app.minutes.set("10.000000000")
root.destroy()
assert not b.load_settings(b.CONFIG)["problem"]
with open(b.CONFIG + ".bak", encoding="utf-8-sig") as f:
    assert f.read() == broken
for name in os.listdir("dev"):
    if name.startswith("test_config.json"):
        os.remove("dev/" + name)
missing = b.load_settings("dev/nao_existe.json")
assert missing["synthesis"] and not missing["problem"]
if os.path.exists(b.CONFIG):
    os.remove(b.CONFIG)
hero = cv2.imread("dev/stash_tabs.png")
assert b.inventory_shown(hero, b.find(hero, "btn_stash"))
# inventário todo ocupado (parada real): as linhas saem dos vãos, não dos espaços vazios
full = cv2.imread("dev/inventory_full.png")
cells = b.inventory_cells(full, b.find(full, "btn_stash"))
assert len(cells) >= 14 and all(b.slot_filled(full, *p) for p in cells[:14]), cells
# os dois primeiros têm os quadrados de decoração na borda: podem sair como desconhecidos (aí o balão é lido)
assert [b.slot_grade(full, *p) for p in cells[9:14]] == ["Raro"] * 5
assert all(b.slot_grade(full, *p) in (None, "Lendário") for p in cells[7:9])
# borda ilegível: a cor ainda separa o que está abaixo do grau marcado (Raro e Incomum) do que não está
assert [b.border_below(full, *p, 3) for p in cells[:19]] == [False] * 9 + [True] * 10
assert not any(b.border_below(full, *p, 2) for p in cells[:18]) and b.border_below(full, *cells[18], 2)
assert not any(b.border_below(solid(h, 190, 150), 30, 30, 5) for h in (140, 169))  # Arcano e Além
# número do balão equipado logo abaixo do título (parada real) não vira título
assert gear.classify([(310, 404, "2,10"), (529, 398, "Arco Eterno"), (508, 440, "Grau Lendário")], (727, 615)) == ("equip", 0, 3)
assert gear.classify([(728, 376, "Explorador"), (744, 422, "Virote Dimensional"), (707, 465, "Grau Raro")], (547, 735)) == ("equip", 1, 2)
# idiomas: mesmos campos nas duas línguas, e o botão troca a janela e grava a escolha
import re
import lang
holes = lambda s: sorted(re.findall(r"\{\w+\}", s))
assert all(holes(k) == holes(v) and ("mouse" in k) == ("mouse" in v.lower()) for k, v in lang.EN.items())
b.CONFIG = os.path.join(tempfile.mkdtemp(), "c.json")
b.LOG = b.CONFIG + ".log"
root = tk.Tk(); root.withdraw()
app = b.App(root)
app.set_language("en")
root.update()
# o aviso de destruição sai inteiro em inglês
asked = []
b.messagebox.askyesno = lambda title, text, **_: asked.append((title, text))
app.top, app.level = 4, 8
app.synthesis.set(True), app.dry.set(False), app.gear.set(False)
app.refresh()
assert app.hint.cget("text") == "Warning: this will destroy items Legendary and Immortal.", app.hint.cget("text")
app.toggle()
assert asked and "up to Immortal" in asked[0][1] and "não" not in asked[0][1], asked
assert app.button.cget("text") == "START  (ESC)" and app.tabs["Funções"][0].cget("text") == "Functions"
assert b.load_settings(b.CONFIG)["language"] == "en" and not b.load_settings(b.CONFIG)["problem"]
app.set_language("pt")
root.update()
assert app.button.cget("text") == "LIGAR  (ESC)"
# letras coloridas que o OCR perdia (paradas reais): título laranja, material com título dourado, grau vermelho
import gear
ocr = gear.Ocr()
def told(name, cursor):
    return gear.identify(ocr, cv2.copyMakeBorder(cv2.imread(f"dev/tt_{name}.png"), 0, 0, 0, 0, cv2.BORDER_CONSTANT), cursor)
boots = cv2.imread("dev/tooltip_boots.png")  # o cursor não para sempre no mesmo ponto do item
assert [gear.identify(ocr, boots, p) for p in ((596, 566), (596, 626), (602, 602))] == [("equip", 5, 8)] * 3
assert told("cetro", (10, 290)) == ("equip", 0, 4)
assert told("reliquia", (350, 420)) == ("other",)
assert told("machado", (300, 400)) == ("equip", 0, 3)
cosmic = cv2.resize(cv2.imread("dev/cosmic_tile.png")[2:-2, 2:-2], (54, 54), interpolation=cv2.INTER_NEAREST)
assert not any(b.border_below(cosmic, 27, 27, g) for g in range(1, 6))  # escuro, mas não é grau baixo
print("OK")
