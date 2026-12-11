"""
Classe Robot: os dados de um robot de limpeza e as regras que só dependem dele.

Não sabe nada de base de dados nem de interface: só representa um robot.
"""

from dataclasses import dataclass

import config


@dataclass
class Robot:
    """Um robot de limpeza (corresponde a uma linha da tabela 'robots')."""

    id: int
    modelo: str
    estado: str
    bateria: float       # % de 0 a 100
    deposito: float      # % de enchimento, de 0 a 100
    localizacao: str     # nome de uma divisão ou "Base"
    ativo: int           # 1 = ativo, 0 = removido (soft delete)

    def id_formatado(self):
        """Devolve o id no formato mostrado ao utilizador (ex.: 1 -> 'R001')."""
        return f"R{self.id:03d}"

    def pode_fazer(self, tipo_limpeza):
        """Devolve True se o modelo deste robot consegue fazer este tipo de limpeza."""
        # Verifica no config se o modelo do robot está autorizado a fazer este tipo de limpeza
        return tipo_limpeza in config.COMPATIBILIDADE[self.modelo]

    def bateria_utilizavel(self):
        """Bateria que o robot pode gastar antes de chegar ao nível crítico (nunca negativa)."""
        # O max(0, ...) impede valores negativos: se a conta der negativa, assume 0
        return max(0, self.bateria - config.BATERIA_CRITICA)

    def espaco_deposito(self):
        """Espaço livre no depósito antes de ficar cheio (nunca negativo)."""
        # O max(0, ...) impede valores negativos: se a conta der negativa, assume 0
        return max(0, config.DEPOSITO_CHEIO - self.deposito)

    def esta_disponivel(self):
        """
        Devolve True se o robot pode receber uma tarefa nova:
        está ativo, Estacionado, com bateria acima da crítica e com espaço no depósito.
        """
        return (
            self.ativo == 1
            and self.estado == "Estacionado"
            and self.bateria_utilizavel() > 0
            and self.espaco_deposito() > 0
        )


# Testes rápidos, sem BD: python3 -m modelos.robot
if __name__ == "__main__":
    r = Robot(1, "Aspirador", "Estacionado", 60, 0, "Base", 1)
    assert r.id_formatado() == "R001"
    assert r.pode_fazer("Aspiração") is True
    assert r.pode_fazer("Lavagem") is False
    assert r.bateria_utilizavel() == 40
    assert r.espaco_deposito() == 100
    assert r.esta_disponivel() is True

    # Bateria abaixo da crítica: a utilizável nunca é negativa e o robot não fica disponível
    r.bateria = 15
    assert r.bateria_utilizavel() == 0
    assert r.esta_disponivel() is False

    # Um robot avariado não está disponível
    r.bateria = 60
    r.estado = "Com Avaria"
    assert r.esta_disponivel() is False

    # Um robot removido (soft delete) não está disponível
    r.estado = "Estacionado"
    r.ativo = 0
    assert r.esta_disponivel() is False

    print("Todos os testes do Robot passaram ✅")
