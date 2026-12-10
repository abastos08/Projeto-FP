"""
Ligação à base de dados SQLite e criação das tabelas.

Funções principais:
    obter_ligacao()   -> abre a BD, pronta a usar
    inicializar_bd()  -> cria as tabelas e insere as divisões iniciais
"""

import sqlite3

import config


def obter_ligacao():
    """
    Abre uma ligação à base de dados e devolve-a.

    - Liga as chaves estrangeiras, que no SQLite vêm DESLIGADAS por defeito
      e têm de ser ativadas em cada ligação.
    - Usa sqlite3.Row para podermos aceder às colunas pelo nome:
      linha["bateria"] em vez de linha[4].
    """
    ligacao = sqlite3.connect(config.CAMINHO_BD)
    ligacao.execute("PRAGMA foreign_keys = ON")
    ligacao.row_factory = sqlite3.Row
    return ligacao


def criar_tabelas(ligacao):
    """
    Cria as 5 tabelas do sistema, se ainda não existirem.

    Robots e tarefas nunca são apagados: "remover" marca ativo = 0
    (soft delete). Assim, o histórico (sessões e alertas) continua
    válido para os relatórios.

    Os valores de texto (modelos, estados, tipos) são validados na camada
    'logica', com as listas do config.py. Aqui só garantimos as regras que
    nunca podem ser quebradas: campos obrigatórios, intervalos de 0 a 100
    e ligações entre tabelas (chaves estrangeiras).
    """
    # executescript permite correr várias instruções SQL de uma vez
    ligacao.executescript("""
        CREATE TABLE IF NOT EXISTS divisoes (
            id       INTEGER PRIMARY KEY,
            nome     TEXT    NOT NULL UNIQUE,
            area_m2  REAL    NOT NULL CHECK (area_m2 > 0)
        );

        CREATE TABLE IF NOT EXISTS robots (
            id           INTEGER PRIMARY KEY,
            modelo       TEXT NOT NULL,
            estado       TEXT NOT NULL DEFAULT 'Estacionado',
            bateria      REAL NOT NULL DEFAULT 100 CHECK (bateria  BETWEEN 0 AND 100),
            deposito     REAL NOT NULL DEFAULT 0   CHECK (deposito BETWEEN 0 AND 100),
            localizacao  TEXT NOT NULL DEFAULT 'Base',
            ativo        INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1))  -- 0 = removido
        );

        CREATE TABLE IF NOT EXISTS tarefas (
            id            INTEGER PRIMARY KEY,
            tipo          TEXT    NOT NULL,
            id_divisao    INTEGER NOT NULL REFERENCES divisoes(id),
            estado        TEXT    NOT NULL DEFAULT 'Pendente',
            progresso     REAL    NOT NULL DEFAULT 0 CHECK (progresso BETWEEN 0 AND 100),
            id_robot      INTEGER REFERENCES robots(id),   -- robot atual (NULL se Pendente)
            data_criacao  TEXT    NOT NULL,
            data_inicio   TEXT,                            -- início da 1.ª sessão
            data_fim      TEXT,                            -- preenchida quando Concluída
            ativo         INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1))  -- 0 = removida
        );

        -- Cada "bocado" de trabalho de um robot numa tarefa
        CREATE TABLE IF NOT EXISTS sessoes (
            id                 INTEGER PRIMARY KEY,
            id_tarefa          INTEGER NOT NULL REFERENCES tarefas(id),
            id_robot           INTEGER NOT NULL REFERENCES robots(id),
            inicio             TEXT    NOT NULL,
            fim                TEXT    NOT NULL,
            percentagem_feita  REAL    NOT NULL CHECK (percentagem_feita BETWEEN 0 AND 100)
        );

        CREATE TABLE IF NOT EXISTS alertas (
            id         INTEGER PRIMARY KEY,
            id_robot   INTEGER NOT NULL REFERENCES robots(id),
            tipo       TEXT    NOT NULL,   -- 'Bateria fraca', 'Depósito cheio', 'Avaria'
            data_hora  TEXT    NOT NULL,
            descricao  TEXT
        );
    """)


def inserir_divisoes_iniciais(ligacao):
    """
    Insere as divisões predefinidas (config.DIVISOES_INICIAIS),
    mas só se a tabela ainda estiver vazia, para não as duplicar
    sempre que o programa arranca.
    """
    total = ligacao.execute("SELECT COUNT(*) FROM divisoes").fetchone()[0]

    if total == 0:
        # executemany corre o mesmo INSERT para cada tuplo da lista
        ligacao.executemany(
            "INSERT INTO divisoes (nome, area_m2) VALUES (?, ?)",
            config.DIVISOES_INICIAIS,
        )


def inicializar_bd():
    """
    Prepara a base de dados para usar: cria as tabelas e as divisões iniciais.
    É seguro chamar esta função sempre que o programa arranca.
    """
    ligacao = obter_ligacao()
    criar_tabelas(ligacao)
    inserir_divisoes_iniciais(ligacao)
    ligacao.commit()
    ligacao.close()


# Teste rápido: python3 -m bd.ligacao (correr a partir da raiz do projeto)
if __name__ == "__main__":
    inicializar_bd()

    ligacao = obter_ligacao()
    print("Divisões na BD:")
    for divisao in ligacao.execute("SELECT id, nome, area_m2 FROM divisoes"):
        print(f"  {divisao['id']}. {divisao['nome']:<18} {divisao['area_m2']:>5} m²")
    ligacao.close()
