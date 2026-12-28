
import { getConfiguredSystemId } from "@/services/system"
import { getAuthHeaders } from "@/services/auth"

// --------------------------------------------------
// Backend and Prometheus configuration
// --------------------------------------------------

const API_BASE_URL = (
  import.meta.env.VITE_BACKEND_URL ||
  import.meta.env.VITE_API_URL ||
  "http://localhost:8000"
).replace(/\/+$/, "")

const PROMETHEUS_URL = (
  import.meta.env.VITE_PROMETHEUS_URL ||
  "http://localhost:9090"
).replace(/\/+$/, "")

// Resolve this lazily so the login page can render before dashboard bootstrap.
const getSystemId = () => getConfiguredSystemId()

// --------------------------------------------------
// Common response handler
// --------------------------------------------------

// FastAPI returns `detail` as a string for HTTP errors, but as a list of
// { loc, msg } objects for validation errors (422).
function getErrorMessage(json, fallbackMessage) {
  const { detail, message } = json || {}

  if (typeof detail === "string" && detail) return detail

  if (Array.isArray(detail)) {
    const messages = detail
      .filter((item) => typeof item?.msg === "string")
      .map((item) => {
        const field = item.loc?.at(-1)
        return typeof field === "string" && field !== "body"
          ? `${field.replaceAll("_", " ")}: ${item.msg}`
          : item.msg
      })
    if (messages.length > 0) return messages.join(". ")
  }

  return typeof message === "string" && message ? message : fallbackMessage
}

async function handleResponse(response, fallbackMessage) {
  const text = await response.text()

  let json = {}

  if (text) {
    try {
      json = JSON.parse(text)
    } catch {
      if (response.ok) {
        return text
      }

      throw new Error(text || fallbackMessage)
    }
  }

  if (!response.ok) {
    throw new Error(getErrorMessage(json, fallbackMessage))
  }

  return json
}

// --------------------------------------------------
// Mock API endpoints
// --------------------------------------------------

export const api = {
  async purgeCache() {
    await new Promise((resolve) => setTimeout(resolve, 800))

    return {
      success: true,
      message: "Kernel cache flushed successfully",
    }
  },

  async killProcess(pid) {
    await new Promise((resolve) => setTimeout(resolve, 600))

    return {
      success: true,
      message: `Process with PID ${pid} terminated`,
    }
  },

  async runDiagnostics() {
    await new Promise((resolve) => setTimeout(resolve, 1500))

    return {
      success: true,
      stabilityIndex: 0.999,
      timestamp: new Date().toISOString(),
      issuesFound: 0,
      report: "No critical kernel anomalies or thermal throttling detected.",
    }
  },

  async exportLogs(format = "json") {
    await new Promise((resolve) => setTimeout(resolve, 1000))

    return {
      success: true,
      downloadUrl: "#",
      format,
    }
  },

  async rebootInterface(interfaceName) {
    await new Promise((resolve) => setTimeout(resolve, 1200))

    return {
      success: true,
      message: `Interface ${interfaceName} re-initialized`,
    }
  },
}

export async function registerUser(user) {
  const response = await fetch(`${API_BASE_URL}/users`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(user),
  })

  return handleResponse(response, "Failed to create operator account")
}

export async function loginUser(credentials) {
  let response
  try {
    response = await fetch(`${API_BASE_URL}/users/login`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(credentials),
    })
  } catch {
    throw new Error("Unable to reach the server. Check your connection and try again.")
  }

  // 422 means the input could not be valid credentials (e.g. password too short).
  if (response.status === 401 || response.status === 422) {
    throw new Error("Incorrect email or password. Please try again.")
  }
  if (response.status >= 500) {
    throw new Error("Something went wrong on our side. Please try again shortly.")
  }

  return handleResponse(response, "Failed to authenticate operator")
}

export async function requestPasswordReset(email) {
  const response = await fetch(`${API_BASE_URL}/users/password-reset/request`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ email }),
  })

  return handleResponse(response, "Failed to send password reset code")
}

export async function verifyPasswordResetCode({ email, code }) {
  const response = await fetch(`${API_BASE_URL}/users/password-reset/verify`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ email, code }),
  })

  return handleResponse(response, "Failed to verify password reset code")
}

export async function completePasswordReset({ email, reset_token, new_password }) {
  const response = await fetch(`${API_BASE_URL}/users/password-reset/complete`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ email, reset_token, new_password }),
  })

  return handleResponse(response, "Failed to update password")
}

export async function getUserProfile(userId) {
  const response = await fetch(`${API_BASE_URL}/users/${encodeURIComponent(userId)}`, {
    method: "GET",
    headers: {
      "Content-Type": "application/json",
      ...getAuthHeaders(),
    },
  })

  return handleResponse(response, "Failed to load your profile")
}

export async function updateUserProfile(userId, profile) {
  const response = await fetch(`${API_BASE_URL}/users/${encodeURIComponent(userId)}`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      ...getAuthHeaders(),
    },
    body: JSON.stringify({
      operator_name: profile.name,
      email: profile.email,
    }),
  })

  return handleResponse(response, "Failed to save your profile")
}

export async function createSystem(system) {
  const response = await fetch(`${API_BASE_URL}/systems`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(system),
  })

  return handleResponse(response, "Failed to create system")
}

export async function updateSystem(systemId, system) {
  const response = await fetch(`${API_BASE_URL}/systems/${encodeURIComponent(systemId)}`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      ...getAuthHeaders(),
    },
    body: JSON.stringify(system),
  })

  return handleResponse(response, "Failed to update system")
}

export async function deleteSystem(systemId) {
  const response = await fetch(`${API_BASE_URL}/systems/${encodeURIComponent(systemId)}`, {
    method: "DELETE",
    headers: {
      "Content-Type": "application/json",
      ...getAuthHeaders(),
    },
  })

  return handleResponse(response, "Failed to remove system")
}

export async function getUserSystems(userId) {
  const response = await fetch(`${API_BASE_URL}/systems/by-user/${encodeURIComponent(userId)}`, {
    method: "GET",
    headers: {
      "Content-Type": "application/json",
    },
  })

  return handleResponse(response, "Failed to load your systems")
}

export async function createMember(organizationId, member) {
  const response = await fetch(`${API_BASE_URL}/users/${encodeURIComponent(organizationId)}/members`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(member),
  })

  return handleResponse(response, "Failed to create member")
}

export async function getOrganizationMembers(organizationId) {
  const response = await fetch(`${API_BASE_URL}/users/${encodeURIComponent(organizationId)}/members`, {
    method: "GET",
    headers: {
      "Content-Type": "application/json",
    },
  })

  return handleResponse(response, "Failed to load members")
}

export async function updateMember(organizationId, memberId, member) {
  const response = await fetch(`${API_BASE_URL}/users/${encodeURIComponent(organizationId)}/members/${encodeURIComponent(memberId)}`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      ...getAuthHeaders(),
    },
    body: JSON.stringify(member),
  })

  return handleResponse(response, "Failed to update member")
}

// --------------------------------------------------
// Prometheus API
// --------------------------------------------------

export async function queryPrometheus(query) {
  const response = await fetch(
    `${PROMETHEUS_URL}/api/v1/query?query=${encodeURIComponent(query)}`
  )

  const json = await handleResponse(
    response,
    "Prometheus query failed"
  )

  if (json.status !== "success") {
    throw new Error("Prometheus query failed")
  }

  return json.data?.result || []
}

export async function queryPrometheusMetricNames() {
  const response = await fetch(
    `${PROMETHEUS_URL}/api/v1/label/__name__/values`
  )

  const json = await handleResponse(
    response,
    "Failed to retrieve Prometheus metric names"
  )

  if (
    json.status !== "success" ||
    !Array.isArray(json.data)
  ) {
    throw new Error(
      "Prometheus returned an invalid metric-name response"
    )
  }

  return json.data
}

// --------------------------------------------------
// Incident Management API
// --------------------------------------------------

export async function getIncidents(systemId = getSystemId()) {
  const url = new URL(`${API_BASE_URL}/incidents`)

  if (systemId !== null && systemId !== undefined) {
    url.searchParams.set("system_id", String(systemId))
  }

  const response = await fetch(url, {
    method: "GET",
    headers: {
      "Content-Type": "application/json",
    },
  })

  const json = await handleResponse(
    response,
    "Failed to load incidents"
  )

  return Array.isArray(json) ? json : []
}

export async function getOpenIncidents(systemId = getSystemId()) {
  const url = new URL(`${API_BASE_URL}/incidents/open`)

  if (systemId !== null && systemId !== undefined) {
    url.searchParams.set("system_id", String(systemId))
  }

  const response = await fetch(url, {
    method: "GET",
    headers: {
      "Content-Type": "application/json",
    },
  })

  const json = await handleResponse(
    response,
    "Failed to load active incidents"
  )

  return Array.isArray(json) ? json : []
}

export async function resolveIncident(incidentId) {
  const response = await fetch(
    `${API_BASE_URL}/incidents/${encodeURIComponent(incidentId)}/resolve`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(),
      },
    }
  )

  return handleResponse(
    response,
    "Failed to resolve incident"
  )
}

export async function triggerHealingAction(
  incidentId,
  payload = {}
) {
  const actionName = String(payload.action || "").trim()

  const normalizedActionKey = actionName
    .toLowerCase()
    .replace(/_/g, "-")

  const actionPayload = {
    action: actionName || "restart_service",
    target: payload.target || "nginx",
    system_id: Number(payload.system_id ?? getSystemId()),
    category: payload.category || "system",
    pid: payload.pid ?? null,

    ...(normalizedActionKey === "run-command" &&
    payload.script !== undefined &&
    payload.script !== null
      ? { script: String(payload.script) }
      : {}),
  }

  const response = await fetch(
    `${API_BASE_URL}/incidents/${encodeURIComponent(incidentId)}/approve-execute`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(actionPayload),
    }
  )

  return handleResponse(
    response,
    "Failed to trigger healing action"
  )
}

// --------------------------------------------------
// Process Inventory API
// --------------------------------------------------

export async function getProcess(system_id = getSystemId()) {
  const response = await fetch(
    `${API_BASE_URL}/processes_inventory/${encodeURIComponent(system_id)}`,
    {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    }
  )

  return handleResponse(
    response,
    "Failed to take process details"
  )
}

// --------------------------------------------------
// Service Inventory API
// --------------------------------------------------

export async function getService(system_id = getSystemId()) {
  const response = await fetch(
    `${API_BASE_URL}/services_inventory/${encodeURIComponent(system_id)}`,
    {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    }
  )

  return handleResponse(
    response,
    "Failed to fetch service details"
  )
}

// --------------------------------------------------
// Network Interface Inventory API
// --------------------------------------------------

export async function getNetworkInterfaces(system_id = getSystemId()) {
  const response = await fetch(
      `${API_BASE_URL}/network_interfaces_inventory/${encodeURIComponent(system_id)}`,
      {
        method: "GET",
        headers: {
          "Content-Type": "application/json",
        },
      }
  )

  return handleResponse(
      response,
      "Failed to fetch network interface details."
  )
}

// --------------------------------------------------
// User Rules API
// --------------------------------------------------

export async function userRules(form) {
  const payload = {
    ...form,
    system_id: form.system_id ?? getSystemId(),
  }

  const response = await fetch(
    `${API_BASE_URL}/user_rules`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(),
      },
      body: JSON.stringify(payload),
    }
  )

  return handleResponse(
    response,
    "Failed to save user rule"
  )
}

export async function getUserRules(systemId = getSystemId()) {
  const url = new URL(`${API_BASE_URL}/get_user_rules`)

  url.searchParams.set("system_id", String(systemId))

  const response = await fetch(url, {
    method: "GET",
    headers: {
      "Content-Type": "application/json",
    },
  })

  return handleResponse(
    response,
    "Failed to load user rules"
  )
}

export async function updateUserRule(ruleId, updates) {
  const response = await fetch(
    `${API_BASE_URL}/user_rules/${encodeURIComponent(ruleId)}`,
    {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(),
      },
      body: JSON.stringify(updates),
    }
  )

  return handleResponse(
    response,
    "Failed to update user rule"
  )
}

export async function deleteUserRule(ruleId) {
  const response = await fetch(
    `${API_BASE_URL}/user_rules/${encodeURIComponent(ruleId)}`,
    {
      method: "DELETE",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(),
      },
    }
  )

  return handleResponse(
    response,
    "Failed to delete user rule"
  )
}
