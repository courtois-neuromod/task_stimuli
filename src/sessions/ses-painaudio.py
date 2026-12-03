"""Session `painaudio` (audio -> ISI -> pain -> rating).

Run it from the repo root, with the same flags you used for the audio test:
    python main.py --subject sub-test --session 01 --tasks painaudio --output ./derivatives/

Everything you normally change is in the block below. The PainAudio(...) call
at the end is built when main.py loads this file, so a wrong path or a typo in
the design / steps fails immediately, before any window opens.
"""
from ..shared import fmri
from ..shared.isi import jittered_isi, triangular_isi, fixed_isi
from ..shared.stimulator import DryRunStimulator, ArduinoDigitimer
from ..tasks.painaudio import PainAudio


# ============================== EDIT HERE ==============================

# 1. Hardware
STIMULATOR = ArduinoDigitimer()

# 2. Run synchronization
START_SYNC = "none" #"arduino"  # "ttl" or "arduino" or None

# 3. Stimulation timing
TR = fmri.MR_settings["TR"]
STIM_ISI_FN = triangular_isi(4.0, 6.0, 8.0, seed=1)
STIM_COPY_CHANNELS = (1,)

# 4. Trial structure
PAIN_RATING = "À quel point la douleur était-elle intense?"

REINDUCTION = "data/test_audio/re-induction.wav"

STEPS = [
    #("audio", REINDUCTION), #36 sec
    ("gap", 2.0), 
    ("audio", "suggestion"), # 103 sec / 81 sec
    ("gap", 3.0),
    ("audio", "attention"), # 8 sec / 7 sec 
    ("stim", 10), # + ISIs from the STIM_ISI_FN function
    ("gap", 10.0),
]

# 5. Trial sequence
DESIGN = "data/test_audio/design_short.csv"

# =======================================================================

TASKS = [
    PainAudio(
        design=DESIGN,
        steps=STEPS, # ajouter parametre de run 
        stimulator=STIMULATOR,
        stim_isi_fn=STIM_ISI_FN,
        stim_copy_channels=STIM_COPY_CHANNELS,
        start_sync=START_SYNC,
        tr=TR,
        name="task-painaudio",
    ),
]