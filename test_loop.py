"""Sem jogo: falha não encerra o temporizador, filtro é conferido uma vez por volta e só funde o que foi pedido."""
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

def fake_game(stock, kind=0):
    """Cubo de mentira: o preenchimento entrega o menor grau marcado que tiver item."""
    lines = []
    g = b.Game(threading.Event(), lines.append)
    g.lines = lines
    cube, state = (0, 0), {"slots": [], "crafts": []}
    def click(point, right=False, wait=0):
        if point == g.at(cube, b.CUBE_AUTOFILL):
            grade = next((n for n, on in zip(b.GRADES, state["filter"]) if on and stock.get(n)), None)
            state["slots"] = [grade] * min(9, stock.get(grade, 0))
        elif point == g.at(cube, b.CUBE_CRAFT):
            stock[state["slots"][0]] -= 9; state["crafts"].append(state["slots"][0]); state["slots"] = ["?"]
        else:
            state["slots"] = []
    def set_filter(c, top):
        state["filter"] = g.wanted(kind, top)
    def filled(c):
        if state["slots"] == ["?"]:
            return None, [g.at(cube, b.MIDDLE)]
        return None, [g.at(cube, s) for s in b.SLOTS[:len(state["slots"])]]
    g.click, g.set_filter, g.filled, g.check_cube = click, set_filter, filled, lambda *a: None
    g.left_level = lambda c, img: state.get("jumped", False)
    g.select_level = lambda c: state.update(reselected=True, jumped=False)
    def slot_grade(img, x, y):
        if state["slots"] == ["?"]:  # resultado da fusão: um grau acima, ou o que o teste mandar
            return state["made"] if "made" in state else b.GRADES[b.GRADES.index(state["crafts"][-1]) + 1]
        return state["slots"][0]
    b.slot_grade = slot_grade
    return g, cube, state

g, cube, st = fake_game({"Comum": 27, "Raro": 9, "Lendário": 90})
g.synthesize(cube, 0, 2, False)
assert st["crafts"] == ["Comum"] * 3 + ["Raro"], st  # nunca passa de Raro
g, cube, st = fake_game({"Comum": 5, "Incomum": 9, "Lendário": 9})
g.synthesize(cube, 0, 2, False)
assert st["crafts"] == [] and st["slots"] == [], st  # incompleto: acabou
# jogo pulou de nível: devolve e encerra sem fundir nem dar erro
g, cube, st = fake_game({"Incomum": 9})
st["jumped"] = True
g.synthesize(cube, 0, 3, False)
assert st["crafts"] == [] and st["reselected"], st  # volta ao nível escolhido
# material não tem nível: o botão mostra "-" e isso não é um pulo; o registro diz o tipo
g, cube, st = fake_game({"Incomum": 9}, 2)
st["jumped"] = True
g.synthesize(cube, 2, 3, False)
assert st["crafts"] == ["Incomum"] and "reselected" not in st, st
assert g.lines == ["Fundido: 9 Incomum (Materiais)", "Materiais: sem itens para mais sínteses"], g.lines
# um a um até o preenchimento vir faltando item
g, cube, st = fake_game({"Incomum": 20, "Raro": 9})
g.synthesize(cube, 0, 3, False)
assert st["crafts"] == ["Incomum", "Incomum"], st
g, cube, st = fake_game({"Comum": 18})
g.synthesize(cube, 0, 2, True)
assert st["crafts"] == [] and st["slots"] == [], st  # simulação não funde e devolve

# mochila cheia prende o resultado no cubo: guarda os materiais e retira de novo; sem essa opção, para
for materials in (True, False):
    g, cube, st = fake_game({"Comum": 9}, 2)
    g.materials, st["full"], press = materials, True, g.click
    g.store_materials = lambda: st.update(full=False)
    g.click = lambda point, right=False, wait=0: None if right and st["full"] else press(point, right, wait)
    g.until = lambda check, seconds=4.0: check()
    try:
        g.synthesize(cube, 2, 2, False); stuck = False
    except b.Abort:
        stuck = True
    assert stuck != materials and st["crafts"] == ["Comum"], (materials, st)

# incompleto e de cor desconhecida: devolve sem erro; com 9, para sem fundir
for count in (4, 9):
    g, cube, st = fake_game({"Comum": count}, 3)
    b.slot_grade = lambda img, x, y: None
    try:
        g.synthesize(cube, 3, 3, False); assert count == 4
    except b.Abort:
        assert count == 9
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
g.prepare_cube, g.grab = lambda kind: None, lambda: None
def fuse(cube, kind, top, dry):
    runs.append(top); g.fusions += 1
g.synthesize = fuse
b.find_chests = lambda img: pending.pop(0)
g.work(2, False)
assert len(runs) == 3, runs
runs.clear(); g.work(2, True)
assert len(runs) == 1
runs.clear(); b.find_chests = lambda img: True; g.work(2, False)
assert len(runs) == 10  # teto
runs.clear(); g.synthesize = lambda cube, kind, top, dry: runs.append(top); g.work(2, False)
assert len(runs) == 1  # nada fundido: não repete

# Lv1~10 não tem Imortal, mas só nos tipos que têm nível
g = b.Game(threading.Event(), lambda m: None)
g.level = 0
assert [g.wanted(kind, 4)[4] for kind in range(5)] == [False, False, True, True, True]
assert g.wanted(0, 4) == [True] * 4 + [False] * 5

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
    g.prepare_cube, g.synthesize = lambda kind: None, lambda *a: done.append("cubo")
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
        done.append("guarda"); g.pending |= left; g.unscanned = False
    g.store_gear, g.prepare_cube = store, lambda kind: None
    def fuse(*a):
        done.append("cubo")
        if fused:
            g.fusions += 1
            g.unscanned = True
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
g.open_chests = g.ensure_hero = g.grab = lambda: None
g.prepare_cube = lambda kind: None
def store(dry):
    done.append("guarda"); g.pending |= {2} if g.fusions else set(); g.unscanned = False
def fuse(*a):
    done.append("cubo"); g.fusions += 1; g.unscanned = True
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
assert sent == [0, 4] and g.stored == 2 and not g.pending and not g.unscanned, (sent, g.pending)
g, sent = inventory_game([bow, bow], 48)
assert sent == [0] and g.pending == {2}, (sent, g.pending)
g, sent = inventory_game([("unknown",)], 0)
assert sent == [] and g.pending == {2}, g.pending
g, sent = inventory_game([bow], 0, dry=True)
assert sent == [], sent

assert g.clicked == [b.Game.at((100, 900), b.INV_SORT)] * 2, g.clicked  # ordena antes de ler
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
# item que caiu depois de ordenar fica no fim: só uma linha inteira vazia encerra
late = ["Lendário", "Raro", "Lendário"] + [None] * 7
assert scans(late, empty=set(range(3, 10))) == 0 and scans(late[:-1], empty=set(range(3, 9))) == 2
assert scans(late + late, empty=set(range(3, 10)) | set(range(13, 20))) == 2  # há buraco no meio: lê até o fim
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
assert g.synthesize(cube, 0, 2, False) is True and st["crafts"] == ["Incomum"], st
g, cube, st = fake_game({"Incomum": 9})
g.gear, g.gear_rules = True, {1: ({0}, {5})}
assert not g.synthesize(cube, 0, 2, False)
for made, top, stops in (("Raro", 2, True), ("Incomum", 2, False), (None, 2, True), (None, 1, False), ("Raro", 1, False)):
    g, cube, st = fake_game({"Comum": 9})  # vale o grau que saiu de fato: 9 Comum podem dar um Raro
    g.gear, g.gear_rules, st["made"] = True, {1: (set(), {2})}, made
    assert bool(g.synthesize(cube, 0, top, False)) == stops, (made, top)
g, cube, st = fake_game({"Incomum": 9}, 2)  # material nunca manda varrer o inventário
g.gear, g.gear_rules = True, {1: (set(), {2})}
assert not g.synthesize(cube, 2, 2, False) and st["crafts"] == ["Incomum"]
assert g.unscanned  # Game novo: nada varrido ainda
for kind in (0, 2):  # só equipamento e acessório fundidos pedem outra varredura do inventário
    g, cube, st = fake_game({"Comum": 9}, kind)
    g.unscanned = False
    g.synthesize(cube, kind, 0, False)
    assert st["crafts"] == ["Comum"] and g.unscanned == (kind == 0), (kind, st)

# cada baú com a sua regra; baú cheio passa para o próximo que aceita o item
rules = {1: ({0}, set()), 2: (set(), {7}), 3: ({5}, {2}), 4: ({0}, {2})}
items = [("equip", 0, 7), ("equip", 3, 7), ("equip", 5, 2), ("equip", 5, 1)]
g, sent = inventory_game(items, 0, rules=rules)
assert sent == [0, 1, 2] and g.where == [1, 2, 3], (sent, g.where)
g, sent = inventory_game([("equip", 0, 2)], {1: 49, 4: 0}, rules=rules)
assert g.where == [4] and not g.pending, (g.where, g.pending)
g, sent = inventory_game([("equip", 0, 2)], 49, rules=rules)
assert sent == [] and g.pending == {2}, g.pending

# preparar o cubo: Único primeiro, tipo antes do nível (sem nível o jogo mostra "-"), baú como o jogador escolheu
def cube_game(kind, types_shown=2, level=5, stash=False, want_stash=False, storing=False, broken=(), opened=False, flips=False):
    g = b.Game(threading.Event(), lambda m: None)
    now, order = {"single": False, "type": types_shown, "level": level, "stash": stash, "open": opened}, []
    def press(point, right=False, wait=0):
        rows = {y: i for i, (_, _, y, _) in enumerate(b.SYNTH_TYPES)}
        name = ("modo" if point == b.CUBE_MODE else "bau" if point == b.CUBE_BAG else "lista" if point == b.CUBE_AUTOFILL_ARROW
                else "tipo" if point[0] == -75 else "nivel" if point[0] == 126 else "abre nivel")
        order.append(name)
        if name in broken:
            return
        if name == "modo": now["single"] = True
        if name == "bau":
            assert not now["open"], "clicou no baú com a lista por cima"
            now["stash"] = not now["stash"]
        if name == "lista": now["open"] = not now["open"]
        if name == "tipo":
            assert now["open"], order
            now["open"], now["type"] = False, rows[point[1]]
            if flips: now["single"] = False
        if name == "nivel":
            assert now["type"] in b.GEAR_TYPES, order
            now["level"] = round((point[1] - 105) / 39.75)
    g.click, g.grab, g.park = press, lambda: None, lambda p: None
    g.window, g.until = lambda title, button: (0, 0), lambda check, seconds=4.0: check()
    g.stash_items, g.gear = want_stash, storing
    b.find, b.slot_filled = lambda img, name: None, lambda img, x, y: False
    b.synthesis_shown, b.single_mode = lambda img, c: True, lambda img, c: now["single"]
    b.type_shown = lambda img, c, k: now["type"] == k
    b.read_level = lambda img, c: now["level"] if now["type"] in b.GEAR_TYPES else None
    b.stash_included, b.types_open = lambda img, c: None if now["open"] else now["stash"], lambda img, c: now["open"]
    try:
        g.prepare_cube(kind)
    except b.Abort as error:
        raise b.Abort(str(error), order) from None
    return order, now
assert cube_game(0)[0] == ["modo", "lista", "tipo", "abre nivel", "nivel"], cube_game(0)
for kind in range(5):
    for left in (False, True):  # como o jogador deixou no jogo
        for choice in (False, True):
            for storing in (False, True):
                order, now = cube_game(kind, types_shown=(kind + 1) % 5, stash=left, want_stash=choice, storing=storing)
                assert now["stash"] == (choice and not (storing and kind < 2)) and now["type"] == kind, (kind, left, choice, now)
                assert ("nivel" in order) == (kind < 2), (kind, order)
# lista de tipos deixada aberta: fecha antes de tudo, com o tipo certo ou errado por baixo
assert cube_game(3, types_shown=3, want_stash=True, opened=True) == (
    ["modo", "lista", "bau"], {"single": True, "type": 3, "level": 5, "stash": True, "open": False})
assert cube_game(3, types_shown=0, opened=True)[0] == ["modo", "lista", "lista", "tipo"]
# se ela não fecha, ou se a troca de tipo volta para Contínuo, nenhum clique às cegas
for last, args in (("lista", {"kind": 3, "types_shown": 3, "opened": True, "broken": ("lista",)}), ("tipo", {"kind": 0, "flips": True})):
    try:
        cube_game(**args); raise SystemExit(f"deveria abortar: {args}")
    except b.Abort as error:
        assert error.args[1][-1] == last, error.args
for bad, args in (("bau", {"stash": True}), ("bau", {"want_stash": True}), ("bau", {"stash": None}), ("tipo", {}), ("nivel", {})):
    try:
        cube_game(0, broken=(bad,), **args); raise SystemExit(f"deveria abortar: {bad} {args}")
    except b.Abort:
        pass

# filtro do jogo de mentira: abas, caixas, botão Salvar aceso só quando há mudança
def filter_game(types, saved=None, fault=None, top=2):
    log = []
    g = b.Game(threading.Event(), log.append)
    ui = {"open": False, "tab": -165, "opens": 0, "saves": 0, "clicks": 0, "log": log,
          "saved": saved if saved is not None else {x: {(162, 517)} for x in (-165, -55, 57, 167)}}
    ui["shown"] = {x: set(v) for x, v in ui["saved"].items()}
    ui["pending"] = False
    def press(point, right=False, wait=0):
        assert ui["open"] or point == b.CUBE_GEAR, point  # fora da janela o clique cairia no cubo
        if point == b.CUBE_GEAR and not ui["open"]:
            ui.update(open=True, opens=ui["opens"] + 1)
        elif point == b.SET_CLOSE:
            ui.update(open=False, pending=False, shown={x: set(v) for x, v in ui["saved"].items()})
        elif point[1] == b.SET_TAB_Y:
            if fault != "aba":
                ui["tab"] = point[0]
        elif point == b.SET_SAVE:
            if fault != "salvar":  # salvar fecha a janela
                ui.update(open=False, pending=False, saves=ui["saves"] + 1, saved={x: set(v) for x, v in ui["shown"].items()})
        else:
            ui["clicks"] += 1
            ui["shown"][ui["tab"]] ^= {point}
            ui["pending"] = fault != "apagado"
    g.click, g.park, g.grab = press, lambda p: None, lambda: None
    g.until = lambda check, seconds=4.0: check()
    b.find = lambda img, name: (0, 0) if (name == "set_title") == ui["open"] else None
    b.filter_tab, b.unsaved = lambda img, p: ui["tab"], lambda img, p: ui["pending"]
    b.is_checked = lambda img, x, y: (x, y) in ui["shown"][ui["tab"]]
    g.types, g.level = types, 8
    ui["error"] = None
    try:
        g.set_filter((0, 0), top); g.set_filter((0, 0), top)
    except b.Abort as error:
        ui["error"] = str(error)
    return g, ui
row = lambda y, n=3: {(-98 + 33 * i, y) for i in range(n)}
g, ui = filter_game([0, 1, 2, 3, 4])
assert (ui["opens"], ui["saves"]) == (1, 1) and not ui["open"] and ui["error"] is None and g.filter_checked, ui  # cinco tipos mudados: abre uma vez, salva uma vez
assert ui["saved"] == {-165: {b.SET_EXCLUDE_UNIQUE, (162, 517)} | row(418), -55: {b.SET_EXCLUDE_UNIQUE, (162, 517)} | row(418),
                       57: {(162, 517)} | row(154) | row(187) | row(253), 167: {(162, 517)} | row(154) | row(187)}, ui["saved"]
g, again = filter_game([0, 1, 2, 3, 4], ui["saved"])
assert (again["opens"], again["saves"], again["clicks"], again["log"]) == (1, 0, 0, []) and g.filter_checked, again  # já estava certo: cinco tipos, uma abertura só
g.filter_checked = False
g.set_filter((0, 0), 2)
assert again["opens"] == 2  # volta nova confere de novo
g, ui = filter_game([2], {-165: set(), -55: set(), 57: row(154, 9) | row(220, 9), 167: set()})
assert ui["saved"][57] == row(154) | row(187) | row(253), ui  # graus acima e tipos não escolhidos ficam desmarcados
g, ui = filter_game([3], {-165: set(), -55: set(), 57: set(), 167: row(154, 5)})
assert ui["saved"][167] == row(154, 5) | row(187), ui  # só a linha do Relicário muda
for fault in ("apagado", "salvar"):
    g, ui = filter_game([0, 1], fault=fault)
    assert ui["error"] and not ui["open"] and not g.filter_checked, (fault, ui)
g, ui = filter_game([2], fault="aba")  # outra aba aberta: nem lê as caixas
assert ui["error"] and ui["clicks"] == 0 and not ui["open"] and not g.filter_checked, ui

# ordem dos tipos; item marcado que ficou só impede equipamento e acessórios; materiais são guardados depois de fundir
def round_of(types, left=(), stash=False, made=()):
    g = b.Game(threading.Event(), lambda m: None)
    done, made = [], list(made)
    g.types, g.stash_items, g.gear, g.stashes_checked, g.filter_checked = types, stash, True, True, True
    g.open_chests, g.ensure_hero = lambda: done.append(g.filter_checked), lambda: None
    g.store_materials = lambda: done.append("mat")
    def store(dry):
        done.append("guarda"); g.pending |= set(left); g.unscanned = False
    def synthesize(cube, kind, top, dry):
        done.append(kind)
        g.unscanned |= kind in made
        return kind in made and not made.remove(kind)
    g.store_gear, g.prepare_cube, g.synthesize, g.grab = store, lambda kind: None, synthesize, lambda: None
    b.find_chests = lambda img: []
    g.work(2, False)
    return done
assert round_of([0, 1]) == [False, "mat", "guarda", 0, 1]  # False: a volta começa com o filtro por conferir
for stash in (False, True):
    want = ["mat", "guarda", 0, 1, 2, 3, 4] if stash else ["guarda", 0, 1, 2, 3, 4, "mat"]
    assert round_of([0, 1, 2, 3, 4], stash=stash) == [False] + want
assert round_of([0, 1, 2, 4], left={1}) == [False, "guarda", 2, 4, "mat"]
assert round_of([0, 1], left={1}) == [False, "mat", "guarda"]
assert round_of([0, 2], made=[0]) == [False, "guarda", 0, "guarda", 0, 2, "mat"]

# varre de novo enquanto achar algo novo (o que caiu durante a varredura) e antes de cada tipo que pode gastar equipamento
g = b.Game(threading.Event(), lambda m: None)
drops, passes = [1, 1, 0], []
def store(dry):
    g.stored += drops[len(passes)]; passes.append(1); g.unscanned = False
g.store_gear = store
g.protect_gear(False)
assert len(passes) == 3, passes
g, done = b.Game(threading.Event(), lambda m: None), []
g.gear, g.types, g.unscanned = True, [0, 1, 2], False
def synthesize(cube, kind, top, dry):
    done.append(kind); g.unscanned = kind == 0
def store(dry):
    done.append("guarda"); g.unscanned = False
g.synthesize, g.prepare_cube, g.store_gear = synthesize, lambda kind: None, store
g.fuse(2, False)
assert done == [0, "guarda", 1, 2], done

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
b.is_checked, b.filter_tab, b.unsaved = lambda img, x, y: bool(img), lambda img, p: 57, lambda img, p: False
g.grab = lambda: next(frames)
assert g.read_settings((0, 0), 57, [(1, 1), (2, 2)]) == ({(1, 1): True, (2, 2): True}, False)
print("OK")
