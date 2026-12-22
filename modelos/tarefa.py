"""
Classe Tarefa: os dados de uma tarefa de limpeza e as regras que só dependem dela.

Não sabe nada de base de dados nem de interface: só representa uma tarefa.
"""

from dataclasses import dataclass

import config


@dataclass
class Tarefa:
    """Uma tarefa de limpeza (corresponde a uma linha da tabela 'tarefas')."""

    id: int
    tipo: str            # 'Aspiração' ou 'Lavagem'
    id_divisao: int      # id da divisão a limpar (tabela 'divisoes')
    estado: str          # 'Pendente', 'Em Execução', 'Concluída', 'Cancelada', 'Falhada'
    progresso: float     # % já feita, de 0 a 100 (fica guardada se a tarefa for interrompida)
    id_robot: int        # robot que a está a fazer; None quando está Pendente
    data_criacao: str    # datas em texto ISO: "2026-12-15 14:30:00"
    data_inicio: str     # None até a 1.ª sessão começar
    data_fim: str        # None até ficar Concluída
    ativo: int           # 1 = ativa, 0 = removida (soft delete)

    def id_formatado(self):
        """Devolve o id no formato mostrado ao utilizador (ex.: 5 -> 'T005')."""
        return f"T{self.id:03d}"

    def falta(self):
        """
        Devolve a fração da tarefa que ainda falta fazer, entre 0 e 1.
        Ex.: progresso 47.6 -> falta 0.524. É o passo 1 do algoritmo (PLANO.md).
        """
        return (100 - self.progresso) / 100

    def esta_terminada(self):
        """Devolve True se a tarefa está num estado final (já não pode mudar de estado)."""
        return self.estado in config.ESTADOS_FINAIS_TAREFA

    def pode_ser_removida(self):
        """
        Devolve True se a tarefa pode ser removida (soft delete).
        Só não pode se estiver Em Execução, porque há um robot a trabalhar nela.
        As Pendentes e as terminadas podem ser removidas: o histórico (sessões)
        continua guardado na BD para os relatórios.
        """
        return self.estado != "Em Execução"
