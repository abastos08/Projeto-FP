"""
Regras de negócio das tarefas (camada 'logica').

Verifica se os dados de uma tarefa fazem sentido (ex.: o tipo de limpeza
é válido, a divisão existe, não se remove uma tarefa em execução) antes
de os gravar. Abre a ligação à BD, faz commit se tudo correr bem ou
rollback se houver erro, e fecha sempre a ligação.
Não tem SQL (isso fica em 'bd/') nem tkinter (isso fica em 'gui/').
"""

import config
import datetime
from bd.ligacao import obter_ligacao
from bd import tarefas_bd
from bd import divisoes_bd


def criar_tarefa(tipo, id_divisao):
    """
    Cria uma tarefa nova e grava-a na base de dados.

    A tarefa começa com os valores por defeito da tabela
    (Pendente, progresso 0, sem robot atribuído).

    Parâmetros:
        tipo (str): 'Aspiração' ou 'Lavagem'
        id_divisao (int): o id da divisão a limpar

    Devolve:
        int: o id da tarefa criada

    Lança:
        ValueError: se o tipo não estiver em config.TIPOS_LIMPEZA
                    ou se a divisão não existir
    """
    # Validar antes de abrir a ligação: se o tipo é inválido,
    # não vale a pena mexer na BD.
    if tipo not in config.TIPOS_LIMPEZA:
        raise ValueError(f"Tipo de limpeza inválido. Tente: {', '.join(config.TIPOS_LIMPEZA)}")

    ligacao = obter_ligacao()
    try:
        # A divisão só se pode validar com a BD aberta. A chave estrangeira
        # também a recusaria, mas com um IntegrityError pouco claro para o utilizador.
        divisao = divisoes_bd.obter_divisao(ligacao, id_divisao)
        if divisao is None:
            raise ValueError(f"Não existe nenhuma divisão com id {id_divisao}")

        # A data é calculada aqui (e não na bd/) para os dados de exemplo
        # poderem usar inserir_tarefa com datas passadas.
        data_criacao = datetime.datetime.now().strftime(config.FORMATO_DATA)

        id_tarefa = tarefas_bd.inserir_tarefa(ligacao, tipo, id_divisao, data_criacao)
        ligacao.commit()
    except Exception:
        # Desfaz o que ficou a meio e volta a lançar o erro para a GUI.
        ligacao.rollback()
        raise
    finally:
        # Corre sempre, com ou sem erro, para nunca deixar a ligação aberta.
        ligacao.close()

    # Só chega aqui se não houve erro, por isso id_tarefa tem sempre valor.
    return id_tarefa