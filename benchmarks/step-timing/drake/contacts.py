"""Summarize positive force at each finger/object interface during an untimed replay."""


def contact_key(a, b):
    finger, target = (a, b) if "finger_link" in a else (b, a)
    if "finger_link" not in finger or target not in {"lid", "carrot"}:
        return None
    return f"{finger} -> {target}"


def add_forces(history, step, forces):
    for key, value in forces.items():
        if value <= 1e-6:
            continue
        item = history.setdefault(
            key,
            dict(
                first_step=step,
                last_step=step,
                loaded_steps=0,
                max_force_norm_sum_n=0.0,
            ),
        )
        item.update(
            last_step=step,
            loaded_steps=item["loaded_steps"] + 1,
            max_force_norm_sum_n=max(item["max_force_norm_sum_n"], value),
        )
