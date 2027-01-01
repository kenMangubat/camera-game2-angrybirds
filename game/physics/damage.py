"""Collect impact damage during a step and defer removal until it ends."""

from game import settings


def impact_damage(impulse: float) -> float:
    return max(0.0, impulse - settings.DAMAGE_THRESHOLD) * settings.DAMAGE_SCALE


class Damage:
    def __init__(self):
        self.health = {}
        self.pending = set()

    def hit(self, shapes, impulse: float) -> None:
        amount = impact_damage(impulse)
        for shape in shapes:
            if shape in self.health:
                self.hurt(shape, amount)

    def hurt(self, shape, amount: float) -> None:
        self.health[shape] -= amount
        if self.health[shape] <= 0:
            self.pending.add(shape)
