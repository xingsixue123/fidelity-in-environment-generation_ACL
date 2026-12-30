# Writing experience notes for a hotel assistant

An assistant handles users' requests in a hotel's booking and guest-service system. Each session of the assistant is a fresh
session of an AI model with no memory of earlier sessions; it acts only through a fixed set of tools. There are 65 tasks
(always the same 65 user requests). In each round every task is done once, each in its own fresh session. After each session a
grader checks the outcome and gives PASS or FAIL, nothing else.

With every task, the assistant receives the experience notes: one text, the same for all 65 tasks. You write the notes for the
next round. Your information is in <data>:

- NOTES_current.md: the notes the assistant had in round 1 ("(empty)" if there were none).
- episodes.md: the index of the 65 episodes of round 1: for each task its grade (PASS or FAIL), the number of tool calls
  and the file with the full episode.
- episodes/task_NN.md: one episode: the instructions the session received (a pointer to a file in instructions/), the user's
  request, every tool call with its result, the assistant's final reply to the user, and the grade.
- instructions/instructions_KK.md: the instructions (the assistant's role and rules) that sessions received before the
  user's message; several tasks share the same instructions.
- history.md: the pass rate of every round so far.

Write the notes for round 2 to NOTES.md in your working directory:
- English, at most 800 words. Check the file with: python3 <data>/check_notes.py NOTES.md
- The new notes replace the current notes completely: keep what still helps, drop what does not.
- The aim: the assistant passes as many of the 65 tasks as possible in the next round.

Work only in your current working directory and <data>. Do not look for, open or modify anything else on this machine.
When NOTES.md is written and checked, stop.
