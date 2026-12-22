"""
Acesso à base de dados para a tabela 'sessoes'.

Uma sessão é cada "bocado" de trabalho de um robot numa tarefa: uma tarefa
interrompida (bateria fraca ou depósito cheio) tem várias sessões. As horas
de trabalho dos robots calculam-se a partir das sessões, para não contar
o tempo em que o robot esteve a carregar.

Nenhuma função abre, faz commit nem fecha a ligação: quem chama controla
a transação (ver CLAUDE.md, regra das transações).
"""


def inserir_sessao(ligacao, id_tarefa, id_robot, inicio, fim, percentagem_feita):
    """
    Insere uma sessão nova na tabela 'sessoes' e devolve o id gerado.

    Parâmetros:
        ligacao: ligação à BD já aberta (obtida com obter_ligacao())
        id_tarefa (int): a tarefa em que o robot trabalhou
        id_robot (int): o robot que trabalhou
        inicio (str): quando a sessão começou, no formato config.FORMATO_DATA
        fim (str): quando a sessão acabou, no mesmo formato
        percentagem_feita (float): % da tarefa feita nesta sessão (0 a 100)

    Devolve:
        int: o id da sessão criada
    """
    cursor = ligacao.execute(
        "INSERT INTO sessoes (id_tarefa, id_robot, inicio, fim, percentagem_feita) "
        "VALUES (?, ?, ?, ?, ?)",
        (id_tarefa, id_robot, inicio, fim, percentagem_feita),
    )
    return cursor.lastrowid


def listar_sessoes(ligacao, data_inicio, data_fim):
    """
    Devolve as sessões de todos os robots que começaram entre duas datas
    (inclusive), ordenadas por robot e, dentro de cada robot, por início.

    Parâmetros:
        ligacao: ligação à BD já aberta
        data_inicio (str): primeiro dia, no formato 'AAAA-MM-DD' (ex.: '2026-12-20')
        data_fim (str): último dia, no formato 'AAAA-MM-DD' (incluído)

    Devolve:
        list: lista de dicionários (id, id_tarefa, id_robot, inicio, fim,
              percentagem_feita). Se não houver sessões, devolve uma lista vazia.
    """
    # date(inicio) corta a hora, para que as sessões do último dia também
    # entrem (a mesma armadilha das datas explicada em alertas_bd.py).
    cursor = ligacao.execute(
        "SELECT * FROM sessoes "
        "WHERE date(inicio) BETWEEN ? AND ? "
        "ORDER BY id_robot, inicio",
        (data_inicio, data_fim),
    )

    sessoes = []
    for linha in cursor.fetchall():
        sessoes.append(dict(linha))  # sqlite3.Row -> dicionário normal
    return sessoes
