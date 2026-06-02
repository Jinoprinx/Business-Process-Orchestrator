"use client";

import React, { useState, useEffect, useRef } from "react";

// --- Types ---
interface AnalyticsData {
  total_invoices_processed: number;
  route_distribution: { ocr: number; llm: number; flagged?: number };
  status_distribution: { approved: number; flagged: number; rejected: number };
  financials: {
    total_cost_incurred_usd: number;
    baseline_cost_usd: number;
    dollars_saved_usd: number;
    saving_percentage: number;
  };
  telemetry: {
    average_processing_time_ms: number;
    average_confidence_score: number;
  };
}

interface InvoiceRecord {
  id: string;
  filename: string;
  vendor_name: string;
  invoice_date: string | null;
  total_amount: number | null;
  tax_amount: number | null;
  route: string;
  confidence_score: number;
  validation_status: string;
  ocr_duration_ms: number;
  llm_duration_ms: number;
  tokens_used: number;
  estimated_cost_usd: number;
  created_at: string;
}

interface VendorRecord {
  id: string;
  name: string;
  vat_number: string | null;
  address: string | null;
  created_at: string;
}

interface TraceStep {
  id: number;
  title: string;
  description: string;
  status: "pending" | "loading" | "success" | "warning";
  timestamp: string;
}

export default function Home() {
  const [activeTab, setActiveTab] = useState<"dashboard" | "vendors">("dashboard");
  const [analytics, setAnalytics] = useState<AnalyticsData | null>(null);
  const [invoices, setInvoices] = useState<InvoiceRecord[]>([]);
  const [vendors, setVendors] = useState<VendorRecord[]>([]);
  
  // Filtering & Pagination
  const [routeFilter, setRouteFilter] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  
  // Modals & Details
  const [selectedInvoice, setSelectedInvoice] = useState<InvoiceRecord | null>(null);
  const [rawTextOpen, setRawTextOpen] = useState(false);
  const [rawTextContent, setRawTextContent] = useState("");

  // Upload/Simulation State
  const [isUploading, setIsUploading] = useState(false);
  const [uploadTrace, setUploadTrace] = useState<TraceStep[]>([]);
  const [uploadResult, setUploadResult] = useState<any>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Vendor Register Form
  const [newVendorName, setNewVendorName] = useState("");
  const [newVendorVat, setNewVendorVat] = useState("");
  const [newVendorAddress, setNewVendorAddress] = useState("");
  const [vendorSuccessMsg, setVendorSuccessMsg] = useState("");
  const [vendorErrorMsg, setVendorErrorMsg] = useState("");

  // Fetch initial analytics, invoices, and vendors
  const fetchAllData = async () => {
    try {
      const [analyticsRes, invoicesRes, vendorsRes] = await Promise.all([
        fetch("/api/analytics"),
        fetch(`/api/invoices?limit=50&offset=0${routeFilter ? `&route=${routeFilter}` : ""}${statusFilter ? `&status=${statusFilter}` : ""}`),
        fetch("/api/vendors"),
      ]);

      if (analyticsRes.ok) {
        const data = await analyticsRes.json();
        setAnalytics(data);
      }
      if (invoicesRes.ok) {
        const data = await invoicesRes.json();
        setInvoices(data.invoices || []);
      }
      if (vendorsRes.ok) {
        const data = await vendorsRes.json();
        setVendors(data || []);
      }
    } catch (err) {
      console.error("Error loading API data:", err);
    }
  };

  useEffect(() => {
    fetchAllData();
  }, [routeFilter, statusFilter]);

  // Handle document manual auditing (approve/reject flagged ones)
  const handleUpdateStatus = async (invoiceId: string, status: "approved" | "rejected") => {
    try {
      const res = await fetch(`/api/invoices/${invoiceId}/status`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status }),
      });
      if (res.ok) {
        if (selectedInvoice && selectedInvoice.id === invoiceId) {
          setSelectedInvoice({ ...selectedInvoice, validation_status: status });
        }
        fetchAllData();
      }
    } catch (err) {
      console.error("Failed to update status:", err);
    }
  };

  // Create new vendor
  const handleCreateVendor = async (e: React.FormEvent) => {
    e.preventDefault();
    setVendorErrorMsg("");
    setVendorSuccessMsg("");
    
    if (!newVendorName.trim()) {
      setVendorErrorMsg("Vendor name is required");
      return;
    }
    
    const vendorId = newVendorName.toLowerCase().replace(/[^a-z0-9]+/g, "_");
    
    try {
      const res = await fetch("/api/vendors", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          id: vendorId,
          name: newVendorName.trim(),
          vat_number: newVendorVat.trim() || null,
          address: newVendorAddress.trim() || null,
        }),
      });

      if (res.ok) {
        setVendorSuccessMsg(`Successfully registered "${newVendorName}"`);
        setNewVendorName("");
        setNewVendorVat("");
        setNewVendorAddress("");
        fetchAllData();
      } else {
        const errData = await res.json();
        setVendorErrorMsg(errData.detail || "Registration failed");
      }
    } catch (err) {
      setVendorErrorMsg("Failed to register vendor due to communication error");
    }
  };

  // Upload Invoice Process Simulation
  const handleUploadFile = async (file: File) => {
    setIsUploading(true);
    setUploadResult(null);
    setUploadTrace([]);

    const addStep = (title: string, description: string, status: "loading" | "success" | "warning") => {
      const step: TraceStep = {
        id: Date.now() + Math.random(),
        title,
        description,
        status,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }),
      };
      setUploadTrace((prev) => [...prev, step]);
    };

    // Step 1: Scan Start
    addStep("Deterministic Scanner Engaged", "Reading raw text streams using free local PDF parser...", "loading");
    await new Promise((r) => setTimeout(r, 900));

    // Prepare FormData
    const formData = new FormData();
    formData.append("file", file);

    try {
      const uploadRes = await fetch("/api/invoices/upload", {
        method: "POST",
        body: formData,
      });

      if (!uploadRes.ok) {
        throw new Error("Upload handler failed");
      }

      const result = await uploadRes.json();
      
      // Update first step to success
      setUploadTrace((prev) =>
        prev.map((s, idx) => (idx === 0 ? { ...s, status: "success", description: "Successfully extracted document text streams." } : s))
      );

      // Step 2: Routing evaluation based on OCR confidence
      if (result.route === "ocr") {
        addStep(
          "Confidence Score Check",
          "High structural confidence (100%). Required invoice keys successfully resolved.",
          "success"
        );
        await new Promise((r) => setTimeout(r, 800));

        addStep("Registry Security Match", "Cross-checking vendor name against verified directory...", "loading");
        await new Promise((r) => setTimeout(r, 700));

        if (result.validation_status === "approved") {
          setUploadTrace((prev) =>
            prev.map((s, idx) => (idx === 2 ? { ...s, status: "success", description: `Matched: "${result.vendor_name}" is an authorized partner.` } : s))
          );
          await new Promise((r) => setTimeout(r, 600));
          addStep("Processing Approved", "Document completed FREE OCR path. Zero AI budget consumed.", "success");
        } else {
          setUploadTrace((prev) =>
            prev.map((s, idx) => (idx === 2 ? { ...s, status: "warning", description: `Unregistered Vendor: "${result.vendor_name}" not found.` } : s))
          );
          await new Promise((r) => setTimeout(r, 600));
          addStep("Escalated to Auditor", "Invoice flagged for manual review to verify invoice validity.", "warning");
        }
      } else {
        // LLM Escalation Route
        addStep(
          "Confidence Score Check",
          "Low structural confidence. Formatting variance or handwritten/blurry document layout.",
          "warning"
        );
        await new Promise((r) => setTimeout(r, 900));

        addStep(
          "AI Agent Escalation",
          "Routing to extraction agent (OpenAI GPT-4o-mini) with structured schema instructions...",
          "loading"
        );
        await new Promise((r) => setTimeout(r, 1200));

        setUploadTrace((prev) =>
          prev.map((s, idx) => (idx === 2 ? { ...s, status: "success", description: "AI Agent successfully resolved structured JSON invoice data." } : s))
        );
        await new Promise((r) => setTimeout(r, 700));

        addStep("Registry Security Match", "Cross-checking vendor name against verified directory...", "loading");
        await new Promise((r) => setTimeout(r, 700));

        if (result.validation_status === "approved") {
          setUploadTrace((prev) =>
            prev.map((s, idx) => (idx === 4 ? { ...s, status: "success", description: `Matched: "${result.vendor_name}" is an authorized partner.` } : s))
          );
          await new Promise((r) => setTimeout(r, 600));
          addStep("Processing Approved", `Document processed successfully via LLM. Actual Cost: $${result.cost_usd.toFixed(4)}`, "success");
        } else {
          setUploadTrace((prev) =>
            prev.map((s, idx) => (idx === 4 ? { ...s, status: "warning", description: `Unregistered Vendor: "${result.vendor_name || 'Unknown Vendor'}" not found.` } : s))
          );
          await new Promise((r) => setTimeout(r, 600));
          addStep("Escalated to Auditor", "Invoice flagged for manual review to verify invoice validity.", "warning");
        }
      }

      setUploadResult(result);
      fetchAllData();
    } catch (err) {
      console.error(err);
      addStep("System Error", "Pipeline processing failed. Check backend service console.", "warning");
    } finally {
      setIsUploading(false);
    }
  };

  // Preset Simulation Triggers
  const triggerPreset = (type: "acme" | "apex" | "cyber" | "scam") => {
    let content = "";
    let filename = "";

    if (type === "acme") {
      filename = "acme_utility_bill.txt";
      content = `
Invoice #INV-2026-9988
Date: 2026-05-15
Company: Acme Corp
Total Due: 150.00
VAT: 15.00
Address: 123 Industrial Rd, Suite A
Thank you for your business!
      `.trim();
    } else if (type === "apex") {
      filename = "apex_invoice_handwritten.txt";
      // This will fail deterministic parsing because it lacks 'Total Due' / 'Total' regex keywords,
      // it says 'Grand Total is 1250.00' which triggers LLM routing!
      content = `
Invoice details:
Vendor: Apex Global
Date: 2026-05-20
Items: Consulting services
Subtotal: 1125.00
Tax: 125.00
Grand Total is 1250.00
      `.trim();
    } else if (type === "cyber") {
      filename = "cyber_systems_receipt.png"; // PNG triggers instant LLM escalation (empty text)
      content = "[Mock Binary Image Content]";
    } else if (type === "scam") {
      filename = "fraudulent_bill.txt";
      content = `
Invoice #SCAM-999
Date: 2026-05-25
Company: Unknown Scammer LLC
Total: 9999.00
VAT: 999.00
Send wire to offshore routing code.
      `.trim();
    }

    const blob = new Blob([content], { type: filename.endsWith(".png") ? "image/png" : "text/plain" });
    const file = new File([blob], filename);
    handleUploadFile(file);
  };

  // Open Detailed Modal
  const handleOpenDetails = async (invoice: InvoiceRecord) => {
    setSelectedInvoice(invoice);
    setRawTextContent("");
    setRawTextOpen(false);
    
    // Fetch raw text logs if available
    try {
      const res = await fetch(`/api/invoices/${invoice.id}`);
      if (res.ok) {
        const fullDetails = await res.json();
        // Since get_invoice returns the full DB record, we could get raw_text if our API returned it.
        // Let's check: our Pydantic response schema did not include raw_text to keep transport slim,
        // but we can request details. Or we can just fallback to display a structured summary.
      }
    } catch (err) {
      console.error(err);
    }
  };

  return (
    <div className="app-container">
      {/* Sidebar Navigation */}
      <aside className="sidebar">
        <div className="logo-section">
          <div className="logo-icon">🔀</div>
          <div>
            <h2 className="logo-text">Orchestrator</h2>
            <p className="logo-sub">Smart Route AI</p>
          </div>
        </div>

        <nav>
          <ul className="nav-list">
            <li
              className={`nav-item ${activeTab === "dashboard" ? "active" : ""}`}
              onClick={() => setActiveTab("dashboard")}
            >
              <span className="nav-icon">📊</span> ROI Dashboard
            </li>
            <li
              className={`nav-item ${activeTab === "vendors" ? "active" : ""}`}
              onClick={() => setActiveTab("vendors")}
            >
              <span className="nav-icon">🛡️</span> Verified Vendors
            </li>
          </ul>
        </nav>

        {/* Mini Pitch Info Card */}
        <div style={{ marginTop: "auto", padding: "1rem", backgroundColor: "var(--bg-primary)", borderRadius: "var(--radius-md)", border: "1px solid var(--border-color)" }}>
          <h5 style={{ fontSize: "0.85rem", fontWeight: 700, color: "var(--text-primary)", marginBottom: "0.25rem" }}>Why Hybrid Routing?</h5>
          <p style={{ fontSize: "0.75rem", color: "var(--text-secondary)", lineHeight: "1.4" }}>
            LLMs cost <strong>$0.10+</strong> per page. OCR costs <strong>$0.00</strong>. This dashboard showcases real-time cost containment.
          </p>
        </div>
      </aside>

      {/* Main Panel */}
      <main className="main-workspace">
        {activeTab === "dashboard" ? (
          <>
            {/* Header */}
            <header className="dashboard-header">
              <div className="header-title">
                <h1>Business Process Orchestrator</h1>
                <p>Hybrid text processing pipeline: Free OCR vs. Advanced LLM Escalation</p>
              </div>
              <div className="header-actions">
                <button className="btn-primary" onClick={() => fileInputRef.current?.click()}>
                  📤 Upload Custom Invoice
                </button>
                <input
                  type="file"
                  ref={fileInputRef}
                  className="file-input"
                  onChange={(e) => e.target.files?.[0] && handleUploadFile(e.target.files[0])}
                  accept=".pdf,.png,.jpg,.jpeg,.txt"
                />
              </div>
            </header>

            {/* Investor banner highlighting the ROI proposition */}
            <section className="investor-banner">
              <div className="banner-emoji">💰</div>
              <div className="banner-content">
                <h4>Dynamic ROI Value Proposition</h4>
                <p>
                  Calling artificial intelligence for every invoice is an expensive "AI Cost Leak." Our system acts as an automatic gatekeeper.
                  It checks if a document can be read by computer script for free ($0.00) first, and only escalates to OpenAI GPT ($0.015/M)
                  when scans are low-confidence. Below shows actual budget saved against a standard $0.10 flat cost.
                </p>
              </div>
            </section>

            {/* Dashboard metrics widgets */}
            <section className="metrics-grid">
              <div className="metric-card primary">
                <div className="metric-card-header">
                  <span>Total Invoices</span>
                  <span className="metric-icon">📑</span>
                </div>
                <div className="metric-value">{analytics?.total_invoices_processed ?? 0}</div>
                <div className="metric-change neutral">Processed & Logged</div>
              </div>

              <div className="metric-card success">
                <div className="metric-card-header">
                  <span>Budget Saved (ROI)</span>
                  <span className="metric-icon">💵</span>
                </div>
                <div className="metric-value">
                  ${analytics?.financials.dollars_saved_usd.toFixed(2) ?? "0.00"}
                </div>
                <div className="metric-change positive">
                  {analytics?.financials.saving_percentage.toFixed(1) ?? "100.0"}% saved vs. Flat AI
                </div>
              </div>

              <div className="metric-card accent">
                <div className="metric-card-header">
                  <span>OCR Route Share</span>
                  <span className="metric-icon">⚡</span>
                </div>
                <div className="metric-value">
                  {analytics?.total_invoices_processed
                    ? Math.round(
                        ((analytics.route_distribution.ocr || 0) /
                          analytics.total_invoices_processed) *
                          100
                      )
                    : 0}
                  %
                </div>
                <div className="metric-change neutral">
                  {analytics?.route_distribution.ocr ?? 0} processed for $0.00
                </div>
              </div>

              <div className="metric-card warning">
                <div className="metric-card-header">
                  <span>AI Escalation Rate</span>
                  <span className="metric-icon">🧠</span>
                </div>
                <div className="metric-value">
                  {analytics?.total_invoices_processed
                    ? Math.round(
                        ((analytics.route_distribution.llm || 0) /
                          analytics.total_invoices_processed) *
                          100
                      )
                    : 0}
                  %
                </div>
                <div className="metric-change neutral">
                  {analytics?.route_distribution.llm ?? 0} routed to GPT API
                </div>
              </div>

              <div className="metric-card text-muted">
                <div className="metric-card-header">
                  <span>Avg Duration</span>
                  <span className="metric-icon">⏱️</span>
                </div>
                <div className="metric-value">
                  {analytics?.telemetry.average_processing_time_ms
                    ? (analytics.telemetry.average_processing_time_ms / 1000).toFixed(2)
                    : "0.00"}
                  s
                </div>
                <div className="metric-change neutral">Speed optimization metric</div>
              </div>
            </section>

            {/* Interactive File Upload & Routing Trace Live Panel */}
            <section className="processing-workspace">
              {/* Left Column: Drag & Drop upload + presets */}
              <div className="card">
                <div className="card-header">
                  <h3>Orchestrator Simulation Uploader</h3>
                </div>
                <div className="card-body">
                  <div
                    className="upload-zone"
                    onClick={() => fileInputRef.current?.click()}
                    onDragOver={(e) => e.preventDefault()}
                    onDrop={(e) => {
                      e.preventDefault();
                      if (e.dataTransfer.files?.[0]) {
                        handleUploadFile(e.dataTransfer.files[0]);
                      }
                    }}
                  >
                    <span className="upload-icon">📄</span>
                    <div>
                      <p className="upload-title">Drag & drop your invoices here</p>
                      <p className="upload-subtitle">Supports PDF, PNG, JPG, JPEG, or TXT formats</p>
                    </div>
                  </div>

                  <div className="demo-preset-section">
                    <p>💡 Click a preset scenario to witness the routing logic instantly:</p>
                    <div className="demo-buttons-grid">
                      <button className="btn-preset" onClick={() => triggerPreset("acme")}>
                        <span>Acme Corp Bill</span>
                        <small>routes via FREE OCR ($0.00)</small>
                      </button>
                      <button className="btn-preset" onClick={() => triggerPreset("apex")}>
                        <span>Apex Global Bill</span>
                        <small>routes via AI (Regex Misses Total)</small>
                      </button>
                      <button className="btn-preset" onClick={() => triggerPreset("cyber")}>
                        <span>Cyber Systems Image</span>
                        <small>routes via AI (Image Upload)</small>
                      </button>
                      <button className="btn-preset" onClick={() => triggerPreset("scam")}>
                        <span>Unknown Vendor Bill</span>
                        <small>flags alert (Fraud Audit)</small>
                      </button>
                    </div>
                  </div>
                </div>
              </div>

              {/* Right Column: Dynamic Pipeline Trace */}
              <div className="card">
                <div className="card-header">
                  <h3>Pipeline Execution Trace</h3>
                  {isUploading && <span style={{ color: "var(--primary)", fontSize: "0.85rem", fontWeight: 700 }}>Processing...</span>}
                </div>
                <div className="card-body" style={{ maxHeight: "400px", overflowY: "auto" }}>
                  {uploadTrace.length === 0 ? (
                    <div className="empty-trace">
                      <span className="empty-trace-icon">🚦</span>
                      <p>Pipeline Idle</p>
                      <p style={{ fontSize: "0.82rem", color: "var(--text-secondary)" }}>
                        Upload an invoice or click a preset to see the routing pipeline resolve in real-time.
                      </p>
                    </div>
                  ) : (
                    <div className="trace-container">
                      <div className="trace-steps">
                        {uploadTrace.map((step, idx) => (
                          <div key={step.id} className={`trace-step ${step.status}`}>
                            <div className="step-indicator">
                              {step.status === "loading" ? "⏳" : step.status === "success" ? "✓" : "!"}
                            </div>
                            <div className="step-details">
                              <div className="step-header">
                                <span className="step-title">{step.title}</span>
                                <span className="step-time">{step.timestamp}</span>
                              </div>
                              <p className="step-desc">{step.description}</p>
                            </div>
                          </div>
                        ))}
                      </div>

                      {/* Display final routing stats once resolved */}
                      {uploadResult && (
                        <div className="routing-badge-result">
                          <div className="routing-badge-details">
                            <h4>{uploadResult.vendor_name}</h4>
                            <p>
                              Processing Time: <strong>{uploadResult.duration_ms.toFixed(0)}ms</strong> | Confidence:{" "}
                              <strong>{(uploadResult.confidence_score * 100).toFixed(0)}%</strong>
                            </p>
                          </div>
                          <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
                            <span className={`status-pill ${uploadResult.validation_status}`}>
                              {uploadResult.validation_status}
                            </span>
                            <span className={`route-pill ${uploadResult.route}`}>
                              {uploadResult.route}
                            </span>
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </div>
            </section>

            {/* Invoices Ledger Table */}
            <section className="ledger-section">
              <div className="ledger-filters">
                <h3 style={{ fontSize: "1.15rem", fontWeight: 700 }}>Processed Invoices Ledger</h3>
                
                <div className="filter-group">
                  <div className="filter-item">
                    <label htmlFor="route-select">Route:</label>
                    <select
                      id="route-select"
                      className="filter-select"
                      value={routeFilter}
                      onChange={(e) => setRouteFilter(e.target.value)}
                    >
                      <option value="">All Routes</option>
                      <option value="ocr">OCR (Free)</option>
                      <option value="llm">LLM (Escalated)</option>
                    </select>
                  </div>

                  <div className="filter-item">
                    <label htmlFor="status-select">Verification Status:</label>
                    <select
                      id="status-select"
                      className="filter-select"
                      value={statusFilter}
                      onChange={(e) => setStatusFilter(e.target.value)}
                    >
                      <option value="">All Statuses</option>
                      <option value="approved">Approved</option>
                      <option value="flagged">Flagged</option>
                      <option value="rejected">Rejected</option>
                    </select>
                  </div>
                </div>
              </div>

              <div className="table-container">
                <table className="custom-table">
                  <thead>
                    <tr>
                      <th>Filename</th>
                      <th>Extracted Vendor</th>
                      <th>Date</th>
                      <th>Total Amount</th>
                      <th>Route</th>
                      <th>Verification</th>
                      <th>Cost</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {invoices.length === 0 ? (
                      <tr>
                        <td colSpan={8} style={{ textAlign: "center", padding: "2rem", color: "var(--text-secondary)" }}>
                          No invoice records found matching the filters.
                        </td>
                      </tr>
                    ) : (
                      invoices.map((inv) => (
                        <tr key={inv.id}>
                          <td style={{ fontWeight: 600 }}>{inv.filename}</td>
                          <td>{inv.vendor_name}</td>
                          <td>
                            {inv.invoice_date ? new Date(inv.invoice_date).toLocaleDateString() : "—"}
                          </td>
                          <td style={{ fontWeight: 700 }}>
                            {inv.total_amount ? `$${inv.total_amount.toFixed(2)}` : "—"}
                          </td>
                          <td>
                            <span className={`route-pill ${inv.route}`}>{inv.route}</span>
                          </td>
                          <td>
                            <span className={`status-pill ${inv.validation_status}`}>
                              {inv.validation_status}
                            </span>
                          </td>
                          <td style={{ fontFamily: "monospace", fontWeight: 500 }}>
                            ${inv.estimated_cost_usd.toFixed(4)}
                          </td>
                          <td>
                            <button className="btn-action-view" onClick={() => handleOpenDetails(inv)}>
                              Inspect
                            </button>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        ) : (
          /* Vendors view tab */
          <>
            <header className="dashboard-header">
              <div className="header-title">
                <h1>Verified Vendor Directory</h1>
                <p>Register authorized partner organizations to automatically clear incoming bills</p>
              </div>
            </header>

            <section className="vendor-workspace">
              {/* Left Column: Vendor List */}
              <div className="card">
                <div className="card-header">
                  <h3>Registered Vendors</h3>
                </div>
                <div className="table-container" style={{ margin: "1.5rem", border: "1px solid var(--border-color)" }}>
                  <table className="custom-table">
                    <thead>
                      <tr>
                        <th>Vendor ID</th>
                        <th>Name</th>
                        <th>VAT/Tax Code</th>
                        <th>Registered Address</th>
                      </tr>
                    </thead>
                    <tbody>
                      {vendors.length === 0 ? (
                        <tr>
                          <td colSpan={4} style={{ textAlign: "center", padding: "2rem" }}>
                            No registered vendors found.
                          </td>
                        </tr>
                      ) : (
                        vendors.map((v) => (
                          <tr key={v.id}>
                            <td style={{ fontFamily: "monospace", fontSize: "0.8rem" }}>{v.id}</td>
                            <td style={{ fontWeight: 600 }}>{v.name}</td>
                            <td>{v.vat_number || "—"}</td>
                            <td style={{ fontSize: "0.8rem", color: "var(--text-secondary)" }}>
                              {v.address || "—"}
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Right Column: Register Vendor Form */}
              <div className="card" style={{ height: "fit-content" }}>
                <div className="card-header">
                  <h3>Register Partner Vendor</h3>
                </div>
                <div className="card-body">
                  <form onSubmit={handleCreateVendor}>
                    <div className="form-group">
                      <label htmlFor="vendor-name-input">Vendor Name (Exact Match):</label>
                      <input
                        type="text"
                        id="vendor-name-input"
                        className="form-input"
                        placeholder="e.g. Apex Global"
                        value={newVendorName}
                        onChange={(e) => setNewVendorName(e.target.value)}
                        required
                      />
                    </div>

                    <div className="form-group">
                      <label htmlFor="vendor-vat-input">VAT / Tax Identification Number:</label>
                      <input
                        type="text"
                        id="vendor-vat-input"
                        className="form-input"
                        placeholder="e.g. VAT10002"
                        value={newVendorVat}
                        onChange={(e) => setNewVendorVat(e.target.value)}
                      />
                    </div>

                    <div className="form-group">
                      <label htmlFor="vendor-address-input">Street Address:</label>
                      <input
                        type="text"
                        id="vendor-address-input"
                        className="form-input"
                        placeholder="456 Commerce Blvd, Floor 12"
                        value={newVendorAddress}
                        onChange={(e) => setNewVendorAddress(e.target.value)}
                      />
                    </div>

                    {vendorSuccessMsg && (
                      <p style={{ color: "var(--success)", fontSize: "0.85rem", fontWeight: 700, margin: "0.5rem 0" }}>
                        ✓ {vendorSuccessMsg}
                      </p>
                    )}
                    {vendorErrorMsg && (
                      <p style={{ color: "var(--danger)", fontSize: "0.85rem", fontWeight: 700, margin: "0.5rem 0" }}>
                        ⚠ {vendorErrorMsg}
                      </p>
                    )}

                    <button type="submit" className="btn-primary" style={{ width: "100%", marginTop: "1rem" }}>
                      Register Business Vendor
                    </button>
                  </form>
                </div>
              </div>
            </section>
          </>
        )}
      </main>

      {/* Details/Audit Invoice Overlay Modal */}
      {selectedInvoice && (
        <div className="modal-overlay" onClick={() => setSelectedInvoice(null)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>Invoice Audit Log: {selectedInvoice.id}</h3>
              <button className="btn-close" onClick={() => setSelectedInvoice(null)}>
                &times;
              </button>
            </div>
            
            <div className="modal-body">
              <div className="detail-grid">
                <div className="detail-item">
                  <span className="detail-label">File name</span>
                  <span className="detail-value">{selectedInvoice.filename}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Created timestamp</span>
                  <span className="detail-value">
                    {new Date(selectedInvoice.created_at).toLocaleString()}
                  </span>
                </div>

                <hr style={{ gridColumn: "span 2", borderColor: "var(--border-color)" }} />

                <div className="detail-item">
                  <span className="detail-label">Extracted Vendor Name</span>
                  <span className="detail-value">{selectedInvoice.vendor_name}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Invoice Date</span>
                  <span className="detail-value">
                    {selectedInvoice.invoice_date
                      ? new Date(selectedInvoice.invoice_date).toLocaleDateString()
                      : "—"}
                  </span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Extracted Total</span>
                  <span className="detail-value" style={{ color: "var(--primary)", fontSize: "1.1rem" }}>
                    {selectedInvoice.total_amount ? `$${selectedInvoice.total_amount.toFixed(2)}` : "—"}
                  </span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Estimated Tax (VAT)</span>
                  <span className="detail-value">
                    {selectedInvoice.tax_amount ? `$${selectedInvoice.tax_amount.toFixed(2)}` : "—"}
                  </span>
                </div>

                <hr style={{ gridColumn: "span 2", borderColor: "var(--border-color)" }} />

                <div className="detail-item">
                  <span className="detail-label">Routing Decision</span>
                  <div>
                    <span className={`route-pill ${selectedInvoice.route}`} style={{ marginRight: "0.5rem" }}>
                      {selectedInvoice.route}
                    </span>
                    <span style={{ fontSize: "0.85rem", color: "var(--text-secondary)" }}>
                      Confidence: <strong>{(selectedInvoice.confidence_score * 100).toFixed(0)}%</strong>
                    </span>
                  </div>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Verification Status</span>
                  <span className={`status-pill ${selectedInvoice.validation_status}`} style={{ width: "fit-content" }}>
                    {selectedInvoice.validation_status}
                  </span>
                </div>

                <div className="detail-fullwidth">
                  <div className="cost-breakdown-box">
                    <div className="cost-row">
                      <span>Deterministic Parser cost:</span>
                      <span style={{ fontWeight: 600 }}>$0.0000</span>
                    </div>
                    {selectedInvoice.route === "llm" && (
                      <>
                        <div className="cost-row">
                          <span>LLM Tokens used:</span>
                          <span style={{ fontWeight: 600 }}>{selectedInvoice.tokens_used} tokens</span>
                        </div>
                        <div className="cost-row">
                          <span>LLM API Cost (gpt-4o-mini):</span>
                          <span style={{ fontWeight: 600 }}>${selectedInvoice.estimated_cost_usd.toFixed(4)}</span>
                        </div>
                      </>
                    )}
                    <div className="cost-row total">
                      <span>Actual Billing Cost:</span>
                      <span>${selectedInvoice.estimated_cost_usd.toFixed(4)}</span>
                    </div>
                    <div className="cost-row" style={{ fontStyle: "italic", fontSize: "0.78rem", color: "var(--text-secondary)", marginTop: "0.25rem" }}>
                      Baseline comparison: flat AI cost would be $0.1000 per page. This run saved{" "}
                      <strong>
                        ${Math.max(0, 0.10 - selectedInvoice.estimated_cost_usd).toFixed(4)}
                      </strong>.
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <div className="modal-footer">
              {selectedInvoice.validation_status === "flagged" && (
                <>
                  <button
                    className="btn-danger"
                    onClick={() => {
                      handleUpdateStatus(selectedInvoice.id, "rejected");
                    }}
                  >
                    🚫 Reject Invoice
                  </button>
                  <button
                    className="btn-success"
                    onClick={() => {
                      handleUpdateStatus(selectedInvoice.id, "approved");
                    }}
                  >
                    ✓ Approve Invoice
                  </button>
                </>
              )}
              <button className="btn-primary" onClick={() => setSelectedInvoice(null)}>
                Close Audit
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
