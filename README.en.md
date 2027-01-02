<div align="center">

# tbh-auto-store

**Automates the repetitive chores in _TBH: Task Bar Hero_: opening chests, storing materials and equipment and running cube synthesis.**

[Português](README.md) · [English](README.en.md)

<img src="docs/en_janela.png" alt="TBH Bot Start tab" width="300"> <img src="docs/en_janela_funcoes.png" alt="Functions tab" width="300"> <img src="docs/en_janela_baus.png" alt="Item stashes tab" width="300"> <img src="docs/en_janela_resumo.png" alt="Summary tab" width="300">

![Windows](https://img.shields.io/badge/Windows-10%2F11-0078D6)
![Python](https://img.shields.io/badge/Python-3.14-3776AB)
![License](https://img.shields.io/badge/license-MIT-blue)

[What it does](#what-it-does) · [Requirements](#requirements) · [How to use](#how-to-use) · [Troubleshooting](#troubleshooting)

</div>

---

In _Task Bar Hero_ chests keep dropping, the inventory fills up and cube synthesis turns into endless clicking. This program runs that cycle on its own at the interval you choose. Only opening chests is fixed: every other function has its own **on/off** switch.

The window has four tabs: **Início** (start: interval, what runs in the cycle, counters and log), **Funções** (materials, synthesis and options) **Baús de itens** (item stashes) and **Resumo** (summary of each stash rule). Your choices are saved to `tbhbot_config.json`, next to the program, and come back the next time. If the file has an error, the bot says so in the log, turns synthesis off and keeps a copy in `tbhbot_config.json.bak`.

The bot's window and the game screenshots are in Portuguese.

## What it does

The window and the log work in **Portuguese** or **English**: use the **PT / EN** buttons at the top while the bot is off. The choice is saved.

### Opens chests

<img src="docs/baus.png" alt="Stage chest and common chest balloons" width="260">

Right-clicks the chest balloons, stage and common, including the **plague chests**. The counter adds up the real number of chests, read from the dots on each balloon. If more chests drop during synthesis, it goes back to open them.

### Stores materials (optional)

<img src="docs/stash.png" alt="Stash on the materials tab" width="340">

Opens the stash on the materials tab (anvil icon) and clicks **Guardar Tudo** (Store All). That tab comes with a **paid DLC**: the option starts on, switch it off if you don't own it. With **Materials** in a bag-only synthesis, it fuses first and stores what is left.

### Synthesizes in the cube (optional)

<img src="docs/sintese.png" alt="Cube holding 9 items for synthesis" width="340">

Opens the cube on **Synthesis**, uses **auto-fill**, crafts and takes the new item out, until there are no longer 9 items of the same grade.

- **What to synthesize:** equipment, accessories, materials, reliquary and relic, one or more. For materials, pick decoration, engraving, inscription and crafting.
- **Level:** Lv1~10 to Lv80~90, for equipment and accessories only. If the game switches level on its own, it returns the items and goes back to yours.
- **Where to take items from:** **bag only** (default) or **bag and stash**, which also destroys stored items. While **Store gear** is on, equipment and accessories come from the bag only.
- **Contaminated:** contaminated relics and reliquaries are not used in synthesis; they stay in the inventory.

### Stores equipment (optional, off by default)

Sends the pieces you pick to a numbered stash tab:

- **Stashes you have:** the number grows with runes and DLCs. On the first cycle the program counts the tabs and **turns off** if it does not match.
- **One rule per stash:** each takes the pieces and rarities you mark. A group with nothing marked means any (only "Arcano" = any Arcane piece); both empty, the stash takes nothing. A summary shows every rule.
- **Priority and space:** the lowest-numbered stash that accepts the item wins. Each has 49 slots; when full, the next accepting one is tried.
- **Pieces:** main weapon, off-hand, helmet, armor, gloves, boots, amulet, earring, ring and bracelet.
- **Rarities:** Common to Cosmic.
- **When:** **before** synthesis (marked items are never fused) or **after** it (fuses first, stores what is left).

Before reading, it clicks the **sort** button next to Inventory. Items whose border color no stash wants are skipped; for the others it hovers each one, reads the tooltip with Windows' own OCR and uses **Ctrl + right-click** to store. It stops at the first item below every marked rarity.

### Respects the rarity you choose

<img src="docs/filtro.png" alt="The game's auto-fill filter" width="340">

You pick the highest grade (Common, Uncommon, Rare, Legendary or Immortal) and the program sets the filter of the chosen types, for equipment and accessories always with **exclude unique equipment** checked. Before crafting, it checks the color of all 9 items.

The filter is checked once per round, with every grade up to the chosen one, and saved only if something differs. Synthesis runs **one at a time** (Único); when auto-fill returns fewer than 9 items, there is nothing left.

### Also

- **Timer:** repeats every N minutes.
- **ESC** turns it on and off, even while another program has focus.
- **Simulate** (**Simular**): does not craft or move equipment, only says what it would do. It still opens chests and stores materials.
- **Hidden game:** with the box checked, it brings the game to the front, reopens the HERO window with Tab and then gives focus back.
- **Log:** everything goes to `tbhbot.log`, and the last failure saves `tbhbot_erro.png`, next to the program.

## Requirements

- **Windows 10 or 11**.
- **TBH: Task Bar Hero** with the **HERO** window available. Buttons are found by icon and position; item tooltips are read in **Portuguese or English**. In other languages, storing by piece type does not work.
- The same resolution and UI scale as the images in `templates/` (cut on a 2560x1440 monitor). On a different setup, cut them again.

## How to use

To just use it, download the `.exe` from the [latest release](https://github.com/AbnerAlexandre/tbh-auto-store/releases/latest) and follow from step 2 (run the downloaded file in step 3). Changes per version are in the [CHANGELOG](CHANGELOG.md) (Portuguese).

1. Install Python and build the executable:

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\pip install -r requirements.txt
```

```powershell
.venv\Scripts\pyinstaller --onefile --noconsole --name TBHBot --add-data "templates;templates" --add-data "ocr.ps1;." tbhbot.py
```

2. Start the game.
3. Run `dist\TBHBot.exe`.
4. Switch on only what you want and set it up. The first time, check **Simular** and watch.
5. Click **LIGAR** (start) or press **ESC**. The cycle begins after 5 seconds.

> **Warning:** synthesis destroys the items used and cannot be undone. The program changes the game's auto-fill filter and does not restore your previous one. While working, it uses your mouse and keyboard.

## Troubleshooting

- **"abra a janela HERO (tecla Tab) no jogo"** (open the HERO window): open it, or check the box that opens the game.
- **"outra janela está na frente do jogo"** (another window covers the game): check the box or keep the game visible.
- **"o mouse foi movido durante um clique"** (mouse moved during a click): the cycle stopped to avoid a wrong click; it retries next time.
- **"você informou N baús, mas o jogo mostra M"** (stash count mismatch): fix **Baús numerados que você tem** and start again.
- **"Não consegui ler um item"** (could not read an item): keep the item info window visible in the game (Z key). The item stays in the inventory.
- **"não vou fundir, há item marcado..."** (synthesis skipped): the stashes that accept the item are full or an item was not read. Free space or change the rules.
- **"não consegui usar o OCR do Windows"** (Windows OCR unavailable): install Portuguese text recognition in the Windows language settings.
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
