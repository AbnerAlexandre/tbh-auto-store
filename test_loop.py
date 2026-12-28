"""Sem jogo: falha não encerra o temporizador, filtro é ajustado uma vez e só sobe quando há sobra."""
import threading
import numpy as np
import tbhbot as b

b.LOG = "dev/test.log"; b.ERROR_SHOT = "dev/test_err.png"
original_cycle = b.Game.cycle
calls, lines = [], []
def cycle(self, top, dry):
    calls.append(top)
    if len(calls) == 1: raise b.Abort("teste")
    if len(calls) == 2: raise ValueError("teste")
    self.stop.set(); raise b.Stop
b.Game.cycle = cycle
b.Game.sleep = lambda self, s: None
b.Game.grab = lambda self: (_ for _ in ()).throw(b.Abort("sem jogo"))
class Fake:
    log = staticmethod(lines.append)
b.App.run(Fake(), b.Game(threading.Event(), lines.append), 40, 2, False)
assert len(calls) == 3 and lines[-1] == "Desligado", lines

def fake_game(stock):
    """Cubo de mentira: o preenchimento entrega o menor grau marcado que tiver item."""
    g = b.Game(threading.Event(), lambda m: None)
    cube, state = (0, 0), {"slots": [], "filter": None, "saves": 0, "crafts": []}
    def click(point, right=False, wait=0):
        if point == g.at(cube, b.CUBE_AUTOFILL):
            grade = next((n for n, on in zip(b.GRADES, state["filter"]) if on and stock.get(n)), None)
            state["slots"] = [grade] * min(9, stock.get(grade, 0))
        elif point == g.at(cube, b.CUBE_CRAFT):
            stock[state["slots"][0]] -= 9; state["crafts"].append(state["slots"][0]); state["slots"] = ["?"]
        else:
            state["slots"] = []
    def set_grades(c, wanted):
        state["filter"] = list(wanted); state["saves"] += 1
    def filled(c):
        if state["slots"] == ["?"]:
            return None, [g.at(cube, b.MIDDLE)]
        return None, [g.at(cube, s) for s in b.SLOTS[:len(state["slots"])]]
    g.click, g.set_grades, g.filled, g.check_cube = click, set_grades, filled, lambda *a: None
    g.open_settings, g.close_settings = lambda c: None, lambda p: None
    g.left_level = lambda c, img: state.get("jumped", False)
    g.select_level = lambda c: state.update(reselected=True, jumped=False)
    g.read_settings = lambda p: (state["filter"], True)
    b.slot_grade = lambda img, x, y: state["slots"][0]
    return g, cube, state

g, cube, st = fake_game({"Comum": 27, "Raro": 9, "Lendário": 90})
g.synthesize(cube, 2, False); g.synthesize(cube, 2, False)
assert st["crafts"] == ["Comum"] * 3 + ["Raro"] and st["saves"] == 1, st  # nunca passa de Raro, filtro 1 vez
g, cube, st = fake_game({"Comum": 5, "Incomum": 9, "Lendário": 9})
g.synthesize(cube, 2, False)
assert st["crafts"] == ["Incomum"] and st["saves"] == 2, st  # sobra de Comum: desmarca e sobe
# jogo pulou de nível: devolve e encerra sem fundir nem dar erro
g, cube, st = fake_game({"Incomum": 9})
st["jumped"] = True
g.synthesize(cube, 3, False)
assert st["crafts"] == [] and st["reselected"], st  # volta ao nível escolhido
# sobra em vários graus: sobe um por um até o escolhido
g, cube, st = fake_game({"Comum": 5, "Incomum": 20, "Raro": 3, "Lendário": 9, "Imortal": 9})
g.synthesize(cube, 3, False)
assert st["crafts"] == ["Incomum", "Incomum", "Lendário"], st
g, cube, st = fake_game({"Comum": 18})
g.synthesize(cube, 2, True)
assert st["crafts"] == [], st  # simulação não funde

# incompleto e de cor desconhecida: devolve sem erro
g, cube, st = fake_game({"Comum": 4})
b.slot_grade = lambda img, x, y: None
g.synthesize(cube, 3, False)
assert st["crafts"] == [] and st["slots"] == [], st

# janela já aberta e não reconhecida: o 1º clique fecha, o 2º reabre
g = b.Game(threading.Event(), print)
g.sleep = lambda s: None
g.grab = lambda: None
g.until = lambda check, seconds=4.0: check()
ui = {"open": True, "clicks": 0}
def toggle(point, right=False, wait=0):
    ui["open"] = not ui["open"]; ui["clicks"] += 1
g.click = toggle
b.find = lambda img, name: (1, 1) if name.startswith("btn") or (ui["open"] and ui["clicks"]) else None
assert g.window("stash_title", "btn_stash") == (1, 1) and ui["clicks"] == 2, ui

# baú que não dá para clicar não derruba o ciclo
def blocked(point, right=False, wait=0):
    raise b.Abort("outra janela está na frente do jogo")
g.click, b.find_chests = blocked, lambda img: [(5, 5)]
g.open_chests()
assert g.chests == 0

# baús que caem durante a fusão: repete até não sobrar; simulação faz uma volta só
g = b.Game(threading.Event(), lambda m: None)
runs, pending = [], [True, True, False]
g.open_chests = g.ensure_hero = g.store_materials = lambda: None
g.prepare_cube, g.grab = lambda: None, lambda: None
def fuse(cube, top, dry):
    runs.append(top); g.fusions += 1
g.synthesize = fuse
b.find_chests = lambda img: pending.pop(0)
g.work(2, False)
assert len(runs) == 3, runs
runs.clear(); g.work(2, True)
assert len(runs) == 1
runs.clear(); b.find_chests = lambda img: True; g.work(2, False)
assert len(runs) == 10  # teto
runs.clear(); g.synthesize = lambda cube, top, dry: runs.append(top); g.work(2, False)
assert len(runs) == 1  # nada fundido: não repete

# Lv1~10 não tem Imortal: o filtro nem tenta marcar
g, cube, st = fake_game({})
g.level = 0
g.synthesize(cube, 4, False)
assert st["filter"] == [True] * 4 + [False] * 5, st

# com itens no cubo nunca clica na lista de níveis (o item cairia no botão de produzir)
g = b.Game(threading.Event(), lambda m: None)
clicks = []
g.grab, g.click, g.filled = lambda: None, lambda *a, **k: clicks.append(a), lambda c: (None, [(1, 1)])
b.read_level = lambda img, cube: 0
try:
    g.select_level((0, 0)); raise SystemExit("deveria abortar")
except b.Abort:
    assert not clicks, clicks

# materiais e síntese são opcionais; baús sempre
for materials, synthesis, want in ((False, True, ["baus", "cubo"]), (True, False, ["baus", "mat"]), (False, False, ["baus"])):
    g = b.Game(threading.Event(), lambda m: None)
    done = []
    g.materials, g.synthesis = materials, synthesis
    g.open_chests, g.ensure_hero = lambda: done.append("baus"), lambda: None
    g.store_materials = lambda: done.append("mat")
    g.prepare_cube, g.synthesize = lambda: None, lambda *a: done.append("cubo")
    b.find_chests = lambda img: []
    g.grab = lambda: None
    g.work(2, False)
    assert done == want, (materials, synthesis, done)

# sem permissão não aperta Tab; com permissão aperta até a HERO aparecer
g = b.Game(threading.Event(), lambda m: None)
g.sleep, g.grab, g.hwnd = lambda s: None, lambda: None, 7
g.until = lambda check, seconds=4.0: check()
tabs = []
b.tap = tabs.append
b.win32api = type("A", (), {"keybd_event": staticmethod(lambda *a: None)})
b.win32gui = type("W", (), {"error": OSError, "SetForegroundWindow": staticmethod(lambda h: None),
                            "GetForegroundWindow": staticmethod(lambda: 7)})
b.find = lambda img, name: (1, 1) if b.win32con.VK_TAB in tabs else None
g.may_show = False
try:
    g.ensure_hero(); raise SystemExit("deveria abortar")
except b.Abort:
    assert not tabs
g.may_show = True
g.ensure_hero()
assert tabs.count(b.win32con.VK_TAB) == 1, tabs

g = b.Game(threading.Event(), print)
g.sleep = lambda s: None
frames = iter([0, 1, 1])
b.find = lambda img, name: (0, 0)
b.is_checked = lambda img, x, y: bool(img)
g.grab = lambda: next(frames)
assert g.read_settings((0, 0)) == ([True] * 9, True)
print("OK")
