<div align="center">

# tbh-auto-store

**Deixa as tarefas repetitivas do _TBH: Task Bar Hero_ no automático: abrir baús, guardar materiais e sintetizar no cubo.**

[Português](README.md) · [English](README.en.md)

<img src="docs/janela.png" alt="Janela do TBH Bot" width="420">

![Windows](https://img.shields.io/badge/Windows-10%2F11-0078D6)
![Python](https://img.shields.io/badge/Python-3.14-3776AB)
![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-blue)

[O que faz](#o-que-faz) · [O que você precisa](#o-que-você-precisa) · [Como usar](#como-usar) · [Se não funcionar](#se-não-funcionar)

</div>

---

No _Task Bar Hero_ os baús caem o tempo todo, o inventário enche e a síntese no cubo vira uma repetição de cliques. O programa faz esse ciclo sozinho no intervalo que você escolher.

## O que faz

### Abre os baús

<img src="docs/baus.png" alt="Balões de baú de estágio e baú comum" width="260">

Clica com o botão direito nos balões de baú, de estágio e comum, inclusive os **baús da peste**. Se caírem mais baús durante a síntese, ele volta para abrir.

### Guarda os materiais

<img src="docs/stash.png" alt="Stash na aba de materiais" width="340">

Abre a stash na aba de materiais (ícone de bigorna) e clica em **Guardar Tudo**.

### Sintetiza no cubo

<img src="docs/sintese.png" alt="Cubo com 9 itens para síntese" width="340">

Abre o cubo em **Síntese** no nível que você escolher (de Lv1~10 a Lv80~90), usa o **Preenchimento automático**, produz e retira o item criado, até não haver mais 9 itens do mesmo grau. Se o jogo trocar de nível sozinho, ele devolve os itens e volta ao seu.

### Respeita a raridade que você escolher

<img src="docs/filtro.png" alt="Filtro de preenchimento automático do jogo" width="340">

Você escolhe o grau máximo (Comum, Incomum, Raro, Lendário ou Imortal) e o programa ajusta sozinho o filtro da linha do nível escolhido, sempre com **Excluir equipamento único** marcado. Antes de produzir, ele confere a cor dos 9 itens.

### E mais

- **Temporizador:** repete no intervalo definido em minutos.
- **ESC** liga e desliga, mesmo com outro programa em foco.
- **Simular:** faz o ciclo sem produzir nada no cubo (ainda abre baús e guarda materiais).
- **Jogo escondido:** com a caixinha marcada, traz o jogo para a frente, reabre a janela HERO com Tab e devolve o foco depois.
- **Registro:** tudo fica em `tbhbot.log`, e a última falha gera `tbhbot_erro.png`, ao lado do programa.

## O que você precisa

- **Windows 10 ou 11**.
- **TBH: Task Bar Hero** em **português**, com a janela **HERO** disponível.
- A mesma resolução e escala de interface dos recortes em `templates/` (feitos em um monitor 2560x1440). Em outra configuração, recorte as imagens de novo.
- Opção **Único** do cubo desligada.

## Como usar

1. Instale o Python e gere o executável:

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\pip install -r requirements.txt
```

```powershell
.venv\Scripts\pyinstaller --onefile --noconsole --name TBHBot --add-data "templates;templates" tbhbot.py
```

2. Abra o jogo.
3. Abra `dist\TBHBot.exe`.
4. Escolha o intervalo e a raridade máxima. Na primeira vez, marque **Simular** e acompanhe.
5. Clique em **LIGAR** ou aperte **ESC**. O ciclo começa em 5 segundos.

> **Atenção:** a síntese destrói os itens usados e não tem volta. O programa muda o filtro de preenchimento automático do jogo e não restaura o anterior. Enquanto trabalha, ele usa o mouse e o teclado.

## Se não funcionar

- **"abra a janela HERO (tecla Tab) no jogo":** abra a janela HERO ou marque a caixinha de abrir o jogo.
- **"outra janela está na frente do jogo":** marque a caixinha ou deixe o jogo à mostra.
- **"o mouse foi movido durante um clique":** o ciclo parou para não clicar no lugar errado; ele tenta de novo no próximo.
- **Não reconhece botões ou baús:** recorte os modelos de `templates/` na sua resolução.
- **"item fora da raridade permitida no cubo":** nada foi produzido; confira `tbhbot_erro.png`.

## Testes

Rodam sem o jogo, usando capturas em `dev/`:

```powershell
.venv\Scripts\python test_tbhbot.py
```

```powershell
.venv\Scripts\python test_loop.py
```

## Aviso

Ferramenta de uso pessoal, sem ligação com os criadores do jogo. Automação pode contrariar os termos do jogo ou da plataforma; use por sua conta. As imagens do jogo pertencem aos seus donos.

## Licença

Licença MIT, em [LICENSE](LICENSE).
