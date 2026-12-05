"""Session `calibeval` (pain calibration, part 2: ratings only).

The experimenter delivers the shocks MANUALLY (DS8R). The task only shows the pain rating
scale again and again, each followed by a short break on the fixation dot, so the events
file tells when every rating happened. There are more ratings than needed: press Ctrl+C in
the task window when you have enough (preferably during the 1 s fixation break: a rating in
progress is not saved). The events recorded so far are kept.

Run it from the repo root:
    python main.py --subject test --session 01 --tasks calibeval --output ./derivatives/

No Arduino and no scanner are used here (DryRunStimulator, start_sync="none").
"""
from ..tasks.painaudio import PainAudio
from ..shared.response_box import ResponseBox


# ============================== EDIT HERE ==============================

# 1. Response box (same as the real session: keep it identical for the participant)
RESPONSE_BOX = ResponseBox(mode="keyboard", keys={"left": "c", "right": "a"})

# 2. Rating screen (copy of the real session, so the participant sees the same scale)
PAIN_RATING = {
    "question": (
        "Évaluer la douleur ressentie durant les dernières stimulations "
        "\n(0 = aucune douleur; 1 = Plus petite douleur perceptible; 100 = pire douleur imaginable)"
    ),
    "anchors": ("Aucune douleur", "Pire douleur imaginable"),
}
RATING_TEXT_SIZES = {"question": 64, "anchors": 64, "value": 64}

# Same timing as the real task: leave these at the PainAudio defaults, or write them here
# to change them for the calibration only, e.g. rating_timeout=15.0, rating_confirm_delay=15
# (see the PainAudio(...) call below).

# 3. How many rating screens are prepared (Ctrl+C when you have enough) and the break between them
N_RATINGS = 20
BREAK_SECONDS = 1.0

# =======================================================================

INSTRUCTION = "Calibration de la douleur.\nÉvaluez chaque stimulation avec l'échelle."
STEPS = [("rating", PAIN_RATING), ("gap", BREAK_SECONDS)]
DESIGN = [{"condition": "calib"} for _ in range(N_RATINGS)]


def get_tasks(parsed):
    return [
        PainAudio(
            design=DESIGN,
            steps=STEPS,
            response_box=RESPONSE_BOX,
            rating_text_sizes=RATING_TEXT_SIZES,
            start_sync="none",  # no scanner here (the class default is "arduino")
            initial_wait=2,
            final_wait=1,
            instruction=INSTRUCTION,
            name="task-calibeval",
        ),
    ]