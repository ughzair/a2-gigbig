# AI usage

| Tool | Used for |
|---|---|
| Claude Code (Claude Sonnet 5.5) | Wrote the code, tests, simulator, synthetic data generator, evaluation runners, web app and the first draft of all documents in this repository, working from the assignment brief. |

## Things it got wrong that were caught

1. Tool errors raised inside an in-memory MCP session were wrapped by the session, so a refused,
   unapproved write was reported as "marketplace unavailable". A unit test failed and the parsing
   was moved outside the session.
2. The claim verifier did not recognize full-width citation brackets from the model and counted
   "I was excited to see your need" as an experience claim. This inflated the unsupported-claim
   rate until the removed sentences were read.

## What the student still has to do

Read the code, run it, and be able to change it. Add here anything you find wrong yourself.
