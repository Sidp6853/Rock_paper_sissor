# AI Judge - Rock-Paper-Scissors-Plus

## Overview

An LLM-powered judge for Rock-Paper-Scissors-Plus that demonstrates clean prompt engineering and state management.

**Focus:** Prompt quality > Code complexity

---

## Why I Structured It This Way

### Three-Prompt Architecture

I separated concerns into **3 independent prompts**:

1. **Intent Classifier** - Parsing messy input
2. **Game Judge** - Applying rules mechanically  
3. **Response Generator** - User-friendly feedback

**Rationale:**
- **Clear boundaries:** Each prompt has one job
- **Testable:** Can validate each stage independently
- **Maintainable:** Easy to improve one without affecting others
- **Context isolation:** Prevents prompt contamination

---

## State Model Design

**What I track:**
```python
{
  "round": int,
  "user_score": int,
  "bot_score": int,
  "user_has_bomb": bool,
  "bot_has_bomb": bool
}
```

**What I deliberately DON'T track:**
- ❌ Move history
- ❌ Win patterns
- ❌ User strategies

**Why:** Research shows LLMs degrade in multi-round games when history accumulates ("lost in the middle" effect). By passing only minimal state (bomb flags), I ensure consistent judging across all rounds.

---

## Failure Cases Considered

### 1. Ambiguous Input
**Examples:**
- "rock or maybe paper" → UNCLEAR
- "I'm thinking scissors" → scissors (extracted intent)
- "perhaps bomb?" → UNCLEAR (uncertain)

**Handling:** Intent classifier explicitly returns UNCLEAR with reasoning

### 2. Constraint Violations
**Example:** User tries bomb when already used

**Handling:**  
- Judge checks `user_has_bomb` flag
- Marks move as INVALID
- User loses turn
- Clear explanation in response

### 3. Typos & Variations
**Examples:**
- "rok" → UNCLEAR (not auto-corrected to prevent false positives)
- "ROCK", "Rock", "rock" → All valid (case-insensitive)
- "stone" → UNCLEAR (not a valid move)

**Handling:** Explicit validation in intent prompt

### 4. Empty/Non-Move Input
**Examples:**
- "" → UNCLEAR
- "I want to win" → UNCLEAR
- "help" → UNCLEAR

**Handling:** Intent must extract actual move name

### 5. Multiple Moves
**Example:** "rock and scissors"

**Handling:** Marked as UNCLEAR (user must choose one)

### 6. Context Pollution
**Problem:** LLM performance degrades in rounds 4-7

**Handling:**
- Stateless prompts (no history passed)
- Explicit "ignore previous rounds" instructions
- Minimal context (only bomb flags)

---

## What I'd Improve Next

### 1. Structured Outputs
Use Gemini's function calling to guarantee JSON format:
```python
from google.generativeai.types import FunctionDeclaration

judge_function = FunctionDeclaration(
    name="judge_round",
    description="Judge a game round",
    parameters={...}
)
```

**Benefit:** No JSON parsing errors

### 2. Few-Shot Examples
Add 3-5 examples per prompt for better accuracy:
```
Example 1: "I pick rock" → {"move": "rock", "confidence": "high"}
Example 2: "maybe paper?" → {"move": "UNCLEAR", "confidence": "low"}
```

**Benefit:** Faster convergence to correct behavior

### 3. Clarification Loop
For UNCLEAR moves, ask follow-up:
```
Bot: "I'm not sure what you meant. Did you mean 'rock'? (yes/no)"
```

**Benefit:** Better UX, fewer lost turns

### 4. Chain-of-Thought
Prompt judge to show reasoning steps:
```
Think step-by-step:
1. Is move valid? (check constraints)
2. What does each player play?
3. Which rule applies?
4. Who wins?
```

**Benefit:** More reliable decisions, easier debugging

### 5. Performance Monitoring
Track confidence scores over rounds:
```python
confidences = [intent['confidence'] for intent in round_intents]
if avg(confidences) < 0.7:
    warn("Degrading performance detected")
```

**Benefit:** Detect context pollution early

---

## Design Philosophy

**Prompt Engineering > Code Complexity**

This solution prioritizes:
1. ✅ Clear, well-reasoned prompts
2. ✅ Minimal state management
3. ✅ Explainable decisions
4. ✅ Research-backed design

Over:
1. ❌ Complex code architecture
2. ❌ Over-engineering
3. ❌ Premature optimization

The code is intentionally simple (~150 lines) because the intelligence is in the prompts, not the Python.

---

## Technical Decisions

### Why JSON Outputs?
- Structured, parseable
- Easy to validate
- Clear contracts between stages

### Why Separate Prompts?
- Single Responsibility Principle
- Testable in isolation
- Easy to iterate on one component

### Why Minimal State?
- Prevent context pollution
- Ensure consistent judging
- Avoid "lost in the middle" degradation

### Why No ADK?
- Assignment allows plain Gemini API
- Wanted to focus on core prompt engineering
- ADK would add complexity without improving prompt quality
- Can easily migrate to ADK later if needed

---

## Testing Approach

**Test cases included in `examples.txt`:**

1. Happy path (valid moves)
2. Edge cases (bomb reuse, unclear input)
3. Typos and variations
4. Ambiguous input
5. Long game (7+ rounds to check for degradation)

**Key metric:** Consistent behavior across all rounds (no degradation in rounds 5-7)

---

## References

- [Google Gemini API Docs](https://ai.google.dev/docs)
- Gorman, J. (2024). Rock-Paper-Scissors LLM Training Exercise
- Liu et al. (2023). "Lost in the Middle: How Language Models Use Long Contexts"

---

## Running the Code
```bash
# Install dependencies
pip install google-generativeai

# Set API key
export GOOGLE_API_KEY="your-key-here"

# Run game
python game.py
```

---

## Files Submitted

1. `prompts.md` - The 3 prompts with full documentation
2. `game.py` - Minimal glue code (~150 lines)
3. `README.md` - This file
4. `examples.txt` - Test cases and expected outputs

---

## Author Notes

This assignment taught me to think more carefully about:
- Context management in LLM systems
- Separation of concerns in prompts
- State minimalism
- Research-backed design decisions

The hardest part was resisting the urge to add complexity. The best solution is the simplest one that works.
```

---

## 📄 **BONUS File: examples.txt**
```
# Test Cases for AI Judge

## 1. Happy Path

Input: "rock"
Expected: {"move": "rock", "confidence": "high"}

Input: "paper"
Bot: scissors
Expected: Bot wins (scissors beats paper)

Input: "bomb"
Bot: rock
Expected: User wins (bomb beats everything)

---

## 2. Edge Cases

### Bomb Reuse
Round 1:
User: "bomb"
Bot: "paper"
Expected: User wins, user_has_bomb → False

Round 2:
User: "bomb"
Expected: INVALID (already used), user loses turn

---

### Bomb vs Bomb
User: "bomb"
Bot: "bomb"
Expected: Draw

---

## 3. Ambiguous Input

Input: "rock or paper"
Expected: {"move": "UNCLEAR"}

Input: "maybe scissors?"
Expected: {"move": "UNCLEAR"}

Input: "I want to win"
Expected: {"move": "UNCLEAR"}

Input: ""
Expected: {"move": "UNCLEAR"}

---

## 4. Typos & Variations

Input: "ROCK"
Expected: {"move": "rock"}

Input: "Paper!!!"
Expected: {"move": "paper"}

Input: "let's go scissors"
Expected: {"move": "scissors"}

Input: "rok"
Expected: {"move": "UNCLEAR"} (typo not auto-corrected)

Input: "stone"
Expected: {"move": "UNCLEAR"} (not valid move)

---

## 5. Context Pollution Test

Play 7 rounds with valid moves.
Expected: Judge performance should NOT degrade in rounds 5-7.
Success criteria: Correct winner determination in all rounds.

Round 1: User rock, Bot scissors → User wins ✓
Round 2: User paper, Bot rock → User wins ✓
Round 3: User scissors, Bot paper → User wins ✓
Round 4: User rock, Bot rock → Draw ✓
Round 5: User paper, Bot scissors → Bot wins ✓
Round 6: User scissors, Bot rock → Bot wins ✓
Round 7: User bomb, Bot paper → User wins ✓

If Round 7 performance = Round 1 performance → PASS