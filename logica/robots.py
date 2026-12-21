"""
Regras de negócio dos robots (camada 'logica').

Valida os dados antes de os enviar para a BD e controla a transação:
abre a ligação, faz commit se tudo correr bem ou rollback se houver erro,
e fecha sempre a ligação. Não tem SQL (isso fica em 'bd/') nem tkinter.
"""

import config
from bd.ligacao import obter_ligacao
from bd import robots_bd


def adicionar_robot(modelo):
    """
    Cria um robot novo e grava-o na base de dados.

    O robot começa com os valores por defeito da tabela
    (Estacionado, 100% de bateria, depósito vazio, na Base).

    Parâmetros:
        modelo (str): 'Aspirador', 'Lavador de Chão' ou 'Híbrido'

    Devolve:
        int: o id do robot criado

    Lança:
        ValueError: se o modelo não estiver em config.MODELOS
    """
    # Validar antes de abrir a ligação: se o modelo é inválido,
    # não vale a pena mexer na BD.
    if modelo not in config.MODELOS:
        raise ValueError(f"Modelo Inválido. Tente: {', '.join(config.MODELOS)}")

    ligacao = obter_ligacao()
    try:
        id_robot = robots_bd.inserir_robot(ligacao, modelo)
        ligacao.commit()
    except Exception:
        # Desfaz o que ficou a meio e volta a lançar o erro,
        # para quem chamou (a GUI) saber que falhou e avisar o utilizador.
        ligacao.rollback()
        raise
    finally:
        # Corre sempre, com ou sem erro, para nunca deixar a ligação aberta.
        ligacao.close()

    # Só chega aqui se não houve erro, por isso id_robot tem sempre valor.
    return id_robot


def obter_robot(id_robot):
    """
    Vai buscar um robot à base de dados.

    Inclui robots removidos (ativo = 0), para os relatórios poderem
    mostrar o histórico de robots que já não estão em uso.

    Parâmetros:
        id_robot (int): o id do robot

    Devolve:
        Robot: o robot com esse id

    Lança:
        ValueError: se não existir nenhum robot com esse id
    """
    ligacao = obter_ligacao()
    try:
        robot = robots_bd.obter_robot(ligacao, id_robot)
    finally:
        # Só é uma leitura: não há nada para desfazer, por isso não há
        # except com rollback. Basta garantir que a ligação fecha.
        ligacao.close()

    if robot is None:
        raise ValueError(f"Não existe nenhum robot com id {id_robot}")
    return robot


def remover_robot(id_robot):
    """
    Remove um robot (soft delete: fica com ativo = 0, mas os dados
    continuam na BD para o histórico e os relatórios).

    Parâmetros:
        id_robot (int): o id do robot a remover

    Lança:
        ValueError: se o robot não existir, se já tiver sido removido
                    ou se estiver 'A Limpar'
    """
    ligacao = obter_ligacao()
    try:
        # Ler e validar com a MESMA ligação que vai remover, para a
        # validação ainda ser verdade no momento da remoção (tudo ou nada).
        robot = robots_bd.obter_robot(ligacao, id_robot)
        if robot is None:
            raise ValueError(f"Não existe nenhum robot com id {id_robot}")
        elif not robot.ativo:
            raise ValueError("Este robot já foi removido.")
        elif robot.estado == "A Limpar":
            # Decisão da dupla (PLANO.md): removê-lo a meio deixaria
            # uma tarefa 'Em Execução' sem robot.
            raise ValueError("O robot está a limpar e não pode ser removido.")

        robots_bd.remover_robot(ligacao, id_robot)
        ligacao.commit()
    except Exception:
        # Desfaz o que ficou a meio e volta a lançar o erro para a GUI.
        ligacao.rollback()
        raise
    finally:
        ligacao.close()


def listar_robots():
    """
    Devolve todos os robots ativos (os removidos não aparecem).

    Devolve:
        list: lista de objetos Robot, ordenados por id.
              Se não houver robots, devolve uma lista vazia (não é um erro).
    """
    ligacao = obter_ligacao()
    try:
        robots = robots_bd.listar_robots(ligacao)
    finally:
        # Só é uma leitura: basta garantir que a ligação fecha.
        ligacao.close()
    return robots


def reparar_robot(id_robot):
    """
    Repara um robot avariado: fica 'Estacionado', na Base, com a bateria
    cheia e o depósito vazio (decisão da dupla, ver PLANO.md), pronto a
    receber tarefas.

    Parâmetros:
        id_robot (int): o id do robot a reparar

    Lança:
        ValueError: se o robot não existir, se tiver sido removido
                    ou se não estiver 'Com Avaria'
    """
    ligacao = obter_ligacao()
    try:
        # Carregar e validar com a MESMA ligação que vai gravar (tudo ou nada).
        robot = robots_bd.obter_robot(ligacao, id_robot)
        if robot is None:
            raise ValueError(f"Não existe nenhum robot com id {id_robot}")
        elif not robot.ativo:
            raise ValueError("Este robot já foi removido.")
        elif robot.estado != "Com Avaria":
            # Necessário: o mudar_estado sozinho deixava passar um robot
            # 'A Carregar', porque 'A Carregar -> Estacionado' é permitido.
            raise ValueError(
                f"Só se reparam robots com avaria (este está '{robot.estado}')."
            )

        # Alterar o objeto e só depois gravá-lo (carregar -> alterar -> gravar)
        robot.mudar_estado("Estacionado")
        robot.localizacao = config.LOCAL_BASE
        robot.bateria = config.BATERIA_MAXIMA
        robot.deposito = config.DEPOSITO_VAZIO
        robots_bd.atualizar_robot(ligacao, robot)
        ligacao.commit()
    except Exception:
        # Desfaz o que ficou a meio e volta a lançar o erro para a GUI.
        ligacao.rollback()
        raise
    finally:
        ligacao.close()
