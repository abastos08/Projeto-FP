"""
Acesso à base de dados para a tabela 'tarefas'.

Traduz entre linhas da tabela e objetos Tarefa. Só tem SQL: as validações
(tipo válido, divisão existe, tarefa em execução...) ficam na camada 'logica'.

Nenhuma função abre, faz commit nem fecha a ligação: quem chama controla
a transação (ver CLAUDE.md, regra das transações).
"""

from modelos.tarefa import Tarefa


def inserir_tarefa(ligacao, tipo, id_divisao, data_criacao):
    """
    Insere uma tarefa nova na tabela 'tarefas' e devolve o id gerado.

    Os outros campos ficam com os valores por defeito da tabela:
    Pendente, progresso 0, sem robot, sem datas de início/fim, ativa.

    Parâmetros:
        ligacao: ligação à BD já aberta (obtida com obter_ligacao())
        tipo (str): 'Aspiração' ou 'Lavagem'
        id_divisao (int): id da divisão a limpar (tem de existir em 'divisoes')
        data_criacao (str): data/hora em texto ISO (config.FORMATO_DATA).
            Vem de fora para os dados de exemplo poderem usar datas passadas.

    Devolve:
        int: o id da tarefa criada (ex.: 5, que se mostra como T005)
    """
    cursor = ligacao.execute(
        "INSERT INTO tarefas (tipo, id_divisao, data_criacao) VALUES (?, ?, ?)",
        (tipo, id_divisao, data_criacao),
    )
    return cursor.lastrowid


def _linha_para_tarefa(linha):
    """
    Converte uma linha da tabela 'tarefas' num objeto Tarefa.
    O "_" no início indica que é uma função interna deste ficheiro.
    """
    return Tarefa(
        id=linha["id"],
        tipo=linha["tipo"],
        id_divisao=linha["id_divisao"],
        estado=linha["estado"],
        progresso=linha["progresso"],
        id_robot=linha["id_robot"],
        data_criacao=linha["data_criacao"],
        data_inicio=linha["data_inicio"],
        data_fim=linha["data_fim"],
        ativo=linha["ativo"],
    )


def listar_tarefas(ligacao):
    """
    Devolve uma lista com todas as tarefas ATIVAS (objetos Tarefa),
    ordenadas por data/hora de criação (exigência do enunciado).
    Se duas tiverem a mesma data, desempata pelo id (a criada primeiro vem antes).
    """
    cursor = ligacao.execute(
        "SELECT * FROM tarefas WHERE ativo = 1 ORDER BY data_criacao, id"
    )
    return [_linha_para_tarefa(linha) for linha in cursor.fetchall()]


def obter_tarefa(ligacao, id_tarefa):
    """
    Devolve a tarefa com este id (objeto Tarefa), ou None se não existir.

    Inclui tarefas removidas (ativo = 0), porque os relatórios podem precisar
    de mostrar dados de tarefas antigas.
    """
    cursor = ligacao.execute(
        "SELECT * FROM tarefas WHERE id = ?",
        (id_tarefa,),  # tuplo com um só valor: a vírgula é obrigatória
    )
    linha = cursor.fetchone()  # uma linha, ou None se não encontrar
    if linha is None:
        return None
    return _linha_para_tarefa(linha)


def obter_tarefa_em_execucao(ligacao, id_robot):
    """
    Devolve a tarefa que está 'Em Execução' neste robot, ou None se não houver.
    """
    cursor = ligacao.execute(
        "SELECT * FROM tarefas WHERE id_robot = ? AND estado = ? AND ativo = 1",
        (id_robot, "Em Execução"),
    )
    linha = cursor.fetchone()
    if linha is None:
        return None
    return _linha_para_tarefa(linha)


def atualizar_tarefa(ligacao, tarefa):
    """
    Grava na BD o estado, o progresso, o robot e as datas de início/fim da tarefa.
    Não altera o id, o tipo, a divisão, a data de criação nem o ativo
    (o ativo só muda em remover_tarefa).
    Devolve True se atualizou, False se a tarefa não existe ou foi removida.
    """
    cursor = ligacao.execute(
        "UPDATE tarefas SET estado = ?, progresso = ?, id_robot = ?, "
        "data_inicio = ?, data_fim = ? "
        "WHERE id = ? AND ativo = 1",
        (tarefa.estado, tarefa.progresso, tarefa.id_robot,
         tarefa.data_inicio, tarefa.data_fim, tarefa.id),
    )
    # rowcount diz quantas linhas o UPDATE alterou: 1 se correu bem, 0 se não encontrou
    return cursor.rowcount == 1


def remover_tarefa(ligacao, id_tarefa):
    """
    Remove uma tarefa (soft delete: marca ativo = 0; os dados ficam na BD para o histórico).
    Devolve True se removeu, False se a tarefa não existe ou já tinha sido removida.
    """
    cursor = ligacao.execute(
        "UPDATE tarefas SET ativo = 0 WHERE id = ? AND ativo = 1",
        (id_tarefa,),
    )
    return cursor.rowcount == 1
