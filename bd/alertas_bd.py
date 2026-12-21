"""
Acesso à base de dados para a tabela 'alertas'.

Um alerta regista um problema de um robot (bateria fraca, depósito cheio
ou avaria) com a data/hora em que aconteceu. Serve para o mapa de alertas.

Nenhuma função abre, faz commit nem fecha a ligação: quem chama controla
a transação (ver CLAUDE.md, regra das transações).
"""


def inserir_alerta(ligacao, id_robot, tipo, data_hora, descricao=None):
    """
    Insere um alerta novo na tabela 'alertas' e devolve o id gerado.

    Parâmetros:
        ligacao: ligação à BD já aberta (obtida com obter_ligacao())
        id_robot (int): o robot que teve o problema
        tipo (str): um dos config.TIPOS_ALERTA (ex.: 'Bateria fraca')
        data_hora (str): quando aconteceu, no formato config.FORMATO_DATA
        descricao (str, opcional): mais pormenores; se não for dada, fica vazia (NULL)

    Devolve:
        int: o id do alerta criado
    """
    cursor = ligacao.execute(
        "INSERT INTO alertas (id_robot, tipo, data_hora, descricao) VALUES (?, ?, ?, ?)",
        (id_robot, tipo, data_hora, descricao),
    )
    return cursor.lastrowid


def listar_alertas(ligacao, data_inicio, data_fim):
    """
    Devolve os alertas de todos os robots entre duas datas (inclusive),
    ordenados por robot e, dentro de cada robot, por data/hora.

    Parâmetros:
        ligacao: ligação à BD já aberta
        data_inicio (str): primeiro dia, no formato 'AAAA-MM-DD' (ex.: '2026-12-20')
        data_fim (str): último dia, no formato 'AAAA-MM-DD' (incluído)

    Devolve:
        list: lista de dicionários (id, id_robot, tipo, data_hora, descricao).
              Se não houver alertas nesse intervalo, devolve uma lista vazia.
    """
    # date(data_hora) corta a hora ('2026-12-21 14:30:00' -> '2026-12-21').
    # Sem isto, um alerta do último dia às 14:30 ficava de fora, porque
    # '2026-12-21 14:30:00' <= '2026-12-21' dá False (o texto mais comprido
    # é "maior" quando o início é igual).
    cursor = ligacao.execute(
        "SELECT * FROM alertas "
        "WHERE date(data_hora) BETWEEN ? AND ? "
        "ORDER BY id_robot, data_hora",
        (data_inicio, data_fim),
    )

    alertas = []
    for linha in cursor.fetchall():
        alertas.append(dict(linha))  # sqlite3.Row -> dicionário normal
    return alertas
