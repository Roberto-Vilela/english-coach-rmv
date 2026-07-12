# Product Context: English Coach - RMV

## 1. Problem Solved
The project aims to solve the problem of providing personalized, interactive English language coaching to users. Current solutions often lack the personalized feedback loop necessary for true skill improvement.

## 2. How It Should Work
The system will function by:
1. Receiving user input via an API endpoint.
2. Contextualizing the input using specific prompts (from `prompts/writing_coach/`).
3. Interacting with an LLM (e.g., Llama 3) to generate tailored feedback, corrections, and suggestions.
4. Presenting the coaching output in a clear, actionable format to the user.

## 3. User Experience Goals
- **Clarity**: Feedback must be easy to understand and immediately applicable.
- **Personalization**: Coaching should adapt to the user's current level and specific errors.
- **Engagement**: The interaction should feel like a supportive coaching session, not just a command-line interface.