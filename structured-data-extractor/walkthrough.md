# Six-minute walkthrough script

## 0:00–0:45 · Show the assignment and architecture

**On screen** — Open the assignment directory and the README diagram.

> This project extracts a single commercial invoice from a PDF, raw HTML, or plain text. The demo uses synthetic invoices. Follow the first path through the diagram. The app normalizes the text, sends it to local Ollama with a JSON Schema generated from Pydantic, and validates the result in Python. If validation fails, the extractor can send a corrective prompt. At the end of the provider attempt budget, it checks whether a syntax-only repair is safe. A failed extraction is written to the local dead-letter queue.

## 0:45–1:40 · Explain the invoice contract

**On screen** — Open `models.py` at `LineItem` and `InvoiceExtraction`.

> An invoice must have a vendor, an invoice number that matches this pattern, a calendar date, one of three currency codes, and at least one line item. Quantity is a strict positive integer. Unit price is positive, and the other monetary values are nonnegative. All monetary arithmetic uses Decimal. For each line I compare quantity times unit price to the reported total. I also compare the sum of reported line totals to subtotal and subtotal plus tax to grand total. A discrepancy of exactly two cents passes. An absolute discrepancy above two cents fails. The date normalizer accepts a form such as “12th of Oct, 2024” and rejects ambiguous numeric dates.

## 1:40–2:55 · Run the real messy PDF

**On screen** — In Streamlit, leave **Live Ollama** and **Messy PDF** selected. Click **Extract invoice**, give the local model time to respond, then scroll through the result and reconciliation table.

> This run calls the installed qwen2.5 seven-billion-parameter model. The PDF puts the invoice and due dates on nearby lines and includes a separate prior balance. Before the request, the PDF parser pulls out text and preserves the row context. While Ollama runs, the app reports the current attempt. The raw document and validated JSON are side by side. The expected invoice number is HLS-1042 and the invoice date is October 12, 2024. Subtotal is 1,249.50 dollars, tax is 99.96, and grand total is 1,349.46. Here are the four reconciliation checks. Each difference was zero in the verified run. Open the attempt trace to see the actual attempt count and any issues from this recording.

## 2:55–4:00 · Demonstrate corrective recovery

**On screen** — Choose **Simulation · reflection recovery**, keep corrective retries enabled, and click **Extract invoice**. Expand both attempts.

> This mode uses a scripted provider, so it deliberately returns a zero quantity on the first attempt. The error identifies the first line item's quantity, includes the validation message, and shows the Pydantic error type. The next attempt shows the exact corrective user message. It contains the invoice evidence, the previous response, and the validation error in a bounded JSON envelope. In live mode the extractor sends the same native JSON Schema with every request and waits using exponential backoff. The simulation's second scripted response validates. Notice the “recovered” execution status and the separate “reflection” stage.

## 4:00–4:55 · Demonstrate exhaustion and persistence

**On screen** — Choose **Simulation · irrecoverable failure** and run it. Show the attempt count, the empty output panel, and the DLQ record.

> The second simulation returns the invalid quantity every time. It starts with one request and sends three corrective attempts. The payload has valid JSON syntax, so syntax repair cannot address this business error. The app stops after attempt four and shows no validated invoice. The dead-letter entry contains the record ID, UTC timestamp, and error details for all the attempts. The actual file is in a private local directory. In the repository I include the synthetic screenshot and a summary of the persisted record.

## 4:55–6:00 · Review tests, audit, and deployment

**On screen** — Open the automated test logs, the AI audit, and the deployment evidence. Finish on the README verification section.

> The default test command passed 48 cases and skipped the opt-in network test. The real Ollama integration passed separately, with the native schema and raw output captured in the evidence. In the original schema probe, Pydantic accepted a Boolean as a positive quantity. It also interpreted a timestamp string as a valid date. The final code restricts both fields and has regression tests for those inputs. The Docker Compose configuration passed validation. Docker Desktop reported that it ran out of space while writing the Linux VM log, and the browser could not connect to the Compose port. The native Streamlit health check and browser runs passed. The README links the results and lists the commands to reproduce them.
