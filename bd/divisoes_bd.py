"""
Acesso à base de dados para a tabela 'divisoes'.

As divisões são predefinidas (inseridas pelo bd/ligacao.py no arranque),
por isso aqui só há funções de LEITURA: listar e obter.

Cada divisão é devolvida como um dicionário {"id", "nome", "area_m2"}:
só tem 3 dados e nenhuma regra própria, por isso uma classe não traria vantagem.

Nenhuma função abre, faz commit nem fecha a ligação: quem chama controla
a transação (ver CLAUDE.md, regra das transações).
"""


def _linha_para_divisao(linha):
    """
    Converte uma linha da tabela 'divisoes' num dicionário.
    O "_" no início indica que é uma função interna deste ficheiro.
    """
    return {
        "id": linha["id"],
        "nome": linha["nome"],
        "area_m2": linha["area_m2"],
    }


def listar_divisoes(ligacao):
    """
    Devolve uma lista com todas as divisões (dicionários), ordenadas por nome.
    Usada, por exemplo, para preencher a Combobox das divisões no ecrã de tarefas.
    """
    cursor = ligacao.execute("SELECT * FROM divisoes ORDER BY nome")
    return [_linha_para_divisao(linha) for linha in cursor.fetchall()]


def obter_divisao(ligacao, id_divisao):
    """
    Devolve a divisão com este id (dicionário), ou None se não existir.
    Útil para validar uma tarefa nova e para obter a área nos cálculos de consumo.
    """
    cursor = ligacao.execute(
        "SELECT * FROM divisoes WHERE id = ?",
        (id_divisao,),  # tuplo com um só valor: a vírgula é obrigatória
    )
    linha = cursor.fetchone()  # uma linha, ou None se não encontrar
    if linha is None:
        return None
    return _linha_para_divisao(linha)
