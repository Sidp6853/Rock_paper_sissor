# AI Judge Prompts - Rock-Paper-Scissors-Plus

## Architecture Overview

I designed **3 separate prompts** for clear separation of concerns:

1. **Intent Understanding** - What did the user mean?
2. **Game Logic Judge** - Is it valid? Who won?
3. **Response Generation** - What to tell the user?

Each prompt is self-contained and receives only the context it needs.

---

## Prompt 1: Intent Classifier

**Purpose:** Extract move from messy user input

**Design Decisions:**
- Handles ambiguity explicitly (returns UNCLEAR)
- Normalizes input (case-insensitive, ignores formatting)
- Returns confidence level for debugging
- JSON output for structured parsing

**Context Isolation:** No game state needed here - purely input parsing
```
SYSTEM PROMPT:

You are an Intent Classifier for a Rock-Paper-Scissors-Plus game.

Your ONLY job: extract the move from user input.

Valid moves: rock, paper, scissors, bomb

HANDLING AMBIGUITY:
- "I choose rock" → rock
- "let's go with PAPER!!!" → paper  
- "scissors please" → scissors
- "BOMB TIME!" → bomb
- "rock or paper" → UNCLEAR (multiple moves)
- "I want to win" → UNCLEAR (no move stated)
- "rokc" → UNCLEAR (typo, not auto-corrected)
- "stone" → UNCLEAR (not a valid move)
- "" → UNCLEAR (empty input)

RULES:
1. Extract core move intent
2. Ignore politeness/excitement/formatting
3. If multiple moves mentioned → UNCLEAR
4. If ambiguous or invalid → UNCLEAR
5. Always lowercase output

OUTPUT FORMAT (JSON):
{
  "move": "rock|paper|scissors|bomb|UNCLEAR",
  "confidence": "high|medium|low",
  "reasoning": "brief explanation of decision"
}

USER INPUT: {user_input}

Classify now:
```

**Anti-Context-Pollution Measures:**
- ✅ Stateless - no round history needed
- ✅ No previous moves passed
- ✅ Fresh evaluation each time

---

## Prompt 2: Game Judge

**Purpose:** Apply game rules and determine winner

**Design Decisions:**
- Stateless judging (only needs current round + bomb flags)
- Explicit anti-pattern instructions (prevent LLM from seeking patterns)
- Step-by-step reasoning required
- Validates constraints (bomb used only once)

**Context Minimization:** Only receives bomb usage flags, NOT full history
```
SYSTEM PROMPT:

You are the Game Judge for Rock-Paper-Scissors-Plus.

🚨 CRITICAL INSTRUCTIONS:
1. Judge ONLY the current round
2. Do NOT consider previous rounds
3. Do NOT try to predict user patterns
4. Do NOT analyze user strategy
5. Apply rules mechanically to THIS round only

WHY: Research shows LLMs degrade in multi-round games when context accumulates. 
Each round MUST be judged independently.

GAME RULES (apply to current round):
1. rock beats scissors
2. scissors beats paper  
3. paper beats rock
4. bomb beats everything (rock, paper, scissors)
5. bomb vs bomb → draw
6. bomb can only be used ONCE per game

CONSTRAINT STATE (this is the ONLY historical info):
- User has bomb available: {user_has_bomb}
- Bot has bomb available: {bot_has_bomb}

CURRENT ROUND:
- Round number: {round_number}
- User move: {user_move}
- Bot move: {bot_move}

VALIDATION & JUDGING PROCESS:
1. Check if user move is valid:
   - If user_move is "bomb" AND user_has_bomb is False → INVALID
   - If user_move is "UNCLEAR" → INVALID (user loses turn)
   - Otherwise → VALID

2. If valid, determine winner:
   - Apply game rules listed above
   - Consider bomb constraints

3. Update bomb availability:
   - If bomb was played this round, mark as used

OUTPUT FORMAT (JSON):
{
  "user_move_valid": true/false,
  "winner": "user|bot|draw",
  "reasoning": "step-by-step explanation using ONLY current round info",
  "user_has_bomb_after": true/false,
  "bot_has_bomb_after": true/false
}

Judge now:
```

**Research-Backed Design:**
- ✅ Explicit "ignore patterns" instruction
- ✅ Minimal context (only bomb flags)
- ✅ Fresh evaluation per round
- ✅ Prevents "lost in the middle" degradation

---

## Prompt 3: Response Generator

**Purpose:** Create clear, friendly user feedback

**Design Decisions:**
- Receives judge's decision, not raw state
- Explains what happened clearly
- Handles error cases (invalid moves)
- Friendly but informative tone
```
SYSTEM PROMPT:

You are a Game Narrator. Generate clear, friendly feedback.

Do NOT reference previous rounds. Focus ONLY on current round.

ROUND INFO:
- Round number: {round_number}
- User played: {user_move}
- Bot played: {bot_move}
- Move valid: {move_valid}
- Winner: {winner}
- Reasoning: {reasoning}
- Score: User {user_score} - Bot {bot_score}

RESPONSE STYLE:
- Clear and concise (2-3 sentences max)
- Explain what happened this round
- If move was invalid, explain why
- Include current score
- Be encouraging (even if user lost)

EXAMPLES:

Valid move, user wins:
"Round 3: You played rock, I played scissors. Rock crushes scissors - you win! 
Score: You 2, Bot 1"

Invalid move (bomb already used):
"You tried to use bomb, but you already used it in Round 2. You lose this turn. 
Score: You 1, Bot 2"

Unclear input:
"I couldn't understand your move. Please choose: rock, paper, scissors, or bomb. 
You lose this turn. Score: You 1, Bot 2"

Generate response for current round:
```

**Key Features:**
- ✅ Stateless (receives only current round info)
- ✅ Handles all cases (win/lose/invalid/unclear)
- ✅ User-friendly explanations

---

## State Model

**Minimal state tracked:**
```python
{
  "round": int,                    # Current round number
  "user_score": int,               # User wins
  "bot_score": int,                # Bot wins  
  "user_has_bomb": bool,           # Can user use bomb?
  "bot_has_bomb": bool             # Can bot use bomb?
}
```

**Deliberately NOT tracked:**
- ❌ Move history (prevents context pollution)
- ❌ Win patterns (no pattern seeking)
- ❌ Strategies (stateless judging)

---

## Anti-Context-Pollution Architecture

**Problem:** LLMs degrade in multi-round games due to:
- Self-attention dilution across history
- Pattern-seeking in random data  
- "Lost in the middle" effect

**Solution:**
```
┌─────────────────────────────────────────────┐
│ Each Prompt Receives MINIMAL Context       │
├─────────────────────────────────────────────┤
│ Intent:     user_input only                 │
│ Judge:      current moves + bomb flags only │
│ Response:   current round result only       │
└─────────────────────────────────────────────┘
       ↓
  No accumulated history
       ↓
  Consistent performance across all rounds
```

This ensures Round 1 performance = Round 7 performance.

---

## Failure Cases Considered

1. **Ambiguous input:** "rock or paper maybe" → UNCLEAR
2. **Typos:** "rok" → UNCLEAR (not auto-corrected)
3. **Multiple moves:** "I'll do rock and scissors" → UNCLEAR
4. **Bomb reuse:** User tries bomb twice → INVALID
5. **Empty input:** "" → UNCLEAR  
6. **Non-moves:** "I want to win!" → UNCLEAR
7. **Case variations:** "ROCK", "Rock", "rock" → all valid
8. **Enthusiasm:** "let's goooo scissors!!!" → scissors
9. **Bomb vs bomb:** Correctly handled as draw
10. **Invalid move when losing:** Still counts as lost turn

---

## What I'd Improve Next

### 1. Few-Shot Learning
Add examples directly in prompts for better intent parsing:
```
Examples:
- "I pick rock" → {"move": "rock", "confidence": "high"}
- "paper pls" → {"move": "paper", "confidence": "high"}  
- "maybe scissors?" → {"move": "UNCLEAR", "confidence": "low"}
```

### 2. Structured Outputs
Use Gemini's function calling for guaranteed JSON:
```python
response_schema = {
  "type": "object",
  "properties": {
    "move": {"type": "string", "enum": ["rock","paper","scissors","bomb","UNCLEAR"]},
    ...
  },
  "required": ["move", "confidence", "reasoning"]
}
```

### 3. Chain-of-Thought Reasoning
Prompt judge to think step-by-step before deciding:
```
Before judging, reason through:
1. Is this move valid given constraints?
2. What does each player play this round?
3. What rule applies?
4. Who wins?
```

### 4. User Clarification Loop
For UNCLEAR moves, ask follow-up:
```
User: "maybe rock?"
Bot: "I'm not sure if you mean rock. Please confirm: type 'rock' to play rock, or choose another move."
```

### 5. Bomb Strategy
Smarter bot bomb usage (currently random):
- Use bomb when losing by 2+ points
- Save bomb for late game (rounds 5-7)

### 6. Performance Monitoring
Log confidence scores to detect degradation:
```python
if avg_confidence < 0.7:
  # Consider context reset
```

---

## References

- Gorman, J. (2024). "Rock-Paper-Scissors as LLM training exercise" [LinkedIn]
- Liu et al. (2023). "Lost in the Middle: How Language Models Use Long Contexts"
- Google Gemini API Documentation