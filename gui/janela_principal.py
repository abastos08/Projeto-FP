"""
Janela principal do programa (camada 'gui').

Cria a janela e os separadores (ttk.Notebook), um por ecrã:
Robots, Tarefas e Relatórios. Não tem regras de negócio nem SQL.

Ao abrir, avisa dos robots que precisam de atenção (notificações).

Abre-se a partir do main.py:  python3 main.py   (no Windows: py main.py)
"""

import tkinter as tk
from tkinter import ttk, messagebox

from gui import estilos
from gui.ecra_robots import EcraRobots
from gui.ecra_tarefas import EcraTarefas
from gui.ecra_relatorios import EcraRelatorios
from logica import robots


class JanelaPrincipal:
    """A janela da aplicação, com um separador para cada ecrã."""

    def __init__(self):
        """Cria a janela, aplica os estilos e cria os separadores."""
        self.janela = tk.Tk()
        self.janela.title("Gestão de Robots de Limpeza")
        self.janela.geometry("1100x650")    # largura x altura, em píxeis
        self.janela.minsize(950, 550)       # não deixa encolher até ficar ilegível
        estilos.aplicar_estilo(self.janela)

        # Se acontecer um erro que NÃO é um ValueError (ex.: um problema na BD),
        # o tkinter chama este método em vez de só escrever no terminal.
        # Assim o erro nunca fica escondido e o programa não fecha.
        self.janela.report_callback_exception = self.mostrar_erro_inesperado

        # O Notebook é o conjunto de separadores. Os ecrãs usam-no como "pai".
        # fill + expand: ocupa a janela toda, mesmo quando é redimensionada.
        self.separadores = ttk.Notebook(self.janela)
        self.separadores.pack(fill="both", expand=True, padx=8, pady=8)

        # Cada ecrã cria o seu Frame (self.frame); aqui só o pomos num separador
        self.ecra_robots = EcraRobots(self.separadores)
        self.separadores.add(self.ecra_robots.frame, text="  Robots  ")

        self.ecra_tarefas = EcraTarefas(self.separadores)
        self.separadores.add(self.ecra_tarefas.frame, text="  Tarefas  ")

        self.ecra_relatorios = EcraRelatorios(self.separadores)
        self.separadores.add(self.ecra_relatorios.frame, text="  Relatórios  ")

        # Ao mudar de separador, os ecrãs voltam a ler a BD: uma ação num ecrã
        # pode ter mudado o outro (ex.: atribuir uma tarefa muda o robot).
        self.separadores.bind("<<NotebookTabChanged>>", self.ao_mudar_separador)

        # Notificações (valorização): meio segundo depois de a janela abrir,
        # avisa dos robots que precisam de atenção. O after(ms, método) espera
        # e só depois chama o método; assim o aviso aparece por cima da
        # janela já desenhada (e não antes de ela aparecer).
        self.janela.after(500, self.mostrar_avisos)

    def ao_mudar_separador(self, evento):
        """
        Atualiza os três ecrãs sempre que se muda de separador.
        (O 'evento' é passado pelo tkinter; aqui não precisamos dele.)
        """
        self.ecra_robots.atualizar()
        self.ecra_tarefas.atualizar()
        # Os mapas mostram o trabalho acabado de fazer. avisar=False: com uma data
        # mal escrita, o aviso só aparece quando se carrega num botão do ecrã
        self.ecra_relatorios.atualizar(avisar=False)

    def mostrar_avisos(self):
        """
        Mostra numa messagebox os avisos sobre os robots (avarias, bateria
        fraca, depósito cheio e manutenção). Se estiver tudo bem, não mostra nada.
        """
        avisos = robots.listar_avisos()
        if len(avisos) == 0:
            return
        texto = "Estes robots precisam de atenção:\n"
        for aviso in avisos:
            texto = texto + "\n• " + aviso
        messagebox.showwarning("Avisos", texto)

    def mostrar_erro_inesperado(self, tipo, erro, rasto):
        """
        Mostra numa messagebox um erro inesperado num botão.
        O tkinter chama-a com 3 dados sobre o erro: o tipo, o erro em si
        e o 'rasto' (onde aconteceu). Mostramos o tipo e a mensagem.
        """
        messagebox.showerror("Erro inesperado",
                             f"Aconteceu um erro inesperado:\n\n{tipo.__name__}: {erro}")

    def correr(self):
        """Mostra a janela e fica à espera de cliques até o utilizador a fechar."""
        self.janela.mainloop()
