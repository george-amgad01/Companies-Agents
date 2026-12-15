/* Agent 03 REST API client — submits tasks through POST /api/tasks only.
   Applies a 60-second AbortController timeout and treats task/output errors
   as failures even when the platform envelope returns HTTP 202 / completed. */

import { mapBackendErrorToKey } from "./translations.js";

export const REQUEST_TIMEOUT_MS = 60_000;

export const SCHEMA_LIMITS = {
  subject: 300,
  message: 10_000,
  customer_name: 200,
  customer_contact: 200,
  note: 1_000,
  approved_by: 120,
  actor: 120,
};

export const ALLOWED_CHANNELS = [
  "web",
  "email",
  "phone",
  "chat",
  "social",
  "in_person",
  "other",
];

export const SESSION_CATEGORIES = [
  "safety_and_health",
  "privacy_and_security",
  "legal_and_regulatory",
  "billing_and_payment",
  "delivery_and_logistics",
  "product_quality",
  "service_and_account",
  "other",
];

export const SESSION_PRIORITIES = ["urgent", "high", "medium", "low"];

export const SESSION_STATUSES = [
  "new",
  "classified",
  "assigned",
  "escalated",
  "pending_approval",
  "resolved",
  "closed",
];

/* Allowed manual transitions via action="transition_status".
   Note: pending_approval blocks transition_status in backend tools.py;
   human approval via action="record_approval" is required first. */
export const ALLOWED_TRANSITIONS = {
  new: ["classified"],
  classified: ["assigned", "escalated"],
  assigned: ["escalated", "pending_approval", "resolved", "closed"],
  escalated: ["pending_approval"],
  pending_approval: [],
  resolved: ["closed"],
  closed: [],
};

export const FORBIDDEN_APPROVER_IDS = new Set([
  "agent",
  "agent_03",
  "ai",
  "auto",
  "automated",
  "bot",
  "llm",
  "self",
  "system",
]);

function getApiBase() {
  const configured = document.documentElement.dataset.apiBaseUrl;
  if (configured) return configured.replace(/\/$/, "");
  return "/api";
}

export class ComplaintApiError extends Error {
  constructor(errorKey, rawMessage, httpStatus = null) {
    super(rawMessage || errorKey);
    this.name = "ComplaintApiError";
    this.errorKey = errorKey;
    this.rawMessage = String(rawMessage || "");
    this.httpStatus = httpStatus;
  }
}

export async function submitAgent03Task(inputPayload) {
  const controller = new AbortController();
  const timerId = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  let response;
  try {
    response = await fetch(`${getApiBase()}/tasks`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        agent_id: "agent_03",
        input: inputPayload,
      }),
      signal: controller.signal,
    });
  } catch (err) {
    clearTimeout(timerId);
    if (err && err.name === "AbortError") {
      throw new ComplaintApiError("timeout", "Request aborted after 60000ms.");
    }
    throw new ComplaintApiError(
      "network",
      err && err.message ? err.message : "Network request failed."
    );
  }

  clearTimeout(timerId);

  let body = null;
  const contentType = response.headers.get("content-type") || "";
  try {
    if (contentType.includes("application/json")) {
      body = await response.json();
    } else {
      const text = await response.text();
      body = text ? { message: text } : null;
    }
  } catch (_parseErr) {
    body = null;
  }

  if (!response.ok) {
    const rawMsg =
      (body && (body.message || body.error)) || `HTTP ${response.status}`;
    const errorKey = mapBackendErrorToKey(response.status, rawMsg);
    throw new ComplaintApiError(errorKey, rawMsg, response.status);
  }

  const taskError = body && body.error;
  const output = body && body.output;
  if (
    taskError ||
    !output ||
    output.error === true ||
    output.result === "error"
  ) {
    const rawMsg =
      (output && output.message) ||
      (typeof taskError === "string" ? taskError : null) ||
      (body && body.message) ||
      "Task output reported an error.";
    const errorKey = mapBackendErrorToKey(response.status, rawMsg);
    throw new ComplaintApiError(errorKey, rawMsg, response.status);
  }

  return output;
}
