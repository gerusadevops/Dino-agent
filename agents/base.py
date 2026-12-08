"""Contrato común de los agentes que controlan el juego del dinosaurio.

El bucle de `dino.py` llama `reset()` al empezar cada partida y `act(state, reward, done)`
en cada tick.

- `state`: el `GameState` que devuelve `dino_state.read_state()` (o `None` si aún no
  hay juego).
- `reward`: recompensa del último paso (+1 por seguir vivo, -1 al chocar).
- `done`: `True` cuando la partida terminó (el dino chocó); la acción devuelta se ignora
  en ese tick, así que el agente puede usarlo para cerrar la partida.

El valor de retorno es una acción: `JUMP` (saltar), `DUCK` (agacharse) o `NONE`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dino_state import GameState

JUMP = "jump"
DUCK = "duck"
NONE = "none"
ACTIONS = frozenset({JUMP, DUCK, NONE})


class Agent(ABC):
    """Interfaz de un agente que controla el juego."""

    def reset(self) -> None:
        """Se llama al empezar cada partida; por defecto no hay nada que limpiar."""

    @abstractmethod
    def act(self, state: GameState | None, reward: float = 0.0, done: bool = False) -> str:
        """Devuelve la acción a ejecutar en este tick: `jump`, `duck` o `none`."""
