<div align="center">

# tbh-auto-store

**Deixa as tarefas repetitivas do _TBH: Task Bar Hero_ no automático: abrir baús, guardar materiais e equipamentos e sintetizar no cubo.**

[Português](README.md) · [English](README.en.md)

<img src="docs/janela.png" alt="Aba Início do TBH Bot" width="300"> <img src="docs/janela_funcoes.png" alt="Aba Funções" width="300"> <img src="docs/janela_baus.png" alt="Aba Baús de itens" width="300"> <img src="docs/janela_resumo.png" alt="Aba Resumo" width="300">

![Windows](https://img.shields.io/badge/Windows-10%2F11-0078D6)
![Python](https://img.shields.io/badge/Python-3.14-3776AB)
![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-blue)

[O que faz](#o-que-faz) · [O que você precisa](#o-que-você-precisa) · [Como usar](#como-usar) · [Se não funcionar](#se-não-funcionar)

</div>

---

No _Task Bar Hero_ os baús caem o tempo todo, o inventário enche e a síntese no cubo vira uma repetição de cliques. O programa faz esse ciclo sozinho no intervalo que você escolher. Só abrir baús é fixo: cada outra função tem seu botão **LIGADO/DESLIGADO**.

A janela tem quatro abas: **Início** (intervalo, o que roda no ciclo, contadores e registro), **Funções** (materiais, síntese e opções) **Baús de itens** e **Resumo** (a regra de cada baú). As escolhas são salvas em `tbhbot_config.json`, ao lado do programa, e voltam na próxima abertura. Se o arquivo estiver com erro, o bot avisa no registro, desliga a síntese e guarda uma cópia em `tbhbot_config.json.bak`.

## O que faz

A janela e o registro funcionam em **português** ou **inglês**: use os botões **PT / EN** no topo, com o bot desligado. A escolha fica salva.

### Abre os baús

<img src="docs/baus.png" alt="Balões de baú de estágio e baú comum" width="260">

Clica com o botão direito nos balões de baú, de estágio e comum, inclusive os **baús da peste**. O contador soma os baús de verdade, lidos nas bolinhas de cada balão. Se caírem mais baús durante a síntese, ele volta para abrir.

### Guarda os materiais (opcional)

<img src="docs/stash.png" alt="Stash na aba de materiais" width="340">

Abre a stash na aba de materiais (ícone de bigorna) e clica em **Guardar Tudo**. Essa aba vem em uma **DLC paga**: a opção começa ligada, desligue se você não tiver. Com **Materiais** na síntese só da mochila, ele funde primeiro e guarda o que sobrar.

### Sintetiza no cubo (opcional)

<img src="docs/sintese.png" alt="Cubo com 9 itens para síntese" width="340">

Abre o cubo em **Síntese**, usa o **Preenchimento automático**, produz e retira o item criado, até não haver mais 9 itens do mesmo grau.

- **O que fundir:** equipamento, acessórios, materiais, relicário e relíquia, um ou mais. Em materiais, escolha entre decoração, gravação, inscrição e criação.
- **Nível:** de Lv1~10 a Lv80~90, só para equipamento e acessórios. Se o jogo trocar de nível sozinho, ele devolve os itens e volta ao seu.
- **De onde tirar os itens:** **só da mochila** (padrão) ou **mochila e baú**, que também destrói o que está guardado. Com **Guardar equipamentos** ligado, equipamento e acessórios saem só da mochila.
- **Contaminados:** relíquias e relicários contaminados não entram na síntese; ficam no inventário.

### Guarda equipamentos (opcional, começa desligado)

Envia para um baú numerado as peças que você marcar:

- **Baús que você tem:** a quantidade muda com runas e DLCs. No primeiro ciclo o programa conta as abas e **desliga** se não bater.
- **Uma regra por baú:** cada um recebe as peças e raridades que você marcar. Grupo sem nada marcado vale qualquer um (só "Arcano" = qualquer peça Arcana); os dois vazios, o baú não recebe nada. Um resumo mostra a regra de todos.
- **Prioridade e espaço:** vale o baú de menor número que aceita o item. Cada um tem 49 espaços; cheio, tenta o próximo que aceita.
- **Peças:** arma principal, arma secundária, capacete, armadura, luvas, botas, amuleto, brinco, anel e braçadeira.
- **Raridades:** de Comum a Cósmico.
- **Quando:** **antes** da síntese (o marcado nunca é fundido) ou **depois** (funde primeiro e guarda o que sobrar).

Antes de ler, ele clica no botão de **ordenar** ao lado de Inventário. Itens cuja cor de borda nenhum baú quer são pulados; nos demais ele passa o cursor, lê o balão com o OCR do próprio Windows e usa **Ctrl + clique direito** para guardar. A leitura termina no primeiro item abaixo de todas as raridades marcadas.

### Respeita a raridade que você escolher

<img src="docs/filtro.png" alt="Filtro de preenchimento automático do jogo" width="340">

Você escolhe o grau máximo (Comum, Incomum, Raro, Lendário ou Imortal) e o programa ajusta sozinho o filtro dos tipos escolhidos, em equipamento e acessórios sempre com **Excluir equipamento único** marcado. Antes de produzir, ele confere a cor dos 9 itens.

O filtro é conferido uma vez por volta, com todos os graus até o escolhido, e só é salvo se algo estiver diferente. A síntese é **uma a uma** (Único); quando o preenchimento vem com menos de 9 itens, acabaram os itens.

### E mais

- **Temporizador:** repete no intervalo definido em minutos.
- **ESC** liga e desliga, mesmo com outro programa em foco.
- **Simular:** não funde nem move equipamento; só avisa o que faria. Ainda abre baús e guarda materiais.
- **Jogo escondido:** com a caixinha marcada, traz o jogo para a frente, reabre a janela HERO com Tab e devolve o foco depois.
- **Registro:** tudo fica em `tbhbot.log`, e a última falha gera `tbhbot_erro.png`, ao lado do programa.

## O que você precisa

- **Windows 10 ou 11**.
- **TBH: Task Bar Hero** com a janela **HERO** disponível. Os botões são achados por ícone e posição; o balão dos itens é lido em **português ou inglês**. Em outros idiomas, o armazenamento por tipo de peça não funciona.
- A mesma resolução e escala de interface dos recortes em `templates/` (feitos em um monitor 2560x1440). Em outra configuração, recorte as imagens de novo.

## Como usar

Para só usar, baixe o `.exe` da [última release](https://github.com/AbnerAlexandre/tbh-auto-store/releases/latest) e siga do passo 2 (abra o arquivo baixado no passo 3). O que mudou em cada versão está no [CHANGELOG](CHANGELOG.md).

1. Instale o Python e gere o executável:

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\pip install -r requirements.txt
```

```powershell
.venv\Scripts\pyinstaller --onefile --noconsole --name TBHBot --add-data "templates;templates" --add-data "ocr.ps1;." tbhbot.py
```

2. Abra o jogo.
3. Abra `dist\TBHBot.exe`.
4. Ligue só o que quiser usar e configure. Na primeira vez, marque **Simular** e acompanhe.
5. Clique em **LIGAR** ou aperte **ESC**. O ciclo começa em 5 segundos.

> **Atenção:** a síntese destrói os itens usados e não tem volta. O programa muda o filtro de preenchimento automático do jogo e não restaura o anterior. Enquanto trabalha, ele usa o mouse e o teclado.

## Se não funcionar

- **"abra a janela HERO (tecla Tab) no jogo":** abra a janela HERO ou marque a caixinha de abrir o jogo.
- **"outra janela está na frente do jogo":** marque a caixinha ou deixe o jogo à mostra.
- **"o mouse foi movido durante um clique":** o ciclo parou para não clicar no lugar errado; ele tenta de novo no próximo.
- **"você informou N baús, mas o jogo mostra M":** ajuste **Baús numerados que você tem** e ligue de novo.
- **"Não consegui ler um item":** deixe a janela de informações do item visível no jogo (tecla Z). Ele fica no inventário.
- **"não vou fundir, há item marcado...":** os baús que aceitam o item estão cheios ou um item não foi lido. Libere espaço ou ajuste as regras.
- **"não consegui usar o OCR do Windows":** instale o reconhecimento de texto em português nas configurações de idioma do Windows.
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
