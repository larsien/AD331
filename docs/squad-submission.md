# Week 7 recording and submission

Keep your webcam visible throughout the 6:15 recording. Use a terminal with the repository open and the app running on localhost. Build the worker before recording and confirm the chosen live model is available.

| Time | Screen and talking points |
| --- | --- |
| 0:00–1:05 | Show the README diagram and three role modules. Open the schema definitions and explain which artifacts cross each boundary. |
| 1:05–2:25 | Open the AI prompt log. Show why a timeout used to permit test replacement and why a Docker startup failure should stop the run. Point out the correction in each file. |
| 2:25–3:50 | Select **Live model**, paste the LRU cache request below, and run the squad. Show the acceptance criteria, syntax-highlighted files, pytest output and verdict. |
| 3:50–5:35 | Select **Token Bucket demo**, enable bug injection and run it. In QA, show iteration 1's failed `test_refill_boundary` and iteration 2's passing result. In Coder, compare the token threshold across both attempts and show that the tests stayed intact. |
| 5:35–6:15 | Run `SQUAD_DOCKER_TESTS=1 uv run --locked pytest -v`. Point out the isolation, timeout and four-attempt cases. Show the runner's use of shell-free argv, no network and the 10-second test deadline. |

> Implement an LRUCache(capacity) with put(key, value) and get(key) returning None on miss. Access refreshes recency, existing keys can be updated, and inserting at capacity evicts the least recently used key.

Upload the webcam recording to YouTube as Unlisted or Public and confirm that its playback duration is between 5:00 and 7:00. Paste the completed template into the course LMS. The GitHub link should point to the branch or repository that actually contains the submitted code.

### Week 7 Hands-On Assignment Submission

- **Student Name:** [Your name]
- **GitHub Repository URL:** [Published repository or branch URL]
- **Live Deployment URL (if applicable):** Docker Compose demo at localhost:8501
- **YouTube Video Link:** [Unlisted or public YouTube URL] (Duration: MM:SS)
- **Orchestration Framework:** Custom Python iterator with typed stages
- **Agents Implemented:** Product Spec Agent, Coder Agent, Reviewer/QA Agent
- **Sandbox Execution Security:** Shell-free subprocesses, isolated Docker workers, temporary directories, and 10-second execution deadlines
- **Max Refinement Cycles Allowed:** 4
