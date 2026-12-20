/* Agent 02 API facade. Reuses the shared Fetch client; no second API layer. */
import { api } from "../../js/api/api.js";

export const leaveApi = {
  status: () => api.leaveStatus(),
  demoIdentities: () => api.get("/agents/leave/demo-identities"),
  submit: (payload) => api.leaveSubmit(payload),
  task: (input, conversationId) => api.leaveTask(input, conversationId),
  requests: (params) => api.leaveRequests(params),
  request: (id) => api.leaveRequest(id),
  balance: (params) => api.leaveBalance(params),
  availability: (params) => api.leaveTeamAvailability(params),
  modify: (id, payload) => api.leaveModify(id, payload),
  cancel: (id, payload) => api.leaveCancel(id, payload),
  appeal: (payload) => api.leaveAppeals(payload),
  appealStatus: (id) => api.get(`/agents/leave/appeals/${encodeURIComponent(id)}`),
  metrics: () => api.leaveMetrics(),
  reviews: () => api.leaveReviews(),
  decide: (id, payload) => api.leaveReviewDecision(id, payload),
  history: (id) => api.leaveDecisionHistory(id),
  policies: () => api.leavePolicies(),
  createPolicy: (payload) => api.leaveCreatePolicy(payload),
  conflictSettings: () => api.leaveConflictSettings(),
  autonomy: (payload) => api.leaveAutonomy(payload),
  outbox: () => api.leaveOutbox(),
};
