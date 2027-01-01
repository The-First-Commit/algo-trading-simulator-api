// Use the existing Vite and Nginx API proxy.
const API_BASE = (import.meta.env.VITE_API_BASE_URL || "/api")
  .replace(/\/+$/, "");

export async function apiRequest(path, options = {}) {
  const { token, body, ...requestOptions } = options;

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 15000);

  try {
    const response = await fetch(`${API_BASE}${path}`, {
      ...requestOptions,
      signal: controller.signal,
      headers: {
        ...(body !== undefined
          ? { "Content-Type": "application/json" }
          : {}),
        ...(token
          ? { Authorization: `Bearer ${token}` }
          : {}),
      },
      body: body === undefined
        ? undefined
        : JSON.stringify(body),
    });

    const data = await response.json().catch(() => null);

    if (!response.ok) {
      const detail = data?.detail;

      const message = Array.isArray(detail)
        ? detail.map(item => item.msg).join(". ")
        : typeof detail === "string"
          ? detail
          : "Request failed. Please try again.";

      const error = new Error(message);
  error.status = response.status;
  throw error;
    }

    if (data === null) {
      throw new Error("Unexpected server response.");
    }

    return data;

  } catch (error) {

    if (error.name === "AbortError") {
      throw new Error("Request timed out.");
    }

    if (error instanceof TypeError) {
      throw new Error("Unable to connect to the API.");
    }

    throw error;

  } finally {
    clearTimeout(timeout);
  }
}

export const registerUser = body =>
  apiRequest("/auth/register", {
    method: "POST",
    body,
  });

export const loginUser = body =>
  apiRequest("/auth/login", {
    method: "POST",
    body,
  });

export const getProfile = token =>
  apiRequest("/auth/me", { token });
// Fetch the authenticated user's portfolio summary.
export const getPortfolio = token =>
  apiRequest("/portfolio/summary", { token });
// Retrieve supported market assets.
export function getMarketAssets(
  token,
  { search = "", assetType = "", limit = 20, offset = 0 } = {}
) {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });

  if (search.trim()) {
    params.set("search", search.trim());
  }

  if (assetType) {
    params.set("asset_type", assetType);
  }

  return apiRequest(`/market/assets?${params}`, { token });
}


// Retrieve the selected asset's market quote.
export function getMarketQuote(token, assetId) {
  return apiRequest(
    `/market/assets/${encodeURIComponent(assetId)}/quote`,
    { token }
  );
}

// Execute an authenticated paper trading order.
export function submitTrade(token, order) {
  return apiRequest("/trades", {
    method: "POST",
    token,
    body: order,
  });
}

// Retrieve authenticated transaction history.
export function getTransactions(
  token,
  {
    transactionType = "",
    limit = 20,
    offset = 0,
  } = {}
) {

  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });

  if (transactionType) {
    params.set(
      "transaction_type",
      transactionType
    );
  }

  return apiRequest(
    `/transactions?${params}`,
    { token }
  );
}