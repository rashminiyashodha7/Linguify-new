import api from './apiInstance';

const BASE_URL = import.meta.env.VITE_ORCHESTRATOR_URL;

// Sends the session id and the Part 2 topic so later parts join the same session (D08). A new session can be on
// the workplace / interview track, or a recruiter's screening task (fixed for the rest of the session).
export const fetchTask = (part, sessionId = null, previousTopic = null, { track = null, screeningId = null } = {}) =>
  api.post(`${BASE_URL}/start`, {
    part, session_id: sessionId, previous_topic: previousTopic,
    track: track || undefined, screening_id: screeningId || undefined,
  }, { timeout: 120000 });
