"""
Ponto de entrada do programa: Sistema de Gestão de Robots de Limpeza.

Como correr, a partir da raiz do projeto:
    python3 main.py        (no Windows: py main.py)

Faz só duas coisas:
    1. prepara a base de dados (cria as tabelas e as divisões, se ainda
       não existirem);
    2. abre a janela principal.
"""

from bd.ligacao import inicializar_bd
from gui.janela_principal import JanelaPrincipal


def main():
    """Prepara a BD e abre a interface gráfica."""
    # Seguro de chamar sempre: usa CREATE TABLE IF NOT EXISTS e só insere
    # as divisões se a tabela estiver vazia (não duplica nada)
    inicializar_bd()

    janela = JanelaPrincipal()
    janela.correr()   # fica aqui até o utilizador fechar a janela


if __name__ == "__main__":
    main()
