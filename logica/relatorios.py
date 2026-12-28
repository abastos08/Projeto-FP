"""
Os 4 relatórios ("mapas") pedidos no enunciado (camada 'logica').

    1. mapa_horas(data_inicio, data_fim)    horas de trabalho por robot
    2. mapa_areas()                          áreas mais limpas / que precisam de atenção
    3. mapa_eficiencia(agrupar_por)          tempo médio por modelo ou por divisão
    4. mapa_alertas(data_inicio, data_fim)   alertas por robot
    +  mapa_manutencao()                     extra: robots que precisam de revisão

Todos olham para o HISTÓRICO (sessões, tarefas concluídas e alertas).
Valida os dados do utilizador (as datas), chama as consultas de
bd/relatorios_bd.py e prepara os resultados prontos a mostrar.
Só lê a BD, por isso não há commit nem rollback: basta fechar a ligação.
Não tem SQL (isso fica em 'bd/') nem tkinter (isso fica em 'gui/').
"""

import datetime

import config
from bd.ligacao import obter_ligacao
from bd import relatorios_bd


# ===========================================================================
# FUNÇÕES AUXILIARES (usadas pelos mapas e pelo ecrã)
# ===========================================================================

def validar_intervalo(data_inicio, data_fim):
    """
    Verifica se as duas datas escritas pelo utilizador são válidas.

    Parâmetros:
        data_inicio (str): primeiro dia, no formato 'AAAA-MM-DD'
        data_fim (str): último dia, no formato 'AAAA-MM-DD'

    Devolve:
        tuple: (data_inicio, data_fim) sem espaços à volta, prontas para o SQL

    Lança:
        ValueError: se uma data não estiver no formato certo ou não existir
                    (ex.: '2026-02-30'), ou se o início for depois do fim
    """
    # strip() tira os espaços que o utilizador possa ter escrito sem querer
    data_inicio = data_inicio.strip()
    data_fim = data_fim.strip()

    # strptime lança ValueError se o texto não for uma data a sério.
    # Apanhamo-lo para lançar outro ValueError com uma mensagem em português
    # (o erro não fica escondido: continua a chegar ao ecrã).
    try:
        dia_inicio = datetime.datetime.strptime(data_inicio, config.FORMATO_DIA)
    except ValueError:
        raise ValueError(f"Data de início inválida: '{data_inicio}'. Use AAAA-MM-DD (ex.: 2026-12-15).")
    try:
        dia_fim = datetime.datetime.strptime(data_fim, config.FORMATO_DIA)
    except ValueError:
        raise ValueError(f"Data de fim inválida: '{data_fim}'. Use AAAA-MM-DD (ex.: 2026-12-31).")

    if dia_inicio > dia_fim:
        raise ValueError("A data de início não pode ser depois da data de fim.")

    return data_inicio, data_fim


def formatar_minutos(minutos):
    """
    Transforma minutos num texto em horas e minutos (ex.: 240 -> '4h00').

    Arredonda primeiro ao minuto: as contas com datas dão números como
    239.99999, que sem arredondar apareciam como '3h59'.
    """
    total = round(minutos)
    horas = total // 60        # divisão inteira: quantas horas completas
    resto = total % 60         # o resto: os minutos que sobram
    return f"{horas}h{resto:02d}"   # :02d escreve sempre 2 algarismos (4h05)


# ===========================================================================
# MAPA 1: HORAS DE TRABALHO POR ROBOT (num intervalo de datas)
# ===========================================================================

def mapa_horas(data_inicio, data_fim):
    """
    Quantas horas trabalhou cada robot entre duas datas (inclusive)?

    As horas vêm das SESSÕES e não do início e fim da tarefa, para não
    contar o tempo em que o robot esteve a carregar (ver o PLANO.md).

    Parâmetros:
        data_inicio (str): primeiro dia, 'AAAA-MM-DD'
        data_fim (str): último dia, 'AAAA-MM-DD' (incluído)

    Devolve:
        list: um dicionário por robot (do que trabalhou mais para o que
              trabalhou menos), com id_robot, modelo, removido (bool),
              sessoes e minutos. Lista vazia se ninguém trabalhou.

    Lança:
        ValueError: se as datas forem inválidas
    """
    data_inicio, data_fim = validar_intervalo(data_inicio, data_fim)

    ligacao = obter_ligacao()
    try:
        linhas = relatorios_bd.minutos_por_robot(ligacao, data_inicio, data_fim)
    finally:
        ligacao.close()

    resultado = []
    for linha in linhas:
        resultado.append({
            "id_robot": linha["id_robot"],
            "modelo": linha["modelo"],
            "removido": linha["ativo"] == 0,   # True se o robot já foi removido
            "sessoes": linha["sessoes"],
            "minutos": linha["minutos"],
        })
    return resultado


# ===========================================================================
# MAPA 2: ÁREAS MAIS LIMPAS / QUE PRECISAM DE ATENÇÃO
# ===========================================================================

def mapa_areas(agora=None):
    """
    Que divisões são mais limpas, e quais precisam de atenção?

    Uma divisão "precisa de atenção" se nunca foi limpa, ou se a última
    limpeza concluída foi há mais de config.DIAS_SEM_LIMPEZA dias.

    Parâmetros:
        agora (datetime, opcional): o "hoje" usado para contar os dias.
            Se não for dado, usa a data e hora atuais. Existe para os
            testes darem sempre o mesmo resultado, seja qual for o dia.

    Devolve:
        list: um dicionário por divisão (da mais limpa para a menos limpa),
              com id, nome, area_m2, concluidas, ultima_limpeza (str ou None),
              dias_sem_limpeza (int ou None) e precisa_atencao (bool).
    """
    if agora is None:
        agora = datetime.datetime.now()

    ligacao = obter_ligacao()
    try:
        linhas = relatorios_bd.limpezas_por_divisao(ligacao)
    finally:
        ligacao.close()

    resultado = []
    for linha in linhas:
        if linha["ultima_limpeza"] is None:
            # Nunca foi limpa: precisa de atenção, e não há dias para contar
            dias = None
            precisa_atencao = True
        else:
            ultima = datetime.datetime.strptime(linha["ultima_limpeza"], config.FORMATO_DATA)
            # Subtrair duas datas dá um timedelta; .days são os dias completos
            dias = (agora - ultima).days
            # Como a duração das sessões é calculada, uma limpeza pode acabar
            # "no futuro" (depois de agora): conta como limpa hoje (0 dias).
            if dias < 0:
                dias = 0
            precisa_atencao = dias > config.DIAS_SEM_LIMPEZA

        resultado.append({
            "id": linha["id"],
            "nome": linha["nome"],
            "area_m2": linha["area_m2"],
            "concluidas": linha["concluidas"],
            "ultima_limpeza": linha["ultima_limpeza"],
            "dias_sem_limpeza": dias,
            "precisa_atencao": precisa_atencao,
        })
    return resultado


# ===========================================================================
# MAPA 3: EFICIÊNCIA (tempo médio por modelo de robot ou por divisão)
# ===========================================================================

def mapa_eficiencia(agrupar_por):
    """
    Quanto tempo demora, em média, uma tarefa concluída, por modelo de
    robot ou por divisão?

    O tempo de cada tarefa é o tempo EFETIVO: a soma das suas sessões.
    O modelo é o do robot que concluiu a tarefa.

    Parâmetros:
        agrupar_por (str): 'Modelo' ou 'Divisão' (config.AGRUPAMENTOS_EFICIENCIA)

    Devolve:
        list: um dicionário por grupo (por ordem alfabética), com grupo,
              tarefas (quantas), minutos_total e minutos_medio.
              Lista vazia se ainda não houver tarefas concluídas.

    Lança:
        ValueError: se agrupar_por não for uma das opções
    """
    if agrupar_por not in config.AGRUPAMENTOS_EFICIENCIA:
        opcoes = ", ".join(config.AGRUPAMENTOS_EFICIENCIA)
        raise ValueError(f"Agrupamento inválido. Tente: {opcoes}")

    ligacao = obter_ligacao()
    try:
        tarefas = relatorios_bd.minutos_por_tarefa_concluida(ligacao)
    finally:
        ligacao.close()

    # Juntar as tarefas por grupo com dois dicionários (chave = nome do grupo):
    #   soma_minutos[grupo]  -> minutos de todas as tarefas desse grupo
    #   num_tarefas[grupo]   -> quantas tarefas tem esse grupo
    soma_minutos = {}
    num_tarefas = {}
    for tarefa in tarefas:
        if agrupar_por == "Modelo":
            grupo = tarefa["modelo"]
        else:
            grupo = tarefa["divisao"]

        if grupo not in soma_minutos:      # 1.ª tarefa deste grupo
            soma_minutos[grupo] = 0
            num_tarefas[grupo] = 0
        soma_minutos[grupo] = soma_minutos[grupo] + tarefa["minutos"]
        num_tarefas[grupo] = num_tarefas[grupo] + 1

    # sorted() de um dicionário dá as chaves por ordem alfabética
    resultado = []
    for grupo in sorted(soma_minutos):
        resultado.append({
            "grupo": grupo,
            "tarefas": num_tarefas[grupo],
            "minutos_total": soma_minutos[grupo],
            # média = total / quantidade (num_tarefas nunca é 0 aqui)
            "minutos_medio": soma_minutos[grupo] / num_tarefas[grupo],
        })
    return resultado


# ===========================================================================
# MAPA 4: ALERTAS POR ROBOT (num intervalo de datas)
# ===========================================================================

def mapa_alertas(data_inicio, data_fim):
    """
    Que alertas (bateria fraca, depósito cheio, avaria) teve cada robot
    entre duas datas (inclusive)?

    Parâmetros:
        data_inicio (str): primeiro dia, 'AAAA-MM-DD'
        data_fim (str): último dia, 'AAAA-MM-DD' (incluído)

    Devolve:
        list: um dicionário por robot (por ordem do id), com:
              id_robot, modelo, total,
              por_tipo  -> {tipo: quantos}, com todos os config.TIPOS_ALERTA
              alertas   -> lista dos alertas do robot (tipo, data_hora, descricao)
              Lista vazia se não houver alertas nesse intervalo.

    Lança:
        ValueError: se as datas forem inválidas
    """
    data_inicio, data_fim = validar_intervalo(data_inicio, data_fim)

    ligacao = obter_ligacao()
    try:
        alertas = relatorios_bd.alertas_com_modelo(ligacao, data_inicio, data_fim)
    finally:
        ligacao.close()

    # Os alertas já vêm ordenados por robot. Um dicionário guarda o resumo
    # de cada robot (chave = id do robot); a ordem de inserção mantém-se.
    por_robot = {}
    for alerta in alertas:
        id_robot = alerta["id_robot"]

        if id_robot not in por_robot:      # 1.º alerta deste robot
            # Começa com todos os tipos a 0, para o ecrã mostrar sempre os 3
            por_tipo = {}
            for tipo in config.TIPOS_ALERTA:
                por_tipo[tipo] = 0
            por_robot[id_robot] = {
                "id_robot": id_robot,
                "modelo": alerta["modelo"],
                "total": 0,
                "por_tipo": por_tipo,
                "alertas": [],
            }

        resumo = por_robot[id_robot]
        resumo["total"] = resumo["total"] + 1
        resumo["por_tipo"][alerta["tipo"]] = resumo["por_tipo"][alerta["tipo"]] + 1
        resumo["alertas"].append({
            "tipo": alerta["tipo"],
            "data_hora": alerta["data_hora"],
            "descricao": alerta["descricao"],
        })

    # list(dicionario.values()) dá só os valores (os resumos), por ordem
    return list(por_robot.values())


# ===========================================================================
# EXTRA (valorização): MANUTENÇÃO PREVENTIVA
# ===========================================================================

def mapa_manutencao():
    """
    Que robots precisam de manutenção preventiva?

    Um robot precisa de revisão quando as suas horas de trabalho acumuladas
    (todas as sessões, desde sempre) passam config.HORAS_MANUTENCAO.

    Devolve:
        list: um dicionário por robot ativo (por ordem do id), com id_robot,
              modelo, minutos, precisa_revisao (bool) e minutos_em_falta
              (quanto falta até à revisão; 0 se já precisa).
    """
    ligacao = obter_ligacao()
    try:
        linhas = relatorios_bd.minutos_totais_por_robot(ligacao)
    finally:
        ligacao.close()

    limite = config.HORAS_MANUTENCAO * 60   # o limite em minutos

    resultado = []
    for linha in linhas:
        minutos = linha["minutos"]
        if minutos is None:                  # nunca trabalhou
            minutos = 0

        precisa_revisao = minutos > limite
        if precisa_revisao:
            em_falta = 0
        else:
            em_falta = limite - minutos

        resultado.append({
            "id_robot": linha["id_robot"],
            "modelo": linha["modelo"],
            "minutos": minutos,
            "precisa_revisao": precisa_revisao,
            "minutos_em_falta": em_falta,
        })
    return resultado
