# Business Process Orchestrator (Smart AI Document Router)

An automated document processing system designed to eliminate corporate AI budget leaks. It routes clean, structured invoices through standard computerized scanning (OCR) for **$0.00**, escalating to advanced AI models (LLMs) only when handwriting, formatting errors, or blurry images are detected.

---

## 💼 Investor & Partner Pitch (Simplified Overview)

### The Business Problem (The "AI Cost Leak")
Many companies attempt to automate data entry (reading invoices, receipts, and forms) using powerful Artificial Intelligence (AI). While AI is highly accurate, calling AI models for every single document is **extremely expensive** (often costing $0.05 to $0.15 per page). In a company processing 10,000 invoices a month, this leads to an unnecessary bill of **$1,000/month** when 70% of those invoices are clean, standard PDFs that do not require complex AI "thinking."

### Our Solution: The "Smart Gatekeeper" Pipeline
We build an intelligent routing system that acts like a manager sorting incoming mail:
1. **The Cheap Scanner (Step 1 - Deterministic OCR)**: First, a simple, free computerized tool (OCR) attempts to read the invoice text. This takes less than a second and costs **$0.00**.
2. **The Smart Check (Step 2 - Confidence Evaluation)**: The system checks if the scan was clean. If the computer is highly confident (100% score) that it read the vendor name and total amount, it immediately completes the task.
3. **The AI Expert (Step 3 - Advanced AI Extraction)**: If the document is blurry, a photo, or has messy formatting (low confidence), the system redirects only this specific document to the advanced AI (LLM).
4. **The Security Shield (Step 4 - Vendor Check)**: The extracted data is automatically matched against a database of registered business vendors to verify its authenticity before approval.

### Measurable ROI Dashboard
A Next.js web dashboard that shows:
- **Total Invoices Processed**: Successful entries.
- **Routing Distribution**: What percentage went through the cheap scanner vs. the expensive AI.
- **Dollars Saved**: The exact financial savings calculated by comparing our hybrid routing vs. a 100% AI-only pipeline.

---

## 📊 ROI Mathematical Logic

Our financial tracking is computed dynamically via database aggregates:
- **Baseline Cost (Flat AI)**: Every invoice processed is assumed to cost a standard baseline fee of **$0.10** if we were using a flat AI pipeline.
  $$\text{Baseline Cost} = \text{Total Invoices} \times \$0.10$$
- **Actual Cost**:
  - OCR Route: **$0.00**
  - LLM Route: Calculated using the actual token counts and official pricing for `gpt-4o-mini` ($0.15 per million input tokens, $0.60 per million output tokens):
    $$\text{Actual Cost} = \left(\frac{\text{Input Tokens}}{1,000,000} \times \$0.15\right) + \left(\frac{\text{Output Tokens}}{1,000,000} \times \$0.60\right)$$
- **Dollars Saved**:
  $$\text{Dollars Saved} = \text{Baseline Cost} - \sum(\text{Actual Cost})$$
- **Savings Percentage**:
  $$\text{Savings \%} = \left(\frac{\text{Dollars Saved}}{\text{Baseline Cost}}\right) \times 100\%$$

---

## 🛠️ System Architecture

```mermaid
graph TD
    A[Incoming Invoice PDF / TXT / Image] --> B[FastAPI Backend]
    B --> C[Step 1: Deterministic OCR Reader]
    C -->|Extracts Text & Computes Confidence| D{Is Confidence == 100%?}
    
    D -->|Yes: Direct Route| E[Validate Extracted Vendor]
    D -->|No: Escalate| F[Step 2: LLM Structured Agent]
    
    F -->|Extracted Data| E
    E -->|Lookup Registered Vendor DB| G{Is Vendor Valid?}
    
    G -->|Yes| H[Save Invoice Log & Approve]
    G -->|No| I[Flag for Manual Review]
    
    H -->|Sync API| J[Next.js Dashboard UI]
    I -->|Sync API| J
```

---

## 💻 Tech Stack & Implementation

- **Backend Architecture**: FastAPI, SQLAlchemy (Asynchronous SQLite database for local demo, dual-mode Postgres prepared).
- **AI Structured Parsing**: OpenAI `gpt-4o-mini` (structured JSON mode) with automatic fallback to Anthropic Claude `3.5 Haiku` and tenacity retry mechanics.
- **OCR Engine**: Local deterministic regex-based parser with `pdfplumber` for text streams and native support for `.txt` mock scans.
- **Frontend Dashboard**: Next.js (App Router, TypeScript) styled with **Vanilla CSS** following a premium bright-themed design tokens system.

---

## ⚡ Getting Started

### 1. Backend Setup & Simulation
1. Install dependencies in your virtual environment:
   ```bash
   pip install -e .
   ```
2. Set up environment configurations:
   ```bash
   copy .env.example .env
   ```
3. Run the database seed script to populate historical mock dashboard data:
   ```bash
   python scripts/simulate_processing.py
   ```
4. Start the FastAPI backend server (bound to **Port 8002**):
   ```bash
   python src/orchestrator/main.py
   ```

### 2. Frontend Dashboard Setup
1. Navigate to the dashboard folder:
   ```bash
   cd dashboard
   ```
2. Install packages:
   ```bash
   npm install
   ```
3. Run the Next.js development server (runs on **Port 3000** or customized to **Port 3003**):
   ```bash
   npm run dev -- -p 3003
   ```
4. Open [http://localhost:3003](http://localhost:3003) to explore the bright-themed UI.
