---
name: engineering-review
description: Apply a lightweight ECC-inspired plan, verification, review and evidence workflow for risky or cross-module changes.
---
# Engineering review

Original SENSE procedure informed by ECC (https://github.com/affaan-m/ECC). It does not install ECC or execute its hooks.

- Inspect architecture and current tests before changing code. Identify permissions and failure cases.
- Load only skill metadata initially and activate the few relevant skills. Start with a single agent; use a separate reviewer when justified and authorized.
- Add a regression test for the relevant failure. Implement narrowly, run existing and new checks, and review the diff for correctness and unintended effects.
- Record command output, failures and scope. Treat generated model answers as unverified. Never claim that a test in a mock qualifies as a live integration test.
- When reusable experience is warranted, retain evidence and limitations using SENSE's experience registry, rather than inventing confidence from one run.
