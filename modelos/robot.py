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

    def pode_mudar_para(self, novo_estado):
        """
        Devolve True se o robot pode passar do estado atual para novo_estado
        (ver config.TRANSICOES_ROBOT). Um robot removido nunca pode mudar.
        """
        return (
            self.ativo == 1
            and novo_estado in config.TRANSICOES_ROBOT[self.estado]
        )

    def mudar_estado(self, novo_estado):
        """
        Muda o estado do robot, se a transição for permitida
        (ver config.TRANSICOES_ROBOT).

        Lança ValueError (e o estado fica igual) se o robot tiver sido
        removido ou se a transição não for permitida.
        """
        if not self.pode_mudar_para(novo_estado):
            raise ValueError(
                f"Não é possível passar de '{self.estado}' para '{novo_estado}'."
            )

        self.estado = novo_estado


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

    # Transições de estado: um robot novo, para não depender do que o r sofreu acima
    r2 = Robot(2, "Híbrido", "Estacionado", 60, 0, "Base", 1)
    assert r2.pode_mudar_para("A Limpar") is True
    assert r2.pode_mudar_para("A Regressar à Base") is False

    # Mudança permitida: o estado muda
    r2.mudar_estado("A Limpar")
    assert r2.estado == "A Limpar"

    # Mudança proibida: dá ValueError e o estado fica igual.
    # A variável só fica True se o erro acontecer; se não acontecer, o assert falha.
    deu_erro = False
    try:
        r2.mudar_estado("Estacionado")  # A Limpar volta sempre à base primeiro
    except ValueError:
        deu_erro = True
    assert deu_erro, "devia ter dado ValueError"
    assert r2.estado == "A Limpar"

    # Ciclo completo de um robot (decisão da dupla: volta sempre à base)
    for estado in ["A Regressar à Base", "A Carregar", "Estacionado"]:
        r2.mudar_estado(estado)
    assert r2.estado == "Estacionado"

    # Qualquer estado pode passar a Com Avaria, e só sai daí reparado (Estacionado)
    r2.mudar_estado("Com Avaria")
    assert r2.pode_mudar_para("A Limpar") is False
    r2.mudar_estado("Estacionado")

    # Um robot removido nunca pode mudar (responde False, não rebenta)
    r2.ativo = 0
    assert r2.pode_mudar_para("A Limpar") is False

    print("Todos os testes do Robot passaram ✅")
