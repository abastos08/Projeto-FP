"""
Testes automáticos do projeto (sem janelas).

Como correr, a partir da raiz do projeto:
    python3 testes.py        (no Windows: py testes.py)

Cada função testar_... experimenta uma parte do programa com assert.
Se um assert falhar, o programa pára e o traceback mostra qual foi.
Se tudo correr bem, aparece uma mensagem por cada parte e um resumo no fim.

Os testes usam uma base de dados SÓ para testes (testes.db), que é apagada
no início de cada parte. Assim, nunca estragam os dados do robots.db.
"""

import datetime
import os
import sqlite3

import config

# Mudar a BD ANTES de usar qualquer função da bd/: o obter_ligacao() lê
# config.CAMINHO_BD sempre que abre uma ligação, por isso passa a usar esta.
CAMINHO_BD_TESTES = os.path.join(config.PASTA_PROJETO, "testes.db")
config.CAMINHO_BD = CAMINHO_BD_TESTES

from bd.ligacao import inicializar_bd, obter_ligacao
from bd import robots_bd, tarefas_bd, divisoes_bd, alertas_bd, sessoes_bd
from modelos.robot import Robot
from modelos.tarefa import Tarefa
from logica import robots, tarefas, relatorios, dados_exemplo


# ---------------------------------------------------------------------------
# Funções auxiliares
# ---------------------------------------------------------------------------

def bd_nova():
    """Apaga a BD de testes e cria-a de novo, só com as divisões iniciais."""
    if os.path.exists(CAMINHO_BD_TESTES):
        os.remove(CAMINHO_BD_TESTES)
    inicializar_bd()


def deu_value_error(funcao, argumento1, argumento2=None):
    """
    Chama a funcao e devolve True se ela lançar ValueError, False se não lançar.

    Aceita um ou dois argumentos, porque é o que as nossas funções recebem
    (ex.: remover_robot(id) ou criar_tarefa(tipo, id_divisao)).
    """
    try:
        if argumento2 is None:
            funcao(argumento1)
        else:
            funcao(argumento1, argumento2)
    except ValueError:
        return True
    return False


def por_robot_em(id_robot, estado, localizacao=None):
    """
    Muda o estado (e a localização) de um robot diretamente na BD,
    para preparar um teste (ex.: pôr um robot 'A Limpar' ou 'Com Avaria').
    """
    ligacao = obter_ligacao()
    try:
        robot = robots_bd.obter_robot(ligacao, id_robot)
        robot.estado = estado
        if localizacao is not None:
            robot.localizacao = localizacao
        robots_bd.atualizar_robot(ligacao, robot)
        ligacao.commit()
    finally:
        ligacao.close()


def por_bateria_e_deposito(id_robot, bateria, deposito):
    """
    Muda a bateria e o depósito de um robot diretamente na BD,
    para preparar um teste (ex.: um robot com a bateria no nível crítico).
    """
    ligacao = obter_ligacao()
    try:
        robot = robots_bd.obter_robot(ligacao, id_robot)
        robot.bateria = bateria
        robot.deposito = deposito
        robots_bd.atualizar_robot(ligacao, robot)
        ligacao.commit()
    finally:
        ligacao.close()


def ler_tarefa(id_tarefa):
    """Lê uma tarefa da BD (também as removidas), para confirmar o que ficou gravado."""
    ligacao = obter_ligacao()
    try:
        tarefa = tarefas_bd.obter_tarefa(ligacao, id_tarefa)
    finally:
        ligacao.close()
    return tarefa


# ---------------------------------------------------------------------------
# config.py
# ---------------------------------------------------------------------------

def testar_config():
    """As listas e dicionários do config.py batem certo uns com os outros."""
    # Todos os estados do robot têm uma entrada nas transições...
    for estado in config.ESTADOS_ROBOT:
        assert estado in config.TRANSICOES_ROBOT, f"'{estado}' não tem transições"

    # ...e todas as transições apontam para estados que existem (apanha gralhas
    # como "A limpar" em vez de "A Limpar"). Nenhum estado vai para si próprio.
    for estado, seguintes in config.TRANSICOES_ROBOT.items():
        for seguinte in seguintes:
            assert seguinte in config.ESTADOS_ROBOT, f"'{seguinte}' não existe"
        assert estado not in seguintes, f"'{estado}' não pode ir para si próprio"

    # O mesmo para as tarefas: todos os estados têm entrada, sem gralhas
    for estado in config.ESTADOS_TAREFA:
        assert estado in config.TRANSICOES_TAREFA, f"'{estado}' não tem transições"
    for estado, seguintes in config.TRANSICOES_TAREFA.items():
        for seguinte in seguintes:
            assert seguinte in config.ESTADOS_TAREFA, f"'{seguinte}' não existe"
        assert estado not in seguintes, f"'{estado}' não pode ir para si próprio"

    # Os estados finais não vão para lado nenhum
    for estado in config.ESTADOS_FINAIS_TAREFA:
        assert config.TRANSICOES_TAREFA[estado] == [], f"'{estado}' devia ser final"

    # Cada modelo tem compatibilidades, e só com tipos de limpeza que existem
    for modelo in config.MODELOS:
        assert modelo in config.COMPATIBILIDADE, f"'{modelo}' sem compatibilidade"
        for tipo in config.COMPATIBILIDADE[modelo]:
            assert tipo in config.TIPOS_LIMPEZA

    # Os limiares fazem sentido
    assert 0 < config.BATERIA_CRITICA < config.BATERIA_MAXIMA
    assert config.DEPOSITO_VAZIO < config.DEPOSITO_CHEIO
    print("  ✅ config.py")


# ---------------------------------------------------------------------------
# modelos/ (sem BD)
# ---------------------------------------------------------------------------

def testar_modelo_robot():
    """Métodos da classe Robot."""
    r = Robot(1, "Aspirador", "Estacionado", 60, 0, "Base", 1)
    assert r.id_formatado() == "R001"
    assert r.pode_fazer("Aspiração") is True
    assert r.pode_fazer("Lavagem") is False      # Aspirador não lava
    assert r.bateria_utilizavel() == 40          # 60 - 20 (crítica)
    assert r.espaco_deposito() == 100
    assert r.esta_disponivel() is True

    # Bateria abaixo da crítica: a utilizável nunca é negativa e não fica disponível
    r.bateria = 15
    assert r.bateria_utilizavel() == 0
    assert r.esta_disponivel() is False

    # Depósito cheio: sem espaço e não fica disponível
    r.bateria = 60
    r.deposito = 100
    assert r.espaco_deposito() == 0
    assert r.esta_disponivel() is False

    # Um robot avariado não está disponível
    r.deposito = 0
    r.estado = "Com Avaria"
    assert r.esta_disponivel() is False

    # Um robot removido (soft delete) não está disponível
    r.estado = "Estacionado"
    r.ativo = 0
    assert r.esta_disponivel() is False

    # Transições: um robot novo, para não depender do que o r sofreu acima
    r2 = Robot(2, "Híbrido", "Estacionado", 60, 0, "Base", 1)
    assert r2.pode_fazer("Aspiração") is True    # o Híbrido faz as duas
    assert r2.pode_fazer("Lavagem") is True
    assert r2.pode_mudar_para("A Limpar") is True
    assert r2.pode_mudar_para("A Regressar à Base") is False

    # Mudança permitida: o estado muda
    r2.mudar_estado("A Limpar")
    assert r2.estado == "A Limpar"

    # Mudança proibida: dá ValueError e o estado fica igual
    assert deu_value_error(r2.mudar_estado, "Estacionado")  # tem de ir à base primeiro
    assert r2.estado == "A Limpar"

    # Ciclo completo (decisão da dupla: volta sempre à base e carrega)
    for estado in ["A Regressar à Base", "A Carregar", "Estacionado"]:
        r2.mudar_estado(estado)
    assert r2.estado == "Estacionado"

    # Qualquer estado pode passar a Com Avaria, e só sai daí reparado
    r2.mudar_estado("Com Avaria")
    assert r2.pode_mudar_para("A Limpar") is False   # avariado não recebe tarefas
    r2.mudar_estado("Estacionado")

    # Um robot removido nunca pode mudar (responde False, não rebenta)
    r2.ativo = 0
    assert r2.pode_mudar_para("A Limpar") is False

    # carregar_e_esvaziar: Estacionado na Cozinha, com 30% e 70%
    # -> fica Estacionado, na Base, com a bateria cheia e o depósito vazio
    r3 = Robot(3, "Híbrido", "Estacionado", 30, 70, "Cozinha", 1)
    r3.carregar_e_esvaziar()
    assert r3.estado == "Estacionado"
    assert r3.localizacao == config.LOCAL_BASE
    assert r3.bateria == config.BATERIA_MAXIMA
    assert r3.deposito == config.DEPOSITO_VAZIO

    # carregar_e_esvaziar: A Regressar à Base (o caso do trabalhar()) também funciona
    r4 = Robot(4, "Híbrido", "A Regressar à Base", 20, 50, "Open Space", 1)
    r4.carregar_e_esvaziar()
    assert r4.estado == "Estacionado"
    assert r4.bateria == config.BATERIA_MAXIMA

    # carregar_e_esvaziar: A Limpar, Com Avaria e removido (mesmo já A Carregar)
    # dão ValueError, e o robot fica igual. O deu_value_error não serve aqui,
    # porque o método não recebe argumentos; por isso o try/except é escrito à mão.
    casos_proibidos = [
        Robot(5, "Híbrido", "A Limpar", 30, 70, "Cozinha", 1),
        Robot(6, "Híbrido", "Com Avaria", 30, 70, "Cozinha", 1),
        Robot(7, "Híbrido", "A Carregar", 30, 70, "Base", 0),   # removido
    ]
    for r5 in casos_proibidos:
        estado_antes = r5.estado
        deu_erro = False
        try:
            r5.carregar_e_esvaziar()
        except ValueError:
            deu_erro = True
        assert deu_erro
        assert r5.estado == estado_antes      # nada mudou
        assert r5.bateria == 30
        assert r5.deposito == 70
    print("  ✅ modelos/robot.py")


def testar_modelo_tarefa():
    """Métodos da classe Tarefa."""
    t = Tarefa(5, "Lavagem", 4, "Pendente", 0, None, "2026-12-15 10:00:00", None, None, 1)
    assert t.id_formatado() == "T005"
    assert t.falta() == 1
    assert t.esta_terminada() is False

    # Tarefa interrompida a meio (exemplo do R001 no PLANO.md).
    # Usa-se round() porque as contas com floats podem dar 0.5239999...
    t.progresso = 47.6
    assert round(t.falta(), 3) == 0.524

    # Tarefa concluída: não falta nada e o estado é final
    t.progresso = 100
    t.estado = "Concluída"
    assert t.falta() == 0
    assert t.esta_terminada() is True

    # Os outros estados finais também contam
    t.estado = "Cancelada"
    assert t.esta_terminada() is True
    t.estado = "Em Execução"
    assert t.esta_terminada() is False

    # Só não se pode remover uma tarefa Em Execução
    assert t.pode_ser_removida() is False
    t.estado = "Pendente"
    assert t.pode_ser_removida() is True
    t.estado = "Concluída"
    assert t.pode_ser_removida() is True

    # Transições: uma tarefa nova, para não depender do que a t sofreu acima
    t2 = Tarefa(6, "Aspiração", 1, "Pendente", 0, None, "2026-12-15 10:00:00", None, None, 1)
    assert t2.pode_mudar_para("Em Execução") is True
    assert t2.pode_mudar_para("Concluída") is False   # Pendente não salta para Concluída

    # Mudança proibida: dá ValueError e o estado fica igual
    assert deu_value_error(t2.mudar_estado, "Concluída")
    assert t2.estado == "Pendente"

    # Interrompida e retomada: Em Execução pode voltar a Pendente
    t2.mudar_estado("Em Execução")
    t2.mudar_estado("Pendente")
    t2.mudar_estado("Em Execução")
    t2.mudar_estado("Concluída")
    assert t2.estado == "Concluída"

    # Estado final: já não sai de lá (lista vazia, e não KeyError)
    assert t2.pode_mudar_para("Pendente") is False
    assert deu_value_error(t2.mudar_estado, "Pendente")

    # Uma tarefa removida nunca pode mudar (responde False, não rebenta)
    t3 = Tarefa(7, "Lavagem", 4, "Pendente", 0, None, "2026-12-15 10:00:00", None, None, 0)
    assert t3.pode_mudar_para("Em Execução") is False
    print("  ✅ modelos/tarefa.py")


# ---------------------------------------------------------------------------
# bd/ (só SQL, com uma ligação aberta pelo teste)
# ---------------------------------------------------------------------------

def testar_ligacao_e_divisoes():
    """Criação da BD, divisões iniciais e funções de divisoes_bd."""
    bd_nova()
    inicializar_bd()  # chamar duas vezes não pode duplicar as divisões

    ligacao = obter_ligacao()
    try:
        divisoes = divisoes_bd.listar_divisoes(ligacao)
        assert len(divisoes) == len(config.DIVISOES_INICIAIS) == 8

        open_space = divisoes_bd.obter_divisao(ligacao, 4)
        assert open_space["nome"] == "Open Space"
        assert open_space["area_m2"] == 120

        # Um id que não existe devolve None (em vez de rebentar)
        assert divisoes_bd.obter_divisao(ligacao, 999) is None
    finally:
        ligacao.close()
    print("  ✅ bd/ligacao.py e bd/divisoes_bd.py")


def testar_robots_bd():
    """Funções SQL dos robots."""
    bd_nova()
    ligacao = obter_ligacao()
    try:
        # Inserir: o robot novo vem com os valores por defeito da tabela
        id_a = robots_bd.inserir_robot(ligacao, "Aspirador")
        id_b = robots_bd.inserir_robot(ligacao, "Híbrido")
        r = robots_bd.obter_robot(ligacao, id_a)
        assert r.modelo == "Aspirador"
        assert r.estado == "Estacionado"
        assert r.bateria == 100 and r.deposito == 0
        assert r.localizacao == config.LOCAL_BASE
        assert r.ativo == 1
        assert robots_bd.obter_robot(ligacao, 999) is None

        # Listar: ordenados por id
        assert [robot.id for robot in robots_bd.listar_robots(ligacao)] == [id_a, id_b]

        # Atualizar (carregar -> alterar -> gravar)
        r.estado = "A Limpar"
        r.bateria = 55.5
        r.localizacao = "Cozinha"
        assert robots_bd.atualizar_robot(ligacao, r) is True
        r = robots_bd.obter_robot(ligacao, id_a)
        assert r.estado == "A Limpar" and r.bateria == 55.5 and r.localizacao == "Cozinha"

        # Remover (soft delete): sai da lista, mas continua na BD
        assert robots_bd.remover_robot(ligacao, id_a) is True
        assert robots_bd.remover_robot(ligacao, id_a) is False   # já estava removido
        assert [robot.id for robot in robots_bd.listar_robots(ligacao)] == [id_b]
        assert robots_bd.obter_robot(ligacao, id_a).ativo == 0

        # Um robot removido já não se atualiza
        assert robots_bd.atualizar_robot(ligacao, r) is False

        # A BD recusa uma bateria fora de 0..100 (CHECK na tabela)
        r = robots_bd.obter_robot(ligacao, id_b)
        r.bateria = 150
        deu_erro = False
        try:
            robots_bd.atualizar_robot(ligacao, r)
        except sqlite3.IntegrityError:
            deu_erro = True
        assert deu_erro, "a BD devia recusar bateria = 150"
    finally:
        ligacao.close()
    print("  ✅ bd/robots_bd.py")


def testar_tarefas_bd():
    """Funções SQL das tarefas."""
    bd_nova()
    ligacao = obter_ligacao()
    try:
        # Inserir: a B é criada ANTES da A (data mais antiga)
        id_a = tarefas_bd.inserir_tarefa(ligacao, "Lavagem", 4, "2026-12-15 10:00:00")
        id_b = tarefas_bd.inserir_tarefa(ligacao, "Aspiração", 1, "2026-12-14 09:00:00")

        # Obter: a tarefa nova vem com os valores por defeito da tabela
        t = tarefas_bd.obter_tarefa(ligacao, id_a)
        assert t.estado == "Pendente"
        assert t.progresso == 0
        assert t.id_robot is None
        assert tarefas_bd.obter_tarefa(ligacao, 999) is None

        # Listar: ordenadas por data de criação (enunciado), por isso a B vem primeiro
        assert [tarefa.id for tarefa in tarefas_bd.listar_tarefas(ligacao)] == [id_b, id_a]

        # Atualizar (carregar -> alterar -> gravar)
        t.estado = "Em Execução"
        t.progresso = 47.6
        t.data_inicio = "2026-12-15 10:00:00"
        assert tarefas_bd.atualizar_tarefa(ligacao, t) is True
        assert tarefas_bd.obter_tarefa(ligacao, id_a).progresso == 47.6

        # Remover (soft delete): sai da lista, mas continua na BD
        assert tarefas_bd.remover_tarefa(ligacao, id_b) is True
        assert tarefas_bd.remover_tarefa(ligacao, id_b) is False   # já estava removida
        assert id_b not in [tarefa.id for tarefa in tarefas_bd.listar_tarefas(ligacao)]
        assert tarefas_bd.obter_tarefa(ligacao, id_b).ativo == 0

        # Chave estrangeira: uma divisão que não existe é recusada pela BD
        deu_erro = False
        try:
            tarefas_bd.inserir_tarefa(ligacao, "Lavagem", 999, "2026-12-15 10:00:00")
        except sqlite3.IntegrityError:
            deu_erro = True
        assert deu_erro, "a BD devia recusar a divisão 999"
    finally:
        ligacao.close()
    print("  ✅ bd/tarefas_bd.py")


def testar_alertas_bd():
    """Funções SQL dos alertas, incluindo a armadilha das datas."""
    bd_nova()
    ligacao = obter_ligacao()
    try:
        r1 = robots_bd.inserir_robot(ligacao, "Aspirador")
        r2 = robots_bd.inserir_robot(ligacao, "Híbrido")

        # Inserir: com e sem descrição (sem descrição fica None/NULL)
        id_a = alertas_bd.inserir_alerta(ligacao, r2, "Avaria", "2026-12-20 09:00:00", "motor")
        alertas_bd.inserir_alerta(ligacao, r1, "Bateria fraca", "2026-12-21 14:30:00")
        alertas_bd.inserir_alerta(ligacao, r1, "Depósito cheio", "2026-12-20 08:00:00")
        alertas_bd.inserir_alerta(ligacao, r1, "Avaria", "2026-12-19 23:59:59")   # antes do intervalo
        alertas_bd.inserir_alerta(ligacao, r1, "Avaria", "2026-12-22 00:00:00")   # depois do intervalo
        assert isinstance(id_a, int)

        alertas = alertas_bd.listar_alertas(ligacao, "2026-12-20", "2026-12-21")

        # Só os 3 do intervalo, e o do ÚLTIMO dia à tarde tem de entrar
        # (era a armadilha: '2026-12-21 14:30:00' <= '2026-12-21' dá False)
        assert len(alertas) == 3
        assert "2026-12-21 14:30:00" in [alerta["data_hora"] for alerta in alertas]

        # Ordenados por robot e, dentro de cada robot, por data/hora
        ordem = [(alerta["id_robot"], alerta["data_hora"]) for alerta in alertas]
        assert ordem == [
            (r1, "2026-12-20 08:00:00"),
            (r1, "2026-12-21 14:30:00"),
            (r2, "2026-12-20 09:00:00"),
        ]

        # Devolve dicionários, e a descrição em falta vem como None
        assert alertas[0]["descricao"] is None
        assert alertas[2]["descricao"] == "motor"

        # Intervalo sem alertas: lista vazia (não é um erro)
        assert alertas_bd.listar_alertas(ligacao, "2025-01-01", "2025-01-31") == []

        # Chave estrangeira: um robot que não existe é recusado pela BD
        deu_erro = False
        try:
            alertas_bd.inserir_alerta(ligacao, 999, "Avaria", "2026-12-20 10:00:00")
        except sqlite3.IntegrityError:
            deu_erro = True
        assert deu_erro, "a BD devia recusar o robot 999"
    finally:
        ligacao.close()
    print("  ✅ bd/alertas_bd.py")


def testar_sessoes_bd():
    """Funções SQL das sessões (exemplo do R001 no PLANO.md + armadilha das datas)."""
    bd_nova()
    ligacao = obter_ligacao()
    try:
        # As sessões precisam de um robot e de uma tarefa que existam (chaves estrangeiras)
        r1 = robots_bd.inserir_robot(ligacao, "Aspirador")
        r2 = robots_bd.inserir_robot(ligacao, "Híbrido")
        t1 = tarefas_bd.inserir_tarefa(ligacao, "Aspiração", 4, "2026-12-15 09:00:00")

        # Inserir: as 2 sessões do exemplo do R001 (a tarefa foi feita aos bocados)
        id_s = sessoes_bd.inserir_sessao(ligacao, t1, r1, "2026-12-15 10:00:00", "2026-12-15 11:54:00", 47.6)
        sessoes_bd.inserir_sessao(ligacao, t1, r1, "2026-12-15 14:00:00", "2026-12-15 16:06:00", 52.4)
        sessoes_bd.inserir_sessao(ligacao, t1, r2, "2026-12-16 18:00:00", "2026-12-16 19:00:00", 10)   # último dia, ao fim da tarde
        sessoes_bd.inserir_sessao(ligacao, t1, r1, "2026-12-14 23:00:00", "2026-12-15 00:30:00", 10)   # começou antes do intervalo
        sessoes_bd.inserir_sessao(ligacao, t1, r1, "2026-12-17 00:00:00", "2026-12-17 01:00:00", 10)   # depois do intervalo
        assert isinstance(id_s, int)

        sessoes = sessoes_bd.listar_sessoes(ligacao, "2026-12-15", "2026-12-16")

        # Só as 3 que COMEÇARAM no intervalo, e a do último dia às 18:00 tem de entrar
        assert len(sessoes) == 3

        # Ordenadas por robot e, dentro de cada robot, por início
        ordem = [(sessao["id_robot"], sessao["inicio"]) for sessao in sessoes]
        assert ordem == [
            (r1, "2026-12-15 10:00:00"),
            (r1, "2026-12-15 14:00:00"),
            (r2, "2026-12-16 18:00:00"),
        ]

        # Devolve dicionários com os dados certos; as duas do R001 somam 100%
        assert sessoes[0]["percentagem_feita"] == 47.6
        assert sessoes[0]["percentagem_feita"] + sessoes[1]["percentagem_feita"] == 100

        # Intervalo sem sessões: lista vazia (não é um erro)
        assert sessoes_bd.listar_sessoes(ligacao, "2025-01-01", "2025-01-31") == []

        # A BD recusa uma percentagem fora de 0..100 (CHECK na tabela)
        deu_erro = False
        try:
            sessoes_bd.inserir_sessao(ligacao, t1, r1, "2026-12-15 10:00:00", "2026-12-15 11:00:00", 150)
        except sqlite3.IntegrityError:
            deu_erro = True
        assert deu_erro, "a BD devia recusar percentagem_feita = 150"

        # Chave estrangeira: uma tarefa que não existe é recusada pela BD
        deu_erro = False
        try:
            sessoes_bd.inserir_sessao(ligacao, 999, r1, "2026-12-15 10:00:00", "2026-12-15 11:00:00", 10)
        except sqlite3.IntegrityError:
            deu_erro = True
        assert deu_erro, "a BD devia recusar a tarefa 999"
    finally:
        ligacao.close()
    print("  ✅ bd/sessoes_bd.py")


# ---------------------------------------------------------------------------
# logica/ (regras e validações; cada função abre e fecha a sua ligação)
# ---------------------------------------------------------------------------

def testar_logica_robots():
    """Regras dos robots: adicionar, obter, listar, remover e reparar."""
    bd_nova()

    # Adicionar: devolve o id; modelo inválido é recusado
    id_a = robots.adicionar_robot("Aspirador")
    id_b = robots.adicionar_robot("Híbrido")
    id_c = robots.adicionar_robot("Lavador de Chão")
    assert isinstance(id_a, int)
    assert deu_value_error(robots.adicionar_robot, "Torradeira")
    assert deu_value_error(robots.adicionar_robot, "aspirador")   # maiúsculas contam

    # Obter: robot que não existe dá ValueError
    assert robots.obter_robot(id_a).modelo == "Aspirador"
    assert deu_value_error(robots.obter_robot, 999)

    # Listar: só os ativos, por ordem de id
    assert [r.id for r in robots.listar_robots()] == [id_a, id_b, id_c]

    # Remover: não se remove um robot A Limpar (decisão da dupla)
    por_robot_em(id_b, "A Limpar", "Cozinha")
    assert deu_value_error(robots.remover_robot, id_b)
    assert robots.obter_robot(id_b).ativo == 1

    # Remover: caso normal, já removido e inexistente
    robots.remover_robot(id_a)
    assert robots.obter_robot(id_a).ativo == 0
    assert deu_value_error(robots.remover_robot, id_a)
    assert deu_value_error(robots.remover_robot, 999)
    assert [r.id for r in robots.listar_robots()] == [id_b, id_c]

    # Reparar: um robot avariado fica Estacionado, na Base, cheio e vazio
    ligacao = obter_ligacao()
    try:
        r = robots_bd.obter_robot(ligacao, id_c)
        r.estado = "Com Avaria"
        r.localizacao = "WC"
        r.bateria = 35
        r.deposito = 80
        robots_bd.atualizar_robot(ligacao, r)
        ligacao.commit()
    finally:
        ligacao.close()
    robots.reparar_robot(id_c)
    r = robots.obter_robot(id_c)
    assert r.estado == "Estacionado"
    assert r.localizacao == config.LOCAL_BASE
    assert r.bateria == config.BATERIA_MAXIMA
    assert r.deposito == config.DEPOSITO_VAZIO

    # Reparar: só robots Com Avaria. Um robot A Carregar também podia ir para
    # Estacionado pelas transições, por isso tem de ser recusado à parte.
    por_robot_em(id_b, "A Carregar", config.LOCAL_BASE)
    assert deu_value_error(robots.reparar_robot, id_b)
    assert robots.obter_robot(id_b).estado == "A Carregar"     # não mexeu
    assert deu_value_error(robots.reparar_robot, id_c)         # já está reparado
    assert deu_value_error(robots.reparar_robot, id_a)         # removido
    assert deu_value_error(robots.reparar_robot, 999)          # não existe
    print("  ✅ logica/robots.py")


def testar_marcar_avaria():
    """Marcar avaria: robot Com Avaria, tarefa em curso Falhada e alerta gravado."""
    bd_nova()
    id_parado = robots.adicionar_robot("Aspirador")
    id_a_limpar = robots.adicionar_robot("Híbrido")

    # 1. Um robot Estacionado (sem tarefa) fica Com Avaria
    robots.marcar_avaria(id_parado)
    assert robots.obter_robot(id_parado).estado == "Com Avaria"

    # 2. Um robot a limpar fica Com Avaria, e a tarefa dele fica Falhada,
    #    com a data_fim preenchida (decisão da dupla, ver PLANO.md)
    id_tarefa = tarefas.criar_tarefa("Lavagem", 4)
    tarefas.atribuir_tarefa(id_tarefa, id_a_limpar)
    assert robots.obter_robot(id_a_limpar).estado == "A Limpar"
    robots.marcar_avaria(id_a_limpar, "roda presa")
    assert robots.obter_robot(id_a_limpar).estado == "Com Avaria"
    ligacao = obter_ligacao()
    try:
        t = tarefas_bd.obter_tarefa(ligacao, id_tarefa)
        # Intervalo muito largo, para apanhar os alertas seja qual for o dia de hoje
        alertas = alertas_bd.listar_alertas(ligacao, "2000-01-01", "2100-12-31")
    finally:
        ligacao.close()
    assert t.estado == "Falhada"
    assert t.data_fim is not None

    # 3. Ficaram gravados 2 alertas 'Avaria' (vêm ordenados por robot):
    #    o 1.º sem descrição e o 2.º com a descrição que passámos
    assert len(alertas) == 2
    assert alertas[0]["id_robot"] == id_parado
    assert alertas[0]["tipo"] == "Avaria"
    assert alertas[0]["descricao"] is None
    assert alertas[1]["id_robot"] == id_a_limpar
    assert alertas[1]["tipo"] == "Avaria"
    assert alertas[1]["descricao"] == "roda presa"
    # A data do alerta é a mesma da data_fim da tarefa (a mesma variável 'agora')
    assert alertas[1]["data_hora"] == t.data_fim

    # 4. ValueError se já estiver avariado, se tiver sido removido ou se não existir
    assert deu_value_error(robots.marcar_avaria, id_parado)      # já avariado
    id_removido = robots.adicionar_robot("Lavador de Chão")
    robots.remover_robot(id_removido)
    assert deu_value_error(robots.marcar_avaria, id_removido)    # removido
    assert deu_value_error(robots.marcar_avaria, 999)            # não existe

    # 5. Depois da avaria, a reparação funciona e o robot volta a estar disponível
    robots.reparar_robot(id_a_limpar)
    r = robots.obter_robot(id_a_limpar)
    assert r.estado == "Estacionado"
    assert r.esta_disponivel()
    print("  ✅ logica/robots.py: marcar_avaria")


def testar_carregar_robot():
    """Carregar manualmente: o robot fica na Base, cheio, vazio e Estacionado (gravado na BD)."""
    bd_nova()
    id_cansado = robots.adicionar_robot("Híbrido")
    id_a_limpar = robots.adicionar_robot("Aspirador")

    # Preparar: um robot Estacionado na Cozinha, com pouca bateria e o depósito quase cheio
    ligacao = obter_ligacao()
    try:
        r = robots_bd.obter_robot(ligacao, id_cansado)
        r.localizacao = "Cozinha"
        r.bateria = 30
        r.deposito = 70
        robots_bd.atualizar_robot(ligacao, r)
        ligacao.commit()
    finally:
        ligacao.close()

    # 1. Caso normal. O robot é lido OUTRA VEZ da BD: é isso que prova que
    #    a função gravou (e não só mudou o objeto em memória).
    robots.carregar_robot(id_cansado)
    r = robots.obter_robot(id_cansado)
    assert r.estado == "Estacionado"
    assert r.localizacao == config.LOCAL_BASE
    assert r.bateria == config.BATERIA_MAXIMA
    assert r.deposito == config.DEPOSITO_VAZIO

    # 2. Um robot A Limpar não pode ir carregar, e a BD fica igual
    por_robot_em(id_a_limpar, "A Limpar", "Receção")
    assert deu_value_error(robots.carregar_robot, id_a_limpar)
    r = robots.obter_robot(id_a_limpar)
    assert r.estado == "A Limpar"
    assert r.localizacao == "Receção"

    # 3. Um robot Com Avaria também não (tem de ser reparado primeiro)
    por_robot_em(id_a_limpar, "Com Avaria")
    assert deu_value_error(robots.carregar_robot, id_a_limpar)
    assert robots.obter_robot(id_a_limpar).estado == "Com Avaria"

    # 4. Removido e inexistente
    robots.remover_robot(id_cansado)
    assert deu_value_error(robots.carregar_robot, id_cansado)
    assert deu_value_error(robots.carregar_robot, 999)
    print("  ✅ logica/robots.py: carregar_robot")


def testar_logica_tarefas():
    """Regras das tarefas: criar."""
    bd_nova()

    id_t = tarefas.criar_tarefa("Lavagem", 4)
    assert isinstance(id_t, int)

    # A tarefa fica gravada, Pendente, com a data de criação preenchida
    ligacao = obter_ligacao()
    try:
        t = tarefas_bd.obter_tarefa(ligacao, id_t)
    finally:
        ligacao.close()
    assert t.estado == "Pendente"
    assert t.data_criacao is not None

    # Tipo inválido e divisão inexistente são recusados com ValueError
    assert deu_value_error(tarefas.criar_tarefa, "Pintura", 4)
    assert deu_value_error(tarefas.criar_tarefa, "Lavagem", 999)

    # Data de criação dada (usada pelos dados de exemplo): fica a que se deu
    id_t = tarefas.criar_tarefa("Aspiração", 1, "2026-12-15 08:30:00")
    assert ler_tarefa(id_t).data_criacao == "2026-12-15 08:30:00"
    # ...e uma data mal escrita é recusada, sem criar a tarefa
    total_antes = len(tarefas.listar_tarefas())
    try:
        tarefas.criar_tarefa("Aspiração", 1, "15/12/2026")
        deu_erro = False
    except ValueError:
        deu_erro = True
    assert deu_erro
    assert len(tarefas.listar_tarefas()) == total_antes
    print("  ✅ logica/tarefas.py")


def testar_listar_tarefas_e_divisoes():
    """Listar tarefas (ordenadas por data, sem as removidas) e listar divisões."""
    bd_nova()

    # 1. Sem tarefas, devolve uma lista vazia (e não um erro)
    assert tarefas.listar_tarefas() == []

    # 2. Gravar de propósito a mais RECENTE primeiro: se a lista viesse pela
    #    ordem de inserção (id), o teste falhava. Assim prova-se o ORDER BY.
    ligacao = obter_ligacao()
    try:
        id_recente = tarefas_bd.inserir_tarefa(ligacao, "Lavagem", 4, "2026-12-20 10:00:00")
        id_antiga = tarefas_bd.inserir_tarefa(ligacao, "Aspiração", 1, "2026-12-15 09:00:00")
        ligacao.commit()
    finally:
        ligacao.close()
    id_hoje = tarefas.criar_tarefa("Aspiração", 2)   # data de agora: fica em último

    lista = tarefas.listar_tarefas()
    assert [t.id for t in lista] == [id_antiga, id_recente, id_hoje]

    # 3. Uma tarefa removida deixa de aparecer
    tarefas.remover_tarefa(id_recente)
    assert [t.id for t in tarefas.listar_tarefas()] == [id_antiga, id_hoje]

    # 4. Divisões: aparecem todas as predefinidas, ordenadas por nome
    divisoes = tarefas.listar_divisoes()
    assert len(divisoes) == len(config.DIVISOES_INICIAIS)
    nomes = [d["nome"] for d in divisoes]
    assert nomes == sorted(nomes)
    print("  ✅ logica/tarefas.py: listar_tarefas e listar_divisoes")


def testar_atribuir_tarefa():
    """Atribuir: caso normal e todos os motivos para recusar."""
    bd_nova()
    id_hibrido = robots.adicionar_robot("Híbrido")
    id_aspirador = robots.adicionar_robot("Aspirador")

    # 1. Caso normal: a tarefa fica Em Execução com o robot e a data de início,
    #    e o robot fica A Limpar (as duas mudanças ficaram gravadas)
    id_t1 = tarefas.criar_tarefa("Aspiração", 1)
    tarefas.atribuir_tarefa(id_t1, id_hibrido)
    t = ler_tarefa(id_t1)
    assert t.estado == "Em Execução"
    assert t.id_robot == id_hibrido
    assert t.data_inicio is not None
    assert robots.obter_robot(id_hibrido).estado == "A Limpar"

    # 2. Modelo errado: um Aspirador não faz Lavagem.
    #    Confirma-se também que NADA mudou na BD (o rollback funcionou).
    id_lavagem = tarefas.criar_tarefa("Lavagem", 4)
    assert deu_value_error(tarefas.atribuir_tarefa, id_lavagem, id_aspirador)
    assert ler_tarefa(id_lavagem).estado == "Pendente"
    assert ler_tarefa(id_lavagem).id_robot is None
    assert robots.obter_robot(id_aspirador).estado == "Estacionado"

    # 3. Robot ocupado: o Híbrido já está A Limpar a tarefa 1
    assert deu_value_error(tarefas.atribuir_tarefa, id_lavagem, id_hibrido)

    # 4. Tarefa que não está Pendente: a tarefa 1 já está Em Execução,
    #    por isso não pode ser dada a outro robot (mesmo estando ele livre)
    assert deu_value_error(tarefas.atribuir_tarefa, id_t1, id_aspirador)
    assert ler_tarefa(id_t1).id_robot == id_hibrido

    # 5. Robot avariado
    id_aspiracao = tarefas.criar_tarefa("Aspiração", 2)
    por_robot_em(id_aspirador, "Com Avaria")
    assert deu_value_error(tarefas.atribuir_tarefa, id_aspiracao, id_aspirador)

    # 6. Bateria baixa: exatamente no nível crítico já não chega
    #    (não sobra bateria utilizável para trabalhar)
    por_robot_em(id_aspirador, "Estacionado")
    por_bateria_e_deposito(id_aspirador, config.BATERIA_CRITICA, config.DEPOSITO_VAZIO)
    assert deu_value_error(tarefas.atribuir_tarefa, id_aspiracao, id_aspirador)

    # 7. Depósito cheio (com a bateria cheia, para só falhar pelo depósito)
    por_bateria_e_deposito(id_aspirador, config.BATERIA_MAXIMA, config.DEPOSITO_CHEIO)
    assert deu_value_error(tarefas.atribuir_tarefa, id_aspiracao, id_aspirador)

    # 8. Com bateria e depósito em ordem, o mesmo robot já aceita a tarefa
    por_bateria_e_deposito(id_aspirador, config.BATERIA_MAXIMA, config.DEPOSITO_VAZIO)
    tarefas.atribuir_tarefa(id_aspiracao, id_aspirador)
    assert ler_tarefa(id_aspiracao).estado == "Em Execução"

    # 9. Tarefa ou robot que não existem
    assert deu_value_error(tarefas.atribuir_tarefa, 999, id_aspirador)
    assert deu_value_error(tarefas.atribuir_tarefa, id_lavagem, 999)
    print("  ✅ logica/tarefas.py: atribuir_tarefa")


def testar_remover_tarefa():
    """Remover: soft delete de uma tarefa Pendente; recusa em execução, repetida e inexistente."""
    bd_nova()
    id_robot = robots.adicionar_robot("Híbrido")
    id_pendente = tarefas.criar_tarefa("Aspiração", 1)
    id_em_curso = tarefas.criar_tarefa("Lavagem", 4)
    tarefas.atribuir_tarefa(id_em_curso, id_robot)

    # 1. Caso normal: a tarefa continua na BD (para o histórico), mas com ativo = 0
    tarefas.remover_tarefa(id_pendente)
    t = ler_tarefa(id_pendente)
    assert t is not None
    assert t.ativo == 0

    # 2. Remover outra vez a mesma tarefa é recusado
    assert deu_value_error(tarefas.remover_tarefa, id_pendente)

    # 3. Uma tarefa Em Execução não pode ser removida, e continua ativa
    assert deu_value_error(tarefas.remover_tarefa, id_em_curso)
    assert ler_tarefa(id_em_curso).ativo == 1

    # 4. Uma tarefa que não existe
    assert deu_value_error(tarefas.remover_tarefa, 999)
    print("  ✅ logica/tarefas.py: remover_tarefa")


# ===========================================================================
# TRABALHAR NUMA TAREFA (logica/tarefas.py, no fim do ficheiro)
# Usa o exemplo resolvido do R001 no PLANO.md: os números têm de bater certo.
# ===========================================================================

def testar_trabalhar():
    """calcular_custos, calcular_fracao e trabalhar (exemplo do R001, depósito cheio, erros)."""
    # --- 1. As contas sozinhas, sem BD ---
    minutos, bateria, deposito = tarefas.calcular_custos("Lavagem", 120)
    assert (round(minutos, 2), round(bateria, 2), round(deposito, 2)) == (240, 84, 24)

    # Sessão 1 do R001: 40% de bateria utilizável para 84% precisos -> 0.476, limita a bateria
    fracao, motivo = tarefas.calcular_fracao(40, 84, 100, 24)
    assert round(fracao, 3) == 0.476
    assert motivo == "Bateria fraca"

    # Sessão 2 do R001: chega para tudo -> fração 1 (e não 1.82), sem alerta
    fracao, motivo = tarefas.calcular_fracao(80, 44, 100, 12.6)
    assert fracao == 1
    assert motivo is None

    # Depósito quase cheio: é o depósito que limita
    fracao, motivo = tarefas.calcular_fracao(80, 60, 10, 72)
    assert motivo == "Depósito cheio"

    # --- 2. O exemplo do R001 completo, com a BD ---
    bd_nova()
    id_r001 = robots.adicionar_robot("Híbrido")
    por_bateria_e_deposito(id_r001, 60, 0)               # 60% de bateria, depósito vazio
    id_t005 = tarefas.criar_tarefa("Lavagem", 4)          # 4 = Open Space (120 m²)

    # Sessão 1: começa às 10:00 e é interrompida por bateria fraca
    tarefas.atribuir_tarefa(id_t005, id_r001)
    # Enquanto limpa, o robot está na divisão da tarefa (e não na Base)
    assert robots.obter_robot(id_r001).localizacao == "Open Space"
    resumo1 = tarefas.trabalhar(id_t005, "2026-12-15 10:00:00")
    assert resumo1["concluida"] is False
    assert resumo1["motivo"] == "Bateria fraca"
    assert round(resumo1["percentagem_feita"], 1) == 47.6

    t = ler_tarefa(id_t005)
    assert t.estado == "Pendente"                         # volta a Pendente...
    assert round(t.progresso, 1) == 47.6                  # ...com o progresso guardado
    assert t.id_robot is None                             # ...e sem robot
    assert t.data_inicio == "2026-12-15 10:00:00"         # a hora da 1.ª sessão

    # O robot voltou à base, carregou e esvaziou (decisão da dupla)
    r = robots.obter_robot(id_r001)
    assert r.estado == "Estacionado"
    assert r.localizacao == config.LOCAL_BASE             # voltou da divisão para a Base
    assert r.bateria == config.BATERIA_MAXIMA
    assert r.deposito == config.DEPOSITO_VAZIO

    # Sessão 2: retoma às 14:00 e conclui (o robot tem agora 100% de bateria)
    tarefas.atribuir_tarefa(id_t005, id_r001)
    resumo2 = tarefas.trabalhar(id_t005, "2026-12-15 14:00:00")
    assert resumo2["concluida"] is True
    assert resumo2["motivo"] is None

    t = ler_tarefa(id_t005)
    assert t.estado == "Concluída"
    assert t.progresso == 100                             # exatamente 100, não 99.999...
    assert t.data_inicio == "2026-12-15 10:00:00"         # não muda na 2.ª sessão
    assert t.data_fim.startswith("2026-12-15 16:05")      # o PLANO arredonda para 16:06

    # Concluiu: o robot volta à base mas NÃO carrega (decisão revista a 28/12).
    # Fica com os números do PLANO: 100 - 44 = 56% e 0 + 12.6 = 12.6%
    r = robots.obter_robot(id_r001)
    assert r.estado == "Estacionado"
    assert r.localizacao == config.LOCAL_BASE
    assert round(r.bateria, 1) == 56.0
    assert round(r.deposito, 1) == 12.6

    # O que ficou gravado: 2 sessões e 1 alerta
    ligacao = obter_ligacao()
    try:
        sessoes = sessoes_bd.listar_sessoes(ligacao, "2026-12-15", "2026-12-15")
        alertas = alertas_bd.listar_alertas(ligacao, "2026-12-15", "2026-12-15")
    finally:
        ligacao.close()
    assert len(sessoes) == 2
    assert sessoes[0]["inicio"] == "2026-12-15 10:00:00"
    assert sessoes[0]["fim"].startswith("2026-12-15 11:54")   # 114 minutos depois
    assert round(sessoes[0]["percentagem_feita"] + sessoes[1]["percentagem_feita"], 6) == 100
    assert len(alertas) == 1
    assert alertas[0]["tipo"] == "Bateria fraca"
    assert alertas[0]["data_hora"] == sessoes[0]["fim"]     # o alerta é quando parou

    # As duas sessões somam 4h00 de trabalho (e não as 6h05 das 10:00 às 16:05)
    assert round(resumo1["minutos"] + resumo2["minutos"], 6) == 240

    # --- 3. Depósito cheio: um Aspirador quase cheio a aspirar o Open Space ---
    id_cheio = robots.adicionar_robot("Aspirador")
    por_bateria_e_deposito(id_cheio, 100, 90)
    id_tarefa = tarefas.criar_tarefa("Aspiração", 4)
    tarefas.atribuir_tarefa(id_tarefa, id_cheio)
    resumo = tarefas.trabalhar(id_tarefa, "2026-12-16 09:00:00")
    assert resumo["concluida"] is False
    assert resumo["motivo"] == "Depósito cheio"
    assert ler_tarefa(id_tarefa).estado == "Pendente"

    # --- 4. Erros: ValueError, e nada fica gravado ---
    assert deu_value_error(tarefas.trabalhar, id_tarefa)           # está Pendente (não atribuída)
    assert deu_value_error(tarefas.trabalhar, 999)                 # não existe
    tarefas.atribuir_tarefa(id_tarefa, id_cheio)
    assert deu_value_error(tarefas.trabalhar, id_tarefa, "ontem")  # data no formato errado
    assert ler_tarefa(id_tarefa).estado == "Em Execução"           # não mexeu

    # --- 5. Sem hora dada (como na GUI): as sessões nunca se sobrepõem ---
    # A 1.ª sessão começa agora e acaba daqui a umas horas; a 2.ª, pedida logo
    # a seguir, tem de começar quando a 1.ª acabou (e não "agora" outra vez).
    bd_nova()
    id_robot = robots.adicionar_robot("Híbrido")
    id_tarefa = tarefas.criar_tarefa("Lavagem", 4)       # Open Space: precisa de 2 sessões
    tarefas.atribuir_tarefa(id_tarefa, id_robot)
    tarefas.trabalhar(id_tarefa)                          # sem hora: começa agora
    tarefas.atribuir_tarefa(id_tarefa, id_robot)
    tarefas.trabalhar(id_tarefa)                          # logo a seguir
    ligacao = obter_ligacao()
    try:
        sessoes = sessoes_bd.listar_sessoes(ligacao, "2000-01-01", "2100-12-31")
    finally:
        ligacao.close()
    assert len(sessoes) == 2
    assert sessoes[1]["inicio"] == sessoes[0]["fim"]      # a 2.ª começa quando a 1.ª acaba

    # --- 6. A bateria vai descendo de tarefa em tarefa (decisão revista a 28/12) ---
    # Um Híbrido a 100% lava 3 divisões pequenas seguidas, sem carregar à mão:
    #   Receção (40 m²): gasta 28% -> fica 72%   (concluída, não carrega)
    #   Corredor (50 m²): gasta 35% -> fica 37%  (concluída, não carrega)
    #   Escritório A (30 m²): precisava de 21%, mas só tem 17% utilizáveis
    #   -> pára a meio com "Bateria fraca", e aí sim carrega sozinho.
    bd_nova()
    id_robot = robots.adicionar_robot("Híbrido")
    divisoes = [(1, "2026-12-20 09:00:00"), (8, "2026-12-20 10:00:00"), (2, "2026-12-20 12:00:00")]
    resumos = []
    for id_divisao, hora in divisoes:
        id_tarefa = tarefas.criar_tarefa("Lavagem", id_divisao)
        tarefas.atribuir_tarefa(id_tarefa, id_robot)
        resumos.append(tarefas.trabalhar(id_tarefa, hora))
        if len(resumos) == 1:
            assert round(robots.obter_robot(id_robot).bateria, 1) == 72.0
        elif len(resumos) == 2:
            assert round(robots.obter_robot(id_robot).bateria, 1) == 37.0
    assert resumos[0]["concluida"] and resumos[1]["concluida"]
    assert resumos[2]["concluida"] is False
    assert resumos[2]["motivo"] == "Bateria fraca"
    assert robots.obter_robot(id_robot).bateria == config.BATERIA_MAXIMA   # carregou sozinho
    print("  ✅ logica/tarefas.py: trabalhar (exemplo do R001)")


# ===========================================================================
# CANCELAR UMA TAREFA (logica/tarefas.py, no fim do ficheiro)
# ===========================================================================

def testar_cancelar_tarefa():
    """Cancelar: Pendente e Em Execução podem; estados finais, removidas e inexistentes não."""
    bd_nova()
    id_robot = robots.adicionar_robot("Híbrido")

    # 1. Uma tarefa Pendente passa a Cancelada (não há robot para libertar)
    id_pendente = tarefas.criar_tarefa("Aspiração", 1)
    tarefas.cancelar_tarefa(id_pendente)
    assert ler_tarefa(id_pendente).estado == "Cancelada"

    # 2. Uma tarefa Em Execução passa a Cancelada, e o robot fica livre na Base
    id_em_curso = tarefas.criar_tarefa("Lavagem", 4)
    tarefas.atribuir_tarefa(id_em_curso, id_robot)
    assert robots.obter_robot(id_robot).estado == "A Limpar"
    tarefas.cancelar_tarefa(id_em_curso)
    assert ler_tarefa(id_em_curso).estado == "Cancelada"
    r = robots.obter_robot(id_robot)
    assert r.estado == "Estacionado"
    assert r.localizacao == config.LOCAL_BASE
    assert r.esta_disponivel()                     # pode receber outra tarefa logo

    # 3. Estados finais não se cancelam: já Cancelada e Concluída
    assert deu_value_error(tarefas.cancelar_tarefa, id_em_curso)
    id_concluida = tarefas.criar_tarefa("Aspiração", 7)   # 7 = WC, pequena: acaba numa sessão
    tarefas.atribuir_tarefa(id_concluida, id_robot)
    tarefas.trabalhar(id_concluida, "2026-12-15 09:00:00")
    assert ler_tarefa(id_concluida).estado == "Concluída"
    assert deu_value_error(tarefas.cancelar_tarefa, id_concluida)
    assert ler_tarefa(id_concluida).estado == "Concluída"     # não mexeu

    # 4. Removida e inexistente
    id_removida = tarefas.criar_tarefa("Aspiração", 1)
    tarefas.remover_tarefa(id_removida)
    assert deu_value_error(tarefas.cancelar_tarefa, id_removida)
    assert deu_value_error(tarefas.cancelar_tarefa, 999)
    print("  ✅ logica/tarefas.py: cancelar_tarefa")


# ===========================================================================
# RELATÓRIOS (os 4 mapas)
# ===========================================================================

def criar_historico_relatorios():
    """
    Prepara um histórico pequeno e conhecido, para os testes dos mapas:
        - R001 Híbrido: o exemplo do PLANO (lavar o Open Space em 2 sessões,
          10:00 e 14:00 de 15/12, 4h00 no total, 1 alerta de bateria fraca);
        - R002 Aspirador: aspira a Receção (60 min) e o Escritório A (45 min)
          a 16/12, e tem uma avaria registada nesse dia;
        - R003 Lavador de Chão: lava o WC (30 min) a 20/12 e depois é removido;
        - uma tarefa Pendente na Cozinha (não conta como limpeza).

    Devolve:
        tuple: os ids (id_r001, id_r002, id_r003)
    """
    bd_nova()

    id_r001 = robots.adicionar_robot("Híbrido")
    por_bateria_e_deposito(id_r001, 60, 0)
    id_tarefa = tarefas.criar_tarefa("Lavagem", 4)               # Open Space
    tarefas.atribuir_tarefa(id_tarefa, id_r001)
    tarefas.trabalhar(id_tarefa, "2026-12-15 10:00:00")          # pára: bateria fraca
    tarefas.atribuir_tarefa(id_tarefa, id_r001)
    tarefas.trabalhar(id_tarefa, "2026-12-15 14:00:00")          # conclui às 16:05

    id_r002 = robots.adicionar_robot("Aspirador")
    id_tarefa = tarefas.criar_tarefa("Aspiração", 1)             # Receção, 40 m²
    tarefas.atribuir_tarefa(id_tarefa, id_r002)
    tarefas.trabalhar(id_tarefa, "2026-12-16 09:00:00")          # 60 min
    id_tarefa = tarefas.criar_tarefa("Aspiração", 2)             # Escritório A, 30 m²
    tarefas.atribuir_tarefa(id_tarefa, id_r002)
    tarefas.trabalhar(id_tarefa, "2026-12-16 12:00:00")          # 45 min

    # A avaria é gravada diretamente, para ter uma data fixa
    ligacao = obter_ligacao()
    try:
        alertas_bd.inserir_alerta(ligacao, id_r002, "Avaria", "2026-12-16 15:00:00", "roda presa")
        ligacao.commit()
    finally:
        ligacao.close()

    id_r003 = robots.adicionar_robot("Lavador de Chão")
    id_tarefa = tarefas.criar_tarefa("Lavagem", 7)               # WC, 15 m²
    tarefas.atribuir_tarefa(id_tarefa, id_r003)
    tarefas.trabalhar(id_tarefa, "2026-12-20 08:00:00")          # 30 min
    robots.remover_robot(id_r003)

    tarefas.criar_tarefa("Aspiração", 6)                         # Cozinha: fica Pendente

    return id_r001, id_r002, id_r003


def testar_relatorios_auxiliares():
    """validar_intervalo e formatar_minutos (sem BD)."""
    # Datas boas: devolve-as sem os espaços à volta
    assert relatorios.validar_intervalo(" 2026-12-15 ", "2026-12-20") == ("2026-12-15", "2026-12-20")
    assert relatorios.validar_intervalo("2026-12-15", "2026-12-15") == ("2026-12-15", "2026-12-15")

    # Datas más: formato errado, data que não existe, início depois do fim, vazia
    assert deu_value_error(relatorios.validar_intervalo, "ontem", "2026-12-20")
    assert deu_value_error(relatorios.validar_intervalo, "15/12/2026", "2026-12-20")
    assert deu_value_error(relatorios.validar_intervalo, "2026-02-30", "2026-03-01")
    assert deu_value_error(relatorios.validar_intervalo, "2026-12-20", "2026-12-15")
    assert deu_value_error(relatorios.validar_intervalo, "2026-12-15", "")

    assert relatorios.formatar_minutos(240) == "4h00"
    assert relatorios.formatar_minutos(239.99999) == "4h00"   # o arredondamento
    assert relatorios.formatar_minutos(65) == "1h05"
    assert relatorios.formatar_minutos(0) == "0h00"
    print("  ✅ logica/relatorios.py: validar_intervalo e formatar_minutos")


def testar_mapa_horas():
    """Mapa 1: horas de trabalho por robot num intervalo de datas."""
    id_r001, id_r002, id_r003 = criar_historico_relatorios()

    linhas = relatorios.mapa_horas("2026-12-15", "2026-12-16")
    assert len(linhas) == 2
    # Ordenado do que trabalhou mais para o que trabalhou menos
    assert linhas[0]["id_robot"] == id_r001
    assert linhas[0]["modelo"] == "Híbrido"
    assert linhas[0]["sessoes"] == 2
    assert round(linhas[0]["minutos"]) == 240                    # 4h00, e não 6h05
    assert linhas[1]["id_robot"] == id_r002
    assert round(linhas[1]["minutos"]) == 105                    # 60 + 45
    assert linhas[1]["removido"] is False

    # Só um dia: só o R001
    linhas = relatorios.mapa_horas("2026-12-15", "2026-12-15")
    assert len(linhas) == 1
    assert linhas[0]["id_robot"] == id_r001

    # O R003 foi removido, mas o trabalho que fez continua a contar
    linhas = relatorios.mapa_horas("2026-12-20", "2026-12-20")
    assert len(linhas) == 1
    assert linhas[0]["id_robot"] == id_r003
    assert linhas[0]["removido"] is True
    assert round(linhas[0]["minutos"]) == 30

    # Intervalo sem trabalho: lista vazia (não é um erro)
    assert relatorios.mapa_horas("2027-01-01", "2027-01-31") == []

    # Datas inválidas
    assert deu_value_error(relatorios.mapa_horas, "2026-12-20", "2026-12-15")
    assert deu_value_error(relatorios.mapa_horas, "amanhã", "2026-12-15")
    print("  ✅ logica/relatorios.py: mapa_horas")


def testar_mapa_areas():
    """Mapa 2: áreas mais limpas / que precisam de atenção."""
    criar_historico_relatorios()

    # "Hoje" = 18/12 ao meio-dia
    linhas = relatorios.mapa_areas(datetime.datetime(2026, 12, 18, 12, 0, 0))
    assert len(linhas) == 8                                      # todas as divisões

    # Primeiro as limpas (1 limpeza cada, por nome), depois as nunca limpas
    nomes = []
    for linha in linhas:
        nomes.append(linha["nome"])
    assert nomes == ["Escritório A", "Open Space", "Receção", "WC",
                     "Corredor", "Cozinha", "Escritório B", "Sala de Reuniões"]

    open_space = linhas[1]
    assert open_space["concluidas"] == 1
    assert open_space["ultima_limpeza"].startswith("2026-12-15 16:05")
    assert open_space["dias_sem_limpeza"] == 2                   # 2 dias e 20 horas
    assert open_space["precisa_atencao"] is False

    # O WC foi limpo a 20/12, "depois" de hoje: conta como 0 dias
    assert linhas[3]["dias_sem_limpeza"] == 0

    # A Cozinha tem uma tarefa, mas Pendente: não conta como limpeza
    cozinha = linhas[5]
    assert cozinha["concluidas"] == 0
    assert cozinha["ultima_limpeza"] is None
    assert cozinha["dias_sem_limpeza"] is None
    assert cozinha["precisa_atencao"] is True                    # nunca foi limpa

    # "Hoje" = 20/12 à meia-noite: o Open Space passa os 3 dias, a Receção não
    linhas = relatorios.mapa_areas(datetime.datetime(2026, 12, 20, 0, 0, 0))
    assert linhas[1]["nome"] == "Open Space"
    assert linhas[1]["dias_sem_limpeza"] == 4
    assert linhas[1]["precisa_atencao"] is True
    assert linhas[2]["nome"] == "Receção"
    assert linhas[2]["dias_sem_limpeza"] == 3                    # 3 não é MAIS de 3
    assert linhas[2]["precisa_atencao"] is False
    print("  ✅ logica/relatorios.py: mapa_areas")


def testar_mapa_eficiencia():
    """Mapa 3: tempo médio por tarefa concluída, por modelo ou por divisão."""
    criar_historico_relatorios()

    linhas = relatorios.mapa_eficiencia("Modelo")
    assert len(linhas) == 3
    aspirador = linhas[0]                                        # ordem alfabética
    assert aspirador["grupo"] == "Aspirador"
    assert aspirador["tarefas"] == 2
    assert round(aspirador["minutos_total"]) == 105              # 60 + 45
    assert round(aspirador["minutos_medio"], 1) == 52.5          # 105 / 2
    assert linhas[1]["grupo"] == "Híbrido"
    assert round(linhas[1]["minutos_medio"]) == 240              # as 2 sessões somadas
    assert linhas[2]["grupo"] == "Lavador de Chão"               # removido, mas conta

    linhas = relatorios.mapa_eficiencia("Divisão")
    grupos = []
    for linha in linhas:
        grupos.append(linha["grupo"])
    assert grupos == ["Escritório A", "Open Space", "Receção", "WC"]
    assert round(linhas[1]["minutos_medio"]) == 240

    assert deu_value_error(relatorios.mapa_eficiencia, "Cor")

    # Sem tarefas concluídas: lista vazia
    bd_nova()
    assert relatorios.mapa_eficiencia("Modelo") == []
    print("  ✅ logica/relatorios.py: mapa_eficiencia")


def testar_mapa_alertas():
    """Mapa 4: alertas por robot num intervalo de datas."""
    id_r001, id_r002, id_r003 = criar_historico_relatorios()

    linhas = relatorios.mapa_alertas("2026-12-15", "2026-12-16")
    assert len(linhas) == 2                                      # R001 e R002 (o R003 não teve)

    r001 = linhas[0]
    assert r001["id_robot"] == id_r001
    assert r001["modelo"] == "Híbrido"
    assert r001["total"] == 1
    # Os 3 tipos aparecem sempre, mesmo com 0
    assert r001["por_tipo"] == {"Bateria fraca": 1, "Avaria": 0, "Depósito cheio": 0}
    assert r001["alertas"][0]["tipo"] == "Bateria fraca"
    assert r001["alertas"][0]["data_hora"].startswith("2026-12-15 11:54")

    r002 = linhas[1]
    assert r002["id_robot"] == id_r002
    assert r002["por_tipo"]["Avaria"] == 1
    assert r002["alertas"][0]["descricao"] == "roda presa"

    # Só o dia 16: só o R002
    linhas = relatorios.mapa_alertas("2026-12-16", "2026-12-16")
    assert len(linhas) == 1
    assert linhas[0]["id_robot"] == id_r002

    assert relatorios.mapa_alertas("2027-01-01", "2027-01-31") == []
    assert deu_value_error(relatorios.mapa_alertas, "2026-12-16", "2026-13-01")
    print("  ✅ logica/relatorios.py: mapa_alertas")


def testar_mapa_manutencao():
    """Extra: manutenção preventiva pelas horas de trabalho acumuladas."""
    id_r001, id_r002, id_r003 = criar_historico_relatorios()
    id_novo = robots.adicionar_robot("Híbrido")                  # nunca trabalhou

    # Com o limite verdadeiro (10 h), ninguém precisa ainda de revisão
    for linha in relatorios.mapa_manutencao():
        assert linha["precisa_revisao"] is False

    # Baixar o limite só durante este teste (e repor sempre no fim, com finally)
    limite_original = config.HORAS_MANUTENCAO
    config.HORAS_MANUTENCAO = 3
    try:
        linhas = relatorios.mapa_manutencao()
    finally:
        config.HORAS_MANUTENCAO = limite_original

    ids = []
    for linha in linhas:
        ids.append(linha["id_robot"])
    assert ids == [id_r001, id_r002, id_novo]                    # o R003 removido não aparece

    assert linhas[0]["precisa_revisao"] is True                  # 4h00 > 3h
    assert linhas[0]["minutos_em_falta"] == 0
    assert linhas[0]["ultima_revisao"] is None                   # nunca avariou: conta tudo
    # O R002 trabalhou 1h45, mas avariou DEPOIS (15:00): a avaria conta como
    # revisão, por isso as horas recomeçam do 0
    assert linhas[1]["ultima_revisao"] == "2026-12-16 15:00:00"
    assert linhas[1]["minutos"] == 0
    assert linhas[1]["minutos_em_falta"] == 180
    assert linhas[2]["minutos"] == 0                             # nunca trabalhou: 0 e não None
    assert linhas[2]["minutos_em_falta"] == 180
    print("  ✅ logica/relatorios.py: mapa_manutencao")


def testar_listar_avisos():
    """Extra: os avisos mostrados ao abrir o programa."""
    bd_nova()
    id_bom = robots.adicionar_robot("Híbrido")
    assert robots.listar_avisos() == []                          # tudo bem: nenhum aviso

    id_avariado = robots.adicionar_robot("Aspirador")
    por_robot_em(id_avariado, "Com Avaria")
    id_sem_bateria = robots.adicionar_robot("Aspirador")
    por_bateria_e_deposito(id_sem_bateria, config.BATERIA_CRITICA, 0)
    id_cheio = robots.adicionar_robot("Aspirador")
    por_bateria_e_deposito(id_cheio, 100, config.DEPOSITO_CHEIO)

    avisos = robots.listar_avisos()
    assert len(avisos) == 3
    assert avisos[0].startswith(f"R{id_avariado:03d}") and "avaria" in avisos[0]
    assert avisos[1].startswith(f"R{id_sem_bateria:03d}") and "bateria" in avisos[1]
    assert avisos[2].startswith(f"R{id_cheio:03d}") and "depósito" in avisos[2]

    # Um robot removido não gera avisos
    robots.remover_robot(id_cheio)
    assert len(robots.listar_avisos()) == 2

    # A manutenção também aparece (com o limite baixado só para o teste)
    criar_historico_relatorios()
    limite_original = config.HORAS_MANUTENCAO
    config.HORAS_MANUTENCAO = 3
    try:
        avisos = robots.listar_avisos()
    finally:
        config.HORAS_MANUTENCAO = limite_original
    assert len(avisos) == 1
    assert "manutenção" in avisos[0] and "4h00" in avisos[0]
    print("  ✅ logica/robots.py: listar_avisos")


def testar_revisao_automatica():
    """
    Extra: um robot que passa as horas da manutenção fica 'Com Avaria'
    sozinho (revisão preventiva); depois de Reparar, as horas recomeçam do 0.
    """
    # Limite baixado para 3 h só durante este teste (repõe-se sempre no finally)
    limite_original = config.HORAS_MANUTENCAO
    config.HORAS_MANUTENCAO = 3
    try:
        bd_nova()
        id_robot = robots.adicionar_robot("Híbrido")
        por_bateria_e_deposito(id_robot, 60, 0)
        id_tarefa = tarefas.criar_tarefa("Lavagem", 4)             # Open Space: 4h00 no total

        # Sessão 1: 1h54 de trabalho, ainda abaixo das 3 h -> não vai à revisão
        tarefas.atribuir_tarefa(id_tarefa, id_robot)
        resumo = tarefas.trabalhar(id_tarefa, "2026-12-15 10:00:00")
        assert resumo["revisao"] is False
        assert robots.obter_robot(id_robot).estado == "Estacionado"

        # Sessão 2: conclui, e passa as 3 h (4h00) -> vai à revisão
        tarefas.atribuir_tarefa(id_tarefa, id_robot)
        resumo = tarefas.trabalhar(id_tarefa, "2026-12-15 14:00:00")
        assert resumo["concluida"] is True                         # a tarefa não é prejudicada
        assert resumo["revisao"] is True
        assert ler_tarefa(id_tarefa).estado == "Concluída"
        robot = robots.obter_robot(id_robot)
        assert robot.estado == "Com Avaria"
        assert robot.localizacao == config.LOCAL_BASE              # já tinha voltado à base

        # Ficou um alerta Avaria com a descrição da revisão, à hora do fim da sessão
        ligacao = obter_ligacao()
        try:
            alertas = alertas_bd.listar_alertas(ligacao, "2026-12-15", "2026-12-15")
        finally:
            ligacao.close()
        assert len(alertas) == 2                                   # Bateria fraca + Avaria
        assert alertas[1]["tipo"] == "Avaria"
        assert alertas[1]["descricao"].startswith("Revisão preventiva: 4h00")
        assert alertas[1]["data_hora"].startswith("2026-12-15 16:05")

        # Com Avaria não recebe tarefas (a regra de sempre)
        id_outra = tarefas.criar_tarefa("Lavagem", 1)              # Receção: 1h20
        assert deu_value_error(tarefas.atribuir_tarefa, id_outra, id_robot)

        # O mapa já conta do 0 (a revisão "começou"), e o robot aparece Com Avaria
        linha = relatorios.mapa_manutencao()[0]
        assert linha["estado"] == "Com Avaria"
        assert linha["minutos"] == 0

        # Reparar = fazer a revisão: fica pronto, e trabalha outra vez
        robots.reparar_robot(id_robot)
        assert robots.obter_robot(id_robot).estado == "Estacionado"
        tarefas.atribuir_tarefa(id_outra, id_robot)
        resumo = tarefas.trabalhar(id_outra, "2026-12-16 09:00:00")
        assert resumo["revisao"] is False                          # 1h20 desde a revisão < 3 h
        linha = relatorios.mapa_manutencao()[0]
        assert round(linha["minutos"]) == 80                       # só conta depois da revisão
        assert robots.obter_robot(id_robot).estado == "Estacionado"
    finally:
        config.HORAS_MANUTENCAO = limite_original

    # Com o limite verdadeiro (10 h), o exemplo do R001 não vai à revisão
    # (o testar_trabalhar já o prova, porque o robot acaba Estacionado)
    print("  ✅ logica/tarefas.py: revisão preventiva automática")


# ---------------------------------------------------------------------------
# logica/dados_exemplo.py
# ---------------------------------------------------------------------------

def contar_tudo(de, ate):
    """
    Devolve [robots, tarefas, sessões, alertas]: quantos há de cada na BD
    de testes (sessões e alertas entre as datas de e ate). Serve para ver
    se alguma coisa foi duplicada.
    """
    ligacao = obter_ligacao()
    try:
        totais = [
            robots_bd.contar_robots(ligacao),
            len(tarefas_bd.listar_tarefas(ligacao)),
            len(sessoes_bd.listar_sessoes(ligacao, de, ate)),
            len(alertas_bd.listar_alertas(ligacao, de, ate)),
        ]
    finally:
        ligacao.close()
    return totais


def testar_dados_exemplo():
    """Os dados de exemplo enchem os mapas e nunca são criados duas vezes."""
    bd_nova()
    assert dados_exemplo.criar_dados_exemplo() is True

    # O intervalo por defeito do ecrã de relatórios: de -30 a +7 dias
    hoje = datetime.date.today()
    de = (hoje - datetime.timedelta(days=30)).strftime(config.FORMATO_DIA)
    ate = (hoje + datetime.timedelta(days=7)).strftime(config.FORMATO_DIA)

    # Os 4 mapas e o da manutenção não ficam vazios
    assert len(relatorios.mapa_horas(de, ate)) > 0
    assert len(relatorios.mapa_areas()) > 0
    assert len(relatorios.mapa_eficiencia("Modelo")) > 0
    assert len(relatorios.mapa_eficiencia("Divisão")) > 0
    assert len(relatorios.mapa_alertas(de, ate)) > 0
    assert len(relatorios.mapa_manutencao()) > 0

    # Os 3 modelos de robot, e há alertas dos 3 tipos
    modelos = []
    for robot in robots.listar_robots():
        modelos.append(robot.modelo)
    for modelo in config.MODELOS:
        assert modelo in modelos
    tipos_alerta = []
    for robot in relatorios.mapa_alertas(de, ate):
        for alerta in robot["alertas"]:
            tipos_alerta.append(alerta["tipo"])
    for tipo in config.TIPOS_ALERTA:
        assert tipo in tipos_alerta

    # Tarefas em vários estados: o que a demo precisa de mostrar
    estados = []
    for tarefa in tarefas.listar_tarefas():
        estados.append(tarefa.estado)
    assert estados.count("Pendente") == 2
    assert estados.count("Falhada") == 1
    assert estados.count("Cancelada") == 1
    assert estados.count("Em Execução") == 0                     # nenhum robot fica a meio

    # Mapa das áreas: há divisões a precisar de atenção e divisões OK
    situacoes = []
    for divisao in relatorios.mapa_areas():
        situacoes.append(divisao["precisa_atencao"])
    assert True in situacoes and False in situacoes

    # Um robot Com Avaria (para mostrar o Reparar) e os outros Estacionados;
    # ninguém passou as horas da manutenção, mas o R003 está perto
    estados_robots = []
    for robot in robots.listar_robots():
        estados_robots.append(robot.estado)
    assert estados_robots.count("Com Avaria") == 1
    assert estados_robots.count("Estacionado") == len(estados_robots) - 1
    mais_horas = 0
    for linha in relatorios.mapa_manutencao():
        assert linha["precisa_revisao"] is False
        if linha["minutos"] > mais_horas:
            mais_horas = linha["minutos"]
    assert mais_horas > (config.HORAS_MANUTENCAO - 2) * 60       # a menos de 2 h da revisão

    # Chamar outra vez não cria nada (a BD já tem robots)
    antes = contar_tudo(de, ate)
    assert antes == [5, 12, 11, 4]
    assert dados_exemplo.criar_dados_exemplo() is False
    assert contar_tudo(de, ate) == antes

    # Também não cria se os robots tiverem sido todos removidos (o histórico ficou)
    for robot in robots.listar_robots():
        robots.remover_robot(robot.id)
    assert robots.listar_robots() == []
    assert dados_exemplo.criar_dados_exemplo() is False
    print("  ✅ logica/dados_exemplo.py: criar_dados_exemplo")


# ---------------------------------------------------------------------------
# Correr tudo
# ---------------------------------------------------------------------------

def correr_todos():
    """Corre todos os testes, por ordem: do mais simples para o mais complexo."""
    print("A correr os testes...")
    testar_config()
    testar_modelo_robot()
    testar_modelo_tarefa()
    testar_ligacao_e_divisoes()
    testar_robots_bd()
    testar_tarefas_bd()
    testar_alertas_bd()
    testar_sessoes_bd()
    testar_logica_robots()
    testar_marcar_avaria()
    testar_carregar_robot()
    testar_logica_tarefas()
    testar_listar_tarefas_e_divisoes()
    testar_atribuir_tarefa()
    testar_remover_tarefa()
    testar_trabalhar()   # o algoritmo principal: fica no fim porque usa quase tudo
    testar_cancelar_tarefa()
    testar_relatorios_auxiliares()
    testar_mapa_horas()
    testar_mapa_areas()
    testar_mapa_eficiencia()
    testar_mapa_alertas()
    testar_mapa_manutencao()
    testar_listar_avisos()
    testar_revisao_automatica()
    testar_dados_exemplo()   # usa quase tudo: por isso é o último

    # Arrumar: a BD de testes não é precisa depois de os testes acabarem
    os.remove(CAMINHO_BD_TESTES)
    print("Todos os testes passaram ✅")


if __name__ == "__main__":
    correr_todos()
