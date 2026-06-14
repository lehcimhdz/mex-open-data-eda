"""Spanish narrative summary — short, factual, no editorial."""

from __future__ import annotations


def narrate(profile: dict) -> str:
    rows = profile["shape"]["rows"]
    cols = profile["shape"]["columns"]
    sentences: list[str] = [
        f"El dataset contiene {rows:,} registros y {cols} columnas."
    ]

    numeric_lead = _numeric_lead(profile)
    if numeric_lead:
        sentences.append(numeric_lead)

    cat_lead = _categorical_lead(profile)
    if cat_lead:
        sentences.append(cat_lead)

    corr_lead = _correlation_lead(profile)
    if corr_lead:
        sentences.append(corr_lead)

    return " ".join(sentences).replace(",", " ").replace("  ", " ").strip()


def _numeric_lead(profile: dict) -> str:
    candidates = [
        c for c in profile["columns"]
        if c["type"] == "number" and c.get("numeric")
    ]
    if not candidates:
        return ""
    top = max(candidates, key=lambda c: c["numeric"]["std"])
    n = top["numeric"]
    return (
        f"La variable numérica con mayor variabilidad es {top['name']} "
        f"(σ = {n['std']:.2f}, rango {n['min']:.1f}–{n['max']:.1f})."
    )


def _categorical_lead(profile: dict) -> str:
    cats = [c for c in profile["columns"] if c["type"] in ("string", "categorical") and c["distinct"]]
    if not cats:
        return ""
    top = max(cats, key=lambda c: c["distinct"])
    return f"La categórica con más valores distintos es {top['name']} ({top['distinct']:,})."


def _correlation_lead(profile: dict) -> str:
    correls = profile.get("correlations") or []
    if not correls:
        return ""
    top = correls[0]
    return f"La correlación más fuerte es {top['a']} ↔ {top['b']} (r = {top['r']})."
