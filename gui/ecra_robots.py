"""
Ecrã dos robots (camada 'gui'): o separador "Robots" da janela principal.

O que tem:
    - cartões com um resumo da frota (total, disponíveis, a trabalhar, avariados);
    - pesquisa por texto e filtro por estado;
    - tabela com os robots, com cores por estado, que se ordena ao clicar
      no cabeçalho de uma coluna;
    - botões para adicionar, remover, marcar avaria, reparar e carregar;
    - janela de detalhes de um robot (duplo clique ou Enter).

Não tem regras de negócio nem SQL: todas as ações chamam funções da camada
'logica' (logica/robots.py). Se a lógica recusar (ValueError), a mensagem
dela aparece numa messagebox. O ecrã nunca decide se uma ação é permitida.
"""

import datetime
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

import config
from gui import estilos
from logica import robots


# Colunas da tabela: (nome interno, título no cabeçalho, largura, alinhamento).
# O nome interno não tem acentos (regra do CLAUDE.md); o título é o que se vê.
# Alinhamento: "w" = esquerda (west), "center" = centro.
COLUNAS_TABELA = [
    ("id",          "ID",          80,  "center"),
    ("modelo",      "Modelo",      160, "w"),
    ("estado",      "Estado",      170, "w"),
    ("bateria",     "Bateria",     110, "center"),
    ("deposito",    "Depósito",    110, "center"),
    ("localizacao", "Localização", 170, "w"),
]

# Opção do filtro de estado que mostra todos os robots
FILTRO_TODOS = "Todos os estados"


class EcraRobots:
    """O separador dos robots: resumo, filtros, tabela e botões das ações."""

    def __init__(self, pai, mensagem_estado):
        """
        Cria o ecrã dos robots e preenche logo a tabela.

        Parâmetros:
            pai: o widget onde o ecrã fica (o Notebook da janela principal)
            mensagem_estado (tk.StringVar): o texto da barra de estado da
                janela principal. Este ecrã muda-o para dizer o que aconteceu
                (ex.: "R001 carregado."), sem precisar de conhecer a janela.
        """
        self.mensagem_estado = mensagem_estado

        # Os robots lidos da BD na última atualização. A pesquisa, o filtro e a
        # ordenação trabalham sobre esta lista, sem voltar a ler a BD a cada tecla.
        self.lista_robots = []

        # Ordenação atual da tabela (muda ao clicar num cabeçalho)
        self.coluna_ordenar = "id"
        self.ordem_inversa = False

        # Variáveis do tkinter ligadas aos widgets dos filtros: quando o
        # utilizador escreve ou escolhe, o valor delas muda sozinho.
        self.texto_pesquisa = tk.StringVar()
        self.filtro_estado = tk.StringVar(value=FILTRO_TODOS)

        # Frame que vai ser o separador do Notebook (a janela principal faz o add)
        self.frame = ttk.Frame(pai, padding=15)

        # Cada parte do ecrã é criada por um método próprio, de cima para baixo
        self.criar_cabecalho()
        self.criar_cartoes()
        self.criar_filtros()
        self.criar_tabela()
        self.criar_legenda()
        self.criar_botoes()

        # Mostrar os robots logo ao abrir o ecrã
        self.atualizar_tabela()

    # -----------------------------------------------------------------------
    # Construção do ecrã (cada método cria uma "faixa" do ecrã)
    # -----------------------------------------------------------------------

    def criar_cabecalho(self):
        """Cria o título do ecrã e uma frase a explicar como se usa."""
        ttk.Label(self.frame, text="Frota de Robots", style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(
            self.frame,
            text="Selecione um robot na tabela para ativar as ações. "
                 "Duplo clique (ou Enter) abre os detalhes. "
                 "Clique num cabeçalho para ordenar.",
            style="Suave.TLabel",
        ).pack(anchor="w", pady=(0, 10))

    def criar_cartoes(self):
        """Cria os 4 cartões do resumo da frota (os números são preenchidos depois)."""
        faixa = ttk.Frame(self.frame)
        faixa.pack(fill="x", pady=(0, 10))

        # Guardamos o Label do número de cada cartão num dicionário,
        # para o atualizar_cartoes() lhes poder mudar o texto mais tarde.
        self.numeros_cartoes = {}
        cartoes = [
            ("total", "Robots ativos"),
            ("disponiveis", "Disponíveis para tarefas"),
            ("a_trabalhar", "A limpar / a regressar"),
            ("avariados", "Com avaria"),
        ]
        for chave, titulo in cartoes:
            cartao = ttk.Frame(faixa, style="Cartao.TFrame", padding=(15, 8))
            # expand=True: os 4 cartões dividem a largura em partes iguais
            cartao.pack(side="left", expand=True, fill="x", padx=5)
            numero = ttk.Label(cartao, text="0", style="CartaoNumero.TLabel")
            numero.pack(anchor="w")
            ttk.Label(cartao, text=titulo, style="CartaoTexto.TLabel").pack(anchor="w")
            self.numeros_cartoes[chave] = numero

    def criar_filtros(self):
        """Cria a caixa de pesquisa, o filtro por estado e o contador de robots."""
        faixa = ttk.Frame(self.frame)
        faixa.pack(fill="x", pady=(0, 8))

        ttk.Label(faixa, text="Pesquisar:").pack(side="left")
        caixa_pesquisa = ttk.Entry(faixa, textvariable=self.texto_pesquisa, width=25)
        caixa_pesquisa.pack(side="left", padx=(5, 15))
        # <KeyRelease> = "largou uma tecla": a tabela filtra enquanto se escreve.
        # O bind passa sempre um 'evento' à função; aqui não precisamos dele,
        # por isso a lambda recebe-o e ignora-o.
        caixa_pesquisa.bind("<KeyRelease>", lambda evento: self.mostrar_robots())

        ttk.Label(faixa, text="Estado:").pack(side="left")
        escolha_estado = ttk.Combobox(
            faixa,
            textvariable=self.filtro_estado,
            values=[FILTRO_TODOS] + config.ESTADOS_ROBOT,
            state="readonly",   # só se pode escolher da lista, não escrever
            width=20,
        )
        escolha_estado.pack(side="left", padx=5)
        escolha_estado.bind("<<ComboboxSelected>>", lambda evento: self.mostrar_robots())

        ttk.Button(faixa, text="Limpar filtros", command=self.limpar_filtros).pack(side="left", padx=5)
        ttk.Button(faixa, text="⟳ Atualizar", command=self.atualizar_tabela).pack(side="left", padx=5)

        # Contador "A mostrar X de Y robots", encostado à direita
        self.contador = ttk.Label(faixa, text="", style="Suave.TLabel")
        self.contador.pack(side="right")

    def criar_tabela(self):
        """Cria a tabela (Treeview) dos robots, com barra de deslocamento e cores."""
        caixa = ttk.Frame(self.frame)
        caixa.pack(expand=True, fill="both")

        nomes_colunas = []
        for nome, _titulo, _largura, _alinhamento in COLUNAS_TABELA:
            nomes_colunas.append(nome)

        # selectmode="browse": só se pode selecionar uma linha de cada vez
        self.tabela = ttk.Treeview(caixa, columns=nomes_colunas, show="headings",
                                   selectmode="browse")

        for nome, titulo, largura, alinhamento in COLUNAS_TABELA:
            # Clicar no cabeçalho ordena por essa coluna. O "c=nome" guarda o
            # nome DESTA coluna na lambda; sem ele, todas as lambdas usariam
            # o valor de 'nome' no fim do ciclo (a última coluna).
            self.tabela.heading(nome, text=titulo,
                                command=lambda c=nome: self.ordenar_por(c))
            self.tabela.column(nome, width=largura, anchor=alinhamento)

        # Barra de deslocamento vertical, ligada à tabela nos dois sentidos:
        # a barra move a tabela (yview) e a tabela atualiza a barra (set).
        barra = ttk.Scrollbar(caixa, orient="vertical", command=self.tabela.yview)
        self.tabela.configure(yscrollcommand=barra.set)
        self.tabela.pack(side="left", expand=True, fill="both")
        barra.pack(side="right", fill="y")

        # Uma "tag" por estado: cada linha recebe a tag do estado do seu robot,
        # e a tag decide a cor de fundo (cores em gui/estilos.py).
        for estado, cor in estilos.CORES_ESTADO_ROBOT.items():
            self.tabela.tag_configure(estado, background=cor)

        # Eventos da tabela
        self.tabela.bind("<<TreeviewSelect>>", lambda evento: self.atualizar_botoes())
        self.tabela.bind("<Double-1>", lambda evento: self.abrir_detalhes())
        self.tabela.bind("<Return>", lambda evento: self.abrir_detalhes())
        # Tecla Delete (Windows) e Backspace (no Mac, a tecla "delete" é esta)
        self.tabela.bind("<Delete>", lambda evento: self.remover())
        self.tabela.bind("<BackSpace>", lambda evento: self.remover())

    def criar_legenda(self):
        """Mostra o significado de cada cor da tabela."""
        faixa = ttk.Frame(self.frame)
        faixa.pack(fill="x", pady=(6, 0))
        ttk.Label(faixa, text="Legenda:", style="Suave.TLabel").pack(side="left")
        for estado, cor in estilos.CORES_ESTADO_ROBOT.items():
            # tk.Label (e não ttk) porque deixa escolher a cor de fundo diretamente
            tk.Label(faixa, text=f" {estado} ", background=cor,
                     font=estilos.LETRA_NORMAL).pack(side="left", padx=3)
        ttk.Label(faixa, text="   ⚠ = bateria crítica ou depósito cheio",
                  style="Suave.TLabel").pack(side="left")

    def criar_botoes(self):
        """Cria os botões das ações. Os que precisam de um robot começam desativados."""
        faixa = ttk.Frame(self.frame)
        faixa.pack(fill="x", pady=(10, 0))

        ttk.Button(faixa, text="+ Adicionar Robot", style="Destaque.TButton",
                   command=self.abrir_janela_adicionar).pack(side="left", padx=(0, 5))

        # "Remover" e não "Apagar": é um soft delete, o robot fica na BD
        self.botao_remover = ttk.Button(faixa, text="Remover", command=self.remover)
        self.botao_avaria = ttk.Button(faixa, text="Marcar Avaria", command=self.marcar_avaria)
        self.botao_reparar = ttk.Button(faixa, text="Reparar", command=self.reparar)
        self.botao_carregar = ttk.Button(faixa, text="Carregar", command=self.carregar)
        self.botao_detalhes = ttk.Button(faixa, text="Detalhes", command=self.abrir_detalhes)

        # Lista dos botões que só fazem sentido com um robot selecionado
        self.botoes_do_robot = [
            self.botao_remover,
            self.botao_avaria,
            self.botao_reparar,
            self.botao_carregar,
            self.botao_detalhes,
        ]
        for botao in self.botoes_do_robot:
            botao.pack(side="left", padx=5)

    # -----------------------------------------------------------------------
    # Mostrar os dados
    # -----------------------------------------------------------------------

    def atualizar_tabela(self):
        """
        Volta a ler os robots da BD (através da logica) e redesenha o ecrã.
        É chamada ao abrir o ecrã e depois de cada ação, para nunca mostrar
        dados velhos (regra do CLAUDE.md).
        """
        try:
            self.lista_robots = robots.listar_robots()
        except Exception as erro:
            # Ex.: a BD ainda não foi criada. Mostramos o erro (nunca o
            # escondemos), e o programa continua aberto.
            messagebox.showerror("Erro ao ler os robots",
                                 f"Não foi possível ler os robots da base de dados.\n\n{erro}",
                                 parent=self.frame)
            self.lista_robots = []

        self.atualizar_cartoes()
        self.mostrar_robots()

    def atualizar_cartoes(self):
        """Conta os robots por situação e mostra os números nos cartões."""
        disponiveis = 0
        a_trabalhar = 0
        avariados = 0
        for robot in self.lista_robots:
            # A regra de "disponível" está na classe Robot, não aqui
            if robot.esta_disponivel():
                disponiveis += 1
            if robot.estado in ("A Limpar", "A Regressar à Base"):
                a_trabalhar += 1
            if robot.estado == "Com Avaria":
                avariados += 1

        self.numeros_cartoes["total"].config(text=str(len(self.lista_robots)))
        self.numeros_cartoes["disponiveis"].config(text=str(disponiveis))
        self.numeros_cartoes["a_trabalhar"].config(text=str(a_trabalhar))
        self.numeros_cartoes["avariados"].config(text=str(avariados))

    def mostrar_robots(self):
        """
        Redesenha a tabela com os robots da self.lista_robots que passam nos
        filtros, pela ordem escolhida. Não lê a BD (isso é o atualizar_tabela).
        """
        # Lembrar qual estava selecionado, para o voltar a selecionar no fim
        selecionado = self.tabela.selection()

        # 1. Apagar as linhas antigas (senão, cada chamada repetia os robots)
        for linha in self.tabela.get_children():
            self.tabela.delete(linha)

        # 2. Escolher os robots a mostrar (pesquisa + filtro de estado)
        visiveis = []
        for robot in self.lista_robots:
            if self.passa_nos_filtros(robot):
                visiveis.append(robot)

        # 3. Ordenar. O key diz ao sort POR QUE valor comparar cada robot.
        visiveis.sort(key=self.valor_para_ordenar, reverse=self.ordem_inversa)

        # 4. Uma linha por robot. O iid é o id NUMÉRICO (escondido): é esse que
        #    os botões passam à logica. O "R001" é só para o utilizador ver.
        for robot in visiveis:
            self.tabela.insert(
                "", "end",
                iid=robot.id,
                values=self.valores_da_linha(robot),
                tags=(robot.estado,),   # a tag dá a cor de fundo da linha
            )

        # 5. Voltar a selecionar o mesmo robot, se ainda estiver na tabela
        if len(selecionado) > 0 and self.tabela.exists(selecionado[0]):
            self.tabela.selection_set(selecionado[0])
            self.tabela.see(selecionado[0])   # deslocar a tabela até ele

        self.atualizar_contador(len(visiveis))
        self.atualizar_setas_ordenacao()
        self.atualizar_botoes()

    def valores_da_linha(self, robot):
        """
        Devolve os textos das colunas de um robot, pela ordem de COLUNAS_TABELA.
        Acrescenta ⚠ quando a bateria está no nível crítico ou o depósito cheio
        (as regras vêm dos métodos da classe Robot).
        """
        bateria = f"{robot.bateria:.0f}%"
        if robot.bateria_utilizavel() == 0:
            bateria += " ⚠"
        deposito = f"{robot.deposito:.0f}%"
        if robot.espaco_deposito() == 0:
            deposito += " ⚠"
        return (
            robot.id_formatado(),
            robot.modelo,
            robot.estado,
            bateria,
            deposito,
            robot.localizacao,
        )

    def passa_nos_filtros(self, robot):
        """Devolve True se o robot deve aparecer com a pesquisa e o filtro atuais."""
        estado_escolhido = self.filtro_estado.get()
        if estado_escolhido != FILTRO_TODOS and robot.estado != estado_escolhido:
            return False

        # Pesquisa sem distinguir maiúsculas: "r001", "híbrido" e "base" funcionam
        texto = self.texto_pesquisa.get().strip().lower()
        if texto == "":
            return True
        onde_procurar = f"{robot.id_formatado()} {robot.modelo} {robot.estado} {robot.localizacao}"
        return texto in onde_procurar.lower()

    def atualizar_contador(self, quantos_visiveis):
        """Mostra quantos robots estão na tabela (ou uma dica, se não houver nenhum)."""
        total = len(self.lista_robots)
        if total == 0:
            self.contador.config(text="Ainda não há robots: carregue em '+ Adicionar Robot'.")
        elif quantos_visiveis == total:
            self.contador.config(text=f"A mostrar os {total} robots")
        else:
            self.contador.config(text=f"A mostrar {quantos_visiveis} de {total} robots")

    def limpar_filtros(self):
        """Apaga a pesquisa e volta a mostrar todos os estados."""
        self.texto_pesquisa.set("")
        self.filtro_estado.set(FILTRO_TODOS)
        self.mostrar_robots()

    # -----------------------------------------------------------------------
    # Ordenação (clicar no cabeçalho de uma coluna)
    # -----------------------------------------------------------------------

    def ordenar_por(self, coluna):
        """
        Ordena a tabela por esta coluna. Clicar outra vez na mesma coluna
        troca entre crescente e decrescente.
        """
        if coluna == self.coluna_ordenar:
            self.ordem_inversa = not self.ordem_inversa
        else:
            self.coluna_ordenar = coluna
            self.ordem_inversa = False
        self.mostrar_robots()

    def valor_para_ordenar(self, robot):
        """
        Devolve o valor do robot pelo qual se ordena a coluna escolhida.
        Usa os valores originais (números), e não os textos da tabela:
        como texto, "9%" ficaria depois de "10%".
        """
        if self.coluna_ordenar == "modelo":
            return robot.modelo
        elif self.coluna_ordenar == "estado":
            return robot.estado
        elif self.coluna_ordenar == "bateria":
            return robot.bateria
        elif self.coluna_ordenar == "deposito":
            return robot.deposito
        elif self.coluna_ordenar == "localizacao":
            return robot.localizacao
        return robot.id

    def atualizar_setas_ordenacao(self):
        """Põe ▲ ou ▼ no cabeçalho da coluna pela qual a tabela está ordenada."""
        for nome, titulo, _largura, _alinhamento in COLUNAS_TABELA:
            if nome == self.coluna_ordenar:
                if self.ordem_inversa:
                    titulo += " ▼"
                else:
                    titulo += " ▲"
            self.tabela.heading(nome, text=titulo)

    # -----------------------------------------------------------------------
    # Seleção e botões
    # -----------------------------------------------------------------------

    def id_selecionado(self):
        """Devolve o id (int) do robot selecionado na tabela, ou None se não houver."""
        selecao = self.tabela.selection()
        if len(selecao) == 0:
            return None
        # O tkinter devolve o iid como texto ('1'): convertemos para número
        return int(selecao[0])

    def atualizar_botoes(self):
        """
        Ativa os botões das ações só quando há um robot selecionado.
        Não decide se a ação é permitida: isso é a logica que diz, e a
        mensagem dela aparece se o utilizador tentar (bom para a demo).
        """
        if self.id_selecionado() is None:
            novo_estado = "disabled"
        else:
            novo_estado = "normal"
        for botao in self.botoes_do_robot:
            botao.config(state=novo_estado)

    def mostrar_mensagem(self, texto):
        """Escreve uma mensagem na barra de estado da janela, com a hora."""
        hora = datetime.datetime.now().strftime("%H:%M:%S")
        self.mensagem_estado.set(f"[{hora}]  {texto}")

    # -----------------------------------------------------------------------
    # Ações (cada botão chama uma destas)
    # -----------------------------------------------------------------------

    def executar_acao(self, acao, mensagem_sucesso):
        """
        Corre uma ação da logica e trata o resultado, igual para todos os botões:
          - correu bem: atualiza o ecrã e escreve a mensagem na barra de estado;
          - a logica recusou (ValueError): mostra a mensagem dela;
          - outro erro qualquer: mostra-o como erro inesperado (nunca o esconde).

        Parâmetros:
            acao: uma função sem argumentos que faz a ação
                  (ex.: lambda: robots.reparar_robot(3))
            mensagem_sucesso (str): o texto para a barra de estado

        Devolve:
            bool: True se a ação correu bem, False se não
        """
        try:
            acao()
        except ValueError as erro:
            messagebox.showwarning("Não foi possível", str(erro), parent=self.frame)
            return False
        except Exception as erro:
            messagebox.showerror("Erro inesperado",
                                 f"Aconteceu um erro inesperado:\n\n{erro}",
                                 parent=self.frame)
            return False

        self.atualizar_tabela()
        self.mostrar_mensagem(mensagem_sucesso)
        return True

    def remover(self):
        """Pede confirmação e remove o robot selecionado (soft delete)."""
        id_robot = self.id_selecionado()
        if id_robot is None:
            return
        nome = f"R{id_robot:03d}"
        confirmou = messagebox.askyesno(
            "Remover robot",
            f"Tem a certeza de que quer remover o robot {nome}?\n\n"
            "Deixa de aparecer na lista, mas o histórico fica guardado "
            "para os relatórios.",
            parent=self.frame,
        )
        if confirmou:
            self.executar_acao(lambda: robots.remover_robot(id_robot),
                               f"Robot {nome} removido.")

    def marcar_avaria(self):
        """Pede uma descrição (opcional) e marca o robot selecionado como avariado."""
        id_robot = self.id_selecionado()
        if id_robot is None:
            return
        nome = f"R{id_robot:03d}"
        descricao = simpledialog.askstring(
            "Marcar avaria",
            f"Descreva a avaria do robot {nome} (opcional):\n"
            "Se estiver a limpar, a tarefa dele fica 'Falhada'.",
            parent=self.frame,
        )
        if descricao is None:
            return   # carregou em Cancelar: não se faz nada
        # Uma caixa vazia (ou só com espaços) quer dizer "sem descrição"
        descricao = descricao.strip()
        if descricao == "":
            descricao = None
        self.executar_acao(lambda: robots.marcar_avaria(id_robot, descricao),
                           f"Robot {nome} marcado como avariado.")

    def reparar(self):
        """Repara o robot selecionado (fica na Base, cheio, vazio e Estacionado)."""
        id_robot = self.id_selecionado()
        if id_robot is None:
            return
        nome = f"R{id_robot:03d}"
        self.executar_acao(lambda: robots.reparar_robot(id_robot),
                           f"Robot {nome} reparado: está na Base, pronto a trabalhar.")

    def carregar(self):
        """Carrega a bateria e esvazia o depósito do robot selecionado."""
        id_robot = self.id_selecionado()
        if id_robot is None:
            return
        nome = f"R{id_robot:03d}"
        self.executar_acao(lambda: robots.carregar_robot(id_robot),
                           f"Robot {nome} carregado: bateria a 100% e depósito vazio.")

    # -----------------------------------------------------------------------
    # Janelas de diálogo (Toplevel = uma janela extra, por cima da principal)
    # -----------------------------------------------------------------------

    def abrir_janela_adicionar(self):
        """Abre uma janela para escolher o modelo e criar um robot novo."""
        janela = tk.Toplevel(self.frame)
        janela.title("Adicionar robot")
        janela.configure(background=estilos.COR_FUNDO)
        janela.resizable(False, False)
        # transient + grab_set: a janela fica por cima da principal e é
        # "modal" (não se pode mexer na principal enquanto esta estiver aberta)
        janela.transient(self.frame.winfo_toplevel())
        janela.grab_set()

        conteudo = ttk.Frame(janela, padding=20)
        conteudo.pack(fill="both", expand=True)

        ttk.Label(conteudo, text="Novo robot", style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(conteudo, text="Modelo:").pack(anchor="w", pady=(10, 2))

        escolha_modelo = ttk.Combobox(conteudo, values=config.MODELOS,
                                      state="readonly", width=28)
        escolha_modelo.current(0)   # começa com o 1.º modelo escolhido
        escolha_modelo.pack(anchor="w")

        # Mostra o que o modelo escolhido sabe fazer (vem do config.COMPATIBILIDADE)
        texto_faz = ttk.Label(conteudo, text="", style="Suave.TLabel")
        texto_faz.pack(anchor="w", pady=(4, 0))
        ttk.Label(
            conteudo,
            text="Começa Estacionado, na Base, com a bateria a 100% e o depósito vazio.",
            style="Suave.TLabel",
        ).pack(anchor="w", pady=(10, 15))

        # Funções definidas DENTRO deste método: conseguem usar as variáveis
        # daqui (janela, escolha_modelo, texto_faz) sem as passar por parâmetro.
        def mostrar_o_que_faz(evento=None):
            modelo = escolha_modelo.get()
            tipos = config.COMPATIBILIDADE[modelo]
            texto_faz.config(text="Faz: " + ", ".join(tipos))

        def confirmar(evento=None):
            modelo = escolha_modelo.get()
            try:
                id_novo = robots.adicionar_robot(modelo)
            except ValueError as erro:
                messagebox.showwarning("Não foi possível", str(erro), parent=janela)
                return
            except Exception as erro:
                messagebox.showerror("Erro inesperado", str(erro), parent=janela)
                return
            janela.destroy()
            self.limpar_filtros()      # para o robot novo aparecer de certeza
            self.atualizar_tabela()
            # Selecionar o robot novo na tabela, para o utilizador o ver logo
            self.tabela.selection_set(str(id_novo))
            self.tabela.see(str(id_novo))
            self.mostrar_mensagem(f"Robot R{id_novo:03d} ({modelo}) adicionado.")

        escolha_modelo.bind("<<ComboboxSelected>>", mostrar_o_que_faz)
        mostrar_o_que_faz()

        botoes = ttk.Frame(conteudo)
        botoes.pack(fill="x")
        ttk.Button(botoes, text="Cancelar", command=janela.destroy).pack(side="right")
        ttk.Button(botoes, text="Adicionar", style="Destaque.TButton",
                   command=confirmar).pack(side="right", padx=5)

        # Atalhos: Enter confirma, Escape cancela
        janela.bind("<Return>", confirmar)
        janela.bind("<Escape>", lambda evento: janela.destroy())
        escolha_modelo.focus_set()

    def abrir_detalhes(self):
        """Abre uma janela com todos os dados do robot selecionado."""
        id_robot = self.id_selecionado()
        if id_robot is None:
            return
        # Ler da BD outra vez (através da logica), para mostrar dados atuais
        try:
            robot = robots.obter_robot(id_robot)
        except ValueError as erro:
            messagebox.showwarning("Não foi possível", str(erro), parent=self.frame)
            return

        janela = tk.Toplevel(self.frame)
        janela.title(f"Robot {robot.id_formatado()}")
        janela.configure(background=estilos.COR_FUNDO)
        janela.resizable(False, False)
        janela.transient(self.frame.winfo_toplevel())

        conteudo = ttk.Frame(janela, padding=20)
        conteudo.pack(fill="both", expand=True)

        ttk.Label(conteudo, text=f"{robot.id_formatado()} · {robot.modelo}",
                  style="Titulo.TLabel").grid(row=0, column=0, columnspan=3,
                                              sticky="w", pady=(0, 10))

        # O que o modelo sabe fazer (o método pode_fazer da classe Robot)
        sabe_fazer = []
        for tipo in config.TIPOS_LIMPEZA:
            if robot.pode_fazer(tipo):
                sabe_fazer.append(tipo)
        if robot.esta_disponivel():
            disponivel = "Sim"
        else:
            disponivel = "Não"

        # Pares (rótulo, valor), mostrados numa grelha (grid) de 2 colunas
        dados = [
            ("Estado:", robot.estado),
            ("Localização:", robot.localizacao),
            ("Tipos de limpeza:", ", ".join(sabe_fazer)),
            ("Disponível para tarefas:", disponivel),
        ]
        linha = 1
        for rotulo, valor in dados:
            ttk.Label(conteudo, text=rotulo, font=estilos.LETRA_NEGRITO).grid(
                row=linha, column=0, sticky="w", pady=3)
            ttk.Label(conteudo, text=valor).grid(
                row=linha, column=1, columnspan=2, sticky="w", padx=(10, 0))
            linha += 1

        # Barras de progresso para a bateria e o depósito (valores de 0 a 100)
        barras = [
            ("Bateria:", robot.bateria, robot.bateria_utilizavel() == 0,
             "abaixo do nível crítico"),
            ("Depósito:", robot.deposito, robot.espaco_deposito() == 0,
             "cheio"),
        ]
        for rotulo, valor, em_alerta, texto_alerta in barras:
            ttk.Label(conteudo, text=rotulo, font=estilos.LETRA_NEGRITO).grid(
                row=linha, column=0, sticky="w", pady=6)
            ttk.Progressbar(conteudo, length=220, maximum=100, value=valor).grid(
                row=linha, column=1, sticky="w", padx=(10, 5))
            texto = f"{valor:.0f}%"
            if em_alerta:
                texto += f"  ⚠ {texto_alerta}"
            ttk.Label(conteudo, text=texto).grid(row=linha, column=2, sticky="w")
            linha += 1

        ttk.Button(conteudo, text="Fechar", command=janela.destroy).grid(
            row=linha, column=0, columnspan=3, pady=(15, 0))
        janela.bind("<Escape>", lambda evento: janela.destroy())
        janela.bind("<Return>", lambda evento: janela.destroy())
        janela.focus_set()
