"""Reconhece o equipamento pelo balão do jogo (OCR do Windows) e as abas de baú."""
import difflib
import os
import re
import subprocess
import sys
import tempfile
import unicodedata

import cv2
from lang import tr
import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))

# (nome na janela, primeira palavra dos nomes em português, última palavra dos nomes em inglês)
TYPES = [("Arma principal", "espada lamina cutlass rapieira arco cajado cetro besta machado",
          "sword blade cutlas rapier bow staff scepter crossbow axe"),
         ("Arma secundária", "flecha orbe tomo virote machadinha broquel escudo", "arrow orb tome bolt hatchet buckler shield"),
         ("Capacete", "elmo capacete", "helmet"), ("Armadura", "armadura peitoral cota", "armor plate mail"),
         ("Luvas", "luvas", "gloves"), ("Botas", "botas", "boots"), ("Amuleto", "amuleto pingente", "amulet pendant"),
         ("Brinco", "brinco", "earring"), ("Anel", "anel", "ring"), ("Braçadeira", "bracadeira bracelete", "bracer")]
ALL_GRADES = ["Comum", "Incomum", "Raro", "Lendário", "Imortal", "Arcano", "Além", "Celestial", "Divino", "Cósmico"]
CAPACITY = 49  # espaços de um baú: 7 x 7


def norm(text):
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c)).strip()


TYPE_WORDS = {word: i for i, (_, words, _) in enumerate(TYPES) for word in words.split()}
EN_TYPE_WORDS = {word: i for i, (_, _, words) in enumerate(TYPES) for word in words.split()}
GRADE_WORDS = {norm(name): i for i, name in enumerate(ALL_GRADES)}
EN_GRADE_WORDS = {name: i for i, name in enumerate(
    "common uncommon rare legendary immortal arcana beyond celestial divine cosmic".split())}


def grade_line(lines, cursor):
    """(x, y, grau, inglês) da linha de grau do balão do item apontado, ou None."""
    grades = []
    for x, y, text in lines:
        portuguese = re.match(r"grau\s+(\w+)", norm(text))
        english = re.match(r"(\w+)\s+grade", norm(text))
        match, words = (portuguese, GRADE_WORDS) if portuguese else (english, EN_GRADE_WORDS)
        # O balão do item equipado abre mais longe do cursor que o do item apontado.
        if match and match.group(1) in words and abs(x - cursor[0]) < 330 and abs(y - cursor[1]) < 400:
            grades.append(((x - cursor[0]) ** 2 + (y - cursor[1]) ** 2, x, y, words[match.group(1)], bool(english)))
    return min(grades)[1:] if grades else None


def classify(lines, cursor):
    """Lê o balão do item sob o cursor. `lines` = [(x, y, texto)] com o centro de cada linha.

    ("equip", tipo, grau), ("other",) para o que não é equipamento ou ("unknown",) se não deu para ler.
    """
    found = grade_line(lines, cursor)
    if not found:
        return ("unknown",)
    gx, gy, grade, english = found
    # O balão equipado, ao lado, tem números na mesma altura: título tem letras e é a linha mais baixa.
    titles = [(y, text) for x, y, text in lines
              if abs(x - gx) < 200 and gy - 110 < y < gy - 10 and any(c.isalpha() for c in text)]
    words = norm(max(titles)[1]).split() if titles else []
    if len(words) > 1 and words[0] in ("grande", "grandes"):
        words = words[1:]
    table = EN_TYPE_WORDS if english else TYPE_WORDS
    close = difflib.get_close_matches(words[-1 if english else 0], table, 1, 0.85) if words else []
    if close:
        return "equip", table[close[0]], grade
    wearable = any(norm(text).startswith(("requer", "requires")) and abs(x - gx) < 280 and 0 < y - gy < 600 for x, y, text in lines)
    return ("unknown",) if wearable or not words else ("other",)


def reread_title(ocr, img, cursor, lines, found):
    """Nos graus altos o título brilhante pede uma segunda leitura só dele."""
    gx, gy = found[:2]
    title = img[max(gy - 62, 0):max(gy - 22, 0), max(gx - 130, 0):gx + 190]
    if not title.size:
        return None
    # Só as letras brancas, em preto sobre branco, ampliadas.
    white = cv2.inRange(cv2.cvtColor(title, cv2.COLOR_BGR2HSV), (0, 0, 215), (180, 70, 255))
    white = cv2.copyMakeBorder(255 - cv2.resize(white, None, fx=3, fy=3), 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255)
    text = " ".join(t for _, _, t in ocr.read(white))
    if not text:
        return None
    others = [line for line in lines if not (abs(line[0] - gx) < 200 and gy - 110 < line[1] < gy - 10)]
    return classify(others + [(gx, gy - 42, text)], cursor)


def identify(ocr, img, cursor):
    """Classifica o balão na imagem. Se não saiu equipamento, tenta o título sozinho e, por último, a área em
    volta com o canal mais forte invertido: o OCR perde letras coloridas sobre preto (título e grau)."""
    lines = ocr.read(img)
    result = classify(lines, cursor)
    found = grade_line(lines, cursor)
    if result[0] != "equip" and found:
        result = reread_title(ocr, img, cursor, lines, found) or result
    if result[0] == "equip":
        return result
    x, y = max(cursor[0] - 350, 0), max(cursor[1] - 420, 0)
    area = img[y:cursor[1] + 60, x:cursor[0] + 400]
    if not area.size:
        return result
    text = cv2.cvtColor(cv2.resize(255 - area.max(axis=2), None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC),
                        cv2.COLOR_GRAY2BGR)
    lines = [(lx // 2 + x, ly // 2 + y, t) for lx, ly, t in ocr.read(text)]
    again, anchor = classify(lines, cursor), grade_line(lines, cursor)
    if found and anchor and (abs(anchor[0] - found[0]) > 30 or abs(anchor[1] - found[1]) > 30):
        return result  # a segunda leitura se apoiou em outro balão (o do item equipado, ao lado)
    return again if again[0] == "equip" or result[0] == "unknown" else result


# Regra de um baú: (peças, raridades). Grupo vazio = qualquer; os dois vazios = o baú não recebe nada.
def targets(rules, kind, grade):
    """Baús que aceitam o item, do menor número para o maior (o seguinte cobre um baú cheio)."""
    return [tab for tab, (types, grades) in sorted(rules.items())
            if (types or grades) and (not types or kind in types) and (not grades or grade in grades)]


def wanted_grade(rules, grade):
    """Algum baú pode querer um item deste grau, seja qual for a peça."""
    return any((types or grades) and (not grades or grade in grades) for types, grades in rules.values())


def describe(rule):
    types, grades = rule
    if not types and not grades:
        return tr("não recebe nada")
    pieces = (tr("qualquer peça") if len(types) in (0, len(TYPES)) else ", ".join(tr(TYPES[i][0]) for i in sorted(types)))
    rarities = (tr("qualquer raridade") if len(grades) in (0, len(ALL_GRADES))
                else ", ".join(tr(ALL_GRADES[i]) for i in sorted(grades)))
    return f"{pieces} · {rarities}"


def stash_tabs(img, title):
    """Abas numeradas do baú, da esquerda para a direita: [(ponto de clique, selecionada)].

    Procura pela cor, porque sem a DLC de materiais as abas ficam em outra posição.
    """
    left, top = title[0] - 200, title[1] + 42
    h, s, v = cv2.split(cv2.cvtColor(img[top:top + 58, left:left + 420], cv2.COLOR_BGR2HSV))
    mask = (h >= 5) & (h <= 22) & (s > 150) & (v > 60)
    on = list(mask.sum(0) > 6) + [False]
    tabs, start = [], None
    for x, lit in enumerate(on):
        if lit and start is None:
            start = x
        elif not lit and start is not None:
            if x - start > 25:
                rows = np.nonzero(mask[:, start:x].sum(1) > 4)[0]
                tabs.append(((left + (start + x) // 2, title[1] + 64), bool(rows.min() < 3)))  # a escolhida sobe
            start = None
    return tabs


class Ocr:
    """Mantém um PowerShell aberto com o OCR nativo do Windows: nada para instalar."""

    def __init__(self):
        self.process = None
        self.image = os.path.join(tempfile.gettempdir(), f"tbhbot_ocr_{os.getpid()}.png")

    def read(self, img):
        if self.process is None or self.process.poll() is not None:
            flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            self.process = subprocess.Popen(
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(BASE, "ocr.ps1")],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8", creationflags=flags)
        cv2.imencode(".png", img)[1].tofile(self.image)
        try:
            self.process.stdin.write(self.image + "\n")
            self.process.stdin.flush()
            lines = []
            while True:  # shortcut: sem tempo limite; o OCR local responde em décimos de segundo
                row = self.process.stdout.readline()
                if not row or row.startswith("##ERRO"):
                    raise OSError(row.strip() or tr("o OCR do Windows fechou"))
                if row.startswith("##FIM"):
                    return lines
                x, y, text = row.rstrip("\r\n").split("|", 2)
                lines.append((int(x), int(y), text))
        finally:
            try:
                os.remove(self.image)
            except OSError:
                pass
