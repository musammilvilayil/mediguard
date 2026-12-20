import "@fontsource-variable/atkinson-hyperlegible-mono";
import "@fontsource-variable/atkinson-hyperlegible-next";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router";

import { AuthProvider } from "./auth/AuthContext.jsx";
import RequireAuth from "./auth/RequireAuth.jsx";
import AppLayout from "./layouts/AppLayout.jsx";
import AboutPage from "./pages/AboutPage.jsx";
import AccountPage from "./pages/AccountPage.jsx";
import CheckPage from "./pages/CheckPage.jsx";
import ChecksPage from "./pages/ChecksPage.jsx";
import HomePage from "./pages/HomePage.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import NotFoundPage from "./pages/NotFoundPage.jsx";
import RegisterPage from "./pages/RegisterPage.jsx";
import ResultPage from "./pages/ResultPage.jsx";
import StatisticsPage from "./pages/StatisticsPage.jsx";
import ActivityPage from "./pages/admin/ActivityPage.jsx";
import ManufacturersPage from "./pages/admin/ManufacturersPage.jsx";
import MedicinesPage from "./pages/admin/MedicinesPage.jsx";
import ReportsPage from "./pages/admin/ReportsPage.jsx";
import UsersPage from "./pages/admin/UsersPage.jsx";
import "./styles/base.css";
import "./styles/frame.css";
import "./styles/results.css";
import "./styles/lists.css";
import "./styles/landing.css";
import { STAFF } from "./text.js";

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<AppLayout />}>
            <Route index element={<HomePage />} />
            <Route path="about" element={<AboutPage />} />
            <Route path="login" element={<LoginPage />} />
            <Route path="register" element={<RegisterPage />} />
            <Route path="check" element={<CheckPage />} />
            <Route path="checks/:id" element={<ResultPage />} />
            <Route element={<RequireAuth />}>
              <Route path="history" element={<ChecksPage key="mine" scope="mine" />} />
              <Route path="account" element={<AccountPage />} />
            </Route>
            <Route element={<RequireAuth roles={STAFF} />}>
              <Route path="suspicious" element={<ChecksPage key="suspicious" scope="suspicious" />} />
              <Route path="statistics" element={<StatisticsPage />} />
            </Route>
            <Route path="admin" element={<RequireAuth roles={["ADMIN"]} />}>
              <Route path="checks" element={<ChecksPage key="all" scope="all" />} />
              <Route path="reports" element={<ReportsPage />} />
              <Route path="medicines" element={<MedicinesPage />} />
              <Route path="manufacturers" element={<ManufacturersPage />} />
              <Route path="activity" element={<ActivityPage />} />
              <Route path="users" element={<UsersPage />} />
            </Route>
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  </StrictMode>,
);
