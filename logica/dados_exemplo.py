"""
Dados de exemplo com histórico, para a demo (camada 'logica').

Quando o programa abre com a BD sem robots, o main.py chama
criar_dados_exemplo(). Assim os ecrãs e os 4 mapas já têm conteúdo.

Os dados são criados com as funções VERDADEIRAS da logica (adicionar_robot,
criar_tarefa, atribuir_tarefa, trabalhar, marcar_avaria, cancelar_tarefa),
e não com INSERT diretos na BD. Por isso obedecem às mesmas regras e
validações do programa: as baterias, os depósitos, as sessões, as
interrupções e os alertas são todos calculados pelo trabalhar().

As datas são relativas a hoje (ex.: "há 6 dias, às 09:00"), para caberem
sempre no intervalo por defeito do ecrã de relatórios (-30 a +7 dias).
As sessões de cada robot estão por ordem, com as horas sempre a subir,
para nunca se sobreporem.

Não tem SQL (isso fica em 'bd/') nem tkinter (isso fica em 'gui/').
"""

import datetime

import config
from bd.ligacao import obter_ligacao
from bd import robots_bd
from logica import robots, tarefas


def data_hora(dias_atras, hora):
    """
    Devolve a data/hora de há 'dias_atras' dias, à hora dada, no formato
    da BD (config.FORMATO_DATA).

    Parâmetros:
        dias_atras (int): quantos dias antes de hoje (0 = hoje)
        hora (str): a hora, no formato 'HH:MM' (ex.: '09:00')

    Devolve:
        str: ex.: data_hora(6, '09:00') -> '2026-12-22 09:00:00' (se hoje for 28/12)
    """
    dia = datetime.date.today() - datetime.timedelta(days=dias_atras)
    return f"{dia.strftime(config.FORMATO_DIA)} {hora}:00"


def ids_das_divisoes():
    """
    Devolve um dicionário {nome da divisão: id}, para escrever as tarefas
    pelo nome (ex.: divisoes["Open Space"]) em vez de números soltos.
    """
    divisoes = {}
    for divisao in tarefas.listar_divisoes():
        divisoes[divisao["nome"]] = divisao["id"]
    return divisoes


def bd_tem_robots():
    """
    Devolve True se a BD já tiver robots, mesmo removidos.

    Contam também os removidos: se o utilizador removeu todos os robots,
    o histórico deles continua na BD, e os dados de exemplo iam misturar-se.
    """
    ligacao = obter_ligacao()
    try:
        total = robots_bd.contar_robots(ligacao)
    finally:
        # Só é uma leitura: basta garantir que a ligação fecha.
        ligacao.close()
    return total > 0


def fazer_tarefa(id_tarefa, id_robot, horas_das_sessoes):
    """
    Atribui a tarefa ao robot e faz uma sessão de trabalho em cada hora da
    lista. Uma tarefa interrompida (bateria fraca ou depósito cheio) volta
    a Pendente, por isso é atribuída outra vez antes da sessão seguinte.

    Parâmetros:
        id_tarefa (int): a tarefa (tem de estar Pendente)
        id_robot (int): o robot que a faz
        horas_das_sessoes (list): o início de cada sessão (str no formato
            config.FORMATO_DATA), por ordem. Uma hora = uma sessão.
    """
    for hora in horas_das_sessoes:
        tarefas.atribuir_tarefa(id_tarefa, id_robot)
        resumo = tarefas.trabalhar(id_tarefa, hora)
        # Proteções para quando se mudam os valores do config.py (ex.: num
        # desafio da defesa): assim os dados de exemplo nunca rebentam.
        if resumo["revisao"]:
            # Passou as horas da manutenção: o técnico faz logo a revisão
            robots.reparar_robot(id_robot)
        if resumo["concluida"]:
            # Acabou antes do previsto: as horas que sobram já não são precisas
            break


def criar_dados_exemplo():
    """
    Cria robots, tarefas e histórico (sessões e alertas) para a demo,
    mas SÓ se a BD ainda não tiver robots. Assim nunca duplica os dados
    nem estraga dados reais, e é seguro chamá-la sempre que o programa abre.

    O que fica na BD (com os valores do config.py):
        - 5 robots dos 3 modelos;
        - 12 tarefas de Aspiração e de Lavagem: 8 concluídas, 1 falhada,
          1 cancelada e 2 pendentes;
        - interrupções por "Bateria fraca" (2) e por "Depósito cheio" (1),
          todas retomadas e concluídas;
        - uma avaria com descrição (a tarefa do robot fica Falhada);
        - divisões limpas há mais de 3 dias, e divisões nunca limpas;
        - um robot (R003) com 9h00 de trabalho, perto das 10 h da revisão.
    No fim, 4 robots ficam Estacionados (com baterias diferentes) e 1 fica
    Com Avaria, para se poder mostrar o botão Reparar.

    Devolve:
        bool: True se criou os dados, False se a BD já tinha robots
    """
    if bd_tem_robots():
        return False

    divisoes = ids_das_divisoes()

    # --- Robots (todos começam Estacionados na Base, 100% e depósito vazio) ---
    r001 = robots.adicionar_robot("Aspirador")
    r002 = robots.adicionar_robot("Lavador de Chão")
    r003 = robots.adicionar_robot("Híbrido")
    r004 = robots.adicionar_robot("Aspirador")
    robots.adicionar_robot("Híbrido")      # R005: novo, nunca trabalhou

    # --- Há 6 dias ---
    t_cozinha = tarefas.criar_tarefa("Aspiração", divisoes["Cozinha"], data_hora(6, "07:30"))
    t_open_asp = tarefas.criar_tarefa("Aspiração", divisoes["Open Space"], data_hora(6, "07:30"))
    t_rececao_lav = tarefas.criar_tarefa("Lavagem", divisoes["Receção"], data_hora(6, "07:30"))
    # R001 aspira a Cozinha (30 min) e fica com o depósito a 18%...
    fazer_tarefa(t_cozinha, r001, [data_hora(6, "08:00")])
    # ...por isso, no Open Space, o depósito enche a meio: pára por
    # "Depósito cheio", carrega e esvazia, e acaba a tarefa à tarde
    fazer_tarefa(t_open_asp, r001, [data_hora(6, "09:00"), data_hora(6, "13:00")])
    # R003 lava a Receção (80 min); a bateria fica a 72%
    fazer_tarefa(t_rececao_lav, r003, [data_hora(6, "08:00")])

    # --- Há 5 dias: R002 lava o WC (30 min) ---
    t_wc = tarefas.criar_tarefa("Lavagem", divisoes["WC"], data_hora(5, "08:30"))
    fazer_tarefa(t_wc, r002, [data_hora(5, "09:00")])

    # --- Há 4 dias: uma tarefa criada por engano, e cancelada ---
    t_cancelada = tarefas.criar_tarefa("Lavagem", divisoes["Cozinha"], data_hora(4, "10:00"))
    tarefas.cancelar_tarefa(t_cancelada)

    # --- Há 3 dias: R003 lava o Escritório A (60 min) ---
    t_escritorio = tarefas.criar_tarefa("Lavagem", divisoes["Escritório A"], data_hora(3, "08:30"))
    fazer_tarefa(t_escritorio, r003, [data_hora(3, "09:00")])

    # --- Há 2 dias: R003 lava o Open Space ---
    # Só tem 51% de bateria: pára por "Bateria fraca", carrega e acaba à tarde
    t_open_lav = tarefas.criar_tarefa("Lavagem", divisoes["Open Space"], data_hora(2, "08:30"))
    fazer_tarefa(t_open_lav, r003, [data_hora(2, "09:00"), data_hora(2, "13:00")])

    # --- Ontem: R003 aspira a Receção e lava o Corredor ---
    t_rececao_asp = tarefas.criar_tarefa("Aspiração", divisoes["Receção"], data_hora(1, "08:30"))
    t_corredor = tarefas.criar_tarefa("Lavagem", divisoes["Corredor"], data_hora(1, "08:30"))
    fazer_tarefa(t_rececao_asp, r003, [data_hora(1, "09:00")])
    # Com 27% de bateria, pára outra vez por "Bateria fraca" e acaba à tarde.
    # O R003 fica com 9h00 de trabalho: falta 1 hora para a revisão preventiva
    fazer_tarefa(t_corredor, r003, [data_hora(1, "11:00"), data_hora(1, "14:00")])

    # --- Hoje: o R004 avaria no Escritório B, logo no início da tarefa ---
    # O marcar_avaria usa a hora atual: a tarefa fica Falhada e grava-se o alerta
    t_falhada = tarefas.criar_tarefa("Aspiração", divisoes["Escritório B"], data_hora(1, "17:00"))
    tarefas.atribuir_tarefa(t_falhada, r004)
    robots.marcar_avaria(r004, "Roda presa")

    # --- Tarefas Pendentes, à espera de um robot (para a demo) ---
    # A Sala de Reuniões nunca foi limpa (aparece no mapa das áreas), e o
    # Open Space não se lava com uma carga só (interrupção ao vivo)
    tarefas.criar_tarefa("Aspiração", divisoes["Sala de Reuniões"], data_hora(1, "17:00"))
    tarefas.criar_tarefa("Lavagem", divisoes["Open Space"], data_hora(1, "17:00"))

    return True
