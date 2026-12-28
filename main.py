"""
Ponto de entrada do programa: Sistema de Gestão de Robots de Limpeza.

Como correr, a partir da raiz do projeto:
    python3 main.py        (no Windows: py main.py)

Faz só três coisas:
    1. prepara a base de dados (cria as tabelas e as divisões, se ainda
       não existirem);
    2. se a BD ainda não tiver robots, cria os dados de exemplo (com
       histórico), para a demo e para os mapas terem conteúdo;
    3. abre a janela principal.
"""

from bd.ligacao import inicializar_bd
from logica.dados_exemplo import criar_dados_exemplo
from gui.janela_principal import JanelaPrincipal


def main():
    """Prepara a BD (e os dados de exemplo, se for preciso) e abre a interface gráfica."""
    # Seguro de chamar sempre: usa CREATE TABLE IF NOT EXISTS e só insere
    # as divisões se a tabela estiver vazia (não duplica nada)
    inicializar_bd()

    # Também é seguro chamar sempre: só cria os dados se a BD não tiver
    # nenhum robot (nunca duplica nem estraga dados reais)
    criar_dados_exemplo()

    janela = JanelaPrincipal()
    janela.correr()   # fica aqui até o utilizador fechar a janela


if __name__ == "__main__":
    main()
