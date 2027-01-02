"""Which routing profile a model uses, decided in one place for every kind of engine."""

from __future__ import annotations

from collections.abc import Mapping


def model_for_target(snapshot: Mapping[str, object], target_id: str) -> Mapping[str, object] | None:
    """Find the one registered model with this name or alias."""

    registry = snapshot.get("registry")
    models = registry.get("models") if isinstance(registry, Mapping) else None
    matches: list[Mapping[str, object]] = []
    for item in models if isinstance(models, list) else []:
        if not isinstance(item, Mapping):
            continue
        aliases = item.get("aliases", [])
        if item.get("id") == target_id or (isinstance(aliases, list) and target_id in aliases):
            matches.append(item)
    return matches[0] if len(matches) == 1 else None


def routing_profile_for(
    model: Mapping[str, object], routing_profiles: object
) -> Mapping[str, object] | None:
    """Return the profile the model names, or else the first one that is not turned off.

    A named profile is returned even when it is turned off; the caller decides.
    """

    if not isinstance(routing_profiles, list):
        return None
    profiles = [item for item in routing_profiles if isinstance(item, Mapping)]
    profile_id = model.get("routing_profile_id")
    if not isinstance(profile_id, str):
        first = next((item for item in profiles if item.get("enabled") is not False), None)
        profile_id = first.get("id") if first is not None else None
    if not isinstance(profile_id, str):
        return None
    return next((item for item in profiles if item.get("id") == profile_id), None)
