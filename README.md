# tbh-auto-store

Bot para TBH: Task Bar Hero (Windows): abre baús, guarda materiais e faz a síntese no cubo (Lv80~90) até a raridade escolhida, repetindo no intervalo definido. ESC liga e desliga.

Os modelos em `templates/` valem para a resolução e a escala de interface em que foram recortados.

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\pip install -r requirements.txt
```

```powershell
.venv\Scripts\python test_tbhbot.py; .venv\Scripts\python test_loop.py
```

```powershell
.venv\Scripts\pyinstaller --onefile --noconsole --name TBHBot --add-data "templates;templates" tbhbot.py
```

A síntese destrói os itens usados e não tem volta.
