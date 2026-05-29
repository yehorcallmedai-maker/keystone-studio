# Keystone Studio

**Verified AI-assisted software builds. Every project ships with a signed Keystone Report.**

---

## What Keystone Is

Keystone is a one-person studio that builds custom automation tools, scripts, and integrations for independent creators, artists, and startups — and delivers a **Keystone Report** with every project.

The Report is not documentation. It is a signed, auditable record of:
- What was built and what the AI generated vs. what was human-reviewed
- Every acceptance criterion and whether it passed
- Every defect caught during adversarial verification and how it was fixed
- Known limitations — stated honestly, nothing softened
- A personal accountability statement signed by the director

When AI generates code, anyone can ship fast. Keystone ships fast **and proves it works.**

---

## Why This Exists

AI generation is free and instant. The bottleneck has moved to verification, provenance, and trust. Clients can't tell a solid AI-built tool from a fragile one. Keystone solves that by making the verification process as visible as the output.

---

## What Gets Built

- Automation scripts and CLI tools
- Web3 / NFT tooling and metadata pipelines
- API integrations and backend utilities
- Custom agents and workflow automation

If you need something built and need to be able to trust it — that is the work.

---

## The Keystone Report

Every project closes with a signed report containing:

| Section | What it contains |
|---|---|
| Provenance | AI-generated vs. human-edited, line by line |
| Verification summary | Test coverage, tools used, pass/fail results |
| Defects caught | Specific defects found in adversarial review and fixes applied |
| Known limitations | Honest, unsoftened |
| Accountability statement | Signed by Yehor Kaliberda |
| Methodology note | One process improvement identified for the next build |

The format is open. Other developers are welcome to adopt and critique it.

---

## Verified Builds

### Rung 1 — NFT Metadata Compiler + IPFS Pinner
A CLI script that compiles generative AI image CIDs, prompt logs, and audio interview CIDs into ERC-721 compliant JSON metadata and pins it to IPFS via the Pinata API.

- 34 tests, 34 passed
- 2 defects caught in adversarial review before first run (D-1 would have permanently minted broken metadata on-chain)
- [Keystone Report →](Reports/KS-Report-001-NFTMetadataCompiler-2026-05-29.md)

### Rung 2 — `--dry-run` Flag
Added credential-free schema inspection mode to the Rung 1 script. Validates inputs, assembles metadata, prints JSON to stdout, and exits without calling the Pinata API.

- 47 tests total (34 Rung 1 + 13 new), 47 passed
- 0 defects (narrow, well-bounded change — explained in the report)
- [Keystone Report →](Reports/KS-Report-002-DryRunFlag-2026-05-29.md)

---

## The Open Standard

The Keystone Report format lives in [`Standards/KS-Report-Template-v1.md`](Standards/KS-Report-Template-v1.md).

It is a draft open standard for documenting provenance and verification of AI-assisted software. Feedback and critique from the developer community are welcome — the goal is a format rigorous enough to be referenced by professional bodies, not just used internally.

---

## About

Built by **Yehor Kaliberda** — AI Systems Architect based in Aarhus, Denmark.

Also building:
- **CallMed AI** — an autonomous voice receptionist platform for medical clinics ([callmedai.com](https://callmedai.com))
- **Symbiote** — an autonomous multi-agent core for collision-free codebase evolution

Keystone is the verification discipline applied to client work.

---

## Work With Keystone

Currently taking new projects.

Every engagement starts with a formal intake — requirements, acceptance criteria, and a test contract — before any code is written.

**Contact:** yehor@callmedai.com  
**LinkedIn:** [in/yehorkalliberda](https://linkedin.com/in/yehorkalliberda)  
**GitHub:** [yehorcallmedai-maker](https://github.com/yehorcallmedai-maker)
