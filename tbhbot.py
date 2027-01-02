"""Bot do TBH: abre baús, guarda materiais e sintetiza os tipos de item escolhidos até a raridade escolhida."""
import ctypes
import functools
import json
import os
import shutil
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox

import cv2
import numpy as np
import win32api
import win32con
import win32gui
import win32ui

import gear
import lang
from lang import tr

ctypes.windll.shcore.SetProcessDpiAwareness(2)

BASE = os.path.dirname(os.path.abspath(__file__))
GAME_TITLE = "TaskBarHero"
VERSION = "1.4.0"  # igual à tag e à release no GitHub; o que mudou está no CHANGELOG.md
HOME = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
LOG = os.path.join(HOME, "tbhbot.log")
ERROR_SHOT = os.path.join(HOME, "tbhbot_erro.png")  # tela do jogo na última parada
CONFIG = os.path.join(HOME, "tbhbot_config.json")  # escolhas da janela
THRESHOLD = 0.82

# Deslocamentos em pixels a partir do centro do título de cada janela.
STASH_ANVIL, STASH_STORE_ALL = (-189, 66), (61, 578)
CUBE_FUNC, CUBE_FUNC_SINTESE = (-83, 64), (-61, 106)
CUBE_LEVEL = (129, 64)
LEVELS = ["1~10", "10~20", "15~30", "20~40", "30~50", "40~65", "50~65", "65~80", "80~90"]
CUBE_AUTOFILL, CUBE_AUTOFILL_ARROW = (-99, 399), (7, 399)
CUBE_CRAFT, CUBE_RETURN, CUBE_GEAR = (109, 399), (-109, 322), (11, 455)
CUBE_UNIQUE_KNOB_OFF = (56, 456)
CUBE_MODE, CUBE_FUNC_ICON = (110, 456), (-155, 64)  # chave Único/Contínuo e ícone da Síntese
CUBE_BAG = (-138, 454)  # incluir ou não os itens do baú no preenchimento
STASH_SLOTS = [(-181 + 60 * c, 151 + 60 * r) for r in range(7) for c in range(7)]
# Inventário, a partir do botão do baú no HERO.
INV_COLUMNS = [4 + 60 * c for c in range(7)]
INV_TOP, INV_BOTTOM, INV_MIDDLE, INV_AWAY = -281, -99, (184, -192), (184, -560)
INV_SORT = (90, -70)  # botão de ordenar os itens, na aba Inventário
SLOTS = [(dx, dy) for dy in (192, 252, 312) for dx in (-59, 1, 61)]
MIDDLE = SLOTS[4]
SET_TAB_Y, SET_SAVE, SET_CLOSE, SET_EXCLUDE_UNIQUE = 66, (136, 577), (189, 0), (45, 517)

GRADES = ["Comum", "Incomum", "Raro", "Lendário", "Imortal"]

# Tipos da síntese, na ordem de trabalho: (nome, ícone no botão de preencher, y na lista do cubo, x da aba no filtro).
SYNTH_TYPES = [("Equipamento", "sword", 446, -165), ("Acessórios", "type_aces", 527, -55), ("Materiais", "type_mat", 488, 57),
               ("Relicário", "type_relicario", 566, 167), ("Relíquia", "type_reliquia", 603, 167)]
GEAR_TYPES, MATERIALS = (0, 1), 2  # só equipamento e acessório têm nível e podem ser guardados nos baús
SET_ROWS = {2: (0, 1, 2, 3), 3: (1,), 4: (0,)}  # linhas do filtro dos tipos sem nível
KINDS = ["Decoração", "Gravação", "Inscrição", "Criação"]  # linhas da aba Materiais do filtro


class Stop(Exception):
    """Usuário desligou o bot."""


class Abort(Exception):
    """Algo inesperado na tela: parar sem clicar em mais nada."""


def load(name):
    try:
        data = np.fromfile(os.path.join(BASE, "templates", name + ".png"), np.uint8)
    except OSError:
        raise Abort(tr("modelo ausente: {name}", name=name)) from None
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def find(img, name):
    """Centro (x, y) do modelo na imagem, ou None."""
    model = load(name)
    _, score, _, (x, y) = cv2.minMaxLoc(cv2.matchTemplate(img, model, cv2.TM_CCOEFF_NORMED))
    if score < THRESHOLD:
        return None
    h, w = model.shape[:2]
    return x + w // 2, y + h // 2


def icon_at(img, cube, offset, name, slack):
    """O ícone está perto de `offset` do cubo? A folga cobre textos maiores ou menores de outros idiomas."""
    x, y = cube[0] + offset[0], cube[1] + offset[1]
    model = load(name)
    area = img[max(y - 24, 0):y + 24, max(x - slack, 0):x + slack]
    return (area.shape[0] >= model.shape[0] and area.shape[1] >= model.shape[1]
            and cv2.minMaxLoc(cv2.matchTemplate(area, model, cv2.TM_CCOEFF_NORMED))[1] >= 0.9)


@functools.lru_cache(maxsize=None)
def shifted(name):
    """O modelo deslocado em quartos de pixel: conforme a posição da janela o texto é desenhado entre dois pixels."""
    model = load(name)
    size = (model.shape[1], model.shape[0])
    return [cv2.warpAffine(model, np.float32([[1, 0, x / 4], [0, 1, y / 4]]), size, borderMode=cv2.BORDER_REPLICATE)[1:-1, 1:-1]
            for x in range(4) for y in range(4)]


def type_shown(img, cube, kind):
    """O botão de preencher mostra o ícone do tipo (índice em SYNTH_TYPES)."""
    return icon_at(img, cube, CUBE_AUTOFILL, SYNTH_TYPES[kind][1], 90)


def types_open(img, cube):
    """A lista de tipos está aberta, por cima do botão do baú: o ícone de Materiais aparece na linha dele."""
    return icon_at(img, cube, (-124, 487), "type_mat", 60)


def single_mode(img, cube):
    """A chave do cubo está em "Único" (bolinha à esquerda)."""
    return patch(img, cube[0] + CUBE_UNIQUE_KNOB_OFF[0], cube[1] + CUBE_UNIQUE_KNOB_OFF[1], 6).mean() >= 110


def read_level(img, cube):
    """Índice em LEVELS do nível escrito no botão do cubo, ou None."""
    x, y = cube[0] + CUBE_LEVEL[0], cube[1] + CUBE_LEVEL[1]
    area = img[y - 18:y + 18, x - 70:x + 70]
    if area.shape[:2] != (36, 140):
        return None
    # Os rótulos se parecem (40~65 e 50~65): vale o melhor dos nove, não o primeiro que passar.
    score, level = max((max(cv2.minMaxLoc(cv2.matchTemplate(area, m, cv2.TM_CCOEFF_NORMED))[1] for m in shifted(f"lv{i}")), i)
                       for i in range(len(LEVELS)))
    return level if score >= 0.95 else None


def patch(img, x, y, r):
    return img[max(y - r, 0):y + r, max(x - r, 0):x + r]


def is_checked(img, x, y):
    b, g, r = [c.astype(int) for c in cv2.split(patch(img, x, y, 13))]
    return int(((g > r + 60) & (g > b + 40) & (g > 120)).sum()) > 25


def slot_filled(img, x, y):
    return float(cv2.cvtColor(patch(img, x, y, 22), cv2.COLOR_BGR2GRAY).std()) > 18


# Fundo de cada grau: (nome, matiz mín., matiz máx., saturação mín., saturação máx., brilho mín., brilho máx.).
# Matizes estreitos de propósito: Arcano (140) e Além (169) não casam com nenhum e param o ciclo.
BACKGROUNDS = (("Comum", 0, 180, 0, 30, 25, 80), ("Incomum", 46, 55, 140, 255, 55, 215), ("Raro", 101, 112, 140, 255, 55, 215),
               ("Lendário", 9, 18, 170, 255, 55, 215), ("Imortal", 0, 4, 140, 255, 55, 215))


def slot_grade(img, x, y):
    """Grau pela cor da borda do espaço (o desenho do item cobre os cantos). Desconhecido = None."""
    cell = patch(img, x, y, 27)
    if cell.shape[:2] != (54, 54):
        return None
    ring = np.ones((54, 54), bool)
    ring[5:-5, 5:-5] = False
    h, s, v = cv2.cvtColor(cell, cv2.COLOR_BGR2HSV)[ring].T.astype(int)
    shares = []
    for name, h0, h1, s0, s1, v0, v1 in BACKGROUNDS:
        hue = (h >= h0) & (h <= h1) | ((name == "Imortal") & (h >= 177))
        shares.append((float((hue & (s >= s0) & (s <= s1) & (v >= v0) & (v <= v1)).mean()), name))
    (best, name), (second, _) = sorted(shares, reverse=True)[:2]
    return name if best >= 0.45 and second < 0.2 else None


def border_below(img, x, y, grade):
    """A borda só tem cores de graus abaixo de `grade`, mesmo que slot_grade não saiba dizer qual deles."""
    hsv = cv2.cvtColor(patch(img, x, y, 27), cv2.COLOR_BGR2HSV)
    color = np.zeros(hsv.shape[:2], bool)
    for _, h0, h1, s0, s1, v0, v1 in BACKGROUNDS[:grade]:
        color |= cv2.inRange(hsv, (h0, s0, v0), (h1, s1, v1)) > 0
    color[5:-5, 5:-5] = False
    dark = hsv[..., 2] < 55
    dark[5:-5, 5:-5] = False
    # 60% da borda com sombras (nas capturas: 67% ou mais abaixo do grau, 48% ou menos nos outros) e 20% só de
    # cor: o Cósmico é quase todo escuro e passaria por grau baixo.
    return int((color | dark).sum()) > 588 and int(color.sum()) > 196


def item_look(img, x, y):
    """Aparência do item, sem a beirada de baixo: na última linha a moldura a cobre, e depois de rolar pareceria outro."""
    return img[y - 22:y + 16, x - 22:x + 22].tobytes()


def inventory_cells(img, anchor):
    """Centros dos espaços inteiros à vista: o inventário rola aos poucos, as linhas não têm lugar fixo."""
    top, bottom = anchor[1] + INV_TOP, anchor[1] + INV_BOTTOM
    area = img[top:bottom, anchor[0] + INV_COLUMNS[0] - 27:anchor[0] + INV_COLUMNS[-1] + 28]
    if area.shape[0] != INV_BOTTOM - INV_TOP:
        return []
    # Vão entre linhas: faixa lisa, cinza médio, de 6 px. Vale com os espaços vazios ou todos ocupados.
    gray = cv2.cvtColor(area, cv2.COLOR_BGR2GRAY).astype(float)
    middle = np.median(gray, axis=1)
    gaps = np.nonzero((middle >= 36) & (middle <= 58) & (gray.std(axis=1) < 12))[0]
    runs = [r for r in np.split(gaps, np.nonzero(np.diff(gaps) > 1)[0] + 1) if len(r) >= 5]  # cortado na borda engana
    if not runs:
        return []
    phase = int(round(float(np.median([(run.mean() + 29) % 60 for run in runs])))) % 60
    rows = [top + y for y in range(phase, INV_BOTTOM - INV_TOP, 60) if 26 <= y <= INV_BOTTOM - INV_TOP - 26]
    return [(anchor[0] + x, y) for y in rows for x in INV_COLUMNS]


def is_plus(img, x, y):
    """O "+" de comprar espaço, no fim do inventário."""
    cell = patch(img, x, y, 25)
    return (cell.shape[:2] == (50, 50)
            and cv2.minMaxLoc(cv2.matchTemplate(cell, load("inv_plus"), cv2.TM_CCOEFF_NORMED))[1] >= 0.85)


def synthesis_shown(img, cube):
    """O botão de função do cubo mostra o ícone da Síntese."""
    return icon_at(img, cube, CUBE_FUNC_ICON, "synth_icon", 60)


def stash_included(img, cube):
    """True com o botão do cubo em "Incluir itens do baú", False em "Excluir", None se o ícone não é nenhum dos dois."""
    only_bag, both = icon_at(img, cube, CUBE_BAG, "only_bag", 34), icon_at(img, cube, CUBE_BAG, "stash_and_bag", 45)
    return None if only_bag == both else both


def uses_stash(kind, stash_items, storing):
    """Com Guardar equipamentos ligado, o que o bot guardou no baú nunca pode voltar para a síntese."""
    return stash_items and not (storing and kind in GEAR_TYPES)


def filter_tab(img, panel):
    """x da aba aberta no filtro: só ela sobe e cobre a faixa cinza acima das outras. None se não for exatamente uma."""
    tabs = []
    for x in sorted({kind[3] for kind in SYNTH_TYPES}):
        b, _, r = img[panel[1] + 42:panel[1] + 48, panel[0] + x - 40:panel[0] + x + 40].reshape(-1, 3).mean(0)
        if r > b + 70:
            tabs.append(x)
    return tabs[0] if len(tabs) == 1 else None


def unsaved(img, panel):
    """Botão Salvar do filtro: True aceso (há mudança por salvar), False cinza, None se não for nenhum dos dois."""
    x, y = panel[0] + SET_SAVE[0], panel[1] + SET_SAVE[1]
    b, g, r = img[y - 17:y + 17, x - 56:x + 54].reshape(-1, 3).mean(0)
    return True if r > b + 35 else False if max(b, g, r) - min(b, g, r) < 10 and g > 40 else None


def inventory_shown(img, anchor):
    """A aba Inventário do HERO está aberta: o botão de ordenar só aparece nela."""
    x, y = anchor[0] + INV_SORT[0], anchor[1] + INV_SORT[1]
    area = img[y - 20:y + 21, x - 45:x + 46]  # folga para textos de aba de outros idiomas
    return area.shape[:2] == (41, 91) and cv2.minMaxLoc(
        cv2.matchTemplate(area, load("inv_sort"), cv2.TM_CCOEFF_NORMED))[1] >= 0.9


# Balões de baú e o centro da primeira das 10 bolinhas, a partir do centro do modelo.
CHESTS = {"chest_stage": (-21, 18), "chest": (-22, 19), "chest_stage_plague": (-21, 20), "chest_plague": (-22, 21)}


def find_chests(img):
    """Balões de baú (x, y, tipo) acima dos heróis: estágio e comum, normais e da peste."""
    found = []
    for name in CHESTS:
        model = load(name)
        scores = cv2.matchTemplate(img, model, cv2.TM_CCOEFF_NORMED)
        h, w = model.shape[:2]
        for y, x in zip(*np.where(scores >= 0.85)):
            point = (int(x) + w // 2, int(y) + h // 2, name)
            if all(abs(point[0] - p) > w or abs(point[1] - q) > h for p, q, _ in found):
                found.append(point)
    return found


def chest_amount(img, x, y, name):
    """Baús guardados no balão: bolinha cheia vale 1 e roxa vale 2. Ilegível = None."""
    x, y = x + CHESTS[name][0], y + CHESTS[name][1]
    area = img[max(y - 3, 0):y + 12, max(x - 3, 0):x + 45].astype(int)
    if area.shape != (15, 48, 3):
        return None
    light = np.median(area[7, :, 1])  # fundo entre as duas linhas: o balão escurece com o cursor em cima
    marks = []
    for top in (0, 9):
        for left in (0, 10, 21, 31, 42):  # só o miolo da bolinha de 6 px: tolera 1 px de erro na posição
            blue, green, red = area[top + 2:top + 4, left + 2:left + 4].mean(axis=(0, 1))
            marks.append(0 if green >= light / 2 else 2 if min(blue, red) > 2 * green else 1)
    # Enchem em ordem e só ficam roxas depois das 10 cheias: fora disso há algo na frente do balão.
    if not marks[0] or marks != sorted(marks, reverse=True) or {0, 2} <= set(marks):
        return None
    return sum(marks)


def tap(key):
    win32api.keybd_event(key, 0, 0, 0)
    time.sleep(0.08)
    win32api.keybd_event(key, 0, win32con.KEYEVENTF_KEYUP, 0)


class Fatal(Abort):
    """Configuração que não bate com o jogo: desliga o bot."""


class Game:
    def __init__(self, stop_event, log):
        self.stop = stop_event
        self.log = log
        self.hwnd = 0
        self.origin = (0, 0)
        self.filter_checked = False  # o filtro do jogo já foi conferido nesta volta
        self.may_show = True  # pode trazer o jogo para a frente e reabrir a janela HERO
        self.level = 8  # índice em LEVELS
        self.materials = True  # aba de materiais da stash é DLC paga
        self.synthesis = True
        self.types = [0]  # índices em SYNTH_TYPES, em ordem
        self.kinds = {0, 1, 3}  # índices em KINDS
        self.stash_items = False  # a síntese também pega os itens do baú
        self.gear = False  # guardar equipamentos num baú
        self.gear_count = 7  # baús numerados que o jogador tem
        self.gear_rules = {}  # número do baú: (índices em gear.TYPES, índices em gear.ALL_GRADES)
        self.gear_first = True  # guarda antes da síntese: o item marcado nunca é fundido
        self.ocr = gear.Ocr()
        self.stashes_checked = False
        self.ignored = set()  # aparência dos espaços que já se sabe não serem para guardar
        self.pending = set()  # graus de itens marcados (ou ilegíveis) que ficaram no inventário; -1 = sem grau
        self.unscanned = True  # pode haver equipamento no inventário que a varredura desta volta não viu
        self.stored = 0
        self.chests = 0
        self.fusions = 0

    def sleep(self, seconds):
        if self.stop.wait(seconds):
            raise Stop

    def until(self, check, seconds=4.0):
        """Repete a checagem até dar certo: a janela pode ainda estar sendo desenhada."""
        end = time.monotonic() + seconds
        while True:
            result = check()
            if result or time.monotonic() >= end:
                return result
            self.sleep(0.3)

    def grab(self):
        """Imagem (BGR) da área da janela do jogo, como aparece na tela."""
        if self.stop.is_set():
            raise Stop
        self.hwnd = win32gui.FindWindow(None, GAME_TITLE)
        if not self.hwnd:
            raise Abort(tr("jogo não está aberto"))
        left, top, right, bottom = win32gui.GetWindowRect(self.hwnd)
        vx, vy, vw, vh = (win32api.GetSystemMetrics(i) for i in (76, 77, 78, 79))
        left, top = max(left, vx), max(top, vy)
        w, h = min(right, vx + vw) - left, min(bottom, vy + vh) - top
        if w <= 0 or h <= 0:
            raise Abort(tr("janela do jogo fora da tela ou minimizada"))
        screen = win32gui.GetDC(0)
        source = win32ui.CreateDCFromHandle(screen)
        memory = source.CreateCompatibleDC()
        bitmap = win32ui.CreateBitmap()
        try:
            bitmap.CreateCompatibleBitmap(source, w, h)
            memory.SelectObject(bitmap)
            memory.BitBlt((0, 0), (w, h), source, (left, top), win32con.SRCCOPY | 0x40000000)
            data = np.frombuffer(bitmap.GetBitmapBits(True), np.uint8).reshape(h, w, 4)[:, :, :3].copy()
        finally:
            win32gui.DeleteObject(bitmap.GetHandle())
            memory.DeleteDC()
            source.DeleteDC()
            win32gui.ReleaseDC(0, screen)
        self.origin = (left, top)
        return data

    def click(self, point, right=False, wait=0.6):
        """Clica num ponto da imagem, somente se ali estiver a janela do jogo."""
        if self.stop.is_set():
            raise Stop
        x, y = int(point[0] + self.origin[0]), int(point[1] + self.origin[1])
        # A janela do jogo deixa o clique atravessar até o cursor passar por cima: mover antes de checar.
        win32api.SetCursorPos((x, y))
        for attempt in range(20):  # o jogo pode levar mais de um quadro para aceitar o clique
            self.sleep(0.1)
            if win32api.GetCursorPos() != (x, y):
                raise Abort(tr("o mouse foi movido durante um clique"))
            if attempt and self.is_game_at(x, y):
                break
        else:
            raise Abort(tr("outra janela está na frente do jogo"))
        if win32api.GetSystemMetrics(win32con.SM_SWAPBUTTON):  # botões do mouse invertidos no Windows
            right = not right
        down, up = (win32con.MOUSEEVENTF_RIGHTDOWN, win32con.MOUSEEVENTF_RIGHTUP) if right else (
            win32con.MOUSEEVENTF_LEFTDOWN, win32con.MOUSEEVENTF_LEFTUP)
        win32api.mouse_event(down, 0, 0)
        time.sleep(0.08)
        win32api.mouse_event(up, 0, 0)
        self.sleep(wait)

    def is_game_at(self, x, y):
        under = win32gui.WindowFromPoint((x, y))
        return bool(under) and win32gui.GetAncestor(under, win32con.GA_ROOT) == self.hwnd

    def park(self, anchor):
        """Tira o cursor de cima dos itens para nenhuma dica cobrir a tela."""
        win32api.SetCursorPos((int(anchor[0] + self.origin[0]), int(anchor[1] + self.origin[1] - 60)))
        self.sleep(0.4)

    @staticmethod
    def at(anchor, offset):
        return anchor[0] + offset[0], anchor[1] + offset[1]

    def window(self, title, button):
        """Centro do título da janela, abrindo pelo botão do HERO se preciso."""
        anchor = self.until(lambda: find(self.grab(), title), 1.0)
        # O botão abre e fecha: se a janela já estava aberta e não foi vista, o 2º clique reabre.
        for _ in range(2):
            if anchor:
                return anchor
            point = find(self.grab(), button)
            if not point:
                raise Abort(tr("abra a janela HERO (tecla Tab) no jogo"))
            self.click(point, wait=1.2)
            anchor = self.until(lambda: find(self.grab(), title))
        if not anchor:
            raise Abort(tr("não consegui abrir a janela ({title})", title=title))
        return anchor

    # 1) baús
    def covered(self, x, y):
        """Há outra janela por cima do balão? A de trás não conta: o vazio do jogo deixa o ponto passar até ela."""
        order = []  # da janela da frente para a do fundo
        win32gui.EnumWindows(lambda hwnd, _: order.append(hwnd), None)
        for dx, dy in ((-20, -12), (20, -12), (-20, 12), (20, 12)):
            under = win32gui.WindowFromPoint((x + dx + self.origin[0], y + dy + self.origin[1]))
            root = under and win32gui.GetAncestor(under, win32con.GA_ROOT)
            if next((hwnd for hwnd in order if hwnd in (root, self.hwnd)), self.hwnd) != self.hwnd:
                return True
        return False

    def count_chests(self, seen, clicked):
        """Balões à vista; o que baixou em relação a `seen` (tipo: quantidade, x, y) foi aberto e entra na conta."""
        previous = None
        for _ in range(5):  # só vale em duas leituras seguidas iguais: o balão pode piscar
            img = self.grab()
            chests = find_chests(img)
            amounts = {name: chest_amount(img, x, y, name) for x, y, name in chests}
            if amounts == previous:
                for x, y, name in chests:
                    amount = amounts[name]
                    if amount is not None:
                        self.chests += max(seen.get(name, (0,))[0] - amount, 0)
                        seen[name] = amount, x, y
                for name in seen.keys() - amounts.keys():
                    amount, x, y = seen[name]
                    # Sumir só é abrir se o bot clicou neste balão e nenhuma janela o esconde.
                    if name in clicked and not self.covered(x, y):
                        self.chests += amount
                        seen[name] = 0, x, y
                break
            previous = amounts
            self.sleep(0.2)
        return chests

    def open_chests(self):
        before, seen, clicked = self.chests, {}, set()
        try:
            for i in range(40):  # shortcut: teto de 40 cliques; o que sobrar fica para o próximo ciclo
                chests = self.count_chests(seen, clicked)
                if not chests:
                    return
                if not i:
                    self.log(tr("Abrindo baú"))
                chest = chests[i % len(chests)]  # alterna: um balão travado não impede o outro
                try:
                    self.click(chest, right=True, wait=0.8)
                except Stop:  # quase sempre na espera depois do clique
                    clicked.add(chest[2])
                    raise
                except Abort as error:
                    self.count_chests(seen, clicked)  # o clique anterior pode ter aparecido só agora
                    if "mouse" in str(error):
                        raise
                    # O balão muda de lugar quando sobra só um: baú nunca derruba o ciclo.
                    self.log(tr("Baú pulado: {error}", error=error))
                    return
                clicked.add(chest[2])
                self.park(chest)
            self.count_chests(seen, clicked)
        except Stop:
            if clicked:  # o último clique já foi dado: espera a tela e lê mais uma vez, sem mexer no mouse
                stop, self.stop = self.stop, threading.Event()
                try:
                    self.sleep(0.8)
                    self.count_chests(seen, clicked)
                except Abort:
                    pass
                finally:
                    self.stop = stop
            raise
        finally:
            if self.chests > before:
                self.log(tr("Baús abertos: {count}", count=self.chests - before))

    # 2) stash de materiais
    def store_materials(self):
        stash = self.window("stash_title", "btn_stash")
        self.click(self.at(stash, STASH_ANVIL))
        self.park(stash)
        if not find(self.grab(), "anvil_on"):
            raise Abort(tr("aba de materiais (bigorna) não ficou selecionada"))
        self.log(tr("Guardando materiais"))
        self.click(self.at(stash, STASH_STORE_ALL), wait=1.0)

    # equipamentos
    def stash_tabs(self):
        stash = self.window("stash_title", "btn_stash")
        self.park(stash)
        return stash, gear.stash_tabs(self.grab(), stash)

    def check_stashes(self):
        """Na primeira vez confere a quantidade de baús informada e se o OCR funciona."""
        tabs = self.stash_tabs()[1]
        if len(tabs) != self.gear_count:
            raise Fatal(tr("você informou {count} baús, mas o jogo mostra {shown}. Ajuste e ligue de novo",
                           count=self.gear_count, shown=len(tabs)))
        try:
            self.ocr.read(self.grab())
        except OSError as error:
            raise Fatal(tr("não consegui usar o OCR do Windows: {error}", error=error)) from None
        self.stashes_checked = True

    def select_tab(self, number):
        stash, tabs = self.stash_tabs()
        if len(tabs) >= number:
            self.click(tabs[number - 1][0])
            stash, tabs = self.stash_tabs()
        if len(tabs) < number or not tabs[number - 1][1]:
            raise Abort(tr("não consegui selecionar o baú {number}", number=number))
        return stash

    def stash_used(self, stash):
        self.park(stash)
        img = self.grab()
        return sum(slot_filled(img, *self.at(stash, s)) for s in STASH_SLOTS)

    def point_at(self, point):
        """Move o cursor de verdade: só o salto não faz o jogo abrir (nem fechar) o balão do item."""
        x, y = int(point[0] + self.origin[0]), int(point[1] + self.origin[1])
        win32api.SetCursorPos((x - 4, y - 4))
        self.sleep(0.05)
        for _ in range(4):
            win32api.mouse_event(win32con.MOUSEEVENTF_MOVE, 1, 1)
            self.sleep(0.05)
        self.cursor = win32api.GetCursorPos()
        if max(abs(self.cursor[0] - x), abs(self.cursor[1] - y)) > 8:
            raise Abort(tr("o mouse foi movido durante a leitura do inventário"))

    def check_cursor(self):
        """O balão lido só vale se o cursor ainda está onde o bot deixou."""
        if win32api.GetCursorPos() != self.cursor:
            raise Abort(tr("o mouse foi movido durante a leitura do inventário"))

    def scroll(self, anchor, notches):
        self.point_at(self.at(anchor, INV_MIDDLE))
        self.check_cursor()
        if not self.is_game_at(*win32api.GetCursorPos()):
            raise Abort(tr("outra janela está na frente do jogo"))
        for _ in range(abs(notches)):
            win32api.mouse_event(win32con.MOUSEEVENTF_WHEEL, 0, 0, 120 if notches > 0 else -120)
            self.sleep(0.05)
        self.point_at(self.at(anchor, INV_AWAY))
        self.sleep(0.6)

    def send_to_stash(self, point):
        """Ctrl + clique direito manda o item para o baú aberto."""
        win32api.keybd_event(win32con.VK_CONTROL, 0, 0, 0)
        try:
            time.sleep(0.15)
            self.click(point, right=True)
        finally:
            win32api.keybd_event(win32con.VK_CONTROL, 0, win32con.KEYEVENTF_KEYUP, 0)

    def read_item(self, anchor, point):
        self.point_at(point)
        self.sleep(0.9)
        self.check_cursor()
        img = self.grab()
        self.check_cursor()
        result = gear.identify(self.ocr, img, point)
        self.point_at(self.at(anchor, INV_AWAY))
        self.sleep(0.2)
        return result

    def store_gear(self, dry_run):
        """Percorre o inventário e guarda o que o jogador marcou."""
        self.park(self.window("stash_title", "btn_stash"))  # o realce do botão atrapalha o reconhecimento
        anchor = find(self.grab(), "btn_stash")
        if not anchor:
            raise Abort(tr("abra a janela HERO (tecla Tab) no jogo"))
        if not inventory_shown(self.grab(), anchor):
            raise Abort(tr("abra a aba Inventário na janela HERO"))
        for _ in range(2):  # ordena por raridade, sempre da maior para a menor; o 2º clique cobre um 1º perdido
            self.click(self.at(anchor, INV_SORT))
        self.point_at(self.at(anchor, INV_AWAY))
        self.scroll(anchor, 30)
        previous, full, still, current = None, set(), 0, None
        lowest = next((g for g in range(len(gear.ALL_GRADES)) if gear.wanted_grade(self.gear_rules, g)), 0)
        ordered, compact, stored_before = True, True, self.stored
        for _ in range(60):  # shortcut: teto de rolagens, muito além do maior inventário visto
            img = self.grab()
            cells = inventory_cells(img, anchor)
            if not cells or not inventory_shown(img, anchor):
                raise Abort(tr("não consegui ler o inventário: deixe a janela HERO inteira à vista"))
            # Ordenado por raridade, o que interessa vem primeiro: um espaço vazio (se nada saiu daqui nesta
            # varredura, não há buraco nosso) ou um grau abaixo de todos os marcados encerra nesta vista.
            occupied = [slot_filled(img, *p) and not is_plus(img, *p) for p in cells]
            filled = [p for p, on in zip(cells, occupied) if on]
            colors = [slot_grade(img, *p) for p in filled]
            grades = [GRADES.index(c) for c in colors if c]
            ordered = ordered and grades == sorted(grades, reverse=True)  # clique em ordenar perdido: lê tudo
            if self.stored == stored_before and occupied != sorted(occupied, reverse=True):
                ordered = compact = False  # item depois de espaço vazio: não está ordenado
            low = [GRADES.index(c) < lowest if c else border_below(img, *p, lowest) for p, c in zip(filled, colors)]
            if low != sorted(low):
                ordered = False  # borda que pode ser de grau alto depois de um grau baixo: não está ordenado
            # O que cai durante a varredura vai para o fim, fora de ordem: aí só uma linha inteira vazia encerra.
            ended = len(filled) < len(cells) if ordered else compact and not any(occupied[-len(INV_COLUMNS):])
            done = (ordered and any(low)) or (self.stored == stored_before and still == 0 and ended)
            # Ordenado, o primeiro grau abaixo dos marcados encerra: dali em diante só há graus menores.
            for point in filled[:low.index(True)] if ordered and any(low) else filled:
                look = item_look(img, *point)
                if look in self.ignored:
                    continue
                color = slot_grade(img, *point)
                if color and not gear.wanted_grade(self.gear_rules, GRADES.index(color)):
                    continue  # a cor da borda basta: nem precisa abrir o balão
                result = self.read_item(anchor, point)
                if result[0] == "unknown":
                    grade = GRADES.index(color) if color else -1
                    if grade < 0 or gear.wanted_grade(self.gear_rules, grade):
                        self.pending.add(grade)
                        self.log(tr("Não consegui ler um item; ele fica no inventário"))
                    continue
                tabs = gear.targets(self.gear_rules, *result[1:]) if result[0] == "equip" else []
                if not tabs:
                    self.ignored.add(look)
                    continue
                name = f"{tr(gear.TYPES[result[1]][0])} {tr(gear.ALL_GRADES[result[2]])}"
                if dry_run:
                    self.log(tr("Simulação: guardaria {name} no baú {tab}", name=name, tab=tabs[0]))
                    self.ignored.add(look)  # o item continua lá: não anunciar duas vezes
                    continue
                for tab in tabs:
                    if tab in full:
                        continue
                    if tab != current:
                        stash, current = self.select_tab(tab), tab
                    used = self.stash_used(stash)
                    if used >= gear.CAPACITY:
                        full.add(tab)
                        self.log(tr("Baú {tab} cheio ({capacity} itens)", tab=tab, capacity=gear.CAPACITY))
                        continue
                    self.send_to_stash(point)
                    if not self.until(lambda: self.stash_used(stash) == used + 1, 3):
                        raise Abort(tr("o item não foi para o baú {tab}", tab=tab))
                    self.stored += 1
                    self.log(tr("Guardado no baú {tab}: {name} ({used}/{capacity})", tab=tab, name=name, used=used + 1,
                                capacity=gear.CAPACITY))
                    break
                else:
                    self.pending.add(result[2])  # todos os baús que o aceitam estão cheios
            if done:
                break
            img = self.grab()
            cells = inventory_cells(img, anchor)
            view = img[anchor[1] + INV_TOP:anchor[1] + INV_BOTTOM, anchor[0] - 23:anchor[0] + INV_COLUMNS[-1] + 28]
            # Uma rolagem pode se perder: sem o "+", só é o fim quando a vista não muda duas vezes seguidas.
            still = still + 1 if previous is not None and np.array_equal(view, previous) else 0
            if still >= 2 or any(is_plus(img, *p) for p in cells):
                break
            previous = view.copy()
            self.scroll(anchor, -2)
        else:
            raise Abort(tr("não cheguei ao fim do inventário"))
        self.scroll(anchor, 30)
        self.unscanned = False

    def set_stash(self, cube, kind):
        """Deixa o botão do cubo como o jogador escolheu na janela do bot, não como ficou no jogo."""
        include = uses_stash(kind, self.stash_items, self.gear)
        state = lambda: stash_included(self.grab(), cube)
        self.park(cube)  # a dica do botão pode cobrir o ícone
        self.until(lambda: state() is not None)
        if state() is (not include):  # sem reconhecer o botão não clica: pode haver algo por cima dele
            self.click(self.at(cube, CUBE_BAG))
            self.park(cube)
        if not self.until(lambda: state() is include):
            raise Abort(tr('não consegui marcar "Incluir itens do baú" no cubo') if include
                        else tr('não consegui marcar "Excluir itens do baú" no cubo'))

    # 3 e 4) cubo
    def prepare_cube(self, kind):
        """Cubo vazio, em Único e pronto para preencher com o tipo."""
        panel = find(self.grab(), "set_title")
        if panel:  # sobrou aberta de um ciclo interrompido: fecha sem salvar
            self.click(self.at(panel, SET_CLOSE), wait=1.0)
        cube = self.window("cube_title", "btn_cube")
        self.park(cube)
        if not synthesis_shown(self.grab(), cube):
            self.click(self.at(cube, CUBE_FUNC))
            self.click(self.at(cube, CUBE_FUNC_SINTESE))
            self.park(cube)
            if not synthesis_shown(self.grab(), cube):
                raise Abort(tr("não consegui selecionar Síntese no cubo"))
        # Antes de qualquer outro clique: no Contínuo o botão de produzir fica aceso com o cubo vazio,
        # e um clique perdido (lista de níveis que não abre) fundiria em lote.
        if not single_mode(self.grab(), cube):  # o bot só funde um a um
            self.click(self.at(cube, CUBE_MODE))
            self.park(cube)
            if not single_mode(self.grab(), cube):
                raise Abort(tr("não consegui mudar o cubo de Contínuo para Único"))
        if any(slot_filled(self.grab(), *self.at(cube, s)) for s in SLOTS):  # sobra de ciclo interrompido
            self.click(self.at(cube, CUBE_RETURN))  # devolve ao inventário, não destrói
            if self.filled(cube)[1] and self.materials:  # mochila cheia: guardar os materiais abre espaço
                self.store_materials()
                self.click(self.at(cube, CUBE_RETURN))
            if self.filled(cube)[1]:
                raise Abort(tr("o cubo já tem itens; esvazie antes de ligar o bot"))
        if types_open(self.grab(), cube):  # o jogador deixou a lista de tipos aberta
            self.click(self.at(cube, CUBE_AUTOFILL_ARROW))
            self.park(cube)
        # O tipo vem antes do nível: nos tipos sem nível o jogo desliga a lista de níveis.
        if not type_shown(self.grab(), cube, kind):
            self.click(self.at(cube, CUBE_AUTOFILL_ARROW))
            self.click(self.at(cube, (-75, SYNTH_TYPES[kind][2])))
            self.park(cube)
            if not type_shown(self.grab(), cube, kind):
                raise Abort(tr("preenchimento automático não está em {type}", type=tr(SYNTH_TYPES[kind][0])))
        if kind in GEAR_TYPES:
            self.select_level(cube)
        self.set_stash(cube, kind)
        return cube

    def select_level(self, cube):
        if read_level(self.grab(), cube) == self.level:
            return
        # Se a lista não abrir, o clique no item cai no botão de produzir: só mexer com o cubo vazio.
        img, full = self.filled(cube)
        if full:
            raise Abort(tr("o cubo tem itens: o nível não foi trocado"))
        if not single_mode(img, cube):  # no Contínuo esse botão fundiria até com o cubo vazio
            raise Abort(tr("não consegui mudar o cubo de Contínuo para Único"))
        self.click(self.at(cube, CUBE_LEVEL))
        self.click(self.at(cube, (126, round(105 + 39.75 * self.level))))  # item do menu
        self.park(cube)
        if read_level(self.grab(), cube) != self.level:
            raise Abort(tr("não consegui selecionar o nível {level} no cubo", level=LEVELS[self.level]))

    def wanted(self, kind, top):
        """Graus (Comum até os 4 acima de Imortal) que o tipo pode fundir."""
        return [i <= top and not (i == 4 and self.level == 0 and kind in GEAR_TYPES) for i in range(9)]  # Lv1~10 não tem Imortal

    def boxes(self, kind, top):
        """Caixas do filtro nas linhas do tipo e como cada uma tem de ficar: {deslocamento: marcada}."""
        goal = {(-98 + 33 * i, 154 + 33 * row): on and (kind != MATERIALS or row in self.kinds)
                for row in SET_ROWS.get(kind, (self.level,)) for i, on in enumerate(self.wanted(kind, top))}
        return {**goal, SET_EXCLUDE_UNIQUE: True} if kind in GEAR_TYPES else goal

    def open_settings(self, cube):
        self.click(self.at(cube, CUBE_GEAR), wait=1.0)
        panel = self.until(lambda: find(self.grab(), "set_title"))
        if not panel:
            raise Abort(tr("janela de preenchimento automático não abriu"))
        return panel

    def read_settings(self, panel, tab, offsets):
        """(caixas marcadas, estado do Salvar). Exige duas leituras seguidas iguais, na aba certa; sem isso, None."""
        previous = None
        for _ in range(10):
            img = self.grab()
            current = {o: is_checked(img, *self.at(panel, o)) for o in offsets}, unsaved(img, panel)
            if find(img, "set_title") == panel and filter_tab(img, panel) == tab:
                if current == previous:
                    return current
                previous = current
            else:
                previous = None
            self.sleep(0.3)

    def close_settings(self, panel):
        if find(self.grab(), "set_title"):
            self.click(self.at(panel, SET_CLOSE), wait=1.0)
        if not self.until(lambda: find(self.grab(), "cube_title")):
            raise Abort(tr("o cubo não voltou depois de fechar o filtro"))

    def read_tab(self, panel, kind, goal):
        self.click(self.at(panel, (SYNTH_TYPES[kind][3], SET_TAB_Y)))
        self.park(panel)
        return self.read_settings(panel, SYNTH_TYPES[kind][3], goal)

    def check_cube(self, cube, img, kind):
        """Repete as travas na mesma imagem usada para decidir a fusão."""
        if (find(img, "cube_title") != cube
                or not synthesis_shown(img, cube)
                or (kind in GEAR_TYPES and read_level(img, cube) != self.level)
                or not type_shown(img, cube, kind)
                or not single_mode(img, cube)
                or stash_included(img, cube) != uses_stash(kind, self.stash_items, self.gear)):
            raise Abort(tr("o cubo mudou durante o ciclo: nada foi fundido"))

    def left_level(self, cube, img):
        """Sem 9 itens de nenhum grau marcado no nível escolhido, o jogo troca de nível sozinho."""
        return find(img, "cube_title") == cube and read_level(img, cube) != self.level

    def filled(self, cube):
        self.park(cube)
        img = self.grab()
        points = [self.at(cube, s) for s in SLOTS]
        return img, [p for p in points if slot_filled(img, *p)]

    def set_filter(self, cube, top):
        """Uma vez por volta, acerta as caixas de todos os tipos escolhidos numa abertura só do filtro do jogo.

        As mudanças de uma aba continuam pendentes ao ir para outra, e um Salvar grava todas e fecha a janela.
        """
        if self.filter_checked:
            return
        panel, changed, problem = self.open_settings(cube), False, None
        for kind in self.types:
            goal = self.boxes(kind, top)
            seen = self.read_tab(panel, kind, goal)
            wrong = [o for o in goal if seen and seen[0][o] != goal[o]]
            if wrong:
                self.log(tr("Ajustando o filtro: {type}", type=tr(SYNTH_TYPES[kind][0])))
                for offset in wrong:
                    self.click(self.at(panel, offset), wait=0.4)
                self.park(panel)
                changed = True
                seen = self.until(lambda: self.read_settings(panel, SYNTH_TYPES[kind][3], goal) == (goal, True)) and (goal, True)
            if seen != (goal, changed):  # o Salvar fica aceso só enquanto há mudança por gravar
                problem = tr("não consegui ajustar os graus do preenchimento")
                break
        if changed and not problem:
            self.click(self.at(panel, SET_SAVE), wait=1.0)
            # A janela só fecha sozinha quando o jogo gravou: reabrir para conferir é desnecessário.
            if not self.until(lambda: not find(self.grab(), "set_title")):
                problem = tr("o filtro não foi salvo: nada será fundido")
        self.close_settings(panel)
        if problem:
            raise Abort(problem)
        self.filter_checked = True

    def synthesize(self, cube, kind, top, dry_run):
        """Funde em sequência tudo o que o filtro (Comum até o grau `top`) entregar do tipo.

        Devolve True ao criar uma peça de grau marcado para guardar: varra o inventário antes de continuar.
        """
        self.set_filter(cube, top)
        allowed = {g for g, on in zip(GRADES, self.wanted(kind, top)) if on}
        name = tr(SYNTH_TYPES[kind][0])
        no_items = tr("{type}: sem itens para mais sínteses", type=name)
        for _ in range(500):
            self.click(self.at(cube, CUBE_AUTOFILL), wait=1.0)
            img, full = self.filled(cube)
            if kind in GEAR_TYPES and self.left_level(cube, img):
                if full:
                    self.click(self.at(cube, CUBE_RETURN))
                self.select_level(cube)  # deixa o cubo no nível do usuário para o preenchimento manual
                self.log(no_items)
                return
            if not full:
                self.log(no_items)
                return
            grades = {slot_grade(img, *p) for p in full}
            known = len(grades) == 1 and grades <= allowed
            if len(full) < 9:  # preenchimento incompleto: acabaram os itens; o filtro fica como está
                self.click(self.at(cube, CUBE_RETURN))
                self.log(no_items)
                return
            if not known:
                self.click(self.at(cube, CUBE_RETURN))
                raise Abort(tr("item fora da raridade permitida no cubo: nada foi fundido"))
            grade = grades.pop()
            self.check_cube(cube, img, kind)
            if dry_run:
                self.log(tr("Simulação: fundiria 9 itens {grade} ({type})", grade=tr(grade), type=name))
                self.click(self.at(cube, CUBE_RETURN))
                return
            self.click(self.at(cube, CUBE_CRAFT), wait=3.0)
            if not self.until(lambda: self.filled(cube)[1] == [self.at(cube, MIDDLE)], 6):
                raise Abort(tr("resultado da síntese não apareceu só no meio do cubo"))
            made = slot_grade(self.filled(cube)[0], *self.at(cube, MIDDLE))  # pode pular graus: 9 Comum já deram um Raro
            self.click(self.at(cube, MIDDLE), right=True, wait=1.0)
            emptied = lambda: not self.filled(cube)[1]
            if not self.until(emptied) and self.materials:  # mochila cheia: guardar os materiais abre espaço
                self.store_materials()
                self.click(self.at(cube, MIDDLE), right=True, wait=1.0)
            if not self.until(emptied):
                raise Abort(tr("não consegui retirar o item (inventário cheio?)"))
            self.fusions += 1
            self.log(tr("Fundido: 9 {grade} ({type})", grade=tr(grade), type=name))
            self.unscanned |= kind in GEAR_TYPES
            possible = [GRADES.index(made)] if made else range(top + 1)  # cor ilegível: pode ser qualquer um
            if (kind in GEAR_TYPES and self.gear and self.gear_first
                    and any(g <= top and gear.wanted_grade(self.gear_rules, g) for g in possible)):
                return True

    def protect_gear(self, dry_run):
        """Varre até não achar nada novo: o que cai durante uma varredura vai para o fim, fora da vista dela."""
        for _ in range(5):  # shortcut: teto de 5 passadas; nas seguintes só o que é novo abre balão
            before = self.stored, len(self.ignored)
            self.store_gear(dry_run)
            if (self.stored, len(self.ignored)) == before:
                return

    def fuse(self, top, dry_run):
        """Síntese de cada tipo escolhido. Item marcado que ficou no inventário só impede os tipos que podem gastá-lo."""
        for kind in self.types:
            while True:
                if kind in GEAR_TYPES and self.gear and self.gear_first and self.unscanned:
                    self.protect_gear(dry_run)  # o que foi criado ou caiu desde a última varredura pode ser marcado
                if kind in GEAR_TYPES and self.gear_first and any(grade <= top for grade in self.pending):
                    self.log(tr("{type}: não vou fundir, há item marcado para guardar que ficou no inventário",
                                type=tr(SYNTH_TYPES[kind][0])))
                    break
                if not self.synthesize(self.prepare_cube(kind), kind, top, dry_run):
                    break

    def ensure_hero(self):
        """Reabre a janela HERO com Tab, se o usuário permitiu."""
        seen = lambda: find(self.grab(), "btn_cube")
        if self.until(seen, 1.0):
            return
        if self.may_show:
            for _ in range(2):  # Tab abre e fecha: o 2º desfaz um 1º que fechou
                # O Windows só entrega o foco a quem acabou de usar o teclado.
                # Alt fica apertado durante a troca: o outro programa não vê o toque que abre o menu.
                win32api.keybd_event(win32con.VK_MENU, 0, 0, 0)
                try:
                    win32gui.SetForegroundWindow(self.hwnd)
                except win32gui.error:
                    pass
                finally:
                    win32api.keybd_event(win32con.VK_MENU, 0, win32con.KEYEVENTF_KEYUP, 0)
                self.sleep(0.3)
                if win32gui.GetForegroundWindow() != self.hwnd:
                    raise Abort(tr("não consegui dar o foco ao jogo para abrir a janela HERO"))
                self.log(tr("Abrindo a janela HERO (Tab)"))
                tap(win32con.VK_TAB)
                if self.until(seen):
                    return
        raise Abort(tr("abra a janela HERO (tecla Tab) no jogo"))

    def work(self, top, dry_run):
        """Baús, materiais e síntese; repete enquanto caírem baús durante a fusão."""
        if self.gear and not self.stashes_checked:
            self.ensure_hero()
            self.check_stashes()
        for _ in range(10):  # shortcut: teto de 10 voltas; o que sobrar fica para o próximo ciclo
            before = self.fusions + self.stored
            self.pending, self.filter_checked, self.unscanned = set(), False, True
            self.open_chests()
            if self.materials or self.synthesis or self.gear:
                self.ensure_hero()
            # Com Materiais na síntese só da mochila, guardar primeiro a esvaziaria: guarda o que sobrar dela.
            after = self.synthesis and MATERIALS in self.types and not self.stash_items
            if self.materials and not after:
                self.store_materials()
            if self.gear and self.gear_first:
                self.protect_gear(dry_run)
            if self.synthesis:
                self.fuse(top, dry_run)
            if self.materials and after:
                self.store_materials()
            if self.gear and self.unscanned:
                self.store_gear(dry_run)  # o que a síntese criou, ou o que ela deixou para trás
            # Sem liberar espaço nesta volta, repetir não adianta nada.
            if dry_run or self.fusions + self.stored == before or not find_chests(self.grab()):
                return
            self.log(tr("Caíram mais baús; repetindo"))

    def cycle(self, top, dry_run):
        """Se permitido, deixa o jogo na frente das outras janelas só enquanto trabalha."""
        hwnd = win32gui.FindWindow(None, GAME_TITLE)
        if not hwnd:
            raise Abort(tr("jogo não está aberto"))
        if not self.may_show:
            return self.work(top, dry_run)
        previous = win32gui.GetForegroundWindow()
        if win32gui.IsIconic(hwnd):
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        was_on_top = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE) & win32con.WS_EX_TOPMOST
        keep = win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE
        win32gui.SetWindowPos(hwnd, win32con.HWND_TOPMOST, 0, 0, 0, 0, keep)
        try:
            self.sleep(0.5)
            self.work(top, dry_run)
        finally:
            if not was_on_top:
                win32gui.SetWindowPos(hwnd, win32con.HWND_NOTOPMOST, 0, 0, 0, 0, keep)
            if previous and win32gui.GetForegroundWindow() == hwnd != previous:
                try:
                    win32gui.SetForegroundWindow(previous)  # devolve o foco ao que você estava usando
                except win32gui.error:
                    pass


def save_error_shot(game):
    try:
        cv2.imencode(".png", game.grab())[1].tofile(ERROR_SHOT)
    except Exception:  # a foto é só diagnóstico: nunca derruba o bot
        pass


BG, CARD, LINE, TEXT, MUTED = "#14161c", "#1d2029", "#2c3040", "#e8e9ee", "#8b90a3"
GOLD, GREEN, RED = "#f5b942", "#2fa66a", "#d1495b"
GRADE_COLORS = ["#8d929e", "#3f9e4d", "#3b7dd8", "#d9822b", "#c0392b"]
RARITY_COLORS = GRADE_COLORS + ["#8e44ad", "#c2185b", "#3aa6c4", "#b8962e", "#4b3f8f"]  # as dez do jogo
FONT = "Segoe UI"


def load_settings(path):
    """Escolhas da última vez.

    Arquivo ausente: tudo no padrão. Arquivo ilegível ou com valor inválido: o que der para aproveitar volta,
    a síntese fica desligada (o padrão dela destrói itens) e "problem" vem verdadeiro.
    """
    settings = {"language": "pt", "minutes": "10", "top": 2, "level": 8, "materials": True, "synthesis": True,
                "types": [0], "kinds": [0, 1, 3], "stash_items": False, "gear": False, "gear_count": 7, "gear_first": True,
                "dry": False, "show": True, "rules": {}, "problem": False}

    def whole(value, low, high):
        return type(value) is int and low <= value <= high

    try:
        with open(path, encoding="utf-8-sig") as f:  # o Bloco de Notas pode gravar com BOM
            saved = json.load(f)
        # o programa sempre grava todas as chaves: sem "synthesis" ou com chave estranha, alguém editou errado
        if (not isinstance(saved, dict) or not isinstance(saved.get("rules", {}), dict)
                or "synthesis" not in saved or set(saved) - set(settings)):
            raise ValueError
    except FileNotFoundError:
        return settings
    except (OSError, ValueError, RecursionError):
        return dict(settings, synthesis=False, problem=True)

    limits = {"top": (0, len(GRADES) - 1), "level": (0, len(LEVELS) - 1), "gear_count": (1, 7)}
    choices = {"types": len(SYNTH_TYPES), "kinds": len(KINDS)}
    for key, default in list(settings.items()):
        if key in ("rules", "problem") or key not in saved:
            continue
        value = saved[key]
        if key in limits:
            valid = whole(value, *limits[key])
        elif key in choices:
            valid = (isinstance(value, list) and value and all(whole(i, 0, choices[key] - 1) for i in value)
                     and len(set(value)) == len(value))
        elif key == "language":
            valid = value in lang.LANGUAGES
        elif key == "minutes":
            valid = isinstance(value, str) and len(value) <= 8
        else:
            valid = isinstance(value, type(default))
        if valid:
            settings[key] = value
        else:
            settings["problem"] = True
    groups = (len(gear.TYPES), len(gear.ALL_GRADES))
    for number, rule in saved.get("rules", {}).items():
        if (number in map(str, range(1, 8)) and isinstance(rule, list) and len(rule) == 2
                and all(isinstance(group, list) and all(whole(i, 0, limit - 1) for i in group)
                        for group, limit in zip(rule, groups))):
            settings["rules"][int(number)] = (set(rule[0]), set(rule[1]))
        else:
            settings["problem"] = True
    if settings["problem"]:
        settings["synthesis"] = False
    return settings


class App:
    def __init__(self, root):
        self.root = root
        self.stop = threading.Event()
        self.worker = None
        self.game = None
        self.next_run = None
        self.asking = False
        # Escala do monitor, menor se a janela não couber na tela: ela chega a 900 px em 100% e as letras crescem um pouco mais.
        self.k = min(root.winfo_fpixels("1i") / 96, (root.winfo_screenheight() - 80) / 960)
        root.tk.call("tk", "scaling", self.k * 96 / 72)
        root.title(f"TBH Bot {VERSION}")
        root.configure(bg=BG)
        root.resizable(False, False)
        root.attributes("-topmost", True)
        self.locked = []  # controles travados enquanto o bot roda
        self.sections = []  # (variável, botão, cartão, título, corpo)
        saved = load_settings(CONFIG)
        self.can_save = True
        if saved["problem"]:
            backup = CONFIG + ".bak"
            if os.path.exists(backup):  # a primeira cópia costuma ser a que tem as regras: nunca por cima
                backup += time.strftime(".%Y%m%d-%H%M%S")
            try:
                shutil.copyfile(CONFIG, backup)
            except OSError:
                self.can_save = False  # sem cópia, o arquivo do jogador não é sobrescrito
        self.top, self.level = saved["top"], saved["level"]
        self.minutes = tk.StringVar(value=saved["minutes"])
        self.materials = tk.BooleanVar(value=saved["materials"])
        self.synthesis = tk.BooleanVar(value=saved["synthesis"])
        self.types, self.kinds, self.stash_items = set(saved["types"]), set(saved["kinds"]), saved["stash_items"]
        self.gear = tk.BooleanVar(value=saved["gear"])
        self.gear_count, self.editing = saved["gear_count"], 1
        self.rules = {n: saved["rules"].get(n, (set(), set())) for n in range(1, 8)}
        self.gear_first = saved["gear_first"]
        self.dry = tk.BooleanVar(value=saved["dry"])
        self.show = tk.BooleanVar(value=saved["show"])
        self.history = []  # o registro sobrevive à troca de idioma
        self.language = lang.current = saved["language"]
        self.build()
        self.open_tab("Início")
        self.refresh()
        if saved["problem"]:
            self.log(tr("PAREI: as configurações salvas têm erro. A síntese ficou desligada; confira tudo antes de ligar. ")
                     + (tr("Cópia do arquivo em tbhbot_config.json.bak") if self.can_save else tr("O arquivo não foi alterado")))
        self.minutes.trace_add("write", lambda *_: self.save())
        self.esc_down = False
        self.poll_esc()
        self.tick()

    def build(self):
        body = tk.Frame(self.root, bg=BG, padx=self.px(16), pady=self.px(12))
        body.pack()
        self.body = body

        header = tk.Frame(body, bg=BG)
        header.pack(fill="x")
        tk.Label(header, text="TBH Bot", bg=BG, fg=GOLD, font=(FONT, 18, "bold")).pack(side="left")
        self.status = tk.Label(header, bg=CARD, fg=MUTED, font=(FONT, 10, "bold"), padx=self.px(10), pady=self.px(4))
        self.status.pack(side="right")
        for code in reversed(lang.LANGUAGES):
            chip = self.chip(header, code.upper(), lambda c=code: self.set_language(c))
            chip.pack(side="right", padx=(0, self.px(6 if code == lang.LANGUAGES[-1] else 2)))
            self.paint(chip, code == self.language)

        self.button = tk.Button(body, command=self.toggle, relief="flat", bd=0, fg="white", activeforeground="white",
                                font=(FONT, 14, "bold"), cursor="hand2", pady=self.px(6))
        self.button.pack(fill="x", pady=(self.px(10), self.px(2)))
        tk.Label(body, text=tr("ESC liga e desliga, mesmo com outro programa em foco."), bg=BG, fg=MUTED,
                 font=(FONT, 9)).pack()

        bar = tk.Frame(body, bg=BG)
        bar.pack(fill="x", pady=(self.px(10), 0))
        holder = tk.Frame(body, bg=BG)  # as abas ocupam o mesmo lugar: trocar de aba não muda o tamanho
        holder.pack(fill="x")
        self.tabs = {}
        for column, (name, build) in enumerate((("Início", self.build_home), ("Funções", self.build_functions),
                                                ("Baús de itens", self.build_stashes),
                                                ("Resumo", self.build_summary))):
            button = tk.Button(bar, text=tr(name), command=lambda n=name: self.open_tab(n), relief="flat", bd=0,
                               cursor="hand2", font=(FONT, 10, "bold"), pady=self.px(5))
            button.grid(row=0, column=column, sticky="ew", padx=self.px(1))
            bar.columnconfigure(column, weight=1, uniform="tab")
            page = tk.Frame(holder, bg=BG)
            page.grid(row=0, column=0, sticky="nsew")
            build(page)
            self.tabs[name] = (button, page)
        holder.columnconfigure(0, minsize=self.px(430))

    def set_language(self, code):
        if code == self.language or self.running():
            return
        self.language = lang.current = code
        self.body.destroy()
        self.locked, self.sections = [], []
        self.build()
        for line in self.history:
            self._write(line, keep=False)
        self.open_tab("Início")
        self.refresh()
        self.tick(again=False)

    def open_tab(self, name):
        for other, (button, page) in self.tabs.items():
            on = other == name
            button.configure(bg=CARD if on else BG, fg=GOLD if on else MUTED, activebackground=CARD, activeforeground=GOLD)
        self.tabs[name][1].tkraise()

    def build_home(self, parent):
        card = self.card(parent, tr("REPETIR A CADA"))
        row = tk.Frame(card, bg=CARD)
        row.pack(fill="x")
        self.chip(row, "−", lambda: self.step(-5)).pack(side="left")
        self.entry = tk.Entry(row, textvariable=self.minutes, width=5, justify="center", relief="flat", bg=BG, fg=TEXT,
                              insertbackground=TEXT, disabledbackground=BG, disabledforeground=MUTED, font=(FONT, 16, "bold"))
        self.entry.pack(side="left", padx=self.px(6), ipady=self.px(2))
        self.chip(row, "+", lambda: self.step(5)).pack(side="left")
        tk.Label(row, text="min", bg=CARD, fg=MUTED, font=(FONT, 10)).pack(side="left", padx=self.px(8))
        for value in (60, 40, 20, 10):
            self.chip(row, str(value), lambda v=value: self.set_minutes(v)).pack(side="right", padx=(self.px(4), 0))

        card = self.card(parent, tr("NESTE CICLO"))
        self.summary = [tk.Label(card, bg=CARD, font=(FONT, 10), anchor="w", justify="left", wraplength=self.px(400)) for _ in range(4)]
        for line in self.summary:
            line.pack(fill="x")

        row = tk.Frame(parent, bg=BG)
        row.pack(fill="x", pady=(self.px(10), 0))
        self.chest_count = self.stat(row, tr("baús abertos"), 0)
        self.stored_count = self.stat(row, tr("itens guardados"), 1)
        self.fusion_count = self.stat(row, tr("fusões feitas"), 2)

        self.text = tk.Text(parent, width=54, height=10, state="disabled", font=("Consolas", 9), bg=CARD, fg=TEXT,
                            relief="flat", padx=self.px(8), pady=self.px(6), wrap="word")
        self.text.pack(fill="both", expand=True, pady=(self.px(10), 0))
        for tag, color in (("bad", RED), ("good", GREEN)):
            self.text.tag_configure(tag, foreground=color)

    def build_functions(self, parent):
        self.section(parent, tr("Abrir baús"), None, tr("De estágio, comuns e da peste."))
        self.section(parent, tr("Guardar materiais"), self.materials, tr("Aba da bigorna (DLC). Desligue se você não tem."))

        body = self.section(parent, tr("Fazer a síntese"), self.synthesis, None)
        self.label(body, tr("O que fundir"))
        self.synth_chips = self.chips(body, [kind[0] for kind in SYNTH_TYPES], 5, lambda i: self.flip_choice(self.types, i))
        self.synth_chips[0].master.columnconfigure(tuple(range(5)), uniform="")  # larguras iguais alargariam a janela
        self.kind_chips = self.chips(body, KINDS, 4, lambda i: self.flip_choice(self.kinds, i))
        self.label(body, tr("Nível (só equipamento e acessórios)"))
        self.level_chips = self.chips(body, LEVELS, 5, self.choose_level)
        self.label(body, tr("Fundir até a raridade"))
        self.grade_chips = self.chips(body, GRADES, 5, self.choose)
        self.hint = self.note(body)
        self.label(body, tr("De onde tirar os itens"))
        self.source_chips = self.chips(body, ["Só da mochila", "Mochila e baú"], 2, lambda i: self.pick("stash_items", i == 1))
        self.source_hint = self.note(body)
        self.note(body).configure(text=tr("Relíquias e relicários contaminados não entram na síntese."))

        card = self.card(parent, tr("OPÇÕES"))
        for text, var in ((tr("Simular (não funde nem guarda equipamento)"), self.dry),
                          (tr("Abrir o jogo se estiver atrás de outra janela"), self.show)):
            check = tk.Checkbutton(card, text=text, variable=var, command=self.refresh, bg=CARD, fg=TEXT, selectcolor=BG,
                                   activebackground=CARD, activeforeground=TEXT, font=(FONT, 10), bd=0, highlightthickness=0)
            check.pack(anchor="w")
            self.locked.append(check)

    def build_stashes(self, parent):
        body = self.section(parent, tr("Guardar equipamentos"), self.gear, None)
        row = tk.Frame(body, bg=CARD)
        row.pack(fill="x")
        tk.Label(row, text=tr("Baús numerados que você tem"), bg=CARD, fg=TEXT, font=(FONT, 9)).pack(side="left")
        self.chip(row, "+", lambda: self.count_tabs(1)).pack(side="right")
        self.count_label = tk.Label(row, bg=CARD, fg=TEXT, width=3, font=(FONT, 12, "bold"))
        self.count_label.pack(side="right")
        self.chip(row, "−", lambda: self.count_tabs(-1)).pack(side="right")
        self.label(body, tr("Configurar o baú número"))
        self.tab_chips = self.chips(body, [str(n) for n in range(1, 8)], 7, lambda i: self.pick("editing", i + 1))
        self.rule_label = self.note(body)
        self.label(body, tr("Peças"))
        self.type_chips = self.chips(body, [name for name, _, _ in gear.TYPES], 3, lambda i: self.flip(0, i))
        self.label(body, tr("Raridades"))
        self.rarity_chips = self.chips(body, gear.ALL_GRADES, 5, lambda i: self.flip(1, i))
        self.chip(body, tr("Limpar este baú"), self.clear_rule).pack(anchor="e", pady=(self.px(4), 0))
        self.label(body, tr("Quando guardar"))
        self.when_chips = self.chips(body, [tr("Antes da síntese"), tr("Depois da síntese")], 2,
                                     lambda i: self.pick("gear_first", i == 0))
        self.when_hint = self.note(body)


    def build_summary(self, parent):
        card = self.card(parent, tr("RESUMO DOS BAÚS"))
        self.rule_lines = [tk.Label(card, bg=CARD, font=(FONT, 9), anchor="w", justify="left", wraplength=self.px(400))
                           for _ in range(7)]
        for line in self.rule_lines:
            line.pack(fill="x")

    def note(self, parent):
        note = tk.Label(parent, bg=CARD, fg=MUTED, font=(FONT, 9), anchor="w", justify="left", wraplength=self.px(390))
        note.pack(fill="x", pady=(self.px(4), 0))
        return note

    # peças visuais
    def px(self, value):
        return round(value * self.k)

    def card(self, parent, title):
        card = tk.Frame(parent, bg=CARD, padx=self.px(12), pady=self.px(8), highlightbackground=LINE, highlightthickness=1)
        card.pack(fill="x", pady=(self.px(10), 0))
        tk.Label(card, text=title, bg=CARD, fg=MUTED, font=(FONT, 9, "bold")).pack(anchor="w", pady=(0, self.px(4)))
        return card

    def section(self, parent, title, var, subtitle):
        """Bloco de uma função: botão de liga/desliga no título; desligado, as opções somem."""
        card = tk.Frame(parent, bg=CARD, padx=self.px(12), pady=self.px(8), highlightthickness=2)
        card.pack(fill="x", pady=(self.px(10), 0))
        row = tk.Frame(card, bg=CARD)
        row.pack(fill="x")
        name = tk.Label(row, text=title, bg=CARD, font=(FONT, 11, "bold"))
        name.pack(side="left")
        switch = tk.Button(row, relief="flat", bd=0, width=13, font=(FONT, 9, "bold"), pady=self.px(2))
        switch.pack(side="right")
        if var is None:
            switch.configure(text=tr("SEMPRE"), bg=LINE, fg=MUTED, activebackground=LINE, activeforeground=MUTED)
        else:
            switch.configure(cursor="hand2", command=lambda: (var.set(not var.get()), self.refresh()))
            self.locked.append(switch)
        body = tk.Frame(card, bg=CARD, width=self.px(390))
        if subtitle:
            tk.Label(card, text=subtitle, bg=CARD, fg=MUTED, font=(FONT, 9), anchor="w").pack(fill="x")
        self.sections.append((var, switch, card, name, body))
        return body

    def label(self, parent, text):
        tk.Label(parent, text=text.upper(), bg=CARD, fg=MUTED, font=(FONT, 8, "bold")).pack(anchor="w", pady=(self.px(6), self.px(2)))

    def chips(self, parent, names, columns, command):
        row = tk.Frame(parent, bg=CARD)
        row.pack(fill="x")
        chips = []
        for i, name in enumerate(names):
            chip = self.chip(row, tr(name), lambda i=i: command(i))
            chip.grid(row=i // columns, column=i % columns, sticky="ew", padx=self.px(2), pady=self.px(2))
            row.columnconfigure(i % columns, weight=1, uniform="chip")
            chips.append(chip)
        return chips

    def chip(self, parent, text, command):
        chip = tk.Button(parent, text=text, command=command, relief="flat", bd=0, bg=LINE, fg=TEXT, cursor="hand2",
                         activebackground=GOLD, activeforeground=BG, disabledforeground=MUTED,
                         font=(FONT, 9, "bold"), padx=self.px(6), pady=self.px(2))
        self.locked.append(chip)
        return chip

    def paint(self, chip, on, color=None, text="white"):
        color = color or GOLD
        chip.configure(bg=color if on else LINE, fg=(BG if color == GOLD else text) if on else MUTED,
                       disabledforeground=(BG if color == GOLD else text) if on else MUTED)

    def stat(self, parent, label, column):
        box = tk.Frame(parent, bg=CARD, pady=self.px(6))
        box.grid(row=0, column=column, sticky="ew", padx=self.px(3))
        parent.columnconfigure(column, weight=1, uniform="stat")
        value = tk.Label(box, text="0", bg=CARD, fg=TEXT, font=(FONT, 16, "bold"))
        value.pack()
        tk.Label(box, text=label, bg=CARD, fg=MUTED, font=(FONT, 9)).pack()
        return value

    # ações
    def set_minutes(self, value):
        self.minutes.set(f"{value:g}")

    def choose(self, top):
        self.top = top
        self.refresh()

    def choose_level(self, level):
        self.level = level
        self.refresh()

    def pick(self, name, value):
        setattr(self, name, value)
        self.refresh()

    def flip(self, group, index):
        self.rules[self.editing][group].symmetric_difference_update({index})
        self.refresh()

    def flip_choice(self, chosen, index):
        """A última opção ligada não desliga: a seleção nunca fica vazia."""
        if chosen != {index}:
            chosen ^= {index}
        self.refresh()

    def clear_rule(self):
        for group in self.rules[self.editing]:
            group.clear()
        self.refresh()

    def active_rules(self):
        """Só os baús que o jogador tem e que recebem alguma coisa."""
        return {n: (set(t), set(g)) for n, (t, g) in self.rules.items() if n <= self.gear_count and (t or g)}

    def count_tabs(self, delta):
        self.gear_count = min(max(self.gear_count + delta, 1), 7)
        self.editing = min(self.editing, self.gear_count)
        self.refresh()

    def save(self):
        """Grava as escolhas a cada mudança: fechar o programa de qualquer jeito não perde nada."""
        if not self.can_save:
            return
        settings = {"language": self.language, "minutes": self.minutes.get()[:8], "top": self.top, "level": self.level,
                    "materials": self.materials.get(), "synthesis": self.synthesis.get(), "types": sorted(self.types),
                    "kinds": sorted(self.kinds), "stash_items": self.stash_items, "gear": self.gear.get(),
                    "gear_count": self.gear_count, "gear_first": self.gear_first, "dry": self.dry.get(),
                    "show": self.show.get(),
                    "rules": {n: [sorted(t), sorted(g)] for n, (t, g) in self.rules.items() if t or g}}
        try:
            with open(CONFIG + ".tmp", "w", encoding="utf-8") as f:
                json.dump(settings, f, indent=1)
                f.flush()
                os.fsync(f.fileno())  # queda de energia não deixa um arquivo vazio no lugar
            os.replace(CONFIG + ".tmp", CONFIG)  # nunca deixa o arquivo pela metade
        except OSError:
            pass  # pasta sem permissão de escrita: vale só para esta vez

    def fuse_top(self):
        limited = self.level == 0 and self.types <= set(GEAR_TYPES)
        return min(self.top, 3) if limited else self.top  # Lv1~10 não tem Imortal

    def type_names(self, kinds):
        """Nomes dos tipos, com o nível nos que têm nível."""
        return ", ".join(tr(SYNTH_TYPES[i][0]) + (f" Lv{LEVELS[self.level]}" if i in GEAR_TYPES else "") for i in sorted(kinds))

    def stash_types(self):
        """Tipos escolhidos que vão mesmo usar os itens do baú."""
        return {i for i in self.types if uses_stash(i, self.stash_items, self.gear.get())}

    def refresh(self):
        """Redesenha o que está ligado, escolhido e o resumo do ciclo."""
        for var, switch, card, name, body in self.sections:
            on = var is None or var.get()
            card.configure(highlightbackground=GREEN if on else LINE, highlightcolor=GREEN if on else LINE)
            name.configure(fg=TEXT if on else MUTED)
            if var is not None:
                switch.configure(text=tr("● LIGADO") if on else tr("○ DESLIGADO"), bg=GREEN if on else LINE,
                                 fg="white" if on else MUTED, activebackground=GREEN if on else LINE,
                                 activeforeground="white", disabledforeground="white" if on else MUTED)
                if on and body.winfo_children():
                    body.pack(fill="x")
                else:
                    body.pack_forget()
        for i, chip in enumerate(self.level_chips):
            self.paint(chip, i == self.level)
        top = self.fuse_top()
        for i, chip in enumerate(self.grade_chips):
            self.paint(chip, i <= top, GRADE_COLORS[i])
        for chips, chosen in ((self.synth_chips, self.types), (self.kind_chips, self.kinds)):
            for i, chip in enumerate(chips):
                self.paint(chip, i in chosen)
        if MATERIALS in self.types:
            self.kind_chips[0].master.pack(fill="x", after=self.synth_chips[0].master)
        else:
            self.kind_chips[0].master.pack_forget()
        risky, names = top >= 3, self.type_names(self.types)
        unique = tr(" Equipamento único fica de fora.") if self.types & set(GEAR_TYPES) else ""
        self.hint.configure(fg=GOLD if risky else MUTED,
                            text=(tr("Atenção: vai destruir itens {grades}: {types}.", types=names,
                                     grades=tr(" e ").join(tr(g) for g in GRADES[3:top + 1])) if risky
                                  else tr("Funde de Comum até {grade}: {types}.", grade=tr(GRADES[top]), types=names)) + unique)
        for i, chip in enumerate(self.source_chips):
            self.paint(chip, (i == 1) == self.stash_items)
        from_stash = self.stash_types()
        notes = [tr("Destrói também itens guardados no baú.") if from_stash
                 else tr("Nada do baú é usado.")]
        if self.stash_items and from_stash != self.types:
            notes.append(tr("Equipamento e acessórios só da mochila: Guardar equipamentos ligado."))
        self.source_hint.configure(text=" ".join(notes), fg=GOLD if from_stash else MUTED)
        self.count_label.configure(text=str(self.gear_count))
        active = self.active_rules()
        for i, chip in enumerate(self.tab_chips):
            self.paint(chip, i + 1 == self.editing)
            chip.configure(text=f"{i + 1} •" if i + 1 in active else str(i + 1))
            chip.grid() if i < self.gear_count else chip.grid_remove()
        types, grades = self.rules[self.editing]
        self.rule_label.configure(text=tr("Baú {n}: {rule}.\nNada marcado num grupo vale qualquer um.", n=self.editing,
                                          rule=gear.describe((types, grades))))
        for i, chip in enumerate(self.type_chips):
            self.paint(chip, i in types)
        for i, chip in enumerate(self.rarity_chips):
            self.paint(chip, i in grades, RARITY_COLORS[i])
        for n, line in enumerate(self.rule_lines, 1):
            line.configure(text=tr("Baú {n}: {rule}", n=n, rule=gear.describe(self.rules[n])), fg=TEXT if n in active else MUTED)
            line.pack(fill="x") if n <= self.gear_count else line.pack_forget()
        for i, chip in enumerate(self.when_chips):
            self.paint(chip, (i == 0) == self.gear_first)
        self.when_hint.configure(text=tr("O que estiver marcado é guardado primeiro e não é fundido.") if self.gear_first
                                 else tr("Funde primeiro: item marcado dentro da raridade da síntese pode ser destruído."),
                                 fg=MUTED if self.gear_first else GOLD)
        self.refresh_summary()
        self.save()

    def refresh_summary(self):
        synthesis, storing = self.synthesis.get(), self.gear.get()
        sim = tr(" (simulação)") if self.dry.get() else ""
        materials = (tr("Guardar materiais"), self.materials.get())
        if not storing:
            gear_line = (tr("Guardar equipamentos"), False)
        elif self.active_rules():
            numbers = ", ".join(map(str, self.active_rules()))
            gear_line = (tr("Guardar equipamentos nos baús {numbers}{sim}", numbers=numbers, sim=sim), True)
        else:
            gear_line = (tr("Guardar equipamentos: defina o que vai em cada baú"), None)
        fuse = (tr("Síntese até {grade}: {types}{stash}{sim}", grade=tr(GRADES[self.fuse_top()]), types=self.type_names(self.types),
                   stash=tr(", com itens do baú") if self.stash_types() else "", sim=sim) if synthesis else tr("Síntese"), synthesis)
        steps = [gear_line, fuse] if self.gear_first else [fuse, gear_line]
        steps.insert(steps.index(fuse) + 1 if synthesis and MATERIALS in self.types and not self.stash_items else 0, materials)
        steps.insert(0, (tr("Abrir baús"), True))
        for line, (text, on) in zip(self.summary, steps):
            mark, color = ("!", GOLD) if on is None else ("✔", TEXT) if on else ("✖", MUTED)
            line.configure(text=f"{mark}  {text}" + ("" if on is not False else tr(" — desligado")), fg=color)

    def read_minutes(self):
        try:
            value = float(self.minutes.get().replace(",", "."))
        except ValueError:
            return None
        return value if 0.5 <= value <= 1440 else None

    def step(self, delta):
        self.set_minutes(min(max((self.read_minutes() or 10) + delta, 1), 1440))

    def poll_esc(self):
        down = bool(win32api.GetAsyncKeyState(win32con.VK_ESCAPE) & 0x8000)
        if down and not self.esc_down and not self.asking:
            self.toggle()
        self.esc_down = down
        self.root.after(30, self.poll_esc)

    def tick(self, again=True):
        """Estado, contagem regressiva e contadores."""
        on = self.running()
        if not on:
            text, color = tr("● DESLIGADO"), MUTED
        elif self.stop.is_set():
            text, color = tr("● PARANDO"), RED
        elif self.next_run:
            left = max(int(self.next_run - time.monotonic()), 0)
            text, color = tr("● PRÓXIMO EM {time}", time=f"{left // 60:02d}:{left % 60:02d}"), GOLD
        else:
            text, color = tr("● EXECUTANDO"), GREEN
        self.status.configure(text=text, fg=color)
        self.button.configure(text=tr("DESLIGAR  (ESC)") if on else tr("LIGAR  (ESC)"), bg=RED if on else GREEN,
                              activebackground=RED if on else GREEN)
        for widget in self.locked + [self.entry]:
            widget.configure(state="disabled" if on else "normal")
        if self.game:
            self.chest_count.configure(text=str(self.game.chests))
            self.fusion_count.configure(text=str(self.game.fusions))
            self.stored_count.configure(text=str(self.game.stored))
        if again:
            self.root.after(200, self.tick)

    def log(self, message):
        try:
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%d/%m %H:%M:%S')} {message}\n")
        except OSError:
            pass  # sem arquivo, o registro continua na janela
        self.root.after(0, self._write, f"{time.strftime('%H:%M:%S')} {message}\n")

    def _write(self, line, keep=True):
        if keep:
            self.history = self.history[-199:] + [line]
        tag = ("bad" if any(w in line for w in ("PAREI", "ERRO", "STOPPED", "ERROR"))
               else "good" if "Fundido" in line or "Synthesized" in line else "")
        self.text.configure(state="normal")
        self.text.insert("end", line, tag)
        self.text.see("end")
        self.text.configure(state="disabled")

    def running(self):
        return self.worker is not None and self.worker.is_alive()

    def toggle(self):
        if self.running():
            if not self.stop.is_set():
                self.stop.set()
                self.log(tr("Desligando"))
            return
        minutes = self.read_minutes()
        if minutes is None:
            self.log(tr("Minutos inválidos (use de 0,5 a 1440)"))
            return
        self.open_tab("Início")  # é onde aparecem o registro e os contadores
        if self.gear.get() and not self.active_rules():
            self.log(tr("PAREI: defina o que vai em cada baú, ou desligue Guardar equipamentos"))
            return
        top, from_stash = self.fuse_top(), self.stash_types()
        if (top >= 3 or from_stash) and self.synthesis.get() and not self.dry.get():
            self.asking = True
            yes = messagebox.askyesno(
                tr("Fundir estes itens?"),
                tr("O bot vai fundir itens de Comum até {grade}: {types}.", grade=tr(GRADES[top]), types=self.type_names(self.types))
                + (tr("\n\nOs itens guardados no baú também serão usados: {types}.", types=self.type_names(from_stash)) if from_stash else "")
                + tr("\n\nIsso destrói os itens e não tem volta. Ligar mesmo assim?"), icon="warning", default="no", parent=self.root)
            self.asking = False
            if not yes:
                return
        self.stop.clear()
        self.next_run = None
        self.game = Game(self.stop, self.log)
        self.game.may_show = self.show.get()
        self.game.level = self.level
        self.game.materials, self.game.synthesis = self.materials.get(), self.synthesis.get()
        self.game.types, self.game.kinds, self.game.stash_items = sorted(self.types), set(self.kinds), self.stash_items
        self.game.gear, self.game.gear_first = self.gear.get(), self.gear_first
        self.game.gear_count, self.game.gear_rules = self.gear_count, self.active_rules()
        self.worker = threading.Thread(target=self.run, args=(self.game, minutes, self.top, self.dry.get()), daemon=True)
        self.worker.start()

    def run(self, game, minutes, top, dry_run):
        try:
            self.log(tr("Ligado. Começo em 5 s (ESC cancela)"))
            game.sleep(5)
            while True:
                self.next_run = None
                try:
                    game.cycle(top, dry_run)
                except Stop:
                    raise
                except Fatal as error:
                    self.log(tr("PAREI: {error}", error=error))
                    save_error_shot(game)
                    return
                except Exception as error:  # falha: registra e tenta de novo no próximo ciclo
                    known = isinstance(error, Abort)
                    self.log(tr("PAREI este ciclo: {error}", error=error) if known
                             else tr("ERRO: {kind}: {error}", kind=type(error).__name__, error=error))
                    save_error_shot(game)
                self.log(tr("Próximo ciclo em {minutes} min", minutes=f"{minutes:g}"))
                self.next_run = time.monotonic() + minutes * 60
                game.sleep(minutes * 60)
        except Stop:
            self.log(tr("Desligado"))


if __name__ == "__main__":
    if "--check" in sys.argv:  # confere se o .exe achou e abriu todos os modelos
        names = ("anvil_on btn_cube btn_stash chest chest_plague chest_stage chest_stage_plague cube_title "
                 "inv_plus inv_sort only_bag set_title stash_and_bag stash_title synth_icon").split()
        names += [f"lv{i}" for i in range(len(LEVELS))] + [icon for _, icon, _, _ in SYNTH_TYPES]
        ok = all(load(n) is not None for n in names)
        gear.Ocr().read(np.zeros((60, 200, 3), np.uint8))  # o ocr.ps1 foi junto e o Windows tem OCR
        sys.exit(0 if ok else 1)
    window = tk.Tk()
    App(window)
    window.mainloop()
    sys.exit(0)
