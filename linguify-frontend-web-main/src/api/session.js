import api from './apiInstance';

const BASE_URL = import.meta.env.VITE_ORCHESTRATOR_URL;

// Sends the session id and the Part 2 topic so later parts join the same session (D08)
export const fetchTask = (part, sessionId = null, previousTopic = null) =>
  api.post(`${BASE_URL}/start`, { part, session_id: sessionId, previous_topic: previousTopic }, { timeout: 120000 });
