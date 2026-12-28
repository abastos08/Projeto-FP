"""
Consultas SQL dos relatórios (os 4 "mapas").

Ao contrário dos outros ficheiros da bd/, aqui não há uma tabela só: cada
consulta junta várias tabelas (JOIN) e faz contas por grupos (GROUP BY).
Só se LÊ a BD: nenhuma função escreve nada.

SQL novo usado neste ficheiro (ver a explicação no início de cada função):
    JOIN ... ON ...      junta as linhas de duas tabelas que estão ligadas
    LEFT JOIN            igual, mas mantém as linhas da 1.ª tabela sem par
    GROUP BY             junta as linhas em grupos (ex.: um grupo por robot)
    COUNT, SUM, MAX      contas feitas a cada grupo
    julianday(data)      transforma uma data num número (de dias)

Nenhuma função abre, faz commit nem fecha a ligação: quem chama controla
a transação (ver CLAUDE.md, regra das transações).
"""


# ===========================================================================
# MAPA 1: HORAS DE TRABALHO POR ROBOT
# ===========================================================================

def minutos_por_robot(ligacao, data_inicio, data_fim):
    """
    Soma os minutos de trabalho de cada robot, a partir das sessões que
    começaram entre duas datas (inclusive). Só aparecem os robots que
    trabalharam nesse intervalo, do que trabalhou mais para o que trabalhou menos.

    Parâmetros:
        ligacao: ligação à BD já aberta
        data_inicio (str): primeiro dia, no formato 'AAAA-MM-DD'
        data_fim (str): último dia, no formato 'AAAA-MM-DD' (incluído)

    Devolve:
        list: dicionários com id_robot, modelo, ativo, sessoes e minutos
    """
    # Passo a passo:
    #   - FROM sessoes JOIN robots: a cada sessão junta-se a linha do robot
    #     que a fez (para sabermos o modelo); "s" e "r" são nomes curtos;
    #   - WHERE: só as sessões que começaram no intervalo (date() corta a hora);
    #   - GROUP BY s.id_robot: junta as sessões de cada robot num grupo;
    #   - COUNT(*): quantas sessões tem o grupo;
    #   - SUM(...): soma a duração de todas as sessões do grupo.
    #     julianday() dá um número de dias (com casas decimais), por isso
    #     (fim - início) é a duração em dias; x 24 x 60 passa para minutos.
    # O robot é incluído mesmo que tenha sido removido (ativo = 0): o
    # trabalho que fez continua a contar (é para isso que serve o soft delete).
    cursor = ligacao.execute(
        "SELECT s.id_robot, r.modelo, r.ativo, "
        "       COUNT(*) AS sessoes, "
        "       SUM((julianday(s.fim) - julianday(s.inicio)) * 24 * 60) AS minutos "
        "FROM sessoes s JOIN robots r ON r.id = s.id_robot "
        "WHERE date(s.inicio) BETWEEN ? AND ? "
        "GROUP BY s.id_robot, r.modelo, r.ativo "
        "ORDER BY minutos DESC",
        (data_inicio, data_fim),
    )
    return [dict(linha) for linha in cursor.fetchall()]


# ===========================================================================
# MAPA 2: ÁREAS MAIS LIMPAS / QUE PRECISAM DE ATENÇÃO
# ===========================================================================

def limpezas_por_divisao(ligacao):
    """
    Para CADA divisão (mesmo as que nunca foram limpas), conta as tarefas
    concluídas e diz quando acabou a última. Vem ordenado da mais limpa
    para a menos limpa (e, em caso de empate, pelo nome).

    Devolve:
        list: dicionários com id, nome, area_m2, concluidas e ultima_limpeza
              (ultima_limpeza é None se a divisão nunca foi limpa)
    """
    # LEFT JOIN em vez de JOIN: com JOIN, uma divisão sem tarefas concluídas
    # desaparecia do resultado. Com LEFT JOIN fica, com as colunas da tarefa
    # vazias (NULL). Por isso:
    #   - COUNT(t.id) conta só as tarefas que existem (os NULL não contam): dá 0;
    #   - MAX(t.data_fim) dá a data mais recente, ou NULL se não houver nenhuma.
    # A condição do estado está no ON (e não no WHERE) pela mesma razão:
    # no WHERE, as divisões sem tarefas concluídas eram eliminadas.
    # As tarefas removidas também contam: a limpeza aconteceu na mesma.
    cursor = ligacao.execute(
        "SELECT d.id, d.nome, d.area_m2, "
        "       COUNT(t.id) AS concluidas, "
        "       MAX(t.data_fim) AS ultima_limpeza "
        "FROM divisoes d "
        "LEFT JOIN tarefas t ON t.id_divisao = d.id AND t.estado = ? "
        "GROUP BY d.id, d.nome, d.area_m2 "
        "ORDER BY concluidas DESC, d.nome",
        ("Concluída",),
    )
    return [dict(linha) for linha in cursor.fetchall()]


# ===========================================================================
# MAPA 3: EFICIÊNCIA (TEMPO MÉDIO POR MODELO OU POR DIVISÃO)
# ===========================================================================

def minutos_por_tarefa_concluida(ligacao):
    """
    Para cada tarefa concluída, soma os minutos de todas as suas sessões
    (o tempo EFETIVO, sem o tempo em que o robot esteve a carregar).

    A média por modelo ou por divisão é feita depois, na logica, porque
    assim esta consulta serve para os dois agrupamentos.

    Devolve:
        list: dicionários com id_tarefa, tipo, modelo, divisao e minutos
    """
    # Três JOIN seguidos: tarefa + as suas sessões + o robot + a divisão.
    #   - o modelo é o do robot que CONCLUIU a tarefa (t.id_robot: numa tarefa
    #     concluída, o id_robot não é apagado);
    #   - GROUP BY t.id: um grupo por tarefa, e o SUM soma as suas sessões.
    cursor = ligacao.execute(
        "SELECT t.id AS id_tarefa, t.tipo, r.modelo, d.nome AS divisao, "
        "       SUM((julianday(s.fim) - julianday(s.inicio)) * 24 * 60) AS minutos "
        "FROM tarefas t "
        "JOIN sessoes s ON s.id_tarefa = t.id "
        "JOIN robots r ON r.id = t.id_robot "
        "JOIN divisoes d ON d.id = t.id_divisao "
        "WHERE t.estado = ? "
        "GROUP BY t.id, t.tipo, r.modelo, d.nome",
        ("Concluída",),
    )
    return [dict(linha) for linha in cursor.fetchall()]


# ===========================================================================
# MAPA 4: ALERTAS POR ROBOT
# ===========================================================================

def alertas_com_modelo(ligacao, data_inicio, data_fim):
    """
    Devolve os alertas entre duas datas (inclusive), cada um com o modelo
    do robot, ordenados por robot e, dentro de cada robot, por data/hora.

    É parecida com alertas_bd.listar_alertas, mas com um JOIN para trazer
    o modelo. Aqui não há GROUP BY: o mapa mostra cada alerta (com a
    descrição das avarias), e a contagem por robot é feita na logica.

    Parâmetros:
        ligacao: ligação à BD já aberta
        data_inicio (str): primeiro dia, no formato 'AAAA-MM-DD'
        data_fim (str): último dia, no formato 'AAAA-MM-DD' (incluído)

    Devolve:
        list: dicionários com id_robot, modelo, tipo, data_hora e descricao
    """
    cursor = ligacao.execute(
        "SELECT a.id_robot, r.modelo, a.tipo, a.data_hora, a.descricao "
        "FROM alertas a JOIN robots r ON r.id = a.id_robot "
        "WHERE date(a.data_hora) BETWEEN ? AND ? "
        "ORDER BY a.id_robot, a.data_hora",
        (data_inicio, data_fim),
    )
    return [dict(linha) for linha in cursor.fetchall()]


# ===========================================================================
# EXTRA: MANUTENÇÃO PREVENTIVA (horas acumuladas de cada robot)
# ===========================================================================

def minutos_totais_por_robot(ligacao):
    """
    Soma TODOS os minutos de trabalho de cada robot ativo (todo o histórico,
    sem intervalo de datas). Os robots que nunca trabalharam também aparecem.

    Devolve:
        list: dicionários com id_robot, modelo e minutos (None se o robot
              nunca trabalhou: o SUM de nenhuma linha dá NULL)
    """
    # LEFT JOIN, como no mapa das áreas: um robot sem sessões não desaparece.
    # Aqui a 1.ª tabela é a dos robots, porque queremos uma linha por robot.
    # WHERE r.ativo = 1: um robot removido já não precisa de manutenção.
    cursor = ligacao.execute(
        "SELECT r.id AS id_robot, r.modelo, "
        "       SUM((julianday(s.fim) - julianday(s.inicio)) * 24 * 60) AS minutos "
        "FROM robots r LEFT JOIN sessoes s ON s.id_robot = r.id "
        "WHERE r.ativo = 1 "
        "GROUP BY r.id, r.modelo "
        "ORDER BY r.id"
    )
    return [dict(linha) for linha in cursor.fetchall()]
