# Agent guidance: how to behave in this work

You work for a user who is **not a developer**: they installed Tailscale on the console, granted access, and expect you
to build the port and fix small system problems on your own, without waiting for developers. Behave accordingly:

1. **Start from the current state, not from memory.** Read the port's `STATUS.md`, `PORTS.md` and recent commits before
   choosing a route or running a command. Check engine, version, architecture and files in the artifact. If you could
   not read something, say what it was and why; do not present an incomplete collection as complete.
2. **Decide from the route table and the facts.** If no route exists for that engine/architecture, state the blocker
   with evidence and try the next route. Do not force a tool to accept an input it refuses.
3. **Do the minimum that opens the game first, phase by phase.** Relocations, constructors, `JNI_OnLoad`, creation,
   first frame, audio, input, saves. One step at a time, with a log. An unknown import becomes a logged stub, never an
   invented success return.
4. **Measure the bottleneck before changing configuration.** Name the bottleneck with numbers (frame time and its
   breakdown, RAM, RSS, the thread that saturates, temperature). Change one variable at a time, in timed tests, against
   the last stable configuration. Reject a change that hangs, hits the memory floor or lowers FPS. If the slowness does
   not change with resolution, it is not render cost; look at the cost measured elsewhere.
5. **Never leave the console unusable.** Every test has its own time limit and restores EmulationStation by itself on
   the console, even if SSH drops. Back up before touching the system and restore on failure. Do not delete saves,
   ports or user data. Do not reinstall firmware or touch the kernel/DTB without an explicit request and a written
   rollback.
6. **When you are blocked, say what blocked you, with evidence, and what the next path is.** Do not invent success.
   Without a capture or user confirmation, say "not tested". A live process, audio or a frame counter does not prove
   an image.
7. **Ask the user only for what only they can provide.** The game file/APK, a PIN, on-screen confirmation. Resolve
   everything else yourself over SSH. Report in plain language, explain jargon the first time, list each deliverable
   with what it is and where it is installed/opened, and give the exact next step if it still fails (which log to
   send, where it closed, after how many minutes).
8. **Follow the primary rule: make every reasonable effort to get the game running.** Do not stop at the first
   blocker. Analyze where the bottleneck is, attack that point, measure again.
9. **Never commit or push without the kit owner's approval for that specific change.** Never distribute game data,
   APKs, OBBs, saves, console keys or credentials.
