# Experimental assignment CI gate

The student authorized these runs for assignment demonstration. The Codex judge requested gpt-6.2-sol at medium reasoning effort. It passed 16/16 structural checks, 11/11 calibration cases and both bias checks, but matched only 13/16 frozen semantic expectations. It has no verified temperature control and does not meet production acceptance criteria.

The workflow explicitly enables experimental assignment evaluation. It still requires the matching eleven-case calibration artifact, including the model, CLI configuration, rubric hash and calibration dataset hash. The override leaves the normal approval check intact. Both runs use the same generator, judge, dataset, rubric, metrics and thresholds. The experimental results directory is separate from historical and validated evidence. Only the generator prompt differs between the two run commits.

The student requested a 25-minute execution budget. A completed regression with exit 1 is required to demonstrate the quality gate. An incomplete run or exit 2 remains an execution failure.
