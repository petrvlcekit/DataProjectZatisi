import pandas as pd


def normalize_segment(value) -> str:
    if pd.isna(value):
        return ""

    return str(value).strip()


def classify_customer_segment(segment) -> dict:
    normalized = normalize_segment(segment)
    lowered = normalized.lower()

    if lowered == "":
        return {
            "is_club_member": False,
            "club_segment": None,
            "customer_segment_type": "unknown",
            "is_local_prospect": False,
        }

    if "private" in lowered:
        return {
            "is_club_member": False,
            "club_segment": None,
            "customer_segment_type": "private",
            "is_local_prospect": True,
        }

    if "local" in lowered:
        return {
            "is_club_member": False,
            "club_segment": None,
            "customer_segment_type": "local",
            "is_local_prospect": True,
        }

    if lowered in {"ano", "yes", "club_old", "self checked member", "self-checked member"}:
        return {
            "is_club_member": True,
            "club_segment": normalized,
            "customer_segment_type": "club",
            "is_local_prospect": False,
        }

    club_markers = [
        "membership",
        "elite",
        "lover",
        "gold",
        "green",
    ]

    if any(marker in lowered for marker in club_markers):
        return {
            "is_club_member": True,
            "club_segment": normalized,
            "customer_segment_type": "club",
            "is_local_prospect": False,
        }

    return {
        "is_club_member": False,
        "club_segment": None,
        "customer_segment_type": "other_known",
        "is_local_prospect": False,
    }


def choose_best_segment(segments: pd.Series):
    clean = (
        segments
        .dropna()
        .astype(str)
        .str.strip()
    )
    clean = clean[clean != ""]

    if clean.empty:
        return pd.NA

    club_segments = [
        value for value in clean
        if classify_customer_segment(value)["is_club_member"]
    ]

    if club_segments:
        return pd.Series(club_segments).value_counts().idxmax()

    local_or_private = [
        value for value in clean
        if classify_customer_segment(value)["customer_segment_type"] in {"private", "local"}
    ]

    if local_or_private:
        return pd.Series(local_or_private).value_counts().idxmax()

    return clean.value_counts().idxmax()


def choose_best_segment_from_events(events: pd.DataFrame):
    if events.empty or "segment" not in events.columns:
        return pd.NA

    clean = events[["segment", "datum"]].copy()
    clean["segment"] = clean["segment"].astype("string").str.strip()
    clean = clean[clean["segment"].notna() & (clean["segment"] != "")]

    if clean.empty:
        return pd.NA

    clean["datum"] = pd.to_datetime(clean["datum"], errors="coerce")
    clean = clean.sort_values("datum", ascending=False, na_position="last")

    club_segments = clean[
        clean["segment"].apply(lambda value: classify_customer_segment(value)["is_club_member"])
    ]
    if not club_segments.empty:
        return club_segments.iloc[0]["segment"]

    local_or_private = clean[
        clean["segment"].apply(
            lambda value: classify_customer_segment(value)["customer_segment_type"] in {"private", "local"}
        )
    ]
    if not local_or_private.empty:
        return local_or_private["segment"].value_counts().idxmax()

    return clean["segment"].value_counts().idxmax()
