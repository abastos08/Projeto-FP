"""
Aspeto visual da interface (camada 'gui'): tema, cores e letras.

Está tudo aqui, num só sítio, para todos os ecrãs terem o mesmo aspeto.
Para mudar uma cor (ex.: a dos robots avariados), basta mudar este ficheiro.
"""

from tkinter import ttk

# ---------------------------------------------------------------------------
# Cores (formato "#RRGGBB": vermelho, verde e azul em hexadecimal)
# ---------------------------------------------------------------------------

COR_FUNDO = "#f4f6f8"        # fundo das janelas
COR_PRIMARIA = "#1f6feb"     # azul dos títulos e dos números dos cartões
COR_TEXTO_SUAVE = "#57606a"  # cinzento das legendas e da barra de estado

# Cor de fundo das linhas da tabela, conforme o estado do robot.
# São cores claras, para o texto preto continuar fácil de ler.
CORES_ESTADO_ROBOT = {
    "Estacionado":        "#dafbe1",   # verde: livre, pronto a trabalhar
    "A Limpar":           "#ddf4ff",   # azul: a trabalhar
    "A Regressar à Base": "#fff1e5",   # laranja: a caminho da base
    "A Carregar":         "#fff8c5",   # amarelo: a carregar
    "Com Avaria":         "#ffebe9",   # vermelho: precisa de reparação
}

# ---------------------------------------------------------------------------
# Letras (família, tamanho, estilo)
# ---------------------------------------------------------------------------

LETRA_TITULO = ("Helvetica", 16, "bold")
LETRA_NUMERO_CARTAO = ("Helvetica", 20, "bold")
LETRA_NORMAL = ("Helvetica", 11)
LETRA_NEGRITO = ("Helvetica", 11, "bold")


def aplicar_estilo(janela):
    """
    Aplica o tema e os estilos ttk a toda a aplicação.

    Usamos o tema 'clam' porque é igual em macOS, Windows e Linux (o Ivo usa
    Windows) e porque, ao contrário do tema por defeito do macOS, deixa pintar
    o fundo das linhas da Treeview (as cores por estado).

    Parâmetros:
        janela: a janela principal (tk.Tk)
    """
    janela.configure(background=COR_FUNDO)

    estilo = ttk.Style(janela)
    estilo.theme_use("clam")

    # Estilos base: Frames e Labels com o mesmo fundo da janela
    estilo.configure("TFrame", background=COR_FUNDO)
    estilo.configure("TLabel", background=COR_FUNDO, font=LETRA_NORMAL)
    estilo.configure("TButton", font=LETRA_NORMAL, padding=(10, 5))
    estilo.configure("TNotebook", background=COR_FUNDO)
    estilo.configure("TNotebook.Tab", font=LETRA_NEGRITO, padding=(16, 6))

    # Estilos com nome próprio ("Nome.TTipo"): só os widgets que os pedirem
    # com style="..." ficam assim (ex.: ttk.Label(..., style="Titulo.TLabel")).
    estilo.configure("Titulo.TLabel", font=LETRA_TITULO, foreground=COR_PRIMARIA)
    estilo.configure("Suave.TLabel", foreground=COR_TEXTO_SUAVE)
    estilo.configure("Cartao.TFrame", background="white", relief="solid", borderwidth=1)
    estilo.configure("CartaoTexto.TLabel", background="white", foreground=COR_TEXTO_SUAVE)
    estilo.configure("CartaoNumero.TLabel", background="white",
                     foreground=COR_PRIMARIA, font=LETRA_NUMERO_CARTAO)
    estilo.configure("Barra.TLabel", background="#e6e9ed",
                     foreground=COR_TEXTO_SUAVE, padding=(10, 4))

    # Botão de destaque (a ação principal do ecrã, ex.: "Adicionar")
    estilo.configure("Destaque.TButton", font=LETRA_NEGRITO,
                     background=COR_PRIMARIA, foreground="white")
    # map: muda a cor conforme o estado do botão (rato por cima, desativado)
    estilo.map("Destaque.TButton",
               background=[("disabled", "#9fb7e0"), ("active", "#1858c4")])

    # Tabela: linhas mais altas e cabeçalhos a negrito
    estilo.configure("Treeview", font=LETRA_NORMAL, rowheight=28)
    estilo.configure("Treeview.Heading", font=LETRA_NEGRITO)
