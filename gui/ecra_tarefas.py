"""
Ecrã das tarefas (camada 'gui'): o separador "Tarefas" da janela principal.

De cima para baixo:
    1. título;
    2. formulário para criar uma tarefa (tipo de limpeza e divisão);
    3. tabela com todas as tarefas, ordenadas pela data de criação
       (a ordem vem da logica), com uma cor por estado;
    4. ações sobre a tarefa selecionada: atribuir a um robot e iniciar,
       trabalhar (uma sessão), cancelar e remover;
    5. uma linha com a mensagem da última ação.

O ciclo de vida da demo faz-se todo aqui: criar -> atribuir -> trabalhar
(se for interrompida, volta a Pendente) -> atribuir outra vez -> trabalhar
-> Concluída.

Não tem regras de negócio nem SQL: cada botão chama uma função da camada
'logica' (logica/tarefas.py e logica/robots.py).
"""

from tkinter import ttk, messagebox

import config
from gui import estilos
from logica import tarefas, robots


class EcraTarefas:
    """O separador das tarefas: formulário, tabela e botões das ações."""

    def __init__(self, pai):
        """
        Cria o ecrã das tarefas e preenche logo a tabela.

        Parâmetros:
            pai: o widget onde o ecrã fica (o Notebook da janela principal)
        """
        self.frame = ttk.Frame(pai, padding=15)

        # As divisões são fixas (predefinidas), por isso lemos uma só vez.
        # Dois dicionários, porque precisamos de converter nos dois sentidos:
        #   - nome -> id : o utilizador escolhe um NOME, a logica quer o ID;
        #   - id -> nome : a tarefa guarda o ID, a tabela mostra o NOME.
        self.id_por_nome_divisao = {}
        self.nome_por_id_divisao = {}
        for divisao in tarefas.listar_divisoes():
            self.id_por_nome_divisao[divisao["nome"]] = divisao["id"]
            self.nome_por_id_divisao[divisao["id"]] = divisao["nome"]

        # Os robots disponíveis mudam sempre, por isso este dicionário é
        # preenchido de novo em cada atualizar(): texto da lista -> id do robot
        self.id_por_texto_robot = {}

        self.criar_titulo()
        self.criar_formulario()
        self.criar_tabela()
        self.criar_acoes()

        self.mensagem = ttk.Label(self.frame, text="", style="Suave.TLabel")
        self.mensagem.pack(anchor="w", pady=(8, 0))

        self.atualizar()

    # -----------------------------------------------------------------------
    # Construção do ecrã
    # -----------------------------------------------------------------------

    def criar_titulo(self):
        """Cria o título e uma frase a explicar o ciclo de uma tarefa."""
        ttk.Label(self.frame, text="Tarefas", style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(self.frame,
                  text="Crie uma tarefa, atribua-a a um robot e carregue em Trabalhar. "
                       "Se o robot parar a meio, a tarefa volta a Pendente com o progresso guardado.",
                  style="Suave.TLabel").pack(anchor="w", pady=(0, 10))

    def criar_formulario(self):
        """Cria a caixa 'Nova tarefa': tipo de limpeza, divisão e botão Criar."""
        caixa = ttk.LabelFrame(self.frame, text="Nova tarefa", padding=10)
        caixa.pack(fill="x", pady=(0, 10))

        ttk.Label(caixa, text="Tipo:").pack(side="left")
        self.escolha_tipo = ttk.Combobox(caixa, values=config.TIPOS_LIMPEZA,
                                         state="readonly", width=14)
        self.escolha_tipo.current(0)
        self.escolha_tipo.pack(side="left", padx=(5, 15))

        ttk.Label(caixa, text="Divisão:").pack(side="left")
        # list(...) dá a lista das chaves do dicionário (os nomes das divisões)
        self.escolha_divisao = ttk.Combobox(caixa, values=list(self.id_por_nome_divisao),
                                            state="readonly", width=20)
        self.escolha_divisao.current(0)
        self.escolha_divisao.pack(side="left", padx=(5, 15))

        ttk.Button(caixa, text="+ Criar tarefa", style="Destaque.TButton",
                   command=self.criar).pack(side="left")

    def criar_tabela(self):
        """Cria a tabela (Treeview) das tarefas, com barra de deslocamento e cores."""
        caixa = ttk.Frame(self.frame)
        caixa.pack(fill="both", expand=True)

        colunas = ("id", "tipo", "divisao", "estado", "progresso",
                   "robot", "criada", "inicio", "fim")
        self.tabela = ttk.Treeview(caixa, columns=colunas, show="headings",
                                   selectmode="browse")

        self.tabela.heading("id", text="ID")
        self.tabela.heading("tipo", text="Tipo")
        self.tabela.heading("divisao", text="Divisão")
        self.tabela.heading("estado", text="Estado")
        self.tabela.heading("progresso", text="Progresso")
        self.tabela.heading("robot", text="Robot")
        self.tabela.heading("criada", text="Criada em")
        self.tabela.heading("inicio", text="Início")
        self.tabela.heading("fim", text="Fim")
        self.tabela.column("id", width=60, anchor="center")
        self.tabela.column("tipo", width=95)
        self.tabela.column("divisao", width=130)
        self.tabela.column("estado", width=105)
        self.tabela.column("progresso", width=85, anchor="center")
        self.tabela.column("robot", width=65, anchor="center")
        self.tabela.column("criada", width=130, anchor="center")
        self.tabela.column("inicio", width=130, anchor="center")
        self.tabela.column("fim", width=130, anchor="center")

        barra = ttk.Scrollbar(caixa, orient="vertical", command=self.tabela.yview)
        self.tabela.configure(yscrollcommand=barra.set)
        self.tabela.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")

        # Uma cor de fundo por estado da tarefa (cores em gui/estilos.py)
        for estado in estilos.CORES_ESTADO_TAREFA:
            self.tabela.tag_configure(estado, background=estilos.CORES_ESTADO_TAREFA[estado])

    def criar_acoes(self):
        """Cria a caixa das ações: escolher o robot, atribuir, trabalhar, cancelar, remover."""
        caixa = ttk.LabelFrame(self.frame, text="Tarefa selecionada", padding=10)
        caixa.pack(fill="x", pady=(10, 0))

        ttk.Label(caixa, text="Robot disponível:").pack(side="left")
        self.escolha_robot = ttk.Combobox(caixa, state="readonly", width=26)
        self.escolha_robot.pack(side="left", padx=(5, 8))

        ttk.Button(caixa, text="▶ Atribuir e iniciar", style="Destaque.TButton",
                   command=self.atribuir).pack(side="left", padx=(0, 5))
        ttk.Button(caixa, text="⚙ Trabalhar", command=self.trabalhar).pack(side="left", padx=5)
        ttk.Button(caixa, text="Cancelar", command=self.cancelar).pack(side="left", padx=5)
        ttk.Button(caixa, text="Remover", command=self.remover).pack(side="left", padx=5)
        ttk.Button(caixa, text="⟳ Atualizar", command=self.atualizar).pack(side="right")

    # -----------------------------------------------------------------------
    # Mostrar os dados
    # -----------------------------------------------------------------------

    def atualizar(self):
        """
        Volta a ler as tarefas e os robots disponíveis (através da logica)
        e redesenha o ecrã. É chamada ao abrir e depois de cada ação.
        """
        # 1. Tabela: apagar as linhas antigas e pôr uma linha por tarefa
        for linha in self.tabela.get_children():
            self.tabela.delete(linha)

        # listar_tarefas já vem ordenada por data de criação (pedido do enunciado)
        for tarefa in tarefas.listar_tarefas():
            if tarefa.id_robot is None:
                robot = "—"
            else:
                robot = f"R{tarefa.id_robot:03d}"
            self.tabela.insert(
                "", "end",
                iid=tarefa.id,
                values=(tarefa.id_formatado(), tarefa.tipo,
                        self.nome_por_id_divisao[tarefa.id_divisao],
                        tarefa.estado, f"{tarefa.progresso:.1f}%", robot,
                        self.formatar_data(tarefa.data_criacao),
                        self.formatar_data(tarefa.data_inicio),
                        self.formatar_data(tarefa.data_fim)),
                tags=(tarefa.estado,),
            )

        # 2. Lista dos robots disponíveis (só esses podem receber uma tarefa)
        self.id_por_texto_robot = {}
        for robot in robots.listar_robots():
            if robot.esta_disponivel():
                texto = f"{robot.id_formatado()} · {robot.modelo} · {robot.bateria:.0f}%"
                self.id_por_texto_robot[texto] = robot.id
        self.escolha_robot.config(values=list(self.id_por_texto_robot))
        # Se o robot que estava escolhido já não está disponível, limpar a escolha
        if self.escolha_robot.get() not in self.id_por_texto_robot:
            self.escolha_robot.set("")

    def formatar_data(self, data):
        """
        Devolve a data para mostrar na tabela, sem os segundos
        ('2026-12-15 10:00:00' -> '2026-12-15 10:00'), ou '—' se não houver.
        """
        if data is None:
            return "—"
        return data[:16]   # os primeiros 16 caracteres: até aos minutos

    def id_selecionado(self):
        """
        Devolve o id (int) da tarefa selecionada na tabela.
        Se não houver nenhuma selecionada, avisa o utilizador e devolve None.
        """
        selecao = self.tabela.selection()
        if len(selecao) == 0:
            messagebox.showwarning("Nenhuma tarefa selecionada",
                                   "Selecione primeiro uma tarefa na tabela.")
            return None
        return int(selecao[0])

    def mostrar_mensagem(self, texto):
        """Mostra o resultado da última ação na linha de baixo do ecrã."""
        self.mensagem.config(text=texto)

    # -----------------------------------------------------------------------
    # Ações (cada botão chama um destes métodos)
    # Os mesmos passos do ecrã dos robots: ver a seleção, chamar a logica,
    # mostrar o erro (ValueError) ou atualizar o ecrã e escrever a mensagem.
    # -----------------------------------------------------------------------

    def criar(self):
        """Cria uma tarefa com o tipo e a divisão escolhidos no formulário."""
        tipo = self.escolha_tipo.get()
        id_divisao = self.id_por_nome_divisao[self.escolha_divisao.get()]
        try:
            id_nova = tarefas.criar_tarefa(tipo, id_divisao)
        except ValueError as erro:
            messagebox.showwarning("Não foi possível", str(erro))
            return
        self.atualizar()
        self.mostrar_mensagem(f"Tarefa T{id_nova:03d} criada: {tipo} em {self.escolha_divisao.get()}.")

    def atribuir(self):
        """Atribui a tarefa selecionada ao robot escolhido e inicia-a."""
        id_tarefa = self.id_selecionado()
        if id_tarefa is None:
            return
        texto_robot = self.escolha_robot.get()
        if texto_robot not in self.id_por_texto_robot:
            messagebox.showwarning("Nenhum robot escolhido",
                                   "Escolha um robot disponível na lista 'Robot disponível'.")
            return
        id_robot = self.id_por_texto_robot[texto_robot]
        try:
            tarefas.atribuir_tarefa(id_tarefa, id_robot)
        except ValueError as erro:
            # Ex.: "Um Aspirador não faz Lavagem." (a regra está na logica)
            messagebox.showwarning("Não foi possível", str(erro))
            return
        self.atualizar()
        self.mostrar_mensagem(f"Tarefa T{id_tarefa:03d} atribuída ao robot R{id_robot:03d}. "
                              "Carregue em 'Trabalhar' para ele limpar.")

    def trabalhar(self):
        """Faz uma sessão de trabalho na tarefa selecionada e mostra o resultado."""
        id_tarefa = self.id_selecionado()
        if id_tarefa is None:
            return
        try:
            # O trabalhar devolve um dicionário com o resumo da sessão
            resumo = tarefas.trabalhar(id_tarefa)
        except ValueError as erro:
            messagebox.showwarning("Não foi possível", str(erro))
            return
        self.atualizar()

        # As frases que se repetem nos vários casos
        sessao = (f"Nesta sessão: {resumo['percentagem_feita']:.1f}% da tarefa "
                  f"em {resumo['minutos']:.0f} minutos.\n")
        revisao = (f"⚠ O robot passou as {config.HORAS_MANUTENCAO} horas de trabalho "
                   "e foi para revisão preventiva: fica 'Com Avaria' até carregar em "
                   "Reparar no separador Robots.")

        # 4 casos: concluída ou interrompida, com ou sem revisão. Com revisão,
        # não se diz o que o robot fez depois (carregar, Carregar...), porque
        # já não está disponível: só se diz que foi para revisão.
        if resumo["concluida"]:
            texto = f"Tarefa T{id_tarefa:03d} concluída! ✅\n\n" + sessao
            if resumo["revisao"]:
                texto = texto + revisao
            else:
                texto = (texto + "O robot voltou à base com a bateria e o depósito que lhe restam\n"
                         "(veja-os no separador Robots; o botão Carregar enche-o).")
        else:
            texto = f"O robot parou a meio: {resumo['motivo']}. ⚠\n\n" + sessao
            if resumo["revisao"]:
                texto = (texto + "A tarefa voltou a Pendente com o progresso guardado.\n\n"
                         + revisao)
            else:
                texto = (texto + "A tarefa voltou a Pendente com o progresso guardado, e o robot "
                         "foi carregar à base. Atribua-a de novo para continuar.")
        messagebox.showinfo("Resultado da sessão", texto)
        self.mostrar_mensagem(texto.split("\n")[0])   # só a 1.ª linha do texto

    def cancelar(self):
        """Pede confirmação e cancela a tarefa selecionada."""
        id_tarefa = self.id_selecionado()
        if id_tarefa is None:
            return
        confirmou = messagebox.askyesno(
            "Cancelar tarefa",
            f"Tem a certeza de que quer cancelar a tarefa T{id_tarefa:03d}?\n"
            "Se estiver a ser feita, o robot volta à base.",
        )
        if not confirmou:
            return
        try:
            tarefas.cancelar_tarefa(id_tarefa)
        except ValueError as erro:
            messagebox.showwarning("Não foi possível", str(erro))
            return
        self.atualizar()
        self.mostrar_mensagem(f"Tarefa T{id_tarefa:03d} cancelada.")

    def remover(self):
        """Pede confirmação e remove a tarefa selecionada (soft delete)."""
        id_tarefa = self.id_selecionado()
        if id_tarefa is None:
            return
        confirmou = messagebox.askyesno(
            "Remover tarefa",
            f"Tem a certeza de que quer remover a tarefa T{id_tarefa:03d}?\n"
            "O histórico fica guardado para os relatórios.",
        )
        if not confirmou:
            return
        try:
            tarefas.remover_tarefa(id_tarefa)
        except ValueError as erro:
            messagebox.showwarning("Não foi possível", str(erro))
            return
        self.atualizar()
        self.mostrar_mensagem(f"Tarefa T{id_tarefa:03d} removida.")
