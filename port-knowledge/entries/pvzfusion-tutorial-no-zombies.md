# PvZ Fusion 4.1: the first wave waits for the fusion tutorial

- Observed on 2026-12-11 on the RG43H Pro with dArkOS, Android ARM64 adapter v3.1 and NextOS loader.
- Adventure 1-1: the lawn responds to the controller, the sun rises, and the enemy counter stays at zero while a fusion instruction is shown in the bottom strip.
- Plant a peashooter on top of the sunflower. Then plant four peashooters on the same square, one on top of another. The game shows the machine-gun pea shooter and releases the invasion.
- On the device, a KMS capture confirmed a zombie entering from the right and the wave bar active after the instructions were completed. To diagnose a similar case, check the tutorial strip and take a capture after performing its last objective.
- The session used `PF2_LOGCAT=1`, an option already supported by `pvzfusion/session.sh`. The original file was restored. Captures and log in `<ports>/pvzfusion/STATUS.md`. The confirmation covers Adventure 1-1.
