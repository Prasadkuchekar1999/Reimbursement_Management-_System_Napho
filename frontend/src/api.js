// Small helpers for talking to the Django API and remembering who is logged in.

export function getCurrentUser() {
  return JSON.parse(localStorage.getItem("user") || "null");
}

export function setCurrentUser(user) {
  if (user) {
    localStorage.setItem("user", JSON.stringify(user));
  } else {
    localStorage.removeItem("user");
  }
}

// Calls the API and returns the JSON response.
// Throws an Error with a readable message if the request fails.
export async function api(path, { method = "GET", body } = {}) {
  const headers = { "Content-Type": "application/json" };
  const user = getCurrentUser();
  if (user) {
    headers["X-User-Id"] = String(user.id); // mocked login
  }

  let response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers,
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("Cannot reach the server. Is the backend running?");
  }

  if (response.status === 204) {
    return null;
  }

  const data = await response.json().catch(() => null);

  if (!response.ok) {
    const error = new Error(readErrorMessage(data));
    error.status = response.status;
    // Field errors look like {"amount": ["Amount must be more than zero."]}
    error.fieldErrors = data && !data.detail ? data : {};
    throw error;
  }
  return data;
}

function readErrorMessage(data) {
  if (!data) {
    return "Something went wrong.";
  }
  if (data.detail) {
    return data.detail;
  }
  return "Please fix the highlighted fields.";
}
