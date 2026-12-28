"""
Ecrã dos relatórios (camada 'gui'): o separador "Relatórios" da janela principal.

De cima para baixo:
    1. título;
    2. intervalo de datas (usado nos mapas de horas e de alertas);
    3. um botão por mapa;
    4. o resultado: uma explicação, uma tabela e uma linha de resumo.

Há UMA só tabela para os 4 mapas: cada mapa muda as colunas da tabela
antes de a preencher (método preparar_tabela).

Não tem regras de negócio nem SQL: cada botão chama uma função de
logica/relatorios.py e mostra o que ela devolve.
"""

import datetime
from tkinter import ttk, messagebox

import config
from gui import estilos
from logica import relatorios


class EcraRelatorios:
    """O separador dos relatórios: datas, botões dos mapas e tabela do resultado."""

    def __init__(self, pai):
        """
        Cria o ecrã dos relatórios e mostra logo o mapa das horas de trabalho.

        Parâmetros:
            pai: o widget onde o ecrã fica (o Notebook da janela principal)
        """
        self.frame = ttk.Frame(pai, padding=15)

        # Qual o mapa que está a ser mostrado. O atualizar() usa-o para
        # mostrar outra vez o mesmo mapa, com os dados novos da BD.
        self.mapa_atual = "horas"

        self.criar_titulo()
        self.criar_datas()
        self.criar_botoes()
        self.criar_resultado()

        self.atualizar()

    # -----------------------------------------------------------------------
    # Construção do ecrã
    # -----------------------------------------------------------------------

    def criar_titulo(self):
        """Cria o título e uma frase a explicar de onde vêm os dados."""
        ttk.Label(self.frame, text="Relatórios", style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(self.frame,
                  text="Os mapas olham para o histórico: as sessões de trabalho, "
                       "as tarefas concluídas e os alertas.",
                  style="Suave.TLabel").pack(anchor="w", pady=(0, 10))

    def criar_datas(self):
        """Cria a caixa do intervalo de datas, já preenchida com um intervalo por defeito."""
        caixa = ttk.LabelFrame(self.frame, text="Intervalo de datas (mapas de horas e de alertas)",
                               padding=10)
        caixa.pack(fill="x", pady=(0, 10))

        # Por defeito: dos últimos 30 dias até daqui a 7 dias. Vai além de
        # hoje porque a duração das sessões é calculada: uma sessão pedida
        # agora pode começar mais tarde (quando acabar a anterior do robot).
        hoje = datetime.date.today()
        dia_inicio = hoje - datetime.timedelta(days=30)
        dia_fim = hoje + datetime.timedelta(days=7)

        ttk.Label(caixa, text="De:").pack(side="left")
        self.campo_inicio = ttk.Entry(caixa, width=12)
        self.campo_inicio.insert(0, dia_inicio.strftime(config.FORMATO_DIA))
        self.campo_inicio.pack(side="left", padx=(5, 15))

        ttk.Label(caixa, text="Até:").pack(side="left")
        self.campo_fim = ttk.Entry(caixa, width=12)
        self.campo_fim.insert(0, dia_fim.strftime(config.FORMATO_DIA))
        self.campo_fim.pack(side="left", padx=(5, 15))

        ttk.Label(caixa, text="Formato: AAAA-MM-DD (ex.: 2026-12-15)",
                  style="Suave.TLabel").pack(side="left")

    def criar_botoes(self):
        """Cria a caixa com um botão para cada mapa."""
        caixa = ttk.LabelFrame(self.frame, text="Escolher o mapa", padding=10)
        caixa.pack(fill="x", pady=(0, 10))

        # Todos os botões dos mapas são iguais (nenhum em destaque): o mapa que
        # está a ser mostrado já aparece no título da caixa do resultado
        ttk.Button(caixa, text="Horas de trabalho",
                   command=self.mostrar_horas).pack(side="left", padx=(0, 5))
        ttk.Button(caixa, text="Áreas", command=self.mostrar_areas).pack(side="left", padx=5)
        ttk.Button(caixa, text="Eficiência por modelo",
                   command=self.mostrar_eficiencia_modelo).pack(side="left", padx=5)
        ttk.Button(caixa, text="Eficiência por divisão",
                   command=self.mostrar_eficiencia_divisao).pack(side="left", padx=5)
        ttk.Button(caixa, text="⚠ Alertas", command=self.mostrar_alertas).pack(side="left", padx=5)
        ttk.Button(caixa, text="Manutenção", command=self.mostrar_manutencao).pack(side="left", padx=5)
        ttk.Button(caixa, text="⟳ Atualizar", command=self.atualizar).pack(side="right")

    def criar_resultado(self):
        """
        Cria a caixa do resultado: explicação, tabela (sem colunas ainda,
        cada mapa escolhe as suas) e a linha de resumo.
        """
        # O texto desta caixa muda para o nome do mapa (em preparar_tabela)
        self.caixa_resultado = ttk.LabelFrame(self.frame, text="", padding=10)
        self.caixa_resultado.pack(fill="both", expand=True)

        self.explicacao = ttk.Label(self.caixa_resultado, text="", style="Suave.TLabel")
        self.explicacao.pack(anchor="w", pady=(0, 8))

        caixa_tabela = ttk.Frame(self.caixa_resultado)
        caixa_tabela.pack(fill="both", expand=True)

        # selectmode="none": nos relatórios só se lê, não há nada para selecionar
        self.tabela = ttk.Treeview(caixa_tabela, show="headings", selectmode="none")
        barra = ttk.Scrollbar(caixa_tabela, orient="vertical", command=self.tabela.yview)
        self.tabela.configure(yscrollcommand=barra.set)
        self.tabela.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")

        # Duas "etiquetas" (tags) para pintar linhas: as que pedem atenção
        # (a vermelho) e as de resumo (a cinzento e a negrito)
        self.tabela.tag_configure("atencao", background=estilos.COR_ATENCAO)
        self.tabela.tag_configure("resumo", background=estilos.COR_LINHA_RESUMO,
                                  font=estilos.LETRA_NEGRITO)

        self.resumo = ttk.Label(self.caixa_resultado, text="", font=estilos.LETRA_NEGRITO)
        self.resumo.pack(anchor="w", pady=(8, 0))

    # -----------------------------------------------------------------------
    # Funções de apoio aos mapas
    # -----------------------------------------------------------------------

    def preparar_tabela(self, titulo, explicacao, colunas):
        """
        Limpa a tabela e troca as suas colunas pelas do mapa a mostrar.

        Parâmetros:
            titulo (str): o nome do mapa (aparece na moldura da caixa)
            explicacao (str): uma frase a explicar o mapa
            colunas (list): um tuplo por coluna: (nome, título, largura, alinhamento)
                            alinhamento: "w" (esquerda) ou "center"
        """
        self.caixa_resultado.config(text=titulo)
        self.explicacao.config(text=explicacao)

        for linha in self.tabela.get_children():
            self.tabela.delete(linha)

        # 1.º dizer à tabela quais são as colunas (só os nomes)...
        nomes = []
        for coluna in colunas:
            nomes.append(coluna[0])
        self.tabela.config(columns=nomes)

        # ...e depois configurar cada uma. O for "desempacota" cada tuplo
        # nas suas 4 partes (como em: a, b = (1, 2)).
        for nome, texto, largura, alinhamento in colunas:
            self.tabela.heading(nome, text=texto)
            self.tabela.column(nome, width=largura, anchor=alinhamento)

    def ler_datas(self):
        """Devolve o texto escrito nos campos 'De' e 'Até' (a logica valida-o)."""
        return self.campo_inicio.get(), self.campo_fim.get()

    def texto_robot(self, id_robot):
        """Devolve o id do robot no formato do resto do programa (ex.: 1 -> 'R001')."""
        return f"R{id_robot:03d}"

    def formatar_data(self, data):
        """Devolve a data sem os segundos, ou '—' se não houver."""
        if data is None:
            return "—"
        return data[:16]

    def atualizar(self, avisar=True):
        """
        Mostra outra vez o mapa que estava escolhido, com os dados atuais da BD.
        É chamada ao abrir, no botão Atualizar e ao mudar de separador.

        Parâmetros:
            avisar (bool): se as datas estiverem mal escritas, mostra o aviso?
                A janela principal passa False ao mudar de separador: o aviso
                só deve aparecer quando o utilizador carrega num botão, e não
                sempre que muda de separador. Os botões usam o valor por defeito.
        """
        if self.mapa_atual == "horas":
            self.mostrar_horas(avisar)
        elif self.mapa_atual == "areas":
            self.mostrar_areas()
        elif self.mapa_atual == "eficiencia_modelo":
            self.mostrar_eficiencia_modelo()
        elif self.mapa_atual == "eficiencia_divisao":
            self.mostrar_eficiencia_divisao()
        elif self.mapa_atual == "manutencao":
            self.mostrar_manutencao()
        else:
            self.mostrar_alertas(avisar)

    # -----------------------------------------------------------------------
    # Os 4 mapas (cada botão chama um destes métodos)
    # Os mesmos passos em todos: pedir o mapa à logica (se as datas estiverem
    # erradas, mostrar o ValueError e parar), preparar a tabela e preenchê-la.
    # -----------------------------------------------------------------------

    def mostrar_horas(self, avisar=True):
        """
        Mapa 1: horas de trabalho de cada robot no intervalo de datas.
        Com datas inválidas, fica o mapa que estava; o aviso só aparece
        se avisar for True (ver o atualizar).
        """
        data_inicio, data_fim = self.ler_datas()
        try:
            linhas = relatorios.mapa_horas(data_inicio, data_fim)
        except ValueError as erro:
            if avisar:
                messagebox.showwarning("Datas inválidas", str(erro))
            return
        self.mapa_atual = "horas"

        self.preparar_tabela(
            "Horas de trabalho por robot",
            "Soma das sessões de trabalho de cada robot (o tempo a carregar não conta).",
            [("robot", "Robot", 150, "w"),
             ("modelo", "Modelo", 160, "w"),
             ("sessoes", "Sessões", 100, "center"),
             ("horas", "Horas de trabalho", 160, "center")],
        )

        total_minutos = 0
        total_sessoes = 0
        for linha in linhas:
            robot = self.texto_robot(linha["id_robot"])
            if linha["removido"]:
                robot = robot + " (removido)"
            self.tabela.insert("", "end", values=(
                robot, linha["modelo"], linha["sessoes"],
                relatorios.formatar_minutos(linha["minutos"])))
            total_minutos = total_minutos + linha["minutos"]
            total_sessoes = total_sessoes + linha["sessoes"]

        if len(linhas) == 0:
            self.resumo.config(text="Nenhum robot trabalhou neste intervalo de datas.")
        else:
            self.resumo.config(text=f"Total: {relatorios.formatar_minutos(total_minutos)} "
                                    f"em {total_sessoes} sessões.")

    def mostrar_areas(self):
        """Mapa 2: divisões mais limpas e as que precisam de atenção."""
        linhas = relatorios.mapa_areas()
        self.mapa_atual = "areas"

        self.preparar_tabela(
            "Áreas mais limpas / que precisam de atenção",
            f"Precisa de atenção: nunca foi limpa, ou não tem uma limpeza concluída "
            f"há mais de {config.DIAS_SEM_LIMPEZA} dias. (Todo o histórico, sem datas.)",
            [("divisao", "Divisão", 150, "w"),
             ("area", "Área (m²)", 90, "center"),
             ("concluidas", "Limpezas concluídas", 150, "center"),
             ("ultima", "Última limpeza", 150, "center"),
             ("dias", "Dias sem limpeza", 130, "center"),
             ("situacao", "Situação", 170, "w")],
        )

        a_precisar = 0
        for linha in linhas:
            if linha["dias_sem_limpeza"] is None:
                dias = "—"
            else:
                dias = linha["dias_sem_limpeza"]

            if linha["precisa_atencao"]:
                situacao = "⚠ Precisa de atenção"
                etiqueta = ("atencao",)     # pinta a linha de vermelho
                a_precisar = a_precisar + 1
            else:
                situacao = "OK"
                etiqueta = ()               # sem cor

            self.tabela.insert("", "end", tags=etiqueta, values=(
                linha["nome"], f"{linha['area_m2']:.0f}", linha["concluidas"],
                self.formatar_data(linha["ultima_limpeza"]), dias, situacao))

        self.resumo.config(text=f"{a_precisar} de {len(linhas)} divisões precisam de atenção.")

    def mostrar_eficiencia_modelo(self):
        """Mapa 3a: tempo médio por tarefa, por modelo de robot."""
        self.mapa_atual = "eficiencia_modelo"
        self.mostrar_eficiencia("Modelo")

    def mostrar_eficiencia_divisao(self):
        """Mapa 3b: tempo médio por tarefa, por divisão."""
        self.mapa_atual = "eficiencia_divisao"
        self.mostrar_eficiencia("Divisão")

    def mostrar_eficiencia(self, agrupar_por):
        """
        Mostra o mapa de eficiência (usado pelos dois botões de eficiência).

        Parâmetros:
            agrupar_por (str): 'Modelo' ou 'Divisão'
        """
        linhas = relatorios.mapa_eficiencia(agrupar_por)

        self.preparar_tabela(
            f"Eficiência por {agrupar_por.lower()}",
            "Tempo efetivo das tarefas concluídas: a soma das suas sessões "
            "(sem o tempo a carregar). O modelo é o do robot que concluiu a tarefa.",
            [("grupo", agrupar_por, 170, "w"),
             ("tarefas", "Tarefas concluídas", 150, "center"),
             ("total", "Tempo total", 130, "center"),
             ("medio", "Tempo médio por tarefa", 180, "center")],
        )

        total_tarefas = 0
        for linha in linhas:
            self.tabela.insert("", "end", values=(
                linha["grupo"], linha["tarefas"],
                relatorios.formatar_minutos(linha["minutos_total"]),
                relatorios.formatar_minutos(linha["minutos_medio"])))
            total_tarefas = total_tarefas + linha["tarefas"]

        if len(linhas) == 0:
            self.resumo.config(text="Ainda não há tarefas concluídas.")
        else:
            self.resumo.config(text=f"{total_tarefas} tarefas concluídas no total.")

    def mostrar_alertas(self, avisar=True):
        """
        Mapa 4: alertas de cada robot no intervalo de datas.
        Para cada robot, uma linha de resumo (cinzenta) e, por baixo, os seus alertas.
        Com datas inválidas, o aviso só aparece se avisar for True (ver o atualizar).
        """
        data_inicio, data_fim = self.ler_datas()
        try:
            robots_com_alertas = relatorios.mapa_alertas(data_inicio, data_fim)
        except ValueError as erro:
            if avisar:
                messagebox.showwarning("Datas inválidas", str(erro))
            return
        self.mapa_atual = "alertas"

        self.preparar_tabela(
            "Alertas por robot",
            "Bateria fraca e depósito cheio (o robot regressou à base sozinho) e avarias.",
            [("robot", "Robot", 90, "w"),
             ("modelo", "Modelo", 130, "w"),
             ("tipo", "Tipo", 130, "w"),
             ("data", "Data/hora", 150, "center"),
             ("descricao", "Descrição", 330, "w")],
        )

        total = 0
        for robot in robots_com_alertas:
            # Linha de resumo do robot, ex.: "2 Bateria fraca · 0 Depósito cheio · 1 Avaria"
            partes = []
            for tipo in config.TIPOS_ALERTA:
                partes.append(f"{robot['por_tipo'][tipo]} {tipo}")
            if robot["total"] == 1:
                quantos = "1 alerta"
            else:
                quantos = f"{robot['total']} alertas"
            self.tabela.insert("", "end", tags=("resumo",), values=(
                self.texto_robot(robot["id_robot"]), robot["modelo"],
                quantos, "", " · ".join(partes)))

            # Uma linha por alerta, por baixo do resumo
            for alerta in robot["alertas"]:
                descricao = alerta["descricao"]
                if descricao is None:
                    descricao = "—"
                self.tabela.insert("", "end", values=(
                    "", "", alerta["tipo"], self.formatar_data(alerta["data_hora"]), descricao))
            total = total + robot["total"]

        if total == 0:
            self.resumo.config(text="Nenhum alerta neste intervalo de datas.")
        else:
            self.resumo.config(text=f"{total} alertas em {len(robots_com_alertas)} robots.")

    # -----------------------------------------------------------------------
    # Extra (valorização): manutenção preventiva
    # -----------------------------------------------------------------------

    def mostrar_manutencao(self):
        """Mapa extra: horas de cada robot desde a última revisão e quanto falta."""
        linhas = relatorios.mapa_manutencao()
        self.mapa_atual = "manutencao"

        self.preparar_tabela(
            "Manutenção preventiva",
            f"Quando um robot passa as {config.HORAS_MANUTENCAO} horas de trabalho desde a "
            "última revisão, fica 'Com Avaria' sozinho. A revisão faz-se com o botão "
            "Reparar (separador Robots).",
            [("robot", "Robot", 90, "w"),
             ("modelo", "Modelo", 130, "w"),
             ("estado", "Estado", 140, "w"),
             ("ultima", "Última revisão/avaria", 160, "center"),
             ("horas", "Horas desde então", 140, "center"),
             ("falta", "Falta", 90, "center"),
             ("situacao", "Situação", 190, "w")],
        )

        a_rever = 0
        for linha in linhas:
            if linha["estado"] == "Com Avaria":
                situacao = "⚠ À espera de Reparar"
                etiqueta = ("atencao",)
                a_rever = a_rever + 1
            elif linha["precisa_revisao"]:
                situacao = "⚠ Revisão recomendada"
                etiqueta = ("atencao",)
                a_rever = a_rever + 1
            else:
                situacao = "OK"
                etiqueta = ()
            self.tabela.insert("", "end", tags=etiqueta, values=(
                self.texto_robot(linha["id_robot"]), linha["modelo"], linha["estado"],
                self.formatar_data(linha["ultima_revisao"]),
                relatorios.formatar_minutos(linha["minutos"]),
                relatorios.formatar_minutos(linha["minutos_em_falta"]), situacao))

        self.resumo.config(text=f"{a_rever} de {len(linhas)} robots precisam de revisão ou reparação.")
