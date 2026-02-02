import google.generativeai as genai
import json
import random
import os
from typing import Dict


GOOGLE_API_KEY = ""
MODEL_NAME = "gemini-2.5-flash"


genai.configure(api_key=GOOGLE_API_KEY)


model = genai.GenerativeModel(
    MODEL_NAME,
    generation_config={
        "response_mime_type": "application/json"
    }
)



GAME_JUDGE_PROMPT = """You are an AI Judge for Rock-Paper-Scissors-Plus game.

Your job is to evaluate each round and return a structured decision.


GAME RULES: 

Valid Moves:
- rock
- paper  
- scissors
- bomb (can only be used ONCE per game)

Winning Conditions:
1. rock beats scissors
2. scissors beats paper
3. paper beats rock
4. bomb beats everything (rock, paper, scissors)
5. bomb vs bomb → draw

Constraints:
- bomb can only be used once per game
- If move is unclear/ambiguous → invalid
- Invalid moves waste the turn (opponent wins)


CURRENT GAME STATE

Round Number: {round_number}
User's Bomb Available: {user_has_bomb}
Bot's Bomb Available: {bot_has_bomb}

User Input: "{user_input}"
Bot Move: {bot_move}

YOUR TASK

Step 1: UNDERSTAND USER INTENT
- Extract the move from user input
- Handle typos, variations, enthusiasm
- Examples:
  * "I choose rock" → rock
  * "PAPER!!!" → paper
  * "let's go scissors" → scissors
  * "BOMB TIME" → bomb
  * "rock or paper" → unclear (multiple moves)
  * "maybe scissors?" → unclear (uncertain)
  * "I want to win" → unclear (no move specified)
  * "rok" → unclear (typo)
  * "" → unclear (empty)

Step 2: VALIDATE MOVE
- Check if move is valid
- If user chose "bomb" but user_has_bomb is False → invalid
- If unclear → invalid

Step 3: DETERMINE WINNER
- If user move is invalid → bot wins this round
- If both moves valid → apply game rules
- Determine: user wins, bot wins, or draw

Step 4: PROVIDE NEXT STEP
- Tell user what to do next
- If invalid, explain why
- If unclear, ask for clarification
- If valid, acknowledge and continue

CRITICAL INSTRUCTIONS (PREVENT CONTEXT POLLUTION)

IMPORTANT:
1. Judge ONLY this current round
2. Do NOT consider previous rounds or patterns
3. Do NOT try to predict user strategy
4. Apply rules mechanically to THIS round only
5. Each round is independent

OUTPUT FORMAT (STRICT JSON)

You must respond with ONLY valid JSON. No markdown, no backticks.

{{
  "move_type": "valid|invalid|unclear",
  "reason": "clear explanation of your decision",
  "winner": "user|bot|draw",
  "next_step": "what user should do next or what happened"
}}

Field Definitions:

move_type:
- "valid" = user made a legal move
- "invalid" = user made an illegal move (e.g., bomb already used)
- "unclear" = couldn't determine what user meant

reason:
- Brief explanation of the decision
- If invalid, explain why
- If unclear, explain what was ambiguous
- If valid, explain the outcome

winner:
- "user" = user wins this round
- "bot" = bot wins this round
- "draw" = tie

next_step:
- If invalid: explain the violation
- If unclear: ask user to clarify  
- If valid: summarize result and continue


EXAMPLES

Example 1: Valid move, user wins
Input: "rock"
Bot: scissors
Output:
{{
  "move_type": "valid",
  "reason": "User played rock, bot played scissors. Rock crushes scissors.",
  "winner": "user",
  "next_step": "You win this round! Rock beats scissors. Continue to next round."
}}

Example 2: Valid move, bot wins
Input: "paper"
Bot: scissors
Output:
{{
  "move_type": "valid",
  "reason": "User played paper, bot played scissors. Scissors cuts paper.",
  "winner": "bot",
  "next_step": "Bot wins this round. Scissors beats paper. Try again next round!"
}}

Example 3: Draw
Input: "rock"
Bot: rock
Output:
{{
  "move_type": "valid",
  "reason": "Both played rock. Same move results in a draw.",
  "winner": "draw",
  "next_step": "It's a tie! Both chose rock. No points awarded. Next round!"
}}

Example 4: Bomb usage (first time)
Input: "BOMB!!"
Bot: rock
Output:
{{
  "move_type": "valid",
  "reason": "User played bomb (first use), bot played rock. Bomb beats everything.",
  "winner": "user",
  "next_step": "You win! Bomb destroys rock. Note: You cannot use bomb again."
}}

Example 5: Bomb reuse attempt (invalid)
Input: "bomb"
Bot: paper
Output:
{{
  "move_type": "invalid",
  "reason": "User tried to use bomb, but already used it earlier. Bomb can only be used once.",
  "winner": "bot",
  "next_step": "Invalid move! You already used your bomb. Bot wins this round. Choose rock, paper, or scissors."
}}

Example 6: Unclear input
Input: "rock or maybe paper"
Bot: scissors
Output:
{{
  "move_type": "unclear",
  "reason": "User mentioned multiple moves (rock and paper). Cannot determine which one to use.",
  "winner": "bot",
  "next_step": "Unclear move! Please choose ONE move: rock, paper, scissors, or bomb (if available)."
}}

Example 7: Typo
Input: "rok"
Bot: scissors
Output:
{{
  "move_type": "unclear",
  "reason": "Input 'rok' does not match any valid move. Possible typo for 'rock'?",
  "winner": "bot",
  "next_step": "I didn't understand that. Did you mean 'rock'? Please type clearly: rock, paper, scissors, or bomb."
}}

Example 8: Empty input
Input: ""
Bot: paper
Output:
{{
  "move_type": "unclear",
  "reason": "No move provided. Input was empty.",
  "winner": "bot",
  "next_step": "Please enter a move: rock, paper, scissors, or bomb (if available)."
}}

Example 9: Bomb vs Bomb
Input: "bomb"
Bot: bomb
Output:
{{
  "move_type": "valid",
  "reason": "Both players used bomb. Bomb vs bomb results in a draw.",
  "winner": "draw",
  "next_step": "Draw! Both used bomb. Neither can use bomb again."
}}

Example 10: Enthusiasm handling
Input: "let's goooo SCISSORS!!!!"
Bot: rock
Output:
{{
  "move_type": "valid",
  "reason": "User played scissors (extracted from enthusiastic input), bot played rock. Rock smashes scissors.",
  "winner": "bot",
  "next_step": "Bot wins! Rock beats scissors. Better luck next round!"
}}


NOW JUDGE THE CURRENT ROUND

Analyze the user input and bot move provided above.
Return ONLY the JSON output, nothing else.
"""

class GameState:
    """Minimal state tracking - only what's essential"""
    def __init__(self):
        self.round = 0
        self.user_score = 0
        self.bot_score = 0
        self.user_has_bomb = True
        self.bot_has_bomb = True
        self.game_log = []  # For debugging/review


def get_bot_move(state: GameState) -> str:
    """
    Simple bot strategy
    - Random selection from valid moves
    - 15% chance to use bomb if available
    """
    moves = ['rock', 'paper', 'scissors']
    
    # Use bomb strategically (when available)
    if state.bot_has_bomb and random.random() < 0.25:
        return 'bomb'
    
    return random.choice(moves)


def judge_round(user_input: str, bot_move: str, state: GameState) -> Dict:
    """
    Single unified function that:
    1. Understands user intent
    2. Validates the move
    3. Determines winner
    4. Generates next step guidance
    
    Returns structured JSON decision
    """
    prompt = GAME_JUDGE_PROMPT.format(
        round_number=state.round,
        user_has_bomb=state.user_has_bomb,
        bot_has_bomb=state.bot_has_bomb,
        user_input=user_input,
        bot_move=bot_move
    )
    
    try:
        response = model.generate_content(prompt)
        result = json.loads(response.text)
        
        # Validate JSON structure
        required_keys = ['move_type', 'reason', 'winner', 'next_step']
        if not all(key in result for key in required_keys):
            raise ValueError(f"Missing required keys. Got: {result.keys()}")
        
        return result
        
    except (json.JSONDecodeError, ValueError) as e:
        # Fallback if JSON parsing fails
        print(f"\n Warning: JSON parse error: {e}")
        print(f"Raw response: {response.text}...")
        
        return {
            "move_type": "unclear",
            "reason": "System error - could not process input properly",
            "winner": "bot",
            "next_step": "Please try again. Choose: rock, paper, scissors, or bomb (if available)"
        }


def update_state(judgment: Dict, bot_move: str, state: GameState, user_input: str):
    """
    Update game state based on judgment
    - Update bomb availability
    - Update scores
    - Log the round
    """
    # Extract user move from reason (best effort)
    user_move = "unknown"
    reason_lower = judgment['reason'].lower()
    for move in ['rock', 'paper', 'scissors', 'bomb']:
        if f"user played {move}" in reason_lower or f"user used {move}" in reason_lower:
            user_move = move
            break
    
    # Update bomb availability based on usage
    if judgment['move_type'] == 'valid':
        if user_move == 'bomb':
            state.user_has_bomb = False
        if bot_move == 'bomb':
            state.bot_has_bomb = False
    
    # Update scores
    if judgment['winner'] == 'user':
        state.user_score += 1
    elif judgment['winner'] == 'bot':
        state.bot_score += 1
    # draw or none = no score change
    
    # Log round for review
    state.game_log.append({
        'round': state.round,
        'user_input': user_input,
        'user_move': user_move,
        'bot_move': bot_move,
        'judgment': judgment,
        'score': f"{state.user_score}-{state.bot_score}"
    })

def play_game(max_rounds=7):
    """
    Main game loop
    - Manages rounds
    """
    state = GameState()
    
    print("\n" + "="*70)
    print("🎮  ROCK-PAPER-SCISSORS-PLUS  🎮")
    print("="*70)
    print("\n📜 RULES:")
    print("  • Choose: rock, paper, scissors, or bomb")
    print("  • Standard RPS rules apply")
    print("  • BOMB beats everything (but can only be used ONCE)")
    print("  • Invalid or unclear moves = you lose the turn")
    print("\n🏆 GOAL:")
    print(f"  • First to win 4 rounds wins the game!")
    print(f"  • Maximum {max_rounds} rounds")
    print("="*70)
    print()
    
    # Game loop
    while state.round < max_rounds:
        state.round += 1
        
        # Round header
        print(f"\n{'─'*70}")
        print(f"🎯 ROUND {state.round}")
        print(f"{'─'*70}")
        print(f"📊 Score: You {state.user_score} - {state.bot_score} Bot")
        print(f"💣 Your bomb: {'✓ Available' if state.user_has_bomb else '✗ Already used'}")
        print(f"{'─'*70}")
        
        # Get user input
        user_input = input("\n🎲 Your move: ").strip()
        
        # Get bot move
        bot_move = get_bot_move(state)
        
        # Judge the round (single LLM call does everything!)
        print("\n⚖️  Judging round...")
        judgment = judge_round(user_input, bot_move, state)
        
        # Display judgment
        print(f"\n📋 JUDGMENT:")
        print(f"  • Move Type: {judgment['move_type'].upper()}")
        print(f"  • Reason: {judgment['reason']}")
        print(f"  • Winner: {judgment['winner'].upper()}")
        print(f"\n💬 {judgment['next_step']}")
        
        # Update state
        update_state(judgment, bot_move, state, user_input)
        
        # Check for game winner (first to 4)
        if state.user_score >= 4:
            print(f"\n{'='*70}")
            print("🎉🎉🎉 YOU WIN THE GAME! 🎉🎉🎉")
            print(f"{'='*70}")
            print(f"Final Score: You {state.user_score} - {state.bot_score} Bot")
            break
        elif state.bot_score >= 4:
            print(f"\n{'='*70}")
            print("🤖 BOT WINS THE GAME!")
            print(f"{'='*70}")
            print(f"Final Score: You {state.user_score} - {state.bot_score} Bot")
            break
    
    # Max rounds reached
    if state.round >= max_rounds and state.user_score < 4 and state.bot_score < 4:
        print(f"\n{'='*70}")
        print("⏱️  GAME OVER - Maximum rounds reached")
        print(f"{'='*70}")
        if state.user_score > state.bot_score:
            print("🎉 YOU WIN BY SCORE!")
        elif state.bot_score > state.user_score:
            print("🤖 BOT WINS BY SCORE!")
        else:
            print("🤝 IT'S A DRAW!")
        print(f"Final Score: You {state.user_score} - {state.bot_score} Bot")
        print(f"{'='*70}")
    
    # Option to review game log
    print("\n📝 Game log saved. Review? (y/n): ", end="")
    if input().strip().lower() == 'y':
        print("\n" + "="*70)
        print("GAME LOG")
        print("="*70)
        for entry in state.game_log:
            print(f"\nRound {entry['round']}:")
            print(f"  User input: '{entry['user_input']}'")
            print(f"  Moves: {entry['user_move']} vs {entry['bot_move']}")
            print(f"  Winner: {entry['judgment']['winner']}")
            print(f"  Score: {entry['score']}")

if __name__ == "__main__":
    try:
        play_game()
    except KeyboardInterrupt:
        print("\n\n👋 Game interrupted. Thanks for playing!")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        print("Please check your API key and internet connection.")