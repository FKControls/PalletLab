"""PalletLab engine: all pallet, robot and machine calculations run here, on the server."""
from .actions import ActionsMixin
from .codegen import CodegenMixin
from .core import Engine as _Core
from .mech import MechMixin
from .rockwell import RockwellMixin


class Engine(ActionsMixin, RockwellMixin, CodegenMixin, MechMixin, _Core):
    pass


__all__ = ["Engine"]
