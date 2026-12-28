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
# Usados pelo trabalhar() (no fim do ficheiro): grava a sessão e o alerta
from bd import sessoes_bd
from bd import alertas_bd
# Usado pelo trabalhar() para a revisão preventiva (horas desde a última revisão)
from logica import relatorios


def criar_tarefa(tipo, id_divisao, data_criacao=None):
    """
    Cria uma tarefa nova e grava-a na base de dados.

    A tarefa começa com os valores por defeito da tabela
    (Pendente, progresso 0, sem robot atribuído).

    Parâmetros:
        tipo (str): 'Aspiração' ou 'Lavagem'
        id_divisao (int): o id da divisão a limpar
        data_criacao (str, opcional): quando foi criada, no formato
            config.FORMATO_DATA. Serve para os dados de exemplo poderem
            criar tarefas no passado (como a hora_inicio do trabalhar).
            Se não for dada (GUI), é agora.

    Devolve:
        int: o id da tarefa criada

    Lança:
        ValueError: se o tipo não estiver em config.TIPOS_LIMPEZA,
                    se a divisão não existir ou se a data_criacao
                    não estiver no formato certo
    """
    # Validar antes de abrir a ligação: se o tipo é inválido,
    # não vale a pena mexer na BD.
    if tipo not in config.TIPOS_LIMPEZA:
        tipos_validos = ", ".join(config.TIPOS_LIMPEZA)
        raise ValueError(f"Tipo de limpeza inválido. Tente: {tipos_validos}")

    # A data é calculada aqui (e não na bd/): ou a que nos deram, ou agora
    if data_criacao is None:
        data_criacao = datetime.datetime.now().strftime(config.FORMATO_DATA)
    else:
        try:
            datetime.datetime.strptime(data_criacao, config.FORMATO_DATA)
        except ValueError:
            raise ValueError(
                f"Data/hora inválida: '{data_criacao}'. Use o formato AAAA-MM-DD HH:MM:SS."
            )

    ligacao = obter_ligacao()
    try:
        # A divisão só se pode validar com a BD aberta. A chave estrangeira
        # também a recusaria, mas com um IntegrityError pouco claro para o utilizador.
        divisao = divisoes_bd.obter_divisao(ligacao, id_divisao)
        if divisao is None:
            raise ValueError(f"Não existe nenhuma divisão com id {id_divisao}")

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
        # O robot vai para a divisão da tarefa (o PLANO diz: "está numa divisão
        # ou na Base"). Volta a "Base" no fim, com o carregar_e_esvaziar().
        divisao = divisoes_bd.obter_divisao(ligacao, tarefa.id_divisao)
        robot.localizacao = divisao["nome"]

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


# ===========================================================================
# TRABALHAR NUMA TAREFA (o algoritmo da Parte 1 do PLANO.md)
# ===========================================================================
# Está dividido em 4 funções, para cada uma fazer só uma coisa:
#   - calcular_custos()  : só contas. Quanto custa a tarefa TODA?
#   - calcular_fracao()  : só contas. Que parte da tarefa o robot consegue fazer?
#   - enviar_para_revisao_se_precisa() : extra. Passou as horas? Vai à revisão.
#   - trabalhar()        : usa as outras, altera o robot e a tarefa, e grava na BD.
# As duas primeiras não mexem na BD, por isso testam-se com números simples
# (o exemplo do R001 no PLANO.md). Testes: testar_trabalhar() no testes.py.
# ===========================================================================


def calcular_custos(tipo, area_m2):
    """
    Calcula quanto custa fazer uma tarefa INTEIRA (do 0% aos 100%).

    Parâmetros:
        tipo (str): 'Aspiração' ou 'Lavagem'
        area_m2 (float): a área da divisão, em m²

    Devolve:
        tuplo (minutos, bateria, deposito): o tempo, a % de bateria gasta
        e a % de depósito enchida pela tarefa toda.
        Ex.: calcular_custos("Lavagem", 120) -> (240.0, 84.0, 24.0)
    """
    # O config tem os custos POR m² de cada tipo; a tarefa toda é isso × a área
    custos_m2 = config.CUSTOS_POR_M2[tipo]
    minutos = custos_m2["minutos"] * area_m2
    bateria = custos_m2["bateria"] * area_m2
    deposito = custos_m2["deposito"] * area_m2
    return minutos, bateria, deposito


def calcular_fracao(bateria_utilizavel, bateria_precisa, espaco_deposito, deposito_precisa):
    """
    Calcula que fração do que FALTA fazer o robot consegue fazer agora
    (passo 4 do algoritmo) e, se não conseguir tudo, porquê.

    Parâmetros:
        bateria_utilizavel (float): bateria que pode gastar até ao nível crítico
        bateria_precisa (float): bateria que o resto da tarefa precisa
        espaco_deposito (float): espaço livre no depósito
        deposito_precisa (float): depósito que o resto da tarefa enche

    Devolve:
        tuplo (fracao, motivo):
          - fracao: entre 0 e 1 (1 = consegue fazer tudo o que falta)
          - motivo: None se fracao == 1; senão 'Bateria fraca' ou
            'Depósito cheio' (o que acabou primeiro), que é o tipo do alerta.
        Ex. (sessão 1 do R001): calcular_fracao(40, 84, 100, 24) -> (0.476..., 'Bateria fraca')
    """
    # Quanto dá para fazer com a bateria que tem? E com o espaço no depósito?
    # (precisa > 0 sempre, porque só se trabalha numa tarefa que ainda não acabou)
    fracao_bateria = bateria_utilizavel / bateria_precisa
    fracao_deposito = espaco_deposito / deposito_precisa

    # O menor dos três manda. O 1 garante que nunca se faz mais de 100% da tarefa
    # (sem ele, na sessão 2 do R001 dava 80/44 = 1.82, ou seja, 182%).
    fracao = min(1, fracao_bateria, fracao_deposito)

    if fracao == 1:
        motivo = None                 # consegue fazer tudo: não há alerta
    elif fracao_bateria <= fracao_deposito:
        motivo = "Bateria fraca"      # a bateria acabou primeiro
    else:
        motivo = "Depósito cheio"     # o depósito encheu primeiro
    return fracao, motivo


def enviar_para_revisao_se_precisa(ligacao, robot, data_hora):
    """
    Revisão preventiva (valorização): se o robot já trabalhou MAIS do que
    config.HORAS_MANUTENCAO horas desde a última revisão, fica 'Com Avaria'
    (fora de serviço) e grava-se um alerta 'Avaria' com a descrição
    "Revisão preventiva". A revisão faz-se depois com o botão Reparar.

    É chamada pelo trabalhar(), no fim de cada sessão, DENTRO da sua
    transação: por isso recebe a ligação e não faz commit (se algo falhar,
    o trabalhar() desfaz tudo). Só altera o objeto robot; quem o grava
    é o trabalhar().

    Parâmetros:
        ligacao: a ligação do trabalhar(), já com a sessão nova gravada
        robot (Robot): o robot, já Estacionado na base
        data_hora (str): quando a sessão acabou (é a hora do alerta)

    Devolve:
        bool: True se o robot foi para revisão, False se não precisava
    """
    # A função devolve (minutos, data da última revisão); aqui só usamos os minutos
    minutos, ultima = relatorios.minutos_desde_ultima_revisao(ligacao, robot.id)
    if minutos <= config.HORAS_MANUTENCAO * 60:
        return False

    # Estacionado -> Com Avaria (transição permitida no TRANSICOES_ROBOT)
    robot.mudar_estado("Com Avaria")
    descricao = (f"Revisão preventiva: {relatorios.formatar_minutos(minutos)} de trabalho "
                 f"(limite: {config.HORAS_MANUTENCAO} h)")
    alertas_bd.inserir_alerta(ligacao, robot.id, "Avaria", data_hora, descricao)
    return True


def trabalhar(id_tarefa, hora_inicio=None):
    """
    Faz UMA sessão de trabalho numa tarefa 'Em Execução' (já atribuída com
    atribuir_tarefa). É o algoritmo da Parte 1 do PLANO.md:

      1. calcula quanto falta e quanto isso custa em bateria e depósito;
      2. calcula a fração que o robot consegue fazer (calcular_fracao);
      3. gasta a bateria, enche o depósito e avança o progresso;
      4. grava a sessão (início e fim) na tabela 'sessoes';
      5. decide o final:
           - fez tudo   -> tarefa 'Concluída' (progresso 100, data_fim);
           - não fez    -> tarefa volta a 'Pendente' (guarda o progresso,
                           fica sem robot) e grava um alerta
                           ('Bateria fraca' ou 'Depósito cheio');
      6. o robot regressa SEMPRE à base e fica 'Estacionado':
           - se concluiu, com a bateria e o depósito que lhe restam;
           - se foi interrompido, depois de carregar e esvaziar
             (decisão revista a 28/12, ver PLANO.md);
      7. extra: se o robot passou as horas da revisão preventiva,
         fica 'Com Avaria' até ser reparado (enviar_para_revisao_se_precisa).

    Tudo é gravado na mesma transação: ou fica tudo gravado, ou nada.

    Parâmetros:
        id_tarefa (int): a tarefa em que se vai trabalhar
        hora_inicio (str, opcional): quando a sessão começa, no formato
            config.FORMATO_DATA (ex.: "2026-12-15 10:00:00"). Serve para os
            testes e para os dados de exemplo poderem usar datas passadas.
            Se não for dada (GUI), é agora, ou o fim da última sessão do
            robot ou da tarefa, se esse for mais tarde (nunca se sobrepõem).

    Devolve:
        dict com o resumo da sessão, para a GUI mostrar:
          {"concluida": True/False, "percentagem_feita": 47.6,
           "minutos": 114.3, "motivo": None / "Bateria fraca" / "Depósito cheio",
           "revisao": True/False (se o robot foi para revisão preventiva)}

    Lança:
        ValueError: se a tarefa não existir, se não estiver 'Em Execução',
                    se o robot dela não estiver 'A Limpar', ou se a
                    hora_inicio não estiver no formato certo
    """
    # --- Hora de início: a que nos deram (validada), ou "agora" ---
    # O "agora" só se decide mais abaixo, com a BD aberta (ver o passo 2b)
    if hora_inicio is None:
        inicio = None
    else:
        try:
            inicio = datetime.datetime.strptime(hora_inicio, config.FORMATO_DATA)
        except ValueError:
            # Trocamos a mensagem técnica do Python por uma que se percebe
            raise ValueError(
                f"Data/hora inválida: '{hora_inicio}'. Use o formato AAAA-MM-DD HH:MM:SS."
            )

    ligacao = obter_ligacao()
    try:
        # 1. CARREGAR: a tarefa, o robot dela e a divisão (precisamos da área)
        tarefa = tarefas_bd.obter_tarefa(ligacao, id_tarefa)

        # 2. VALIDAR antes de alterar seja o que for
        if tarefa is None or not tarefa.ativo:
            raise ValueError(f"Não existe nenhuma tarefa ativa com id {id_tarefa}")
        if tarefa.estado != "Em Execução":
            raise ValueError(
                f"A tarefa está '{tarefa.estado}': primeiro tem de ser atribuída a um robot."
            )
        robot = robots_bd.obter_robot(ligacao, tarefa.id_robot)
        if robot is None or robot.estado != "A Limpar":
            raise ValueError("O robot desta tarefa não está a limpar.")
        divisao = divisoes_bd.obter_divisao(ligacao, tarefa.id_divisao)

        # 2b. HORA DE INÍCIO quando não nos deram nenhuma (é o caso da GUI).
        #     A duração é calculada, por isso a sessão anterior pode acabar
        #     "no futuro" (ex.: começou agora e acaba daqui a 4 horas). A nova
        #     começa no MAIS TARDE de: agora, ou o fim da última sessão deste
        #     robot ou desta tarefa. Assim as sessões nunca se sobrepõem.
        if inicio is None:
            inicio = datetime.datetime.now()
            ultimo_fim = sessoes_bd.obter_fim_ultima_sessao(ligacao, robot.id, tarefa.id)
            if ultimo_fim is not None:
                fim_anterior = datetime.datetime.strptime(ultimo_fim, config.FORMATO_DATA)
                if fim_anterior > inicio:
                    inicio = fim_anterior

        # 3. CONTAS (passos 1 a 4 do algoritmo)
        falta = tarefa.falta()     # ex.: 1 na 1.ª sessão, 0.524 na 2.ª
        minutos_total, bateria_total, deposito_total = calcular_custos(
            tarefa.tipo, divisao["area_m2"]
        )
        bateria_precisa = bateria_total * falta
        deposito_precisa = deposito_total * falta
        fracao, motivo = calcular_fracao(
            robot.bateria_utilizavel(), bateria_precisa,
            robot.espaco_deposito(), deposito_precisa,
        )

        # 4. APLICAR a fração (passo 5 do algoritmo)
        # Guardar ANTES de mudar o progresso: é a 1.ª sessão se ainda nada foi feito
        primeira_sessao = tarefa.progresso == 0
        minutos = minutos_total * falta * fracao
        percentagem_feita = falta * fracao * 100   # % da tarefa feita NESTA sessão
        robot.bateria -= bateria_precisa * fracao
        robot.deposito += deposito_precisa * fracao
        tarefa.progresso += percentagem_feita

        # O fim da sessão é o início + os minutos (timedelta = uma duração)
        fim = inicio + datetime.timedelta(minutes=minutos)
        texto_inicio = inicio.strftime(config.FORMATO_DATA)
        texto_fim = fim.strftime(config.FORMATO_DATA)

        # Na 1.ª sessão, a data de início da tarefa passa a ser a da sessão
        # (o atribuir_tarefa pôs "agora", mas a sessão pode ter outra hora)
        if primeira_sessao:
            tarefa.data_inicio = texto_inicio

        # 5. DECIDIR O FINAL (passo 7 do algoritmo)
        if fracao == 1:
            tarefa.mudar_estado("Concluída")
            # Regra do CLAUDE.md: pôr 100 explicitamente, porque a soma dos
            # floats pode dar 99.99999...
            tarefa.progresso = 100
            tarefa.data_fim = texto_fim
        else:
            # Interrompida: volta a Pendente, com o progresso guardado, e sem
            # robot (pode ser retomada por este ou por outro robot)
            tarefa.mudar_estado("Pendente")
            tarefa.id_robot = None

        # 6. O robot volta SEMPRE à base (decisão revista a 28/12, ver PLANO.md)
        robot.mudar_estado("A Regressar à Base")
        if fracao == 1:
            # Concluiu: fica Estacionado na base com a bateria e o depósito que
            # lhe restam (só carrega quando precisa, ou com o botão Carregar).
            # A Regressar à Base -> Estacionado
            robot.mudar_estado("Estacionado")
            robot.localizacao = config.LOCAL_BASE
            # Proteção contra os floats: a conta pode dar 100.0000000001, e a
            # BD recusa (CHECK deposito BETWEEN 0 AND 100)
            robot.deposito = min(robot.deposito, config.DEPOSITO_CHEIO)
        else:
            # Parou com a bateria crítica ou o depósito cheio: regressa
            # automaticamente à base, carrega e esvazia (como diz o enunciado).
            # A Regressar à Base -> A Carregar -> Estacionado
            robot.carregar_e_esvaziar()

        # 7. GRAVAR tudo e confirmar de uma vez (tudo ou nada)
        sessoes_bd.inserir_sessao(
            ligacao, tarefa.id, robot.id, texto_inicio, texto_fim, percentagem_feita
        )
        if motivo is not None:
            # O alerta fica com a hora em que o robot parou (o fim da sessão)
            alertas_bd.inserir_alerta(ligacao, robot.id, motivo, texto_fim)
        # 8. REVISÃO PREVENTIVA (extra): depois de gravar a sessão, para ela
        # também contar nas horas. Pode pôr o robot 'Com Avaria'.
        foi_para_revisao = enviar_para_revisao_se_precisa(ligacao, robot, texto_fim)
        tarefas_bd.atualizar_tarefa(ligacao, tarefa)
        robots_bd.atualizar_robot(ligacao, robot)
        ligacao.commit()
    except Exception:
        # Desfaz o que ficou a meio e volta a lançar o erro para a GUI.
        ligacao.rollback()
        raise
    finally:
        ligacao.close()

    # Resumo para a GUI mostrar numa messagebox (ex.: "Feito 47.6%, bateria fraca")
    return {
        "concluida": fracao == 1,
        "percentagem_feita": percentagem_feita,
        "minutos": minutos,
        "motivo": motivo,
        "revisao": foi_para_revisao,   # True se o robot foi para revisão
    }


# ===========================================================================
# CANCELAR UMA TAREFA
# ===========================================================================
# Uma tarefa Pendente ou Em Execução pode ser cancelada (ver TRANSICOES_TAREFA).
# Se estava Em Execução, o robot dela fica livre: volta à base e fica
# Estacionado (sem carregar). Testes: testar_cancelar_tarefa().
# ===========================================================================


def cancelar_tarefa(id_tarefa):
    """
    Cancela uma tarefa 'Pendente' ou 'Em Execução' (passa a 'Cancelada').

    Se a tarefa estava 'Em Execução', o robot que a fazia regressa à base
    e fica 'Estacionado' (pronto para outra tarefa), com a mesma bateria.
    O progresso já feito e as sessões ficam guardados (histórico).

    Parâmetros:
        id_tarefa (int): o id da tarefa a cancelar

    Lança:
        ValueError: se a tarefa não existir, se tiver sido removida ou se
                    já estiver num estado final (Concluída, Cancelada, Falhada)
    """
    ligacao = obter_ligacao()
    try:
        # 1. CARREGAR a tarefa (com a mesma ligação que vai gravar)
        tarefa = tarefas_bd.obter_tarefa(ligacao, id_tarefa)

        # 2. VALIDAR antes de alterar seja o que for
        if tarefa is None or not tarefa.ativo:
            raise ValueError(f"Não existe nenhuma tarefa ativa com id {id_tarefa}")
        if not tarefa.pode_mudar_para("Cancelada"):
            # A regra (só Pendente e Em Execução) está no TRANSICOES_TAREFA
            raise ValueError(
                f"A tarefa está '{tarefa.estado}' e já não pode ser cancelada."
            )

        # Se estava a ser feita, também é preciso o robot (para o libertar).
        # Guardamos esta pergunta ANTES de mudar o estado da tarefa.
        estava_em_execucao = tarefa.estado == "Em Execução"
        robot = None
        if estava_em_execucao:
            robot = robots_bd.obter_robot(ligacao, tarefa.id_robot)

        # 3. ALTERAR, com os métodos das classes (validam as transições)
        tarefa.mudar_estado("Cancelada")
        if robot is not None:
            # O robot pára e volta à base, sem carregar: ainda não tinha
            # trabalhado (as sessões só acontecem no trabalhar), por isso
            # tem a mesma bateria com que começou.
            # A Limpar -> A Regressar à Base -> Estacionado
            robot.mudar_estado("A Regressar à Base")
            robot.mudar_estado("Estacionado")
            robot.localizacao = config.LOCAL_BASE

        # 4. GRAVAR tudo e confirmar de uma vez (tudo ou nada)
        tarefas_bd.atualizar_tarefa(ligacao, tarefa)
        if robot is not None:
            robots_bd.atualizar_robot(ligacao, robot)
        ligacao.commit()
    except Exception:
        # Desfaz o que ficou a meio e volta a lançar o erro para a GUI.
        ligacao.rollback()
        raise
    finally:
        ligacao.close()
