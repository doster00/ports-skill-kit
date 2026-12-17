# Shared ports knowledge base

Start from the [index](INDEX.md) by symptom, backend or device. Fixed documents: [PORTS.md](PORTS.md) (catalog; update the port's line at the end of each piece of work), [ROUTES.md](ROUTES.md), [DEVICES.md](DEVICES.md), [DEVICE-TESTING.md](DEVICE-TESTING.md). This folder lives in the common workspace, outside the individual projects. Each entry must make sense on its own even if the originating port is offline.

When you finish an experiment, update the state and evidence in the project. Publish to the base if you found an error signature, a discriminating test, a compatibility limit or a fix that may apply to another port. A well-documented negative result also counts. Label hypotheses as such and keep them in the project until you have useful evidence to share.

1. Look for entries covering the same symptom or mechanism. Update the best match when they overlap.
2. Use [ENTRY.template.md](ENTRY.template.md) for a new case. Record verifiable evidence, scope and limitations. What was measured on one driver and hardware combination may change on another.
3. Update `INDEX.md` with one line and put the entry's path in the originating experiment. Use terms that will show up in the next search, such as module, engine, error and symptom.
4. Keep raw logs and game data in the project. Reference the evidence locally or publicly, without credentials, private IPs or assets in the shared documents. If the base is maintained by more than one person or computer, keep this folder under version control in a common repository and sync through Git.

A proven finding becomes a reference. When the same procedure starts repeating across ports, extract it into a common tool. Update the skill only when the finding changes how to decide or how to test.
