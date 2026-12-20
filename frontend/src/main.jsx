import "@fontsource-variable/atkinson-hyperlegible-mono";
import "@fontsource-variable/atkinson-hyperlegible-next";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router";

import { AuthProvider } from "./auth/AuthContext.jsx";
import RequireAuth from "./auth/RequireAuth.jsx";
import AppLayout from "./layouts/AppLayout.jsx";
import AboutPage from "./pages/AboutPage.jsx";
import CheckPage from "./pages/CheckPage.jsx";
import ChecksPage from "./pages/ChecksPage.jsx";
import HomePage from "./pages/HomePage.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import NotFoundPage from "./pages/NotFoundPage.jsx";
import RegisterPage from "./pages/RegisterPage.jsx";
import ResultPage from "./pages/ResultPage.jsx";
import StatisticsPage from "./pages/StatisticsPage.jsx";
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
            <Route element={<RequireAuth />}>
              <Route path="check" element={<CheckPage />} />
              <Route path="checks/:id" element={<ResultPage />} />
              <Route path="history" element={<ChecksPage key="mine" scope="mine" />} />
            </Route>
            <Route element={<RequireAuth roles={STAFF} />}>
              <Route path="suspicious" element={<ChecksPage key="suspicious" scope="suspicious" />} />
              <Route path="statistics" element={<StatisticsPage />} />
            </Route>
            <Route path="admin" element={<RequireAuth roles={["ADMIN"]} />}>
              <Route path="checks" element={<ChecksPage key="all" scope="all" />} />
              <Route path="reports" element={<ReportsPage />} />
              <Route path="medicines" element={<MedicinesPage />} />
              <Route path="users" element={<UsersPage />} />
            </Route>
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  </StrictMode>,
);
