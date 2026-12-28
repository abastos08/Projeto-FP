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

    def carregar_e_esvaziar(self):
        """
        Leva o robot à base, carrega a bateria e esvazia o depósito
        (decisão da dupla, ver PLANO.md). Na nossa simulação isto é
        instantâneo, por isso o robot faz o caminho todo de uma vez:
            (Estacionado ou A Regressar à Base) -> A Carregar -> Estacionado

        Serve para o botão "Carregar" da GUI (robot Estacionado) e para o
        trabalhar(), quando o robot pára a meio com a bateria crítica ou o
        depósito cheio (robot A Regressar à Base).
        Se o robot já estiver 'A Carregar', salta o primeiro passo.

        Lança ValueError (e o robot fica igual) se o robot tiver sido
        removido ou se não puder ir carregar (ex.: 'A Limpar', 'Com Avaria').
        """
        # 1. Validar TUDO antes de mexer em qualquer valor: se falhar, o robot
        #    fica como estava.
        #    O ativo é verificado à parte porque o if de baixo salta a validação
        #    quando o robot já está 'A Carregar' (e aí o removido passava).
        if self.ativo != 1:
            raise ValueError(
                f"O robot {self.id_formatado()} foi removido e não pode ir carregar."
            )
        # Máquina de estados (config.TRANSICOES_ROBOT). Um robot já
        # 'A Carregar' não precisa de passar para 'A Carregar'.
        if self.estado != "A Carregar":
            if not self.pode_mudar_para("A Carregar"):
                raise ValueError(
                    f"O robot {self.id_formatado()} não pode ir carregar "
                    f"(estado: '{self.estado}')."
                )
            self.mudar_estado("A Carregar")

        # 2. Na base: bateria cheia e depósito vazio
        self.localizacao = config.LOCAL_BASE
        self.bateria = config.BATERIA_MAXIMA
        self.deposito = config.DEPOSITO_VAZIO

        # 3. Pronto a receber tarefas ('A Carregar -> Estacionado' é sempre permitido)
        self.mudar_estado("Estacionado")
