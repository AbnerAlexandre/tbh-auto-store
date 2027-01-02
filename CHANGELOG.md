# Changelog

Versões no formato [SemVer](https://semver.org/lang/pt-BR/). Cada uma tem uma tag e uma release com o executável.

## 1.4.0 - 2027-01-02

### Novo
- Síntese de acessórios, materiais, relicários e relíquias, além de equipamento. Dá para marcar mais de um tipo.
- Em materiais, escolha entre decoração, gravação, inscrição e criação.
- Escolha de onde a síntese tira os itens: só da mochila (padrão) ou mochila e baú. O bot sempre ajusta o botão do cubo e não usa mais o que ficou marcado no jogo.

### Corrigido
- O filtro do preenchimento abre uma vez por volta, para todos os tipos. Antes abria de novo só para conferir.
- "Baús abertos" conta os baús pelas bolinhas dos balões, e não os cliques.
- O ciclo não para mais com "não consegui selecionar o nível" quando o cubo estava em um tipo sem nível.
- Guardar equipamentos termina no primeiro item abaixo de todas as raridades marcadas e não relê itens depois de rolar. Varre de novo quando algo novo pode ter chegado, para não fundir um item marcado.
- O item criado é protegido pelo grau que saiu de fato: a síntese pode pular graus, e um item marcado podia ser fundido de novo.
- A janela cabe em telas menores com escala do Windows acima de 100%.

## 1.3.0 - 2026-12-31

- Corrige "não consegui selecionar o nível": o nível certo não era reconhecido em certas posições da janela.
- Depois de ordenar, a varredura para no primeiro espaço vazio ou grau abaixo dos marcados, sem rolar até o fim.
- Lê os balões com título ou grau coloridos que saíam como "não consegui ler um item".
- Janela e registro em português ou inglês: botões PT / EN no topo; a escolha fica salva.

## 1.2.0 - 2026-12-28

- A síntese não desmarca mais graus do filtro: um preenchimento com menos de 9 itens encerra.
- Se o cubo estiver em Contínuo, o bot volta para Único.
- Ordena o inventário antes de guardar e pula, pela cor, o que nenhum baú quer.
- Corrige a parada "não consegui ler o inventário" quando todos os espaços à vista estão ocupados.
- Corrige itens não lidos quando o balão do item equipado abre ao lado.
- Não depende do idioma para achar botões; lê o balão em português ou inglês.

## 1.1.0 - 2026-12-28

### Novo
- Reconhece e abre os baús da peste.
- Nível da síntese selecionável, restaurado quando o jogo o troca.
- Guardar materiais e fazer a síntese passam a ser opcionais.
- Guarda equipamentos nos baús numerados, com uma regra de peças e raridades para cada um.
- Janela em abas, com liga/desliga por função e resumo do ciclo e dos baús.
- Configurações salvas e recarregadas ao abrir.

### Proteções
- Item marcado para guardar não é fundido, mesmo criado pela própria síntese ou com o inventário mal lido.
- Arquivo de configuração com erro desliga a síntese e é copiado para `.bak`.

## 1.0.0

Primeira versão: abre baús, guarda materiais e faz a síntese em repetição.
