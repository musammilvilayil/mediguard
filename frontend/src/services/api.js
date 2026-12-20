import axios from "axios";

import { keepPass, passFor } from "./passes.js";

// Same origin in every set-up: nginx proxies /api in Docker, Vite proxies it in development.
const api = axios.create({ baseURL: "/api", timeout: 30_000 });

// A check waits for its turn and then reads the photo, so it gets longer than other requests.
const CHECK_TIMEOUT = 110_000;

let token = null;
let onSessionEnd = () => {};

export function setToken(value) {
  token = value;
}

/** Called when the server no longer accepts the sign-in, for example after 60 minutes. */
export function setSessionEndHandler(handler) {
  onSessionEnd = handler;
}

api.interceptors.request.use((config) => {
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401 && token) onSessionEnd();
    return Promise.reject(error);
  },
);

const FIELD_NAMES = {
  full_name: "Full name",
  email: "Email",
  password: "Password",
  phone: "Phone",
  report_reason: "Reason",
  admin_remarks: "Remarks",
  professional_notes: "Notes",
  current_password: "Current password",
  new_password: "New password",
  medicine_name: "Name",
  composition: "Strength",
  name: "Name",
  country: "Country",
  manufacturer: "Manufacturer",
  batch_number: "Batch number",
  manufacturing_date: "Manufacturing date",
  expiry_date: "Expiry date",
};

/** Turns any failure into { message, retryable, fields } for the screen. */
export async function describeError(error) {
  let body = error.response?.data;
  if (body instanceof Blob) {
    try {
      body = JSON.parse(await body.text());
    } catch {
      body = null;
    }
  }
  if (!error.response) {
    const message =
      error.code === "ECONNABORTED"
        ? "This is taking too long. Nothing was verified. Try again in a moment."
        : "MediGuard could not be reached. Check your connection, then try again.";
    return { message, retryable: true, fields: {} };
  }
  if (!body?.detail) {
    return {
      message: "MediGuard is not available right now. Nothing was verified. Try again in a moment.",
      retryable: true,
      fields: {},
    };
  }
  const fields = {};
  for (const { field, message } of body.fields ?? []) {
    fields[field] = message.replace(/^Value error, /, "");
  }
  const unplaced = Object.entries(fields).map(([name, text]) =>
    FIELD_NAMES[name] ? `${FIELD_NAMES[name]}: ${text}` : text,
  );
  return {
    message: unplaced.length ? unplaced.join(". ") : body.detail,
    code: body.code,
    retryable: Boolean(body.retryable),
    fields,
  };
}

const get = async (url, params, signal, headers) =>
  (await api.get(url, { params: clean(params), signal, headers })).data;
const post = async (url, body, headers) => (await api.post(url, body, { headers })).data;
const patch = async (url, body) => (await api.patch(url, body)).data;
const remove = async (url) => (await api.delete(url)).data;

function clean(params = {}) {
  return Object.fromEntries(
    Object.entries(params).filter(([, value]) => value !== "" && value !== null && value !== undefined),
  );
}

// --- Accounts ---
export const register = (body) => post("/auth/register", body);
export const login = (body) => post("/auth/login", body);
export const changeProfile = (body) => patch("/auth/me", body);
export const changePassword = (body) => post("/auth/password", body);

// --- What this installation offers ---
let features = null;
/** Asked once. Without an answer, the optional parts simply stay away. */
export function getFeatures() {
  features ??= get("/features").catch(() => {
    features = null;
    return { gemini: false, demo_accounts: [], anonymous_hours: 24 };
  });
  return features;
}

// --- Checks ---
async function sendPhoto(url, photo, key, fields = {}) {
  const form = new FormData();
  form.append("image", photo);
  Object.entries(fields).forEach(([name, value]) => form.append(name, value));
  const headers = { "X-Check-Key": key };
  return (await api.post(url, form, { timeout: CHECK_TIMEOUT, headers })).data;
}
/** Reads the photo. Nothing is saved. */
export const readPackage = (photo, key) => sendPhoto("/verifications/preview", photo, key);
/** Checks the photo with the details of the form and saves the result. */
export async function checkPackage(photo, key, fields) {
  const check = await sendPhoto("/verifications", photo, key, fields);
  if (check.access_pass) keepPass(check.verification_id, check.access_pass);
  return check;
}
export const getProgress = async (key) => (await get(`/verifications/progress/${key}`)).step;
export const getCheck = (id, signal) => get(`/verifications/${id}`, {}, signal, passFor(id));
export const getExternal = (id, signal) =>
  api
    .get(`/verifications/${id}/external`, { signal, headers: passFor(id), timeout: CHECK_TIMEOUT })
    .then(({ data }) => data);
export const saveNotes = (id, professional_notes) =>
  patch(`/verifications/${id}/notes`, { professional_notes });
export const getHistory = (params, signal) => get("/verifications/history", params, signal);

export async function getPhoto(id, small, signal) {
  const { data } = await api.get(`/verifications/${id}/image`, {
    params: small ? { small } : {},
    responseType: "blob",
    signal,
    headers: passFor(id),
  });
  return data;
}

export async function downloadHistory(params, format) {
  const { data } = await api.get("/verifications/export", {
    params: clean({ ...params, format }),
    responseType: "blob",
  });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(data);
  link.download = `mediguard-history.${format}`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
}

// --- Reports ---
export const flagCheck = (verification_id, report_reason) =>
  post("/reports", { verification_id, report_reason }, passFor(verification_id));
export const getMyReports = (params, signal) => get("/reports", params, signal);

// --- Staff and admin ---
export const getStats = (days, signal) => get("/stats", { days }, signal);
export const getAdminStats = (days, signal) => get("/admin/stats", { days }, signal);
export const getReports = (params, signal) => get("/admin/reports", params, signal);
export const reviewReport = (id, body) => patch(`/admin/reports/${id}`, body);
export const getUsers = (params, signal) => get("/admin/users", params, signal);
export const addUser = (body) => post("/admin/users", body);
export const changeUser = (id, changes) => patch(`/admin/users/${id}`, changes);
export const getActivity = (params, signal) => get("/activity", params, signal);
export const getManufacturers = (params, signal) => get("/admin/manufacturers", params, signal);
export const addManufacturer = (body) => post("/admin/manufacturers", body);
export const changeManufacturer = (id, body) => patch(`/admin/manufacturers/${id}`, body);
export const deleteManufacturer = (id) => remove(`/admin/manufacturers/${id}`);
export const getMedicines = (params, signal) => get("/admin/medicines", params, signal);
export const addMedicine = (body) => post("/admin/medicines", body);
export const changeMedicine = (id, body) => patch(`/admin/medicines/${id}`, body);
export const deleteMedicine = (id) => remove(`/admin/medicines/${id}`);
export const getBatches = (id, signal) => get(`/admin/medicines/${id}/batches`, {}, signal);
export const addBatch = (id, body) => post(`/admin/medicines/${id}/batches`, body);
export const changeBatch = (id, body) => patch(`/admin/batches/${id}`, body);
export const deleteBatch = (id) => remove(`/admin/batches/${id}`);
