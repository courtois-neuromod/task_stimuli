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
from ..shared.response_box import ResponseBox


# ============================== EDIT HERE ==============================

# 1. Hardware
STIMULATOR = ArduinoDigitimer()

# 2. Run synchronization
START_SYNC = "none" #"arduino"  # "ttl" or "arduino" or None
DUMMY_SYNC = "none"  # "arduino" = wait for the first TTL of the dummy scan (tests the TTL line)

# 3. Response box
RESPONSE_BOX = ResponseBox(
    buttons={"left": 4, "right": 5},
    keys={"left": "c", "right": "a"},
)


# 4. Stimulation timing
TR = fmri.MR_settings["TR"]
STIM_ISI_FN = triangular_isi(4.0, 6.0, 8.0, seed=1)
STIM_COPY_CHANNELS = (1,)

# 5. Trial structure

REINDUCTION = "data/test_audio/re-induction.wav"

# 6 Trial structure
PAIN_RATING = (
    "Évaluer la douleur ressentie durant les dernières stimulations "
    "(0 = aucune douleur; 1 = Plus petite douleur perceptible; 100 = pire douleur imaginable)"
)
RATING_ANCHORS = ("Aucune douleur", "Pire douleur imaginable")

 
STEPS = [
    #("audio", REINDUCTION), #36 sec
    ("gap", 2.0), 
    ("audio", "suggestion"), # 103 sec / 81 sec
    ("gap", 3.0),
    ("audio", "attention"), # 8 sec / 7 sec 
    ("stim", 10), # + ISIs from the STIM_ISI_FN function
    ("gap", 10.0),
    ("rating", PAIN_RATING),
    ("gap", 2.0),
]

# Trial sequence
DESIGN = "data/test_audio/design_short.csv"

# =======================================================================

def _build_real_tasks():
    return [
        PainAudio(
            design=DESIGN,
            steps=STEPS,
            stimulator=STIMULATOR,
            stim_isi_fn=STIM_ISI_FN,
            response_box=RESPONSE_BOX,
            rating_anchors=RATING_ANCHORS,
            start_sync=START_SYNC,
            tr=TR,
            name="task-painaudio",
        ),
    ]
 

DUMMY_AUDIO = [
    "data/test_audio/stimulation_botte.wav",
    "data/test_audio/botte_caoutchouc_10sec_test.wav",
]
DUMMY_LOOPS = 2  # the whole list is played this many times (Ctrl+C skips, Ctrl+Q quits)
DUMMY_GAP = 3.0  # seconds of silence between two files
DUMMY_INSTRUCTION = "Test du son.\nDites-nous si le volume vous convient."

 
def _build_dummy_tasks():
    # one "trial" per file; the step list has no "stim" step: this variant cannot fire a shock
    trials = [
        {"condition": "dummy", "audio_1": path}
        for _ in range(DUMMY_LOOPS)
        for path in DUMMY_AUDIO
    ]
    return [
        PainAudio(
            design=trials,
            steps=[("audio", "audio_1"), ("gap", DUMMY_GAP)],
            stimulator=STIMULATOR,
            response_box=RESPONSE_BOX,
            start_sync=DUMMY_SYNC,
            tr=TR,
            initial_wait=2,
            final_wait=2,
            instruction=DUMMY_INSTRUCTION,
            name="task-dummyaudio",
        ),
    ]
 
 
def get_tasks(parsed):
    if getattr(parsed, "dummy", False):
        print("=" * 60)
        print("DUMMY MODE: audio only, no shock step (task-dummyaudio)")
        print("=" * 60)
        return _build_dummy_tasks()
    return _build_real_tasks()