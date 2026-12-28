<div align="center">

# tbh-auto-store

**Automates the repetitive chores in _TBH: Task Bar Hero_: opening chests, storing materials and running cube synthesis.**

[Português](README.md) · [English](README.en.md)

<img src="docs/janela.png" alt="TBH Bot window" width="420">

![Windows](https://img.shields.io/badge/Windows-10%2F11-0078D6)
![Python](https://img.shields.io/badge/Python-3.14-3776AB)
![License](https://img.shields.io/badge/license-MIT-blue)

[What it does](#what-it-does) · [Requirements](#requirements) · [How to use](#how-to-use) · [Troubleshooting](#troubleshooting)

</div>

---

In _Task Bar Hero_ chests keep dropping, the inventory fills up and cube synthesis turns into endless clicking. This program runs that cycle on its own at the interval you choose.

The bot's window and the game screenshots are in Portuguese.

## What it does

### Opens chests

<img src="docs/baus.png" alt="Stage chest and common chest balloons" width="260">

Right-clicks the chest balloons, stage and common, including the **plague chests**. If more chests drop during synthesis, it goes back to open them.

### Stores materials

<img src="docs/stash.png" alt="Stash on the materials tab" width="340">

Opens the stash on the materials tab (anvil icon) and clicks **Guardar Tudo** (Store All).

### Synthesizes in the cube

<img src="docs/sintese.png" alt="Cube holding 9 items for synthesis" width="340">

Opens the cube on **Synthesis** at the level you pick (Lv1~10 to Lv80~90), uses **auto-fill**, crafts and takes the new item out, until there are no longer 9 items of the same grade. If the game switches level on its own, it returns the items and goes back to yours.

### Respects the rarity you choose

<img src="docs/filtro.png" alt="The game's auto-fill filter" width="340">

You pick the highest grade (Common, Uncommon, Rare, Legendary or Immortal) and the program sets the filter row of the chosen level, always with **exclude unique equipment** checked. Before crafting, it checks the color of all 9 items.

### Also

- **Timer:** repeats every N minutes.
- **ESC** turns it on and off, even while another program has focus.
- **Simulate** (**Simular**): runs the cycle without crafting (it still opens chests and stores materials).
- **Hidden game:** with the box checked, it brings the game to the front, reopens the HERO window with Tab and then gives focus back.
- **Log:** everything goes to `tbhbot.log`, and the last failure saves `tbhbot_erro.png`, next to the program.

## Requirements

- **Windows 10 or 11**.
- **TBH: Task Bar Hero** set to **Portuguese**, with the **HERO** window available.
- The same resolution and UI scale as the images in `templates/` (cut on a 2560x1440 monitor). On a different setup, cut them again.
- The cube's **Único** (Unique) toggle off.

## How to use

1. Install Python and build the executable:

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\pip install -r requirements.txt
```

```powershell
.venv\Scripts\pyinstaller --onefile --noconsole --name TBHBot --add-data "templates;templates" tbhbot.py
```

2. Start the game.
3. Run `dist\TBHBot.exe`.
4. Choose the interval and the highest rarity. The first time, check **Simular** and watch.
5. Click **LIGAR** (start) or press **ESC**. The cycle begins after 5 seconds.

> **Warning:** synthesis destroys the items used and cannot be undone. The program changes the game's auto-fill filter and does not restore your previous one. While working, it uses your mouse and keyboard.

## Troubleshooting

- **"abra a janela HERO (tecla Tab) no jogo"** (open the HERO window): open it, or check the box that opens the game.
- **"outra janela está na frente do jogo"** (another window covers the game): check the box or keep the game visible.
- **"o mouse foi movido durante um clique"** (mouse moved during a click): the cycle stopped to avoid a wrong click; it retries next time.
- **Buttons or chests not recognized:** cut the images in `templates/` at your resolution.
- **"item fora da raridade permitida no cubo"** (item above the allowed rarity): nothing was crafted; check `tbhbot_erro.png`.

## Tests

They run without the game, using the captures in `dev/`:

```powershell
.venv\Scripts\python test_tbhbot.py
```

```powershell
.venv\Scripts\python test_loop.py
```

## Disclaimer

Personal tool, not affiliated with the game's creators. Automation may break the game's or platform's terms; use at your own risk. Game images belong to their owners.

## License

MIT License, see [LICENSE](LICENSE).
