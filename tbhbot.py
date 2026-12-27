"""Bot do TBH: abre baús, guarda materiais e sintetiza equipamento Lv80~90 até a raridade escolhida."""
import ctypes
import os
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

ctypes.windll.shcore.SetProcessDpiAwareness(2)

BASE = os.path.dirname(os.path.abspath(__file__))
GAME_TITLE = "TaskBarHero"
HOME = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
LOG = os.path.join(HOME, "tbhbot.log")
ERROR_SHOT = os.path.join(HOME, "tbhbot_erro.png")  # tela do jogo na última parada
THRESHOLD = 0.82

# Deslocamentos em pixels a partir do centro do título de cada janela.
STASH_ANVIL = (-189, 66)


class Stop(Exception):
    """Usuário desligou o bot."""


class Abort(Exception):
    """Algo inesperado na tela: parar sem clicar em mais nada."""


def load(name):
    try:
        data = np.fromfile(os.path.join(BASE, "templates", name + ".png"), np.uint8)
    except OSError:
        raise Abort(f"modelo ausente: {name}") from None
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def find(img, name):
    """Centro (x, y) do modelo na imagem, ou None."""
    model = load(name)
    _, score, _, (x, y) = cv2.minMaxLoc(cv2.matchTemplate(img, model, cv2.TM_CCOEFF_NORMED))
    # "Lv.30~50" marca 0,90 contra o modelo "Lv.80~90": esse precisa de limiar mais alto.
    if score < (0.95 if name == "lv8090" else THRESHOLD):
        return None
    h, w = model.shape[:2]
    return x + w // 2, y + h // 2


def patch(img, x, y, r):
    return img[max(y - r, 0):y + r, max(x - r, 0):x + r]


def find_chests(img):
    """Balões de baú acima dos heróis: azul (estágio) e marrom (comum)."""
    found = []
    for name in ("chest_stage", "chest"):
        model = load(name)
        scores = cv2.matchTemplate(img, model, cv2.TM_CCOEFF_NORMED)
        h, w = model.shape[:2]
        for y, x in zip(*np.where(scores >= 0.85)):
            point = (int(x) + w // 2, int(y) + h // 2)
            if all(abs(point[0] - p) > w or abs(point[1] - q) > h for p, q in found):
                found.append(point)
    return found


class Game:
    def __init__(self, stop_event, log):
        self.stop = stop_event
        self.log = log
        self.hwnd = 0
        self.origin = (0, 0)
        self.filter = None  # graus já marcados no jogo nesta sessão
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
            raise Abort("jogo não está aberto")
        left, top, right, bottom = win32gui.GetWindowRect(self.hwnd)
        vx, vy, vw, vh = (win32api.GetSystemMetrics(i) for i in (76, 77, 78, 79))
        left, top = max(left, vx), max(top, vy)
        w, h = min(right, vx + vw) - left, min(bottom, vy + vh) - top
        if w <= 0 or h <= 0:
            raise Abort("janela do jogo fora da tela ou minimizada")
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
                raise Abort("o mouse foi movido durante um clique")
            if attempt and self.is_game_at(x, y):
                break
        else:
            raise Abort("outra janela está na frente do jogo")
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
                raise Abort("abra a janela HERO (tecla Tab) no jogo")
            self.click(point, wait=1.2)
            anchor = self.until(lambda: find(self.grab(), title))
        if not anchor:
            raise Abort(f"não consegui abrir a janela ({title})")
        return anchor

    # 1) baús
    def open_chests(self):
        for i in range(20):  # cada balão acumula até 10 baús
            chests = find_chests(self.grab())
            if not chests:
                return
            self.log("Abrindo baú")
            chest = chests[i % len(chests)]  # alterna: um balão travado não impede o outro
            try:
                self.click(chest, right=True, wait=0.8)
            except Abort as error:
                if "mouse" in str(error):
                    raise
                # O balão muda de lugar quando sobra só um: baú nunca derruba o ciclo.
                self.log(f"Baú pulado: {error}")
                return
            self.chests += 1
            self.park(chest)

    # 2) stash de materiais
    def store_materials(self):
        stash = self.window("stash_title", "btn_stash")
        self.click(self.at(stash, STASH_ANVIL))
        self.park(stash)
        if not find(self.grab(), "anvil_on"):
            raise Abort("aba de materiais (bigorna) não ficou selecionada")
        button = find(self.grab(), "guardar")
        if not button:
            raise Abort("botão Guardar Tudo não encontrado")
        self.log("Guardando materiais")
        self.click(button, wait=1.0)
