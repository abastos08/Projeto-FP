"""
Acesso à base de dados para a tabela 'robots'.

Traduz entre linhas da tabela e objetos Robot. Só tem SQL: as validações
(modelo válido, robot ocupado...) ficam na camada 'logica'.

Nenhuma função abre, faz commit nem fecha a ligação: quem chama controla
a transação (ver CLAUDE.md, regra das transações).
"""

from modelos.robot import Robot


def inserir_robot(ligacao, modelo):
    """
    Insere um robot novo na tabela 'robots' e devolve o id gerado.

    Só é preciso o modelo: os outros campos ficam com os valores por defeito
    da tabela (Estacionado, 100% de bateria, depósito vazio, na Base, ativo).

    Parâmetros:
        ligacao: ligação à BD já aberta (obtida com obter_ligacao())
        modelo (str): 'Aspirador', 'Lavador de Chão' ou 'Híbrido'

    Devolve:
        int: o id do robot criado (ex.: 1, que se mostra como R001)
    """
    cursor = ligacao.execute(
        "INSERT INTO robots (modelo) VALUES (?)",  # o ? evita SQL injection
        (modelo,),
    )
    return cursor.lastrowid


def _linha_para_robot(linha):
    """
    Converte uma linha da tabela 'robots' num objeto Robot.

    Usa os nomes das colunas de forma explícita (em vez de Robot(**dict(linha)))
    para continuar a funcionar se a tabela ganhar colunas novas.
    O "_" no início indica que é uma função interna deste ficheiro.
    """
    return Robot(
        id=linha["id"],
        modelo=linha["modelo"],
        estado=linha["estado"],
        bateria=linha["bateria"],
        deposito=linha["deposito"],
        localizacao=linha["localizacao"],
        ativo=linha["ativo"],
    )


def listar_robots(ligacao):
    """
    Devolve uma lista com todos os robots ATIVOS (objetos Robot), ordenados por id.
    Se não houver nenhum, devolve uma lista vazia.
    """
    cursor = ligacao.execute("SELECT * FROM robots WHERE ativo = 1 ORDER BY id")
    return [_linha_para_robot(linha) for linha in cursor.fetchall()]


def obter_robot(ligacao, id_robot):
    """
    Devolve o robot com este id (objeto Robot), ou None se não existir.

    Inclui robots removidos (ativo = 0), porque os relatórios podem precisar
    de mostrar dados de robots que já não estão em uso.
    """
    cursor = ligacao.execute(
        "SELECT * FROM robots WHERE id = ?",
        (id_robot,),  # tuplo com um só valor: a vírgula é obrigatória
    )
    linha = cursor.fetchone()  # uma linha, ou None se não encontrar
    if linha is None:
        return None
    return _linha_para_robot(linha)


def atualizar_robot(ligacao, robot):
    """
        Grava na BD o estado, a bateria, o depósito e a localização do robot.
        Não altera o id, o modelo nem o ativo (o ativo só muda em remover_robot).
        Devolve True se atualizou, False se o robot não existe ou foi removido.
    """
    cursor = ligacao.execute(
        "UPDATE robots SET estado=?, bateria=?, deposito=?, localizacao=? " "WHERE id=? AND ativo = 1",(robot.estado, robot.bateria, robot.deposito, robot.localizacao, robot.id)
    )
    return cursor.rowcount == 1


def remover_robot(ligacao, id_robot):
    """
    Remove um robot (soft delete: marca ativo = 0; os dados ficam na BD para o histórico).
    Devolve True se removeu, False se o robot não existe ou já tinha sido removido.
    """
    cursor = ligacao.execute(
        "UPDATE robots SET ativo = 0 WHERE id = ? AND ativo = 1",
        (id_robot,), 
    )
    return cursor.rowcount == 1


def contar_robots(ligacao):
    """
    Devolve quantos robots existem na tabela, INCLUINDO os removidos
    (ativo = 0). Serve para saber se a BD ainda está vazia (dados de exemplo).
    """
    # COUNT(*) conta as linhas; fetchone()[0] é o único valor da única linha
    cursor = ligacao.execute("SELECT COUNT(*) FROM robots")
    return cursor.fetchone()[0]
