"""
Aspeto visual da interface (camada 'gui'): cores, letras e estilos ttk.

Está tudo aqui, num só sítio, para todos os ecrãs terem o mesmo aspeto.
Para mudar uma cor (ex.: a dos robots avariados), basta mudar este ficheiro.
"""

from tkinter import ttk

# ---------------------------------------------------------------------------
# Cores (formato "#RRGGBB": vermelho, verde e azul em hexadecimal)
# ---------------------------------------------------------------------------

COR_FUNDO = "#f4f6f8"        # fundo das janelas
COR_PRIMARIA = "#1f6feb"     # azul dos títulos e do botão principal
COR_TEXTO_SUAVE = "#57606a"  # cinzento das explicações e das mensagens

# Cor de fundo das linhas da tabela dos robots, conforme o estado.
# São cores claras, para o texto preto continuar fácil de ler.
CORES_ESTADO_ROBOT = {
    "Estacionado":        "#dafbe1",   # verde: livre, pronto a trabalhar
    "A Limpar":           "#ddf4ff",   # azul: a trabalhar
    "A Regressar à Base": "#fff1e5",   # laranja: a caminho da base
    "A Carregar":         "#fff8c5",   # amarelo: a carregar
    "Com Avaria":         "#ffebe9",   # vermelho: precisa de reparação
}

# O mesmo para a tabela das tarefas
CORES_ESTADO_TAREFA = {
    "Pendente":    "#fff8c5",   # amarelo: à espera de um robot
    "Em Execução": "#ddf4ff",   # azul: a ser feita
    "Concluída":   "#dafbe1",   # verde: feita
    "Cancelada":   "#eaeef2",   # cinzento: já não interessa
    "Falhada":     "#ffebe9",   # vermelho: o robot avariou
}

# Relatórios: linhas que pedem atenção (ex.: divisão por limpar há muito tempo)
# e linhas de resumo (ex.: o total de alertas de cada robot)
COR_ATENCAO = "#ffebe9"        # vermelho claro
COR_LINHA_RESUMO = "#eaeef2"   # cinzento claro

# ---------------------------------------------------------------------------
# Letras (família, tamanho, estilo)
# ---------------------------------------------------------------------------

LETRA_TITULO = ("Helvetica", 16, "bold")
LETRA_NORMAL = ("Helvetica", 11)
LETRA_NEGRITO = ("Helvetica", 11, "bold")


def aplicar_estilo(janela):
    """
    Aplica as cores e as letras a toda a aplicação. É chamada uma vez,
    pela janela principal, antes de se criarem os ecrãs.

    Usamos o tema 'clam' porque fica igual em macOS e Windows (o Ivo usa
    Windows) e porque, ao contrário do tema do macOS, deixa pintar o
    fundo das linhas da tabela (as cores por estado).

    Parâmetros:
        janela: a janela principal (tk.Tk)
    """
    janela.configure(background=COR_FUNDO)

    estilo = ttk.Style(janela)
    estilo.theme_use("clam")

    # Estilos base: valem para TODOS os widgets desse tipo
    estilo.configure("TFrame", background=COR_FUNDO)
    estilo.configure("TLabel", background=COR_FUNDO, font=LETRA_NORMAL)
    estilo.configure("TButton", font=LETRA_NORMAL, padding=(10, 5))
    estilo.configure("TNotebook", background=COR_FUNDO)
    estilo.configure("TNotebook.Tab", font=LETRA_NEGRITO, padding=(16, 6))
    estilo.configure("TLabelframe", background=COR_FUNDO)
    estilo.configure("TLabelframe.Label", background=COR_FUNDO,
                     font=LETRA_NEGRITO, foreground=COR_PRIMARIA)

    # Estilos com nome próprio ("Nome.TTipo"): só os widgets que os pedirem
    # com style="..." ficam assim. Ex.: ttk.Label(..., style="Titulo.TLabel")
    estilo.configure("Titulo.TLabel", font=LETRA_TITULO, foreground=COR_PRIMARIA)
    estilo.configure("Suave.TLabel", foreground=COR_TEXTO_SUAVE)

    # Botão de destaque (a ação principal de cada ecrã): azul com letra branca
    estilo.configure("Destaque.TButton", font=LETRA_NEGRITO,
                     background=COR_PRIMARIA, foreground="white")
    # map: cor diferente quando o rato está por cima do botão ("active")
    estilo.map("Destaque.TButton", background=[("active", "#1858c4")])

    # Tabelas: linhas mais altas (mais fáceis de ler) e cabeçalhos a negrito
    estilo.configure("Treeview", font=LETRA_NORMAL, rowheight=28)
    estilo.configure("Treeview.Heading", font=LETRA_NEGRITO)
