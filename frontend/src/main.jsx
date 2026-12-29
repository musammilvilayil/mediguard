import "@fontsource-variable/archivo/wdth.css";
import "@fontsource-variable/atkinson-hyperlegible-mono";
import "@fontsource-variable/atkinson-hyperlegible-next";
import { lazy, StrictMode, Suspense } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router";

import { AuthProvider } from "./auth/AuthContext.jsx";
import RequireAuth from "./auth/RequireAuth.jsx";
import { Loading } from "./components/Feedback.jsx";
import AppLayout from "./layouts/AppLayout.jsx";
import AboutPage from "./pages/AboutPage.jsx";
import AccountPage from "./pages/AccountPage.jsx";
import CheckPage from "./pages/CheckPage.jsx";
import ChecksPage from "./pages/ChecksPage.jsx";
import HomePage from "./pages/HomePage.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import NotFoundPage from "./pages/NotFoundPage.jsx";
import NotificationsPage from "./pages/NotificationsPage.jsx";
import PricesPage from "./pages/PricesPage.jsx";
import RegisterPage from "./pages/RegisterPage.jsx";
import ResultPage from "./pages/ResultPage.jsx";
import ScanPage from "./pages/ScanPage.jsx";
import MedicinePage from "./pages/medicines/MedicinePage.jsx";
import MedicinesPage from "./pages/medicines/MedicinesPage.jsx";
import RareMedicinePage from "./pages/medicines/RareMedicinePage.jsx";
import RareMedicinesPage from "./pages/medicines/RareMedicinesPage.jsx";
import CasePage from "./pages/reviews/CasePage.jsx";
import CasesPage from "./pages/reviews/CasesPage.jsx";
import MyReviewPage from "./pages/reviews/MyReviewPage.jsx";
import MyReviewsPage from "./pages/reviews/MyReviewsPage.jsx";
import RequestReviewPage from "./pages/reviews/RequestReviewPage.jsx";
import "./styles/base.css";
import "./styles/frame.css";
import "./styles/results.css";
import "./styles/lists.css";
import "./styles/medicines.css";
import "./styles/landing.css";
import "./styles/strip.css";

// Only admins need these pages, so only they load them.
const Administration = lazy(() => import("./pages/admin/Administration.jsx"));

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
            <Route path="checks/:id/prices" element={<PricesPage />} />
            <Route path="scan" element={<ScanPage />} />
            <Route path="medicines" element={<MedicinesPage />} />
            <Route path="medicines/rare" element={<RareMedicinesPage />} />
            <Route path="medicines/rare/:id" element={<RareMedicinePage />} />
            <Route path="medicines/:id" element={<MedicinePage />} />
            <Route element={<RequireAuth />}>
              <Route path="request-review/:id" element={<RequestReviewPage />} />
              <Route path="my-reviews" element={<MyReviewsPage />} />
              <Route path="my-reviews/:number" element={<MyReviewPage />} />
              <Route path="notifications" element={<NotificationsPage />} />
              <Route path="history" element={<ChecksPage key="mine" scope="mine" />} />
              <Route path="account" element={<AccountPage />} />
            </Route>
            <Route element={<RequireAuth roles={["HEALTHCARE_PROFESSIONAL"]} />}>
              <Route path="reviews" element={<CasesPage />} />
              <Route path="reviews/:number" element={<CasePage />} />
            </Route>
            <Route element={<RequireAuth roles={["ADMIN"]} />}>
              <Route
                path="admin/*"
                element={
                  <Suspense fallback={<Loading />}>
                    <Administration />
                  </Suspense>
                }
              />
            </Route>
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  </StrictMode>,
);
