# Gestão de Robots de Limpeza

Trabalho de grupo de **Fundamentos de Programação** (Python), CTeSP em Desenvolvimento
de Aplicações de Inteligência Artificial, ISLA Gaia, 2026/2027.

Simula um sistema de gestão e monitorização de uma frota de robots de limpeza numa
empresa: robots, tarefas de limpeza, consumo de bateria e depósito, regresso automático
à base, alertas e relatórios.

## Autores

| Nome |
| ---- |
| Anderson |
| Ivo  |

## Como correr

Precisa só do **Python 3** (usa apenas a biblioteca padrão: `tkinter` e `sqlite3`,
não é preciso instalar nada). A partir da pasta do projeto:

| | macOS / Linux | Windows |
| --- | --- | --- |
| Abrir o programa | `python3 main.py` | `py main.py` |
| Correr os testes | `python3 testes.py` | `py testes.py` |

A base de dados (`robots.db`) é criada sozinha na primeira vez que o programa abre,
já com as divisões da empresa e com dados de exemplo para a demo (robots, tarefas e
uma semana de histórico). Os dados de exemplo só são criados se a BD não tiver robots:
para os ver, apague o `robots.db` e abra o programa outra vez. Os testes usam uma BD própria (`testes.db`, apagada no
fim) e nunca mexem no `robots.db`.

## O que o programa faz

- **Robots:** adicionar, remover e listar (estado, bateria, depósito e localização);
  carregar, marcar avaria e reparar.
- **Tarefas:** criar, listar (por data de criação), remover, cancelar, atribuir a um
  robot disponível e trabalhar. Se a bateria chegar ao nível crítico ou o depósito
  encher, o robot regressa à base e a tarefa volta a `Pendente` com o progresso guardado.
- **Relatórios:** horas de trabalho por robot, áreas mais limpas / que precisam de
  atenção, eficiência (tempo médio por modelo ou por divisão) e alertas por robot.
- **Extras (valorizações):** simulação de consumo pelo tipo de limpeza e área da divisão,
  manutenção preventiva pelas horas de trabalho e avisos ao abrir o programa.

## Organização do código (3 camadas)

```
gui/       Interface (tkinter): só mostra e chama a lógica
logica/    Regras de negócio e validações
bd/        Base de dados (sqlite3): o único sítio com SQL
modelos/   Classes Robot e Tarefa (dados + regras do próprio objeto)
config.py  Constantes (limites de bateria, custos, divisões...)
main.py    Ponto de entrada
testes.py  Testes automáticos, sem janelas
```

As decisões que tomámos (e porquê) estão no [`PLANO.md`](PLANO.md), na Parte 5.
