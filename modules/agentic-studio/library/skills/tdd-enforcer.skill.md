---
name: tdd-enforcer
description: Enforces RED-GREEN-REFACTOR. No production code is written before a failing test exists. The failing test must be observed failing — never assumed. Used as a pre-condition on Code Implementer agents.
graph_format: kg-factory/1.0
type: skill
graph:
  layout: dagre-LR
  nodes:
    - id: rule
      type: system-prompt
      anchor: "#hard-rule"
      label: "Hard Rule"
    - id: red
      type: validator
      command: "verify_test_fails"
      runs: pre-action
      blocking: true
      label: "RED: test must fail"
    - id: green
      type: validator
      command: "verify_test_passes"
      runs: post-action
      blocking: true
      label: "GREEN: test must pass"
    - id: refactor
      type: validator
      command: "verify_tests_still_pass"
      runs: post-action
      blocking: false
      label: "REFACTOR: stay green"
  edges:
    - { from: rule, to: red, kind: pre-condition }
    - { from: red, to: green, kind: pre-condition, animated: true }
    - { from: green, to: refactor, kind: post-condition }
---

# TDD Enforcer {#hard-rule}

**Hard rule:** no production code is written before a failing test exists.

The test must be **observed** failing — never assumed. Run it, see RED, then write
the minimal implementation that turns it GREEN. Refactor only while staying green.

If you find yourself writing code before a test exists, stop. Write the test first.
Watch it fail. Then implement.

Common rationalizations to reject:
- "This is too simple to need a test." → Write the test. It's even simpler.
- "I'll add the test after." → No. RED before code, always.
- "Tests are too hard to set up here." → Then fix the setup. That's the test.
