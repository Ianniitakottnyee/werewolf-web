from typing import Literal
from pydantic import BaseModel, Field, model_validator

class SimulationConfig(BaseModel):
    roles: list[str] = Field(min_length=11, max_length=11)
    seed: int | None = None
    games: int = Field(default=1, ge=1, le=100_000)
    ai_profile: str = Field(default="adaptive", pattern="^(basic|adaptive|advanced)$")

    @model_validator(mode="after")
    def validate_roles(self):
        from .roles import ROLE_BY_NAME
        unknown = sorted(set(self.roles) - set(ROLE_BY_NAME))
        if unknown:
            raise ValueError(f"Role tidak dikenal: {', '.join(unknown)}")
        if len(set(self.roles)) != len(self.roles):
            raise ValueError("Role tidak boleh duplikat dalam satu permainan.")
        counts = {"good": 0, "evil": 0, "neutral": 0}
        for name in self.roles:
            counts[ROLE_BY_NAME[name].faction] += 1
        if counts != {"good": 6, "evil": 3, "neutral": 2}:
            raise ValueError("Komposisi harus 6 tim baik, 3 tim jahat, dan 2 tim netral.")
        if "Penerawang" not in self.roles or "Sorcerer" not in self.roles:
            raise ValueError("Penerawang dan Sorcerer wajib ada dalam setiap permainan.")
        return self

class SimulationRequest(BaseModel):
    config: SimulationConfig

class RandomGameRequest(BaseModel):
    seed: int | None = None

class ActionRequest(BaseModel):
    actor_id: int
    kind: Literal["information", "physical_damage", "magic_damage", "true_damage", "heal", "protect_physical", "reflect", "revive", "recruit", "redirect", "victim_sacrifice"]
    target_id: int | None = None
    value: float = Field(default=0, ge=0)
    information: str | None = None
    redirect_to: int | None = None

class VoteRequest(BaseModel):
    voter_id: int
    target_id: int | None = None
    choice: Literal["vote", "skip", "abstain", "store"] = "vote"
    use_althea_vote: bool = False

class ResolvePostVoteRequest(BaseModel):
    impostor_target_id: int | None = None

class JudgeRequest(BaseModel):
    judge_id: int
    candidate_ids: list[int] = Field(min_length=2, max_length=4)

class OverrideRequest(BaseModel):
    woman_id: int
    target_id: int

class PenghasutCancelRequest(BaseModel):
    penghasut_id: int


class PenghasutDamageRequest(BaseModel):
    penghasut_id: int
    target_id: int


class AltheaAttachRequest(BaseModel):
    althea_id: int
    host_id: int


class AltheaActivateRequest(BaseModel):
    althea_id: int
