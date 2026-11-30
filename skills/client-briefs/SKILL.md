---
name: client-briefs
description: How to turn an SBAIC meeting transcript into analysis, a client-facing brief and an HTML brief. Use when writing pre-discovery briefs, discovery analysis, post-meeting briefs, HTML briefs, wrap-up recaps or final reports.
---

# Client briefs

Follow `sbaic-rules` for tone, labels and privacy. Templates live in the workspace under `01_TEMPLATES/` and in each client folder (copied from `_CLIENT_TEMPLATE`).

## Answer these nine questions first
1. What business does the client operate?
2. What workflow or pain point brought them to SBAIC?
3. What tools do they use now?
4. What did they explicitly ask for?
5. What did they implicitly need?
6. What was decided in the meeting?
7. What should the client do before the next meeting?
8. What should SBAIC prepare?
9. What is out of scope for now?

## The loop for one meeting
Work in the meeting folder `01_Meetings/NN_Name/`.

1. **Read the cleaned transcript** in `analysis/transcript_clean_<date>.txt` (made by `sbaic.py file-inbox`). For long transcripts, hand it to the `transcript-analyst` agent and work from its findings.
2. **Analysis** (internal, candid, tied to the transcript): fill `analysis/key_findings.md`, `decisions_made.md`, `risks_and_guardrails.md`, `client_problem_statement.md`, `ba_read.md`. Use Confirmed / Working assumption / To validate.
3. **Senior BA review**: a short read of the meeting and what the brief must carry. If the consultant covered something but did not package it clearly, say that; never say they missed it unless the transcript shows it. The optional self-review goes in `consultant_performance_review.md` and never leaves the folder.
4. **Brief** `brief/brief.md`: executive summary, problem statement, what we discussed, key findings, decisions, recommended direction, proposed workspace, prompt framework, client homework, SBAIC deliverables, next meeting agenda, out of scope, closing note. Lean, warm, no internal critique.
5. **Claim check**: run the `brief-checker` agent on the brief against the transcript. Fix or label every claim it flags.
6. **HTML**: fill `references/brief_template.html` into `brief/<Business>_<Session>_Brief.html`. Keep content identical to the approved brief. Detailed trees and prompt packs go in the collapsible sections. Anchors: Summary, Findings, Decisions, Workspace, Prompts, Homework, Next Meeting.
7. **Rolling state**: copy homework, next agenda and deliverables into `03_Next_Steps/`. Update `00_Client_Profile/` if the meeting changed what we know.

## Quality check before calling a brief done
- [ ] Clear problem statement
- [ ] Decisions listed
- [ ] Homework clear and short
- [ ] SBAIC deliverables clear
- [ ] Next agenda specific
- [ ] Uncertain items labeled
- [ ] Sensitive-data guardrails included where relevant
- [ ] No internal critique, no dashes, no apologies

## Other documents
- **Pre-discovery brief** (internal): `01_TEMPLATES/pre_discovery_brief.md`. Built from the intake survey and public info only; every item is a working assumption. Ends with discovery questions and a 60-minute agenda.
- **Workspace architecture**: `02_Workspace_Architecture/`. Always labeled a draft for validation. Separate raw inputs, AI drafts, reviewed, approved and archive.
- **Prompt pack**: CRAFT (Role, Context, Action, Format, Test), with one annotated client-specific example. CASE, RCA and Socratic prompting where they fit.
- **Wrap-up recap (step 18)** and **final report (step 19)**: `05_Final_Report/`. The report pulls dates, sessions and hours from the ledger, not memory. Remove the internal lessons section before anything is sent.

## Follow-up email after a brief
Short: thank them, one line on the focus, mention the attached brief, ask them to look at homework and the next agenda, close warmly. It goes into `outbox/` for approval, never straight out.
