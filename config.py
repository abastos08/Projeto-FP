"""
Constantes do Sistema de Gestão de Robots de Limpeza.

Todos os valores "fixos" do programa estão aqui, num só sítio.
Para mudar uma regra (ex.: a bateria crítica), basta alterar este ficheiro.
As decisões por trás destes valores estão explicadas no PLANO.md (Parte 5).
"""

import os

# ---------------------------------------------------------------------------
# Base de dados
# ---------------------------------------------------------------------------

# Caminho absoluto para o ficheiro da BD, ao lado deste config.py.
# Assim a BD é sempre a mesma, seja qual for a pasta de onde se corre o programa.
PASTA_PROJETO = os.path.dirname(os.path.abspath(__file__))
CAMINHO_BD = os.path.join(PASTA_PROJETO, "robots.db")

# Formato das datas guardadas na BD (texto ISO: ordena corretamente como texto)
FORMATO_DATA = "%Y-%m-%d %H:%M:%S"

# Formato de um dia sem hora: é o que o utilizador escreve nos relatórios
FORMATO_DIA = "%Y-%m-%d"

# ---------------------------------------------------------------------------
# Robots
# ---------------------------------------------------------------------------

MODELOS = ["Aspirador", "Lavador de Chão", "Híbrido"]

ESTADOS_ROBOT = [
    "Estacionado",
    "A Carregar",
    "A Limpar",
    "A Regressar à Base",
    "Com Avaria",
]

# Nome da localização da base de carregamento/esvaziamento
LOCAL_BASE = "Base"

# ---------------------------------------------------------------------------
# Tarefas
# ---------------------------------------------------------------------------

TIPOS_LIMPEZA = ["Aspiração", "Lavagem"]

ESTADOS_TAREFA = ["Pendente", "Em Execução", "Concluída", "Cancelada", "Falhada"]

# Estados de onde uma tarefa já não sai (ver a máquina de estados no PLANO.md)
ESTADOS_FINAIS_TAREFA = ["Concluída", "Cancelada", "Falhada"]

# Que tipos de limpeza cada modelo consegue fazer
COMPATIBILIDADE = {
    "Aspirador": ["Aspiração"],
    "Lavador de Chão": ["Lavagem"],
    "Híbrido": ["Aspiração", "Lavagem"],
}

# Máquina de estados do robot (ver o diagrama no PLANO.md):
# estado atual -> lista de estados para onde pode ir. O que não está na lista é proibido.
# No fim de cada sessão de limpeza o robot volta SEMPRE à base (por isso
# "A Limpar" não passa diretamente para "Estacionado"). Na base:
#   - se a tarefa foi interrompida (bateria crítica / depósito cheio), carrega:
#     A Regressar à Base -> A Carregar -> Estacionado;
#   - se a concluiu, fica com a bateria que tem (decisão revista a 28/12):
#     A Regressar à Base -> Estacionado.
TRANSICOES_ROBOT = {
    "Estacionado":        ["A Limpar", "A Carregar", "Com Avaria"],
    "A Limpar":           ["A Regressar à Base", "Com Avaria"],
    "A Regressar à Base": ["A Carregar", "Estacionado", "Com Avaria"],
    "A Carregar":         ["Estacionado", "Com Avaria"],
    "Com Avaria":         ["Estacionado"],
}

# Máquina de estados da tarefa (ver o diagrama no PLANO.md), com a mesma ideia
# do TRANSICOES_ROBOT. "Em Execução" pode voltar a "Pendente" quando o robot é
# interrompido (fica com o progresso guardado). Os estados finais têm uma lista
# vazia: a tarefa já não sai deles.
TRANSICOES_TAREFA = {
    "Pendente":    ["Em Execução", "Cancelada"],
    "Em Execução": ["Pendente", "Concluída", "Falhada", "Cancelada"],
    "Concluída":   [],
    "Cancelada":   [],
    "Falhada":     [],
}

# ---------------------------------------------------------------------------
# Tipos de alerta guardados na tabela 'alertas'.
# ---------------------------------------------------------------------------
TIPOS_ALERTA = ["Bateria fraca", "Avaria", "Depósito cheio"]

# ---------------------------------------------------------------------------
# Simulação de consumo (custos por m², por tipo de limpeza)
# ---------------------------------------------------------------------------

CUSTOS_POR_M2 = {
    "Aspiração": {"minutos": 1.5, "bateria": 0.5, "deposito": 0.9},
    "Lavagem":   {"minutos": 2.0, "bateria": 0.7, "deposito": 0.2},
}

# Limiares (em %)
BATERIA_CRITICA = 20   # o robot pára de limpar aqui e regressa à base
BATERIA_MAXIMA = 100   # o robot pára de carregar aqui e fica estacionado
DEPOSITO_CHEIO = 100   # o robot pára de limpar aqui e regressa à base
DEPOSITO_VAZIO = 0     # como fica o depósito depois de esvaziado na base

# Uma divisão sem limpeza concluída há mais de X dias "precisa de atenção"
DIAS_SEM_LIMPEZA = 3

# Mapa de eficiência: o tempo médio pode ser agrupado por uma destas opções
AGRUPAMENTOS_EFICIENCIA = ["Modelo", "Divisão"]

# Manutenção preventiva (valorização): um robot com MAIS do que estas horas
# de trabalho acumuladas deve ir à revisão
HORAS_MANUTENCAO = 10

# ---------------------------------------------------------------------------
# Divisões predefinidas da empresa: (nome, área em m²)
# Inseridas na tabela "divisoes" na primeira vez que a BD é criada.
# ---------------------------------------------------------------------------

DIVISOES_INICIAIS = [
    ("Receção", 40),
    ("Escritório A", 30),
    ("Escritório B", 30),
    ("Open Space", 120),
    ("Sala de Reuniões", 25),
    ("Cozinha", 20),
    ("WC", 15),
    ("Corredor", 50),
]
