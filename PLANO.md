# Plano de Desenvolvimento: Sistema de Gestão de Robots de Limpeza

> Documento da dupla (Anderson + Ivo). Leiam-no **juntos** antes de escrever qualquer código.
> Todas as decisões de desenho estão **fechadas** (ver a Parte 5). Se quiserem mudar alguma, atualizem este ficheiro primeiro e escrevam o porquê.
>
> **Estado a 01/01/2027:** o programa está completo (ver a checklist da Parte 4). As fases da Parte 2 são o plano que fizemos a 10/12 e ficaram como registo; as decisões que mudaram pelo caminho estão explicadas na Parte 5.

---

## Parte 1: Em que consiste o projeto?

### A ideia numa frase

Uma **aplicação de secretária** (tkinter + SQLite) onde um gestor controla uma frota de robots de limpeza. Regista robots, cria tarefas de limpeza, manda robots fazê-las e, no fim, consulta relatórios sobre o que aconteceu.

### A empresa

A empresa tem um conjunto de **divisões predefinidas**, guardadas na tabela `divisoes`, cada uma com o seu tamanho em m² (ver a Parte 5). Tem também uma frota de **robots**, e cada um:

- é de um **modelo**, e o modelo decide o que sabe fazer:

  | Modelo          | Aspiração | Lavagem |
  | --------------- | :-------: | :-----: |
  | Aspirador       |    ✅     |   ❌    |
  | Lavador de Chão |    ❌     |   ✅    |
  | Híbrido         |    ✅     |   ✅    |

- tem uma **bateria** (0–100%) que **desce** quando limpa;
- tem um **depósito de lixo** (0–100%) que **enche** quando limpa;
- está numa **localização** (uma divisão, ou a `Base`);
- tem um **estado** (está parado? a limpar? avariado?).

### O "ciclo de vida" de tudo

Isto é o coração do projeto. Se perceberem este ciclo, percebem o trabalho todo:

```
1. Gestor cria uma TAREFA            → "Lavar o Open Space"   (estado: Pendente, progresso 0%)
2. Gestor ATRIBUI a um robot         → o sistema verifica as regras:
                                         • o modelo serve para este tipo de limpeza?
                                         • o robot está Estacionado (livre)?
                                         • não está Com Avaria?
                                         • bateria > 20% e depósito < 100%?
3. Tarefa INICIA                     → tarefa: Em Execução | robot: A Limpar
4. Robot TRABALHA                    → aplica o ALGORITMO (ver abaixo): calcula que fração consegue fazer
                                       grava uma SESSÃO (robot, início, fim, % feita)
                                       bateria ↓   depósito ↑   progresso ↑
5a. Fez tudo (fração = 1)            → tarefa: Concluída (data/hora de fim)
                                       robot: A Regressar à Base → Estacionado (volta SEMPRE à base, mas NÃO carrega:
                                       fica com a bateria e o depósito que tem; decisão revista a 28/12)
5b. Bateria crítica / depósito cheio → robot pára a meio e REGRESSA À BASE sozinho
    (fração < 1)                       grava um ALERTA (bateria fraca ou depósito cheio)
                                       tarefa: volta a Pendente, com o progresso guardado
                                       robot: A Regressar à Base → A Carregar → Estacionado
                                     → mais tarde, este ou outro robot RETOMA a tarefa (volta ao passo 2)
5c. Avaria durante a tarefa          → grava um ALERTA (avaria)
                                       tarefa: Falhada | robot: Com Avaria (até ser reparado)
6. Mais tarde, RELATÓRIOS            → olham para todo este histórico (sessões + alertas)
```

👉 **Este cenário é também o vosso pitch de 5 minutos.** Se a demo mostrar este ciclo a funcionar (com uma interrupção e a retoma), já têm a apresentação feita.

### Máquinas de estados (transições permitidas) ✅

O enunciado obriga a que as mudanças de estado sejam **lógicas**. Tudo o que não for uma seta é **proibido**.

**Tarefa:**

```
              ┌──────────────► Cancelada
              │                    ▲
          Pendente ◄─────► Em Execução ──────► Concluída
                 (interrompida:    │
               bateria/depósito)   └─────────► Falhada   (só por avaria)
```

- `Pendente → Em Execução`: o robot começa (ou retoma) a tarefa.
- `Em Execução → Pendente`: o robot foi interrompido por bateria ou depósito, e o progresso fica guardado.
- `Em Execução → Concluída`: o progresso chegou a 100%.
- `Em Execução → Falhada`: o robot avariou.
- `Pendente → Cancelada` e `Em Execução → Cancelada`: o gestor cancela.
- `Concluída`, `Falhada` e `Cancelada` são **finais** e não saem daí.

**Robot:**

```
   Estacionado ──► A Limpar ──► A Regressar à Base ──► A Carregar ──► Estacionado   (interrompida: carrega)
                                       A Regressar à Base ──► Estacionado            (concluída: não carrega)
                   (no fim de cada sessão, concluída ou interrompida, volta SEMPRE à base)

   Estacionado ──► A Carregar                                                 (carregar manualmente)
   (qualquer estado) ──► Com Avaria ──► Estacionado                           (depois de reparado)
```

### 🔄 Uma decisão que revimos (bom material para o relatório)

A primeira ideia era: "se a bateria acabar a meio, a tarefa fica `Falhada`". Ao fazermos as contas, vimos que lavar o Open Space precisa de **84%** de bateria, mas um robot só tem **80% utilizáveis** (de 100% até aos 20% críticos). Com essa regra, o Open Space **nunca** ficaria limpo.

**Solução:** a tarefa é feita **aos bocados**. Quando o robot pára, a tarefa volta a `Pendente` com o progresso guardado, e cada bocado de trabalho fica registado numa **sessão**. `Falhada` passou a ser só para as **avarias**. Isto bate certo com o enunciado: _"bateria suficiente para, pelo menos, **uma parte** da tarefa"_.

💡 Dica de implementação: um **dicionário** em que a chave é o estado atual e o valor é a lista de estados permitidos a seguir. Validar uma transição fica numa só linha.

### O que são os "mapas" (relatórios)?

"Mapa" aqui quer dizer **relatório/tabela**. São 4 e todos olham para o **histórico** guardado na base de dados:

| Mapa                  | Pergunta a que responde                                                     | De onde vêm os dados                                                                                                          |
| --------------------- | --------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| **Horas de trabalho** | Quantas horas trabalhou cada robot entre o dia X e o dia Y?                 | Soma de (fim − início) das **sessões** de cada robot nesse intervalo                                                          |
| **Áreas**             | Que divisões são mais limpas? Quais precisam de mais atenção?               | Contar tarefas concluídas por divisão; **atenção** = sem limpeza concluída há mais de `DIAS_SEM_LIMPEZA` dias, ou nunca limpa |
| **Eficiência**        | Quanto tempo demora, em média, uma tarefa por modelo de robot, ou por área? | Média do tempo **efetivo** (soma das sessões) das tarefas concluídas, agrupada                                                |
| **Alertas**           | Que problemas teve cada robot entre o dia X e o dia Y?                      | Tabela `alertas` (bateria fraca, depósito cheio, avaria) com data/hora                                                        |

⚠️ As horas vêm das **sessões** e não de (fim − início) da tarefa, porque esse intervalo incluiria o tempo em que o robot esteve a carregar.

### Como passa o tempo ✅ Opção A: duração calculada

A duração de cada sessão **é calculada** a partir do tamanho da área, do tipo de limpeza e da fração feita: `fim = início + minutos`. Não se usa o relógio real, porque as durações não fariam sentido na demo.

Para os relatórios terem conteúdo, o programa gera no arranque **dados de exemplo com histórico** (tarefas, sessões e alertas espalhados por vários dias).

_(Opções postas de parte: **B**, um botão "Avançar tempo", que é mais rico mas mais difícil e fica como extra possível; **C**, o tempo real, que dá durações sem sentido.)_

### As 5 tabelas da base de dados ✅

| Tabela     | Colunas (o tipo exato é decidido na Fase 0)                                                                                                       |
| ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| `robots`   | id, modelo, estado, bateria, deposito, localizacao, ativo                                                                                         |
| `divisoes` | id, nome, area_m2                                                                                                                                 |
| `tarefas`  | id, tipo, id_divisao (FK), estado, **progresso**, id_robot (FK, o robot atual; vazio quando Pendente), data_criacao, data_inicio, data_fim, ativo |
| `sessoes`  | id, id_tarefa (FK), id_robot (FK), inicio, fim, percentagem_feita                                                                                 |
| `alertas`  | id, id_robot (FK), tipo, data_hora, descricao                                                                                                     |

- **FK** = chave estrangeira, uma coluna que aponta para o `id` de outra tabela.
- `tarefas` → `sessoes` é uma relação **um-para-muitos**: uma tarefa tem uma ou mais sessões.
- **IDs:** números automáticos do SQLite (`INTEGER PRIMARY KEY`), mostrados no ecrã como `R001` / `T001` com `f"R{id:03d}"`. A unicidade fica garantida pela **chave primária**.
- **Datas:** guardadas como texto ISO (`"2026-12-15 14:30:00"`), que ordena corretamente.

### 📘 Exemplo resolvido: o R001 a lavar o Open Space

**Dados:** o R001 (Híbrido) tem 60% de bateria e o depósito a 0%. A tarefa T005 é lavar o Open Space (120 m²). Lavar custa 2 min, 0,7% de bateria e 0,2% de depósito por m². A tarefa toda custaria **240 min, 84% de bateria e 24% de depósito**.

**Sessão 1: começa às 10:00 (é interrompida)**

| Passo                         | Conta                        | Resultado                        |
| ----------------------------- | ---------------------------- | -------------------------------- |
| Falta fazer                   | 100% − 0%                    | 100% da tarefa                   |
| Bateria precisa               | 84% × 1                      | 84%                              |
| Depósito precisa              | 24% × 1                      | 24%                              |
| Bateria utilizável            | 60 − 20 (crítica)            | 40%                              |
| Espaço no depósito            | 100 − 0                      | 100%                             |
| **Fração que consegue fazer** | menor de: 1 · 40/84 · 100/24 | **0,476** (o limite é a bateria) |
| Tempo                         | 240 × 0,476                  | 114 min → **fim às 11:54**       |
| Bateria final                 | 60 − 40                      | **20%**                          |
| Depósito final                | 0 + 24 × 0,476               | **11,4%**                        |
| Progresso da tarefa           | 0 + 47,6                     | **47,6%**                        |

Como a fração < 1, a tarefa foi **interrompida**:

- **Robot:** A Limpar → A Regressar à Base → A Carregar.
- **Tarefa:** Em Execução → **Pendente** (progresso 47,6%, sem robot atribuído).
- **Gravado na BD:**
  - `INSERT` em `sessoes`: (T005, R001, 10:00, 11:54, 47,6%)
  - `INSERT` em `alertas`: (R001, "Bateria fraca", 11:54)
  - `UPDATE` em `robots`: bateria 20, depósito 11,4, estado, localização
  - `UPDATE` em `tarefas`: estado Pendente, progresso 47,6

**Na base:** o robot carrega e esvazia: bateria 100%, depósito 0%, estado Estacionado.

**Sessão 2: retoma às 14:00 (conclui)**

| Passo                         | Conta                          | Resultado                  |
| ----------------------------- | ------------------------------ | -------------------------- |
| Falta fazer                   | 100% − 47,6%                   | 52,4% da tarefa            |
| Bateria precisa               | 84% × 0,524                    | 44%                        |
| Depósito precisa              | 24% × 0,524                    | 12,6%                      |
| Bateria utilizável            | 100 − 20                       | 80%                        |
| Espaço no depósito            | 100 − 0                        | 100%                       |
| **Fração que consegue fazer** | menor de: 1 · 80/44 · 100/12,6 | **1** (consegue tudo!)     |
| Tempo                         | 240 × 0,524                    | 126 min → **fim às 16:06** |
| Bateria final                 | 100 − 44                       | **56%**                    |
| Depósito final                | 0 + 12,6                       | **12,6%**                  |
| Progresso da tarefa           | 47,6 + 52,4                    | **100%**                   |

Como a fração = 1, a tarefa foi **concluída**:

- **Robot:** A Limpar → A Regressar à Base → Estacionado. Volta à base, mas **não carrega** (decisão revista a 28/12, ver a Parte 5): fica com **56% de bateria e 12,6% de depósito**, e a próxima tarefa começa com esses valores.
- **Tarefa:** Em Execução → **Concluída** (data de fim 16:06).
- **Gravado na BD:**
  - `INSERT` em `sessoes`: (T005, R001, 14:00, 16:06, 52,4%)
  - `UPDATE` em `robots` e em `tarefas`
  - não há alerta

**Resultado para os mapas:** o R001 trabalhou 1h54 + 2h06 = **4h00**, e não as 6h06 que vão das 10:00 às 16:06.

### 🧠 O algoritmo (igual em todas as sessões!)

```
TRABALHAR(robot, tarefa, hora_inicio):
 1. falta        = (100 − progresso da tarefa) ÷ 100      ← entre 0 e 1 (ex.: 0,524)
 2. bat_precisa  = custo de bateria da tarefa toda × falta
    dep_precisa  = custo de depósito da tarefa toda × falta
 3. bat_util     = bateria do robot − BATERIA_CRITICA
    dep_livre    = DEPOSITO_CHEIO − depósito do robot
 4. fracao       = o MENOR de: 1, bat_util ÷ bat_precisa, dep_livre ÷ dep_precisa
 5. Aplicar a fração:
      minutos    = tempo da tarefa toda × falta × fracao
      bateria   −= bat_precisa × fracao
      depósito  += dep_precisa × fracao
      progresso += falta × fracao × 100
 6. Gravar a sessão (tarefa, robot, início, início + minutos, % feita)
 7. Decidir o final:
      SE fracao == 1  → tarefa Concluída
      SENÃO           → tarefa Pendente, gravar alerta (bateria OU depósito,
                         conforme o que limitou)
      Em AMBOS os casos → robot regressa à base. Se foi interrompido, carrega e
                         esvazia; se concluiu, fica Estacionado com a bateria e o
                         depósito que tem (decisão revista a 28/12, ver a Parte 5)
```

- **Porque é que o `1` está no "menor de"?** Garante que nunca se faz mais de 100% da tarefa. Sem ele, na sessão 2 a fração seria 80/44 = 1,82 e o progresso chegaria aos 143%.
- **A avaria não entra aqui:** é um evento à parte, um botão "Marcar avaria", que põe a tarefa em curso como `Falhada`. A única exceção é a revisão preventiva (extra): no fim da sessão, se o robot passou as horas de manutenção, fica `Com Avaria` (ver a Parte 5).
- **Arredondamentos:** façam as contas com todas as casas decimais e só arredondem para mostrar no ecrã.

---

## Parte 2: O plano, fase a fase

Faltam **24 dias** (hoje é 10/12, a entrega é a 03/01 às 23h59). Vamos apontar para ter **tudo pronto a 02/01**, com um dia de margem.

Cada fase tem: **o que fazer → o que aprendem → como sabem que está feita**.

---

### Fase 0: Perceber e desenhar (10–12 dez) · _sem código do projeto_

**O que fazer:**

1. ✅ Ler o enunciado e este documento.
2. ✅ Tomar as decisões de desenho (ver a Parte 5).
3. ✅ Perceber o algoritmo com o exemplo resolvido.
4. Desenhar **em papel**:
   - as 5 tabelas, com o **tipo** de cada coluna no SQLite (`INTEGER`, `REAL`, `TEXT`);
   - os ecrãs da aplicação (que separadores, botões e tabelas).
5. Mini-exercícios **fora do projeto**, numa pasta `treino/`:
   - **SQLite:** criar uma tabela, inserir 3 linhas, `SELECT` com `WHERE` e `ORDER BY`, `UPDATE`, `DELETE`;
   - **tkinter:** uma janela com um `Entry`, um `Button` que adiciona o texto a uma `ttk.Treeview` e um `messagebox`.

**Aprendem:** análise de requisitos, modelação de dados, SQL básico, primeiros passos em tkinter.

**Está feita quando:** conseguem explicar um ao outro o ciclo de vida e o exemplo do R001 sem olhar para o papel.

---

### Fase 1: Base de dados e CRUD (13–16 dez) · _sem GUI_

**O que fazer:**

1. ✅ `config.py`: todas as constantes (modelos, tipos, estados, compatibilidades, custos por m², limiares).
2. ✅ `bd/ligacao.py`: abrir a ligação, criar as 5 tabelas (`CREATE TABLE IF NOT EXISTS`) e inserir as divisões iniciais.
3. ✅`modelos/robot.py` (Anderson) e `modelos/tarefa.py` (Ivo): as classes, com os atributos das tabelas e métodos simples (ex.: `id_formatado()`, `pode_fazer(tipo)`, `bateria_utilizavel()`, `falta()`).
4. `bd/robots_bd.py` e `bd/tarefas_bd.py`: inserir, listar, obter por id, atualizar e remover (soft delete). Devolvem e recebem **objetos**. Todas recebem a `ligacao` como 1.º parâmetro e **não** fazem `commit`/`close`: a transação é controlada pela `logica/` (ver a decisão "Transações" na Parte 5).
5. `logica/robots.py` e `logica/tarefas.py`: adicionar e remover **com validações simples** (modelo válido, divisão válida, não remover um robot que está a limpar…).
6. Um `testes.py` com `assert` que experimenta tudo isto **sem janelas**.

**Aprendem:** classes e objetos aplicados a um caso real, módulos e `import`, funções com parâmetros e retorno, SQL com parâmetros `?`, chaves estrangeiras, tratamento de erros.

**Está feita quando:** `python3 testes.py` cria robots e tarefas, lista-os e apaga-os, e as entradas inválidas são rejeitadas com uma mensagem clara.

---

### Fase 2: Regras de negócio (17–21 dez) · _a parte que mais vale nota_

**O que fazer:**

1. `logica/validacoes.py`:
   - transições de estado (robot e tarefa), com o dicionário de transições;
   - compatibilidade entre modelo e tipo de limpeza;
   - "o robot pode receber esta tarefa?" (Estacionado, sem avaria, bateria > 20%, depósito < 100%).
2. Atribuir e iniciar uma tarefa.
3. **Trabalhar numa tarefa**: implementar o **algoritmo da Parte 1** (gravar a sessão, atualizar robot e tarefa, decidir o final).
4. **Regresso automático à base** com gravação do alerta (bateria fraca ou depósito cheio).
5. Carregar e esvaziar na base: o robot volta a `Estacionado` com 100% de bateria e 0% de depósito.
6. Marcar uma avaria (tarefa em curso → `Falhada`, grava alerta) e reparar.
7. Testes em `testes.py` para **cada regra**. Usem o exemplo do R001 como teste: os números têm de bater certo!

**Aprendem:** condições compostas, dicionários como tabelas de regras, `min()`, `datetime` e `timedelta`, casos-limite.

**Está feita quando:** o exemplo do R001 (2 sessões) corre em `testes.py` com os números certos, o caso de avaria funciona, e todas as validações do enunciado têm pelo menos um teste.

---

### Fase 3: Interface gráfica (22–27 dez) · _com o Natal pelo meio, estimem com calma_

**O que fazer:**

1. `gui/janela_principal.py`: a janela com separadores (`ttk.Notebook`). Cada ecrã é uma classe (ex.: `EcraRobots`), e os widgets ficam em atributos (`self.tabela`…).
2. **Ecrã de Robots:** tabela (`Treeview`) com o estado, a bateria e o depósito; formulário para adicionar; botões para remover, marcar avaria, reparar e carregar.
3. **Ecrã de Tarefas:** tabela **ordenada por data/hora**, com o progresso visível (ex.: "Pendente (47,6%)"); formulário para criar (tipo e divisão em `Combobox`); botões para atribuir/iniciar, cancelar e remover.
4. Todos os erros da lógica aparecem em `messagebox`.
5. `main.py`: inicializa a BD, gera os dados de exemplo e abre a janela.

**Aprendem:** programação orientada a eventos (callbacks), widgets, layout (`grid`/`pack`), ligar a interface à lógica.

**Está feita quando:** conseguem fazer o ciclo de vida completo **só com o rato** (incluindo a interrupção e a retoma), sem o programa rebentar com inputs errados.

---

### Fase 4: Relatórios, dados de exemplo e extras (28–30 dez)

**O que fazer:**

1. `logica/relatorios.py`: as 4 funções dos mapas, que recebem um intervalo de datas quando aplicável e devolvem listas prontas a mostrar.
2. SQL útil para isto: `GROUP BY`, `COUNT`, `SUM`, `AVG`, `MAX`, `BETWEEN`, `JOIN` (ex.: sessões + robots, para obter o modelo).
3. **Ecrã de Relatórios:** escolher o mapa e as datas, e mostrar o resultado numa `Treeview`.
4. ✅ Gerador de **dados de exemplo com histórico** (vários dias, vários robots, interrupções, avarias e alertas), para que a demo seja interessante (feito a 28/12: `logica/dados_exemplo.py`).
5. **Extras, só se o resto estiver 100%:**
   - ecrã para **adicionar divisões** (só adicionar; remover levanta problemas de integridade referencial). Não o fizemos: ficou como trabalho futuro;
   - prioridades nas tarefas (`Urgente`/`Normal`). Não as fizemos: ficaram como trabalho futuro;
   - alertas em popup ✅ (feito a 28/12: avisos ao abrir o programa);
   - sugestão de manutenção preventiva por horas de trabalho ✅ (feito a 28/12, com revisão automática).

**Aprendem:** SQL de agregação, trabalhar com intervalos de datas, formatar resultados.

**Está feita quando:** os 4 mapas mostram resultados que fazem sentido com os dados de exemplo.

---

### Fase 5: Entrega e defesa (31 dez – 3 jan)

**O que fazer:**

1. **Testes finais:** um tenta "partir" o programa do outro (inputs vazios, letras em vez de números, datas ao contrário…).
2. Rever os comentários e as docstrings em todas as funções.
3. **Relatório** (template ISLA, Calibri 12, até 30 páginas): introdução, funções de que se orgulham (o algoritmo!), cenário com prints legendados, dificuldades (a decisão revista!), conclusão e trabalho futuro.
4. **Pitch de 5 min:** o ciclo de vida como "caso de sucesso", com o exemplo do Open Space. Ensaiem com cronómetro.
5. **Simulação da defesa:** cada um explica uma função escrita pelo outro e faz uma alteração pedida ao momento (ex.: "mudem a bateria crítica para 25%").
6. **Submeter no Moodle a 02/01** (um dia de margem): um `.zip` com o código e o relatório, bem identificado.

**Está feita quando:** submetido, e os dois conseguem explicar qualquer ficheiro do projeto.

---

## Parte 3: Como dividir o trabalho entre os dois

⚠️ **A nota é individual e ambos podem ser questionados sobre qualquer parte.** Por isso:

- **Não dividam por camadas** ("eu faço a GUI, tu fazes a BD"), porque cada um fica a perceber só metade.
- **Dividam por funcionalidade, de cima a baixo:**
  - **Anderson:** tudo sobre **robots** (classe `Robot` + BD + lógica + ecrã) + mapas de horas e alertas
  - **Ivo:** tudo sobre **tarefas e divisões** (classe `Tarefa` + BD + lógica + ecrã) + mapas de áreas e eficiência
  - **Juntos:** o **algoritmo de trabalho** e o regresso automático (é onde robots e tarefas se tocam), o relatório e o pitch
- **Cada um revê o código do outro** antes de juntar à `main`. Rever é a melhor forma de aprender a parte que não escreveram.
- Juntem-se à `main` pelo menos **no fim de cada fase**.

### Divisão concreta, fase a fase (14/12)

Ramos: **Ivo → `branch-ivo`**, **Anderson → `anderson`**. ✅ = já está feito.

| Fase              | Anderson (robots)                                                                                                                                                                                                  | Ivo (tarefas e divisões)                                                                                                                                                                                                                                                                                                                                                                                      | Juntos                                                                                               |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| **0** (treino)    | Mini-exercícios SQLite + tkinter em `treino/`                                                                                                                                                                      | Mini-exercícios SQLite + tkinter em `treino/`                                                                                                                                                                                                                                                                                                                                                                 | —                                                                                                    |
| **1** (até 16/12) | ✅ `modelos/robot.py`<br>✅ `bd/robots_bd.py`: inserir, listar, obter, atualizar, remover (soft delete)<br>`logica/robots.py`: adicionar e remover com validações (modelo válido, não remover um robot `A Limpar`) | ✅ `modelos/tarefa.py`: classe `Tarefa` (`id_formatado()` → `T001`, `falta()` → 0 a 1, `esta_terminada()`, `pode_ser_removida()`)<br>✅ `bd/divisoes_bd.py`: listar e obter divisões<br>✅ `bd/tarefas_bd.py`: inserir, listar (**ordenadas por data**), obter, atualizar, remover (soft delete)<br>`logica/tarefas.py`: criar (tipo válido, divisão existe) e remover (não remover uma tarefa `Em Execução`) | `testes.py` (cada um junta os testes da sua parte)                                                   |
| **2** (17–21/12)  | `TRANSICOES_ROBOT` no `config.py` + validação<br>`bd/alertas_bd.py`: inserir e listar alertas<br>Carregar/esvaziar na base; marcar avaria e reparar                                                                | `TRANSICOES_TAREFA` no `config.py` + validação<br>`bd/sessoes_bd.py`: inserir e listar sessões<br>Atribuir/iniciar uma tarefa (compatibilidade, robot disponível) e cancelar                                                                                                                                                                                                                                  | **O algoritmo `trabalhar()`** e o regresso automático à base<br>Teste do exemplo do R001 (2 sessões) |
| **3** (22–27/12)  | `gui/ecra_robots.py`<br>`gui/janela_principal.py` (`ttk.Notebook`)                                                                                                                                                 | `gui/ecra_tarefas.py`<br>`main.py`                                                                                                                                                                                                                                                                                                                                                                            | Ciclo de vida completo só com o rato                                                                 |
| **4** (28–30/12)  | Mapa de **horas de trabalho** e mapa de **alertas**<br>Gerador de dados de exemplo com histórico                                                                                                                   | Mapa de **áreas** e mapa de **eficiência**<br>`gui/ecra_relatorios.py`                                                                                                                                                                                                                                                                                                                                        | Extras, se sobrar tempo                                                                              |
| **5** (31/12–3/1) | —                                                                                                                                                                                                                  | —                                                                                                                                                                                                                                                                                                                                                                                                             | Testes "partir o programa", relatório, pitch, simulação da defesa                                    |

**Onde as duas partes se tocam (combinem os nomes das funções antes de começar):**

- A atribuição (Ivo) usa `robot.pode_fazer(tipo)` e `robot.esta_disponivel()` da classe `Robot` (Anderson). Estas duas já existem.
- Marcar avaria (Anderson) tem de pôr a tarefa em curso como `Falhada`, usando a validação de transições da tarefa (Ivo).
- O `trabalhar()` usa as duas classes, mais as sessões (Ivo) e os alertas (Anderson).
- Os mapas de horas (Anderson) e de eficiência (Ivo) leem ambos a tabela `sessoes`.

---

## Parte 4: Checklist final (copiada do enunciado)

**Funcionalidades**

- [x] Robots: adicionar / remover / listar
- [x] Tarefas: criar / remover / listar
- [x] Atribuir tarefa a robot disponível
- [x] Atualizar estado do robot
- [x] Atualizar estado da tarefa
- [x] Listar robots com estado, bateria e depósito
- [x] Listar tarefas ordenadas por data/hora
- [x] Mapa de horas de trabalho por robot (intervalo de datas)
- [x] Mapa de áreas
- [x] Mapa de eficiência
- [x] Mapa de alertas por robot (intervalo de datas)

**Regras e validações**

- [x] Bateria desce e depósito enche com as tarefas
- [x] Regresso automático à base (bateria crítica / depósito cheio)
- [x] Um robot = uma tarefa de cada vez
- [x] Divisões predefinidas
- [x] IDs únicos
- [x] Modelo compatível com o tipo de limpeza
- [x] Bateria e depósito suficientes para iniciar
- [x] Robot com avaria não recebe tarefas
- [x] Transições de estado lógicas
- [x] Inputs inválidos não rebentam o programa (teste "partir o programa" pela GUI a 28/12)

**Entrega**

- [x] Código comentado, organizado em funções
- [x] Relatório (template ISLA, Calibri 12, ≤ 30 pág., prints legendados)
- [ ] Pitch de 5 min ensaiado
- [ ] `.zip` submetido no Moodle (até 03/01 às 23h59, objetivo 02/01)

---

## Parte 5: As nossas decisões ✅

| Decisão                               | O que escolhemos                                                                                                                        | Porquê                                                                                                                                                                                                         |
| ------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Interface e base de dados             | tkinter + ttk e SQLite                                                                                                                  | Vêm com o Python (nada para instalar, e a entrega em `.zip` funciona em qualquer PC). O SQLite não precisa de servidor e ensina SQL.                                                                           |
| Arquitetura                           | 3 camadas: `gui/` → `logica/` → `bd/`, mais `modelos/` usado por todas                                                                  | Cada parte fica pequena e explicável. A lógica testa-se sem janelas, e só a camada `bd/` escreve SQL.                                                                                                          |
| Classes ou funções                    | **Misto:** classes `Robot` e `Tarefa` (`modelos/`) e uma classe por ecrã na GUI; funções na `bd/` e na `logica/`                        | As regras de um só robot ou de uma só tarefa ficam junto dos dados (`robot.pode_fazer(...)`). O que coordena várias entidades (ex.: o algoritmo) fica em funções. Na GUI, as classes evitam variáveis globais. |
| Transições da tarefa                  | Diagrama da Parte 1. `Em Execução → Pendente` (interrompida) e `→ Cancelada` permitidos. Estados finais: Concluída, Falhada, Cancelada  | Impede saltos ilógicos (ex.: Pendente → Concluída) e permite retomar tarefas interrompidas.                                                                                                                    |
| Transições do robot                   | Diagrama da Parte 1. Depois de reparado, `Com Avaria → Estacionado`, **na Base, com a bateria a 100% e o depósito a 0%** (`reparar_robot`) | Depois da reparação, o robot fica pronto a receber tarefas. Como é levado para a Base para ser reparado, aproveita-se para o carregar e esvaziar, e assim não é preciso passar por `A Carregar` depois. ⚠️ O `trabalhar()` pode assumir que um robot acabado de reparar está cheio e vazio. |
| Fim de cada sessão de limpeza         | **Decisão revista outra vez (28/12):** o robot volta **sempre** à base. Se a tarefa foi **interrompida** (bateria crítica ou depósito cheio), carrega e esvazia sozinho (`A Regressar à Base → A Carregar → Estacionado`). Se a **concluiu**, fica `Estacionado` com a bateria e o depósito que tem (`A Regressar à Base → Estacionado`). Também se pode carregar à mão (botão Carregar) | **17/12:** decidimos carregar sempre, por ser mais simples. **28/12:** ao testar a GUI, vimos que assim os robots começavam todas as tarefas a 100%, e só a Lavagem do Open Space chegava a ser interrompida: o aviso de bateria fraca quase nunca aparecia e o "depósito cheio" nunca. Agora a bateria desce de tarefa em tarefa, como num robot real, e o enunciado é cumprido à letra: "bateria crítica ou depósito cheio → regressa automaticamente à base". |
| Bateria acaba / depósito enche a meio | A tarefa volta a `Pendente` com o progresso guardado, e este ou outro robot retoma-a                                                    | Com "Falhada", as áreas grandes (ex.: lavar o Open Space) nunca ficariam limpas. O enunciado fala em fazer "pelo menos uma parte".                                                                             |
| Trabalho feito aos bocados            | Tabela `sessoes` (um início e um fim por cada bocado)                                                                                   | Uma tarefa pode ter várias sessões, e as horas reais de cada robot não incluem o tempo a carregar.                                                                                                             |
| Avaria a meio da tarefa               | Robot `Com Avaria` e tarefa `Falhada`, **com a `data_fim` preenchida**. Grava-se sempre um alerta `Avaria`, com uma **descrição opcional** (ex.: "roda presa") (`marcar_avaria(id_robot, descricao=None)`) | Uma avaria é um problema real, ao contrário de falta de bateria, que é normal. A tarefa falhada também terminou, por isso a `data_fim` diz quando falhou, o que é útil nos relatórios. A descrição dá mais informação no mapa de alertas, mas é opcional para não obrigar a escrever nada. |
| Como passa o tempo                    | Opção A: duração calculada (área × tipo × fração)                                                                                       | É simples e realista, dá durações coerentes nos relatórios e cumpre a valorização "Simulação de Consumo".                                                                                                      |
| IDs                                   | Automáticos (`INTEGER PRIMARY KEY`), mostrados como `R001` / `T001`                                                                     | A BD garante que são únicos, e o formato é legível para o utilizador.                                                                                                                                          |
| Divisões                              | Tabela `divisoes` com 8 divisões iniciais, escolhidas por nós (o enunciado só diz que são "predefinidas"). Um ecrã para adicionar divisões ficou como trabalho futuro | Os tamanhos são precisos para os cálculos, e numa tabela é possível adicionar mais e fazer `JOIN`.                                                                                                             |
| Transações                            | As funções da `bd/` recebem a `ligacao`, e a `logica/` faz um só `commit()` (ou `rollback()` em caso de erro)                           | Uma operação que mexe em várias tabelas (sessão + alerta + robot + tarefa) grava tudo ou nada. Se o programa falhar a meio, a BD não fica inconsistente.                                                       |
| Remover robots e tarefas              | **Soft delete:** coluna `ativo`, e "remover" é marcar `ativo = 0`. Não se pode remover um robot `A Limpar` nem uma tarefa `Em Execução` | As chaves estrangeiras impedem apagar registos com histórico, e apagar o histórico mudaria os relatórios passados. Assim, o robot desaparece das listas e os relatórios continuam corretos.                    |
| Tipos das colunas                     | `INTEGER` (ids), `REAL` (bateria, depósito, progresso, área), `TEXT` (nomes, estados, datas ISO)                                        | Ver `bd/ligacao.py`. As regras que nunca podem falhar ficam na BD (`NOT NULL`, `CHECK`, `FOREIGN KEY`), e as listas de valores válidos ficam no `config.py`.                                                   |
| Bateria crítica                       | 20%                                                                                                                                     | Dá margem para o robot regressar à base. Com estes valores, as tarefas grandes geram interrupções na demo.                                                                                                     |
| Consumos                              | Por m² e por tipo de limpeza (tabela abaixo)                                                                                            | A Lavagem gasta mais bateria e enche menos o depósito do que a Aspiração.                                                                                                                                      |
| "Área que precisa de atenção"         | Sem limpeza concluída há mais de `DIAS_SEM_LIMPEZA` (3) dias, ou nunca limpa                                                            | É um critério objetivo e fácil de calcular (data da última tarefa concluída por divisão).                                                                                                                      |
| Intervalo de datas nos relatórios     | Só nos mapas de **horas** e de **alertas** (como pede o enunciado). Os mapas de áreas e de eficiência usam todo o histórico. As datas escrevem-se `AAAA-MM-DD` e são validadas (`validar_intervalo`) | Nas áreas, "há quantos dias não é limpa" só faz sentido olhando para todo o histórico. Uma data errada dá uma mensagem, e o programa não rebenta. |
| Eficiência: que modelo conta          | O do robot que **concluiu** a tarefa. O tempo é o **efetivo** (soma das sessões), e a média é calculada na `logica` para servir os dois agrupamentos (modelo e divisão) | Uma tarefa interrompida pode ser acabada por outro robot. Contar quem a concluiu é simples de explicar. Como a duração é calculada (área × tipo), o tempo médio depende sobretudo das tarefas que cada modelo fez (é uma proposta de melhoria para o relatório). |
| Histórico de removidos nos relatórios | Robots e tarefas removidos (`ativo = 0`) **continuam a contar** nos mapas, e o robot aparece com "(removido)" | O trabalho e as limpezas aconteceram mesmo. É para isto que serve o soft delete. |
| Manutenção preventiva (extra)         | **Revisão automática:** no fim de cada sessão, se o robot passou `HORAS_MANUTENCAO` (10 h) de trabalho **desde a última revisão**, fica `Com Avaria` e grava-se um alerta `Avaria` com a descrição "Revisão preventiva". A revisão faz-se com o botão **Reparar**, e as horas recomeçam do 0 (contam-se as sessões depois do último alerta de `Avaria`). Botão "Manutenção" nos relatórios | O enunciado só pede para "sugerir", mas assim o robot não continua a trabalhar sem revisão, como numa empresa a sério. Reaproveita o que já existia: o estado `Com Avaria` (o único que quer dizer "fora de serviço até um técnico intervir"), o Reparar e os alertas; não foi preciso mudar a BD. A revisão só acontece **depois** de a sessão acabar, por isso a tarefa não é prejudicada. Trabalho futuro: um estado e um botão próprios de "Revisão", com uma tabela `revisoes`. |
| Notificações (extra)                  | Ao abrir o programa, uma messagebox junta os avisos: robots com avaria, bateria crítica, depósito cheio e manutenção (`listar_avisos`) | O utilizador vê logo o que precisa de uma ação. Durante o trabalho, o `trabalhar()` já avisa quando o robot pára. |
| Custo do depósito na Aspiração        | **Revisto a 28/12:** de 0,6 para **0,9 %/m²** (`CUSTOS_POR_M2` no `config.py`) | Ao preparar os dados de exemplo, descobrimos que com 0,6 o robot **nunca** parava por "Depósito cheio": na Aspiração o depósito enche 1,2× mais depressa do que a bateria desce, mas há 100% de depósito livre e só 80% de bateria utilizável, por isso a bateria acabava sempre primeiro (confirmado com uma simulação de 20 000 sequências de tarefas: 0 paragens por depósito cheio). Com 0,9, aspirar o Open Space (108%) não cabe num depósito, tal como lavá-lo (84%) não cabe numa carga. Os testes continuaram todos a passar. |
| Dados de exemplo                      | `criar_dados_exemplo()` (`logica/dados_exemplo.py`), chamada pelo `main.py` **só se a BD não tiver nenhum robot** (contam também os removidos). Usa as funções verdadeiras da `logica` (`adicionar_robot`, `criar_tarefa`, `atribuir_tarefa`, `trabalhar` com `hora_inicio` no passado, `cancelar_tarefa`, `marcar_avaria`), com datas relativas a hoje (ex.: há 6 dias, às 09:00) | Os dados obedecem às mesmas regras do programa (as baterias, as sessões e os alertas são calculados pelo `trabalhar()`), por isso a demo mostra o que o programa faz de verdade. Nunca duplica nem estraga dados reais. As datas relativas fazem os dados caber sempre no intervalo por defeito dos relatórios (−30 a +7 dias). Para isso, o `criar_tarefa` ganhou a `data_criacao` opcional (como a `hora_inicio` do `trabalhar`). Resultado: 5 robots dos 3 modelos, 12 tarefas (8 concluídas, 1 falhada, 1 cancelada, 2 pendentes), interrupções por bateria fraca e por depósito cheio, uma avaria com descrição, divisões por limpar e um robot (R003) com 9h00 de trabalho, perto da revisão. |

### Parâmetros da simulação

**Divisões iniciais:**

| Divisão          | Área (m²) |
| ---------------- | --------: |
| Receção          |        40 |
| Escritório A     |        30 |
| Escritório B     |        30 |
| Open Space       |       120 |
| Sala de Reuniões |        25 |
| Cozinha          |        20 |
| WC               |        15 |
| Corredor         |        50 |

**Custo por m², por tipo de limpeza:**

| Tipo      | Tempo (min/m²) | Bateria (%/m²) | Depósito (%/m²) |
| --------- | -------------: | -------------: | --------------: |
| Aspiração |            1.5 |            0.5 |             0.9 |
| Lavagem   |            2.0 |            0.7 |             0.2 |

Exemplo: aspirar a Receção (40 m²) demora 60 min, gasta 20% de bateria e enche 36% do depósito.

O depósito da Aspiração era 0,6 %/m² até 28/12 (ver a decisão "Custo do depósito na Aspiração" na tabela acima).

**Limiares (constantes em `config.py`):**

- `BATERIA_CRITICA = 20`: o robot pára de limpar ao chegar aqui e regressa à base. Só aceita tarefas se tiver **mais** do que isto.
- `DEPOSITO_CHEIO = 100`: ao chegar aqui, o robot regressa à base. Só aceita tarefas se tiver **menos** do que isto.
- `DIAS_SEM_LIMPEZA = 3`: uma área sem limpeza concluída há mais de 3 dias "precisa de atenção".

Porque é que estes números são bons para a demo: o Open Space (120 m²) **não** se consegue lavar com uma carga só (84% de bateria, mas só há 80% utilizáveis), nem aspirar com um depósito só (108% do depósito). Assim, os dois casos "interrupção → alerta → retoma" (bateria fraca e depósito cheio) aparecem naturalmente.
