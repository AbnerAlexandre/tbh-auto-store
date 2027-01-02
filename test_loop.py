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
assert st["crafts"] == [] and st["saves"] == 1 and st["slots"] == [], st  # incompleto: acabou, o filtro não muda
# jogo pulou de nível: devolve e encerra sem fundir nem dar erro
g, cube, st = fake_game({"Incomum": 9})
st["jumped"] = True
g.synthesize(cube, 3, False)
assert st["crafts"] == [] and st["reselected"], st  # volta ao nível escolhido
# um a um até o preenchimento vir faltando item
g, cube, st = fake_game({"Incomum": 20, "Raro": 9})
g.synthesize(cube, 3, False)
assert st["crafts"] == ["Incomum", "Incomum"] and st["saves"] == 1, st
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
find_chests, chest_amount = b.find_chests, b.chest_amount
g.grab = lambda: np.zeros((9, 9, 3), np.uint8)
g.click, b.find_chests = blocked, lambda img: [(5, 5, "chest")]
g.open_chests()
assert g.chests == 0

# conta os baús pelas bolinhas, não pelos cliques: cada item é um quadro {tipo: quantidade}; o último se repete
def opened(frames, blocked_at=None, error="outra janela está na frente do jogo", covered=False, stop_at=None):
    lines, clicks = [], []
    g = b.Game(threading.Event(), lines.append)
    frames = [{"chest": f} if isinstance(f, int) else f for f in frames]
    g.sleep = g.park = lambda *a: None
    g.covered = lambda x, y: covered
    def grab():
        if g.stop.is_set(): raise b.Stop
        return frames.pop(0) if len(frames) > 1 else frames[0]
    def click(point, right=False, wait=0):
        if len(clicks) == blocked_at: raise b.Abort(error)
        clicks.append(point[2])
        if len(clicks) == stop_at:
            g.stop.set()
            raise b.Stop
    g.grab, g.click = grab, click
    b.find_chests = lambda img: [(5, 5, name) for name in img]
    b.chest_amount = lambda img, x, y, name: img[name]
    try:
        g.open_chests()
    except b.Abort as stopped:
        assert "mouse" in str(stopped)
    except b.Stop:
        assert g.stop.is_set() and len(clicks) == stop_at  # continua desligado e sem clicar de novo
    assert lines.count("Abrindo baú") == 1 and lines.count(f"Baús abertos: {g.chests}") == (g.chests > 0), lines
    return g.chests, clicks
assert opened([20, 20, {}]) == (20, ["chest"])  # um clique abriu todos
assert opened([3, 3, 3, 3, 1, 1, {}]) == (3, ["chest"] * 3)  # a tela atrasou um clique
assert opened([5, 5, {}, 5, 5, 4, 4, {}])[0] == 5  # piscou por um quadro
assert opened([2, 2, 1, 1, 4, 4, {}])[0] == 5  # caíram três no meio
assert opened([3, 3, {"chest": None}, {"chest": None}, {}])[0] == 3  # ilegível no meio
assert opened([{"chest": None}])[0] == 0  # nunca legível: não inventa e para no teto
assert opened([{"chest": 2, "chest_stage": 1}] * 2 + [{"chest": 1, "chest_stage": 1}] * 2 + [{"chest": 1}] * 2 + [{}]) == (
    3, ["chest", "chest_stage", "chest"])
assert opened([6, 6, 6, 6, 2], blocked_at=1)[0] == 4  # o clique falhou, mas o anterior abriu
assert opened([6, 6, 6, 6, 2], blocked_at=1, error="o mouse foi movido durante um clique")[0] == 4
assert opened([9] * 80 + [7]) == (2, ["chest"] * 40)  # só apareceu depois do último clique
both = {"chest_stage": 18, "chest": 20}
for error in ("outra janela está na frente do jogo", "o mouse foi movido durante um clique"):
    assert opened([both, both, {}], blocked_at=0, error=error) == (0, [])  # sumiram sem nenhum clique
assert opened([both, both, {}]) == (18, ["chest_stage"])  # só vale o balão clicado
assert opened([both, both, {}], covered=True) == (0, ["chest_stage"])  # clicou, mas uma janela cobriu tudo
assert opened([6, 6, 4, 4, {}], covered=True)[0] == 2  # o que se viu baixar antes de cobrir continua valendo
assert opened([6, 6, 4], stop_at=1) == (2, ["chest"])  # ESC logo depois do clique
assert opened([6, 6, {}], stop_at=1) == (6, ["chest"])
b.find_chests, b.chest_amount = find_chests, chest_amount

# balão coberto: só vale janela acima do jogo (2); a de trás (3) aparece pelo vazio dele
real = b.win32gui.EnumWindows, b.win32gui.WindowFromPoint, b.win32gui.GetAncestor
g = b.Game(threading.Event(), lambda m: None)
g.hwnd, g.origin = 2, (100, 50)
b.win32gui.EnumWindows = lambda add, extra: [add(hwnd, extra) for hwnd in (1, 2, 3)]
b.win32gui.GetAncestor = lambda hwnd, flag: hwnd
for under, want in ((0, False), (1, True), (2, False), (3, False)):
    b.win32gui.WindowFromPoint = lambda point: under
    assert g.covered(30, 30) == want, under
b.win32gui.WindowFromPoint = lambda point: 1 if point[0] > 140 else 2  # cobre só a metade direita
assert g.covered(30, 30)
b.win32gui.EnumWindows, b.win32gui.WindowFromPoint, b.win32gui.GetAncestor = real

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

# guardar antes protege da síntese; baú cheio de item marcado cancela a fusão desse grau
def gear_game(first, left, fused=(), synthesis=True):
    """`fused`: um item por chamada da síntese que funde, com o que ela devolve (True = parou para guardar)."""
    fused = list(fused)
    g = b.Game(threading.Event(), lambda m: None)
    done = []
    g.gear, g.materials, g.gear_first, g.stashes_checked = True, False, first, True
    g.open_chests = g.ensure_hero = lambda: None
    def store(dry):
        done.append("guarda"); g.pending |= left
    g.store_gear, g.prepare_cube = store, lambda: None
    def fuse(*a):
        done.append("cubo")
        if fused:
            g.fusions += 1
            return fused.pop(0)
    g.synthesize, g.synthesis = fuse, synthesis
    b.find_chests, g.grab = lambda img: [], lambda: None
    g.work(2, False)
    return done
assert gear_game(True, set()) == ["guarda", "cubo"]  # nada fundido: não varre de novo
assert gear_game(True, set(), [None]) == ["guarda", "cubo", "guarda"]  # o que a síntese criou
assert gear_game(True, set(), [True]) == ["guarda", "cubo", "guarda", "cubo"]  # já varreu depois da última fusão
assert gear_game(True, set(), [True, None]) == ["guarda", "cubo", "guarda", "cubo", "guarda"]
assert gear_game(True, {2}) == ["guarda"]  # item marcado ficou: não funde
assert gear_game(True, {-1}) == ["guarda"]  # item ilegível: não funde
assert gear_game(True, {7}) == ["guarda", "cubo"]  # grau acima do que se funde não atrapalha
assert gear_game(True, set(), synthesis=False) == ["guarda"]
assert gear_game(False, {2}) == ["cubo", "guarda"]  # guardar depois: é a única varredura
assert gear_game(False, set(), synthesis=False) == ["guarda"]

# item marcado criado pela síntese que não coube: para de fundir e não varre outra vez
g, done = b.Game(threading.Event(), lambda m: None), []
g.gear, g.materials, g.stashes_checked = True, False, True
g.open_chests = g.ensure_hero = g.prepare_cube = g.grab = lambda: None
def store(dry):
    done.append("guarda"); g.pending |= {2} if g.fusions else set()
def fuse(*a):
    done.append("cubo"); g.fusions += 1
    return True
g.store_gear, g.synthesize = store, fuse
g.work(2, False)
assert done == ["guarda", "cubo", "guarda"], done

# quantidade de baús diferente da informada desliga o bot
g = b.Game(threading.Event(), lambda m: None)
g.gear_count = 3
g.stash_tabs = lambda: ((0, 0), [((0, 0), True)] * 7)
try:
    g.check_stashes(); raise SystemExit("deveria desligar")
except b.Fatal as error:
    assert "7" in str(error)

# percorre o inventário: guarda só o tipo e o grau marcados, e para no baú cheio
def inventory_game(items, used, dry=False, broken={}, rules=None):
    g = b.Game(threading.Event(), lambda m: None)
    state = {"used": used, "sent": []}
    frame = np.full((1200, 1200, 3), 50, np.uint8)
    cells = [(100 + 60 * i, 600) for i in range(len(items))]
    for i, (x, y) in enumerate(cells):
        frame[y - 22:y + 22, x - 22:x + 22] = i * 7 % 255
        frame[y - 10:y + 10, x - 10:x + 10] = 255
    g.grab = lambda: frame
    b.inventory_cells = lambda img, anchor: cells
    b.is_plus = lambda img, x, y: False
    b.find = lambda img, name: (100, 900)
    b.inventory_shown = lambda img, anchor: True
    state["used"] = dict(used) if isinstance(used, dict) else {n: used for n in range(1, 8)}
    def select(number):
        state["tab"] = number
        return (0, 0)
    g.select_tab, g.scroll, g.sleep = select, lambda *a: None, lambda s: None
    g.window, g.park = lambda title, button: (0, 0), lambda point: None
    g.clicked, g.hovered = [], []
    g.click, g.point_at = lambda point, **k: g.clicked.append(point), lambda point: None
    def read(anchor, point):
        g.hovered.append(cells.index(point))
        return items[cells.index(point)]
    g.read_item = read
    g.stash_used = lambda stash: state["used"][state["tab"]]
    def send(point):
        state["sent"].append(cells.index(point)); state["used"][state["tab"]] += 1
        state.setdefault("where", []).append(state["tab"])
        x, y = point
        frame[y - 22:y + 22, x - 22:x + 22] = 50  # o item sai do inventário
    g.send_to_stash = send
    g.until = lambda check, seconds=4.0: check()
    g.gear_rules = rules or {1: ({0}, {2, 3})}
    b.slot_grade = lambda img, x, y: "Raro"
    for name, value in broken.items():
        setattr(b, name, value)
    g.store_gear(dry)
    g.where = state.get("where", [])
    return g, state["sent"]

bow = ("equip", 0, 2)
g, sent = inventory_game([bow, ("equip", 1, 2), ("equip", 0, 7), ("other",), ("equip", 0, 3)], 0)
assert sent == [0, 4] and g.stored == 2 and not g.pending, (sent, g.pending)
g, sent = inventory_game([bow, bow], 48)
assert sent == [0] and g.pending == {2}, (sent, g.pending)
g, sent = inventory_game([("unknown",)], 0)
assert sent == [] and g.pending == {2}, g.pending
g, sent = inventory_game([bow], 0, dry=True)
assert sent == [], sent

assert g.clicked == [b.Game.at((100, 900), b.INV_SORT)], g.clicked  # ordena antes de ler
# borda de grau que nenhum baú quer: nem abre o balão
g, sent = inventory_game([bow], 0, rules={1: (set(), {5})})
assert sent == [] and g.hovered == [], g.hovered

# ordenado: espaço vazio ou grau abaixo dos marcados encerra sem rolar até o fim
def scans(grades, empty=(), rules=None, high=(), read=None):
    """Rolagens para baixo. `high`: borda ilegível com cor de grau alto; `read` recebe os espaços inspecionados."""
    rolled, read = [], [] if read is None else read
    def colors(img, x, y):
        return grades[(x - 100) // 60]
    def filled(img, x, y):
        return (x - 100) // 60 not in empty
    real = b.slot_filled, b.border_below
    b.slot_filled, b.border_below = filled, lambda img, x, y, grade: (x - 100) // 60 not in high
    g = b.Game(threading.Event(), lambda m: None)
    b.inventory_cells = lambda img, anchor: [(100 + 60 * i, 600) for i in range(len(grades))]
    b.find, b.inventory_shown, b.is_plus, b.slot_grade = lambda i, n: (100, 900), lambda i, a: True, lambda i, x, y: False, colors
    g.grab = lambda: np.zeros((1200, 1200, 3), np.uint8)
    g.window, g.park, g.sleep = lambda t, n: (0, 0), lambda p: None, lambda s: None
    g.click, g.point_at, g.scroll = lambda p, **k: None, lambda p: None, lambda a, n: rolled.append(n)
    def inspect(anchor, point):
        read.append((point[0] - 100) // 60)
        return ("unknown",)  # não entra em `ignored`: os quadros falsos são todos iguais
    g.read_item = inspect
    g.gear_rules = rules or {1: ({0}, {3})}
    g.store_gear(False)
    b.slot_filled, b.border_below = real
    return rolled.count(-2)
assert scans(["Lendário"] * 3) == 2  # sem sinal de fim: rola até a vista parar de mudar
assert scans(["Lendário", "Raro", "Raro"]) == 0
assert scans(["Lendário"] * 3, empty={2}) == 0
assert scans(["Lendário"] * 3, empty={1}) == 2  # buraco no meio: não está ordenado
assert scans(["Raro", "Lendário", "Raro"]) == 2  # fora de ordem: não confia no atalho
assert scans(["Lendário", "Raro"], rules={1: ({0}, set())}) == 2  # qualquer raridade: grau não encerra
# borda ilegível: antes do primeiro grau baixo é lida; depois dele, só se a ordem não estiver provada
for grades, high, want, rolls in (([None, "Lendário", "Raro", None, "Comum", None], {0}, [0, 1], 0),
                                  ([None, None], {0, 1}, [0, 1] * 3, 2),
                                  ([None, None], {0}, [0], 0),  # a cor ilegível já prova que é grau baixo
                                  (["Raro", None, "Lendário"], {1}, [1, 2] * 3, 2),
                                  (["Lendário", "Raro", None, "Comum"], {2}, [0, 2] * 3, 2)):
    read = []
    assert scans(grades, high=high, read=read) == rolls and read == want, (grades, read)
read = []
assert scans([None, "Imortal", None, "Comum", None], rules={1: (set(), {7})}, high={0}, read=read) == 0 and read == [0], read  # só graus altos

# varredura falha fechada: sem espaços à vista, nada de seguir para a síntese
for name, value in (("inventory_cells", lambda img, anchor: []), ("inventory_shown", lambda img, anchor: False)):
    try:
        inventory_game([], 0, broken={name: value}); raise SystemExit("deveria abortar: " + name)
    except b.Abort:
        pass

# mouse mexido entre apontar e ler: não decide nada sobre o item
g = b.Game(threading.Event(), lambda m: None)
g.cursor, g.sleep, g.point_at = (10, 10), lambda s: None, lambda p: None
b.win32api = type("A", (), {"GetCursorPos": staticmethod(lambda: (70, 10))})
try:
    g.read_item((0, 0), (10, 10)); raise SystemExit("deveria abortar")
except b.Abort:
    pass

# peça marcada criada pela síntese: para, guarda e só então continua
g, cube, st = fake_game({"Incomum": 9, "Raro": 8})
g.gear, g.gear_rules, g.stashes_checked = True, {1: (set(), {2})}, True
assert g.synthesize(cube, 2, False) is True and st["crafts"] == ["Incomum"], st
g, cube, st = fake_game({"Incomum": 9})
g.gear, g.gear_rules = True, {1: ({0}, {5})}
assert not g.synthesize(cube, 2, False)

# cada baú com a sua regra; baú cheio passa para o próximo que aceita o item
rules = {1: ({0}, set()), 2: (set(), {7}), 3: ({5}, {2}), 4: ({0}, {2})}
items = [("equip", 0, 7), ("equip", 3, 7), ("equip", 5, 2), ("equip", 5, 1)]
g, sent = inventory_game(items, 0, rules=rules)
assert sent == [0, 1, 2] and g.where == [1, 2, 3], (sent, g.where)
g, sent = inventory_game([("equip", 0, 2)], {1: 49, 4: 0}, rules=rules)
assert g.where == [4] and not g.pending, (g.where, g.pending)
g, sent = inventory_game([("equip", 0, 2)], 49, rules=rules)
assert sent == [] and g.pending == {2}, g.pending

# cubo em Contínuo: volta para Único antes de mexer em nível, filtro ou preenchimento
g = b.Game(threading.Event(), lambda m: None)
order, mode = [], {"single": False}
def press(point, right=False, wait=0):
    order.append("modo" if point == b.CUBE_MODE else "outro"); mode["single"] = True
g.click, g.grab, g.park = press, lambda: None, lambda p: None
g.window = lambda title, button: (0, 0)
g.select_level = lambda c: order.append("nivel")
b.find, b.slot_filled = lambda img, name: None, lambda img, x, y: False
b.synthesis_shown, b.equipment_mode = lambda img, c: True, lambda img, c: True
b.single_mode = lambda img, c: mode["single"]
g.prepare_cube()
assert order == ["modo", "nivel"], order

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
