"""
Ecrã dos robots (camada 'gui'): o separador "Robots" da janela principal.

De cima para baixo:
    1. título;
    2. formulário para adicionar um robot (escolher o modelo);
    3. tabela com todos os robots (estado, bateria, depósito, localização),
       com uma cor por estado;
    4. botões das ações sobre o robot selecionado;
    5. uma linha com a mensagem da última ação.

Não tem regras de negócio nem SQL: cada botão chama uma função da camada
'logica' (logica/robots.py). Se a lógica recusar (ValueError), a mensagem
dela aparece numa messagebox. O ecrã nunca decide se uma ação é permitida.
"""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

import config
from gui import estilos
from logica import robots


class EcraRobots:
    """O separador dos robots: formulário, tabela e botões das ações."""

    def __init__(self, pai):
        """
        Cria o ecrã dos robots e preenche logo a tabela.

        Parâmetros:
            pai: o widget onde o ecrã fica (o Notebook da janela principal)
        """
        # Frame que vai ser o separador do Notebook (a janela principal faz o add)
        self.frame = ttk.Frame(pai, padding=15)

        # Cada parte do ecrã é criada por um método próprio, de cima para baixo
        self.criar_titulo()
        self.criar_formulario()
        self.criar_tabela()
        self.criar_botoes()

        # Linha da mensagem da última ação (ex.: "Robot R001 reparado.")
        self.mensagem = ttk.Label(self.frame, text="", style="Suave.TLabel")
        self.mensagem.pack(anchor="w", pady=(8, 0))

        # Mostrar os robots logo ao abrir o ecrã
        self.atualizar()

    # -----------------------------------------------------------------------
    # Construção do ecrã
    # -----------------------------------------------------------------------

    def criar_titulo(self):
        """Cria o título e uma frase a explicar como se usa o ecrã."""
        ttk.Label(self.frame, text="Robots", style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(self.frame,
                  text="Selecione um robot na tabela e escolha uma ação em baixo.",
                  style="Suave.TLabel").pack(anchor="w", pady=(0, 10))

    def criar_formulario(self):
        """Cria a caixa 'Novo robot': escolher o modelo e carregar em Adicionar."""
        caixa = ttk.LabelFrame(self.frame, text="Novo robot", padding=10)
        caixa.pack(fill="x", pady=(0, 10))

        ttk.Label(caixa, text="Modelo:").pack(side="left")

        # Combobox "readonly": só se pode escolher da lista (não se escreve),
        # por isso o modelo é sempre um dos válidos
        self.escolha_modelo = ttk.Combobox(caixa, values=config.MODELOS,
                                           state="readonly", width=20)
        self.escolha_modelo.current(0)   # começa com o 1.º modelo escolhido
        self.escolha_modelo.pack(side="left", padx=8)

        ttk.Button(caixa, text="+ Adicionar", style="Destaque.TButton",
                   command=self.adicionar).pack(side="left")

    def criar_tabela(self):
        """Cria a tabela (Treeview) dos robots, com barra de deslocamento e cores."""
        caixa = ttk.Frame(self.frame)
        caixa.pack(fill="both", expand=True)

        # columns: os nomes internos das colunas; show="headings" esconde a
        # 1.ª coluna vazia que o Treeview tem por defeito
        colunas = ("id", "modelo", "estado", "bateria", "deposito", "localizacao")
        self.tabela = ttk.Treeview(caixa, columns=colunas, show="headings",
                                   selectmode="browse")   # uma linha de cada vez

        # Título que aparece no cabeçalho e largura de cada coluna
        self.tabela.heading("id", text="ID")
        self.tabela.heading("modelo", text="Modelo")
        self.tabela.heading("estado", text="Estado")
        self.tabela.heading("bateria", text="Bateria")
        self.tabela.heading("deposito", text="Depósito")
        self.tabela.heading("localizacao", text="Localização")
        self.tabela.column("id", width=70, anchor="center")
        self.tabela.column("modelo", width=150)
        self.tabela.column("estado", width=170)
        self.tabela.column("bateria", width=100, anchor="center")
        self.tabela.column("deposito", width=100, anchor="center")
        self.tabela.column("localizacao", width=160)

        # Barra de deslocamento, ligada à tabela nos dois sentidos
        barra = ttk.Scrollbar(caixa, orient="vertical", command=self.tabela.yview)
        self.tabela.configure(yscrollcommand=barra.set)
        self.tabela.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")

        # Uma "tag" por estado, com a sua cor de fundo. Cada linha recebe
        # a tag do estado do robot (ver atualizar) e fica com essa cor.
        for estado in estilos.CORES_ESTADO_ROBOT:
            self.tabela.tag_configure(estado, background=estilos.CORES_ESTADO_ROBOT[estado])

    def criar_botoes(self):
        """Cria os botões das ações sobre o robot selecionado."""
        caixa = ttk.Frame(self.frame)
        caixa.pack(fill="x", pady=(10, 0))

        ttk.Button(caixa, text="Carregar", command=self.carregar).pack(side="left", padx=(0, 5))
        ttk.Button(caixa, text="Marcar avaria", command=self.marcar_avaria).pack(side="left", padx=5)
        ttk.Button(caixa, text="Reparar", command=self.reparar).pack(side="left", padx=5)
        # "Remover" e não "Apagar": é um soft delete, o histórico fica na BD
        ttk.Button(caixa, text="Remover", command=self.remover).pack(side="left", padx=5)
        ttk.Button(caixa, text="⟳ Atualizar", command=self.atualizar).pack(side="right")

    # -----------------------------------------------------------------------
    # Mostrar os dados
    # -----------------------------------------------------------------------

    def atualizar(self):
        """
        Volta a ler os robots da BD (através da logica) e redesenha a tabela.
        É chamada ao abrir o ecrã e depois de cada ação, para nunca mostrar
        dados velhos (regra do CLAUDE.md).
        """
        # 1. Apagar as linhas antigas (senão, cada atualização repetia os robots)
        for linha in self.tabela.get_children():
            self.tabela.delete(linha)

        # 2. Uma linha por robot. O iid (identificador da linha) é o id
        #    numérico do robot: é esse que os botões passam à logica.
        for robot in robots.listar_robots():
            # ⚠ ao lado da bateria/depósito quando o robot não pode trabalhar
            # por causa deles (as regras vêm dos métodos da classe Robot)
            bateria = f"{robot.bateria:.0f}%"
            if robot.bateria_utilizavel() == 0:
                bateria += " ⚠"
            deposito = f"{robot.deposito:.0f}%"
            if robot.espaco_deposito() == 0:
                deposito += " ⚠"

            self.tabela.insert(
                "", "end",
                iid=robot.id,
                values=(robot.id_formatado(), robot.modelo, robot.estado,
                        bateria, deposito, robot.localizacao),
                tags=(robot.estado,),   # a tag dá a cor de fundo da linha
            )

    def id_selecionado(self):
        """
        Devolve o id (int) do robot selecionado na tabela.
        Se não houver nenhum selecionado, avisa o utilizador e devolve None.
        """
        selecao = self.tabela.selection()
        if len(selecao) == 0:
            messagebox.showwarning("Nenhum robot selecionado",
                                   "Selecione primeiro um robot na tabela.")
            return None
        # O tkinter devolve o iid como texto ('1'): convertemos para número
        return int(selecao[0])

    def mostrar_mensagem(self, texto):
        """Mostra o resultado da última ação na linha de baixo do ecrã."""
        self.mensagem.config(text=texto)

    # -----------------------------------------------------------------------
    # Ações (cada botão chama um destes métodos)
    # Todas seguem os mesmos passos:
    #   1. ver que robot está selecionado;
    #   2. chamar a função da logica;
    #   3. se a logica recusar (ValueError), mostrar a mensagem dela e parar;
    #   4. se correu bem, atualizar a tabela e escrever a mensagem.
    # -----------------------------------------------------------------------

    def adicionar(self):
        """Cria um robot novo com o modelo escolhido no formulário."""
        modelo = self.escolha_modelo.get()
        try:
            id_novo = robots.adicionar_robot(modelo)
        except ValueError as erro:
            messagebox.showwarning("Não foi possível", str(erro))
            return
        self.atualizar()
        self.mostrar_mensagem(f"Robot R{id_novo:03d} ({modelo}) adicionado.")

    def carregar(self):
        """Carrega a bateria e esvazia o depósito do robot selecionado."""
        id_robot = self.id_selecionado()
        if id_robot is None:
            return
        try:
            robots.carregar_robot(id_robot)
        except ValueError as erro:
            messagebox.showwarning("Não foi possível", str(erro))
            return
        self.atualizar()
        self.mostrar_mensagem(f"Robot R{id_robot:03d} carregado: bateria a 100% e depósito vazio.")

    def marcar_avaria(self):
        """Pede uma descrição (opcional) e marca o robot selecionado como avariado."""
        id_robot = self.id_selecionado()
        if id_robot is None:
            return
        # askstring abre uma pequena caixa para escrever texto.
        # Devolve o texto, ou None se o utilizador carregar em Cancelar.
        descricao = simpledialog.askstring(
            "Marcar avaria",
            "Descreva a avaria (opcional).\n"
            "Se o robot estiver a limpar, a tarefa dele fica 'Falhada'.",
        )
        if descricao is None:
            return            # carregou em Cancelar: não se faz nada
        if descricao.strip() == "":
            descricao = None  # caixa vazia = sem descrição
        try:
            robots.marcar_avaria(id_robot, descricao)
        except ValueError as erro:
            messagebox.showwarning("Não foi possível", str(erro))
            return
        self.atualizar()
        self.mostrar_mensagem(f"Robot R{id_robot:03d} marcado como avariado.")

    def reparar(self):
        """Repara o robot selecionado (fica na Base, cheio, vazio e Estacionado)."""
        id_robot = self.id_selecionado()
        if id_robot is None:
            return
        try:
            robots.reparar_robot(id_robot)
        except ValueError as erro:
            messagebox.showwarning("Não foi possível", str(erro))
            return
        self.atualizar()
        self.mostrar_mensagem(f"Robot R{id_robot:03d} reparado: está na Base, pronto a trabalhar.")

    def remover(self):
        """Pede confirmação e remove o robot selecionado (soft delete)."""
        id_robot = self.id_selecionado()
        if id_robot is None:
            return
        # askyesno devolve True (Sim) ou False (Não)
        confirmou = messagebox.askyesno(
            "Remover robot",
            f"Tem a certeza de que quer remover o robot R{id_robot:03d}?\n"
            "O histórico fica guardado para os relatórios.",
        )
        if not confirmou:
            return
        try:
            robots.remover_robot(id_robot)
        except ValueError as erro:
            messagebox.showwarning("Não foi possível", str(erro))
            return
        self.atualizar()
        self.mostrar_mensagem(f"Robot R{id_robot:03d} removido.")
