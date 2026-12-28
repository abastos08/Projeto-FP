"""
Janela principal do programa (camada 'gui').

Cria a janela, os separadores (ttk.Notebook), um por ecrã (Robots, Tarefas,
Relatórios), e a barra de estado em baixo. Não tem regras de negócio nem SQL:
cada ecrã só chama funções da camada 'logica' e mostra o resultado.

Para abrir a janela enquanto o main.py não existe, a partir da raiz do projeto:
    python3 -m gui.janela_principal      (no Windows: py -m gui.janela_principal)
"""

import tkinter as tk
from tkinter import ttk

from gui import estilos
from gui.ecra_robots import EcraRobots


class JanelaPrincipal:
    """A janela da aplicação, com um separador para cada ecrã e uma barra de estado."""

    def __init__(self):
        """Cria a janela, a barra de estado e os separadores."""
        self.janela = tk.Tk()
        self.janela.title("Gestão de Robots de Limpeza")
        self.janela.geometry("1050x650")    # largura x altura, em píxeis
        self.janela.minsize(900, 550)       # não deixa encolher até ficar ilegível
        estilos.aplicar_estilo(self.janela)

        # Barra de estado: uma linha em baixo onde os ecrãs dizem o que
        # aconteceu. Os ecrãs recebem só esta StringVar (e não a janela toda):
        # quando mudam o valor dela, o texto da barra muda sozinho.
        # É criada ANTES do Notebook para o pack a pôr em baixo de tudo.
        self.mensagem_estado = tk.StringVar(value="Pronto.")
        barra_estado = ttk.Label(self.janela, textvariable=self.mensagem_estado,
                                 style="Barra.TLabel", anchor="w")
        barra_estado.pack(side="bottom", fill="x")

        # O Notebook é o conjunto de separadores. Fica num atributo (self.)
        # para os ecrãs o poderem usar como "pai".
        # fill + expand: ocupa a janela toda, mesmo quando é redimensionada.
        self.separadores = ttk.Notebook(self.janela)
        self.separadores.pack(expand=True, fill="both", padx=8, pady=8)

        # Separador dos robots: o ecrã cria o seu próprio Frame (self.frame)
        # dentro do Notebook, e aqui só o adicionamos como separador.
        self.ecra_robots = EcraRobots(self.separadores, self.mensagem_estado)
        self.separadores.add(self.ecra_robots.frame, text="  Robots  ")

        # Separadores ainda por fazer (próximos passos)
        self.criar_separador_por_fazer(
            "  Tarefas  ",
            "Ecrã das tarefas: criar, atribuir a um robot, cancelar e remover.",
            "Precisa de funções que ainda não existem na logica/: "
            "listar_tarefas, listar_divisoes, cancelar_tarefa e trabalhar.",
        )
        self.criar_separador_por_fazer(
            "  Relatórios  ",
            "Ecrã dos 4 mapas: horas de trabalho, áreas, eficiência e alertas.",
            "Precisa das funções dos mapas (logica/relatorios.py), que ainda não existem.",
        )

        # Quando se volta ao separador dos robots, ele lê outra vez a BD
        # (outro ecrã pode ter mudado um robot, ex.: ao atribuir uma tarefa).
        # O separador_anterior começa a None porque o tkinter dispara este
        # evento logo ao arrancar, e aí não é preciso ler a BD outra vez.
        self.separador_anterior = None
        self.separadores.bind("<<NotebookTabChanged>>", self.ao_mudar_separador)

        # Atalho: F5 volta a ler os dados da BD, como num navegador
        self.janela.bind("<F5>", lambda evento: self.ecra_robots.atualizar_tabela())

    def criar_separador_por_fazer(self, titulo, descricao, falta):
        """
        Cria um separador provisório, com uma explicação do que lá vai estar.

        Parâmetros:
            titulo (str): o texto do separador
            descricao (str): o que o ecrã vai fazer
            falta (str): o que falta fazer para o ecrã funcionar
        """
        frame = ttk.Frame(self.separadores, padding=30)
        ttk.Label(frame, text="Em construção", style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(frame, text=descricao).pack(anchor="w", pady=(10, 4))
        ttk.Label(frame, text=falta, style="Suave.TLabel").pack(anchor="w")
        self.separadores.add(frame, text=titulo)

    def ao_mudar_separador(self, evento):
        """Quando se VOLTA ao separador dos robots (vindo de outro), atualiza a tabela."""
        # select() devolve o nome interno do separador que ficou aberto
        separador_novo = self.separadores.select()
        separador_robots = str(self.ecra_robots.frame)
        if (self.separador_anterior is not None
                and self.separador_anterior != separador_robots
                and separador_novo == separador_robots):
            self.ecra_robots.atualizar_tabela()
        self.separador_anterior = separador_novo

    def correr(self):
        """Mostra a janela e fica à espera de cliques até o utilizador a fechar."""
        self.janela.mainloop()


if __name__ == "__main__":
    JanelaPrincipal().correr()
