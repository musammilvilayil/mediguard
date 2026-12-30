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
  designation: "Designation",
  organisation: "Organisation",
  registration_number: "Registration number",
  package_observations: "Package observations",
  professional_assessment: "Professional assessment",
  discrepancy_note: "What differs",
  gtin: "Product number",
  amount: "Price",
  source_url: "Link to the source",
  country_code: "Country code",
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
const put = async (url, body) => (await api.put(url, body)).data;
const patch = async (url, body) => (await api.patch(url, body)).data;
const remove = async (url) => (await api.delete(url)).data;

function clean(params = {}) {
  return Object.fromEntries(
    Object.entries(params).filter(([, value]) => value !== "" && value !== null && value !== undefined),
  );
}

// --- Accounts ---
export const register = (body) => post("/auth/register", body);
export const registerProfessional = (body) => post("/auth/register/professional", body);
export const login = (body) => post("/auth/login", body);
export const getMe = (signal) => get("/auth/me", {}, signal);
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
  await download("/verifications/export", `mediguard-history.${format}`, { ...params, format });
}

async function download(url, name, params) {
  const { data } = await api.get(url, { params: clean(params), responseType: "blob" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(data);
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
}

// --- Medicines, codes and prices: open to everybody ---
export const suggestMedicines = (q, rare, signal) => get("/medicines/suggestions", { q, rare }, signal);
export const findMedicines = (params, signal) => get("/medicines", params, signal);
export const getMedicinePage = (id, signal) => get(`/medicines/${id}`, {}, signal);
export const getMedicinePrices = (id, signal) => get(`/medicines/${id}/prices`, {}, signal);
export const findRareMedicines = (params, signal) => get("/rare-medicines", params, signal);
export const getRareFilters = (signal) => get("/rare-medicines/filters", {}, signal);
export const getRareMedicine = (id, signal) => get(`/rare-medicines/${id}`, {}, signal);
export const getPrices = (id, signal) => get(`/verifications/${id}/prices`, {}, signal, passFor(id));
/** What the camera read. A photo of a code goes to scanPhoto instead. */
export const scanCode = (content) => post("/qr/scans", { content });
export function scanPhoto(photo) {
  const form = new FormData();
  form.append("image", photo);
  return post("/qr/scans/image", form);
}
export const getMyScans = (params, signal) => get("/qr/scans/mine", params, signal);
export const reportScan = (id, discrepancy_note) => post(`/qr/scans/${id}/report`, { discrepancy_note });

// --- Expert reviews and messages ---
/** The pass goes along, so that a check made before registering is not uploaded again. */
export const requestReview = (verification_id, consumer_message) =>
  post(
    "/expert-reviews",
    { verification_id, consumer_message: consumer_message?.trim() || null },
    passFor(verification_id),
  );
export const getMyReviews = (params, signal) => get("/expert-reviews/mine", params, signal);
export const getAssignedReviews = (params, signal) => get("/expert-reviews/assigned", params, signal);
export const getReviewCounts = (signal) => get("/expert-reviews/counts", {}, signal);
export const getReview = (number, signal) => get(`/expert-reviews/${number}`, {}, signal);
export const startReview = (number) => post(`/expert-reviews/${number}/start`);
export const saveDraft = (number, body) => put(`/expert-reviews/${number}/draft`, body);
export const sendResponse = (number, body) => post(`/expert-reviews/${number}/send`, body);
export const closeReview = (number, note) =>
  post(`/expert-reviews/${number}/close`, { note: note?.trim() || null });
export const getNotifications = (params, signal) => get("/notifications", params, signal);
export const markRead = async (notification_ids = null) => {
  await post("/notifications/read", { notification_ids });
  window.dispatchEvent(new Event("mediguard:read"));
};

// --- Reports ---
export const flagCheck = (verification_id, report_reason) =>
  post("/reports", { verification_id, report_reason }, passFor(verification_id));
export const getMyReports = (params, signal) => get("/reports", params, signal);

// --- Admin ---
export const getAllReviews = (params, signal) => get("/admin/expert-reviews", params, signal);
export const getProfessionals = (signal) => get("/admin/expert-reviews/professionals", {}, signal);
export const assignReview = (number, professional_id, note) =>
  post(`/admin/expert-reviews/${number}/assign`, { professional_id, note: note?.trim() || null });
export const getScans = (params, signal) => get("/admin/qr-scans", params, signal);
export const reviewScan = (id, body) => patch(`/admin/qr-scans/${id}`, body);
/** The records that all work the same way: "prices", "qr-codes", "rare-medicines" and so on. */
export const getRecords = (kind, params, signal) => get(`/admin/${kind}`, params, signal);
export const addRecord = (kind, body) => post(`/admin/${kind}`, body);
export const changeRecord = (kind, id, body) => patch(`/admin/${kind}/${id}`, body);
export const deleteRecord = (kind, id) => remove(`/admin/${kind}/${id}`);
export const getImports = (params, signal) => get("/admin/imports", params, signal);
export const getDatasets = (signal) => get("/admin/imports/datasets", {}, signal);
export const downloadTemplate = (dataset) =>
  download(`/admin/imports/template/${dataset}`, `mediguard-${dataset}.csv`, {});
export async function importFile(dataset, source_id, file) {
  const form = new FormData();
  form.append("file", file);
  form.append("dataset", dataset);
  form.append("source_id", source_id);
  return (await api.post("/admin/imports", form, { timeout: CHECK_TIMEOUT })).data;
}
export const getAnalytics = (days, signal) => get("/admin/analytics", { days }, signal);
export const getAttention = (signal) => get("/admin/attention", {}, signal);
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
