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
from bd import robots_bd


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
        tipos_validos = ", ".join(config.TIPOS_LIMPEZA)
        raise ValueError(f"Tipo de limpeza inválido. Tente: {tipos_validos}")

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


def remover_tarefa(id_tarefa):
    """
    Remove uma tarefa (soft delete: fica com ativo = 0, mas os dados
    continuam na BD para o histórico e os relatórios).

    Parâmetros:
        id_tarefa (int): o id da tarefa a remover

    Lança:
        ValueError: se a tarefa não existir, se já tiver sido removida
                    ou se estiver 'Em Execução'
    """
    ligacao = obter_ligacao()
    try:
        # Ler e validar com a MESMA ligação que vai remover, para a
        # validação ainda ser verdade no momento da remoção (tudo ou nada).
        tarefa = tarefas_bd.obter_tarefa(ligacao, id_tarefa)
        if tarefa is None:
            raise ValueError(f"Não existe nenhuma tarefa com id {id_tarefa}")
        elif not tarefa.ativo:
            raise ValueError("Esta tarefa já foi removida.")
        elif not tarefa.pode_ser_removida():
            # A regra está na classe Tarefa: aqui só se decide a mensagem.
            raise ValueError("A tarefa está em execução e não pode ser removida.")

        tarefas_bd.remover_tarefa(ligacao, id_tarefa)
        ligacao.commit()
    except Exception:
        # Desfaz o que ficou a meio e volta a lançar o erro para a GUI.
        ligacao.rollback()
        raise
    finally:
        # Corre sempre, com ou sem erro, para nunca deixar a ligação aberta.
        ligacao.close()


def listar_tarefas():
    """
    Devolve todas as tarefas ativas (as removidas não aparecem),
    ordenadas por data/hora de criação, como pede o enunciado.

    Devolve:
        list: lista de objetos Tarefa, da mais antiga para a mais recente.
              Se não houver tarefas, devolve uma lista vazia (não é um erro).
    """
    ligacao = obter_ligacao()
    try:
        # A ordenação é feita no SQL (ORDER BY), dentro da bd/.
        lista_tarefas = tarefas_bd.listar_tarefas(ligacao)
    finally:
        # Só é uma leitura: não há nada para commit nem rollback,
        # basta garantir que a ligação fecha.
        ligacao.close()
    return lista_tarefas


def listar_divisoes():
    """
    Devolve as divisões predefinidas da empresa, ordenadas por nome.
    Serve para preencher a lista de divisões no ecrã de tarefas.

    Devolve:
        list: lista de dicionários {"id", "nome", "area_m2"}.
    """
    ligacao = obter_ligacao()
    try:
        lista_divisoes = divisoes_bd.listar_divisoes(ligacao)
    finally:
        ligacao.close()
    return lista_divisoes


def atribuir_tarefa(id_tarefa, id_robot):
    """
    Atribui uma tarefa Pendente a um robot disponível e inicia-a:
    a tarefa passa a 'Em Execução' e o robot a 'A Limpar'.

    O trabalho em si (gastar bateria, gravar a sessão, concluir ou
    interromper) fica para o algoritmo trabalhar().

    Parâmetros:
        id_tarefa (int): o id da tarefa a iniciar
        id_robot (int): o id do robot que a vai fazer

    Lança:
        ValueError: se a tarefa ou o robot não existirem ou tiverem sido
                    removidos, se a tarefa não estiver Pendente, se o modelo
                    não fizer este tipo de limpeza ou se o robot não estiver
                    disponível (ocupado, avariado, bateria ou depósito)
    """
    ligacao = obter_ligacao()
    try:
        # 1. Carregar: ler os dois da BD, com a mesma ligação que vai gravar
        tarefa = tarefas_bd.obter_tarefa(ligacao, id_tarefa)
        robot = robots_bd.obter_robot(ligacao, id_robot)

        # 2. Validar TUDO antes de alterar seja o que for
        if tarefa is None or not tarefa.ativo:
            raise ValueError(f"Não existe nenhuma tarefa ativa com id {id_tarefa}")
        if robot is None or not robot.ativo:
            raise ValueError(f"Não existe nenhum robot ativo com id {id_robot}")
        if not tarefa.pode_mudar_para("Em Execução"):
            raise ValueError(
                f"A tarefa está '{tarefa.estado}': só se podem iniciar tarefas Pendentes."
            )
        if not robot.pode_fazer(tarefa.tipo):
            raise ValueError(f"Um {robot.modelo} não faz {tarefa.tipo}.")
        if not robot.esta_disponivel():
            raise ValueError(
                f"O robot {robot.id_formatado()} não está disponível "
                f"(estado: {robot.estado}, bateria: {robot.bateria:.0f}%, "
                f"depósito: {robot.deposito:.0f}%)."
            )

        # 3. Alterar, com os métodos das classes (que voltam a validar as transições)
        tarefa.mudar_estado("Em Execução")
        tarefa.id_robot = robot.id
        # Só na 1.ª vez: se a tarefa for retomada, fica a data em que começou
        if tarefa.data_inicio is None:
            tarefa.data_inicio = datetime.datetime.now().strftime(config.FORMATO_DATA)
        robot.mudar_estado("A Limpar")

        # 4. Gravar as duas e confirmar de uma vez (tudo ou nada)
        tarefas_bd.atualizar_tarefa(ligacao, tarefa)
        robots_bd.atualizar_robot(ligacao, robot)
        ligacao.commit()
    except Exception:
        # Desfaz o que ficou a meio e volta a lançar o erro para a GUI.
        ligacao.rollback()
        raise
    finally:
        # Corre sempre, com ou sem erro, para nunca deixar a ligação aberta.
        ligacao.close()
