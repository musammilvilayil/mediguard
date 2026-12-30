import "@fontsource-variable/atkinson-hyperlegible-mono";
import "@fontsource-variable/atkinson-hyperlegible-next";
import "@fontsource-variable/gabarito";
import { lazy, StrictMode, Suspense } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router";

import { AuthProvider } from "./context/AuthContext.jsx";
import RequireAuth from "./components/RequireAuth.jsx";
import { Loading } from "./components/Feedback.jsx";
import AppLayout from "./layouts/AppLayout.jsx";
import AboutPage from "./pages/home/AboutPage.jsx";
import AccountPage from "./pages/account/AccountPage.jsx";
import CheckPage from "./pages/verification/CheckPage.jsx";
import ChecksPage from "./pages/verification/ChecksPage.jsx";
import HomePage from "./pages/home/HomePage.jsx";
import LoginPage from "./pages/account/LoginPage.jsx";
import NotFoundPage from "./pages/home/NotFoundPage.jsx";
import NotificationsPage from "./pages/account/NotificationsPage.jsx";
import PricesPage from "./pages/price-comparison/PricesPage.jsx";
import RegisterPage from "./pages/account/RegisterPage.jsx";
import ResultPage from "./pages/verification/ResultPage.jsx";
import ScanPage from "./pages/qr-scanner/ScanPage.jsx";
import MedicinePage from "./pages/medicine-search/MedicinePage.jsx";
import MedicinesPage from "./pages/medicine-search/MedicinesPage.jsx";
import RareMedicinePage from "./pages/rare-medicines/RareMedicinePage.jsx";
import RareMedicinesPage from "./pages/rare-medicines/RareMedicinesPage.jsx";
import CasePage from "./pages/professional-dashboard/CasePage.jsx";
import CasesPage from "./pages/professional-dashboard/CasesPage.jsx";
import MyReviewPage from "./pages/consumer-dashboard/MyReviewPage.jsx";
import MyReviewsPage from "./pages/consumer-dashboard/MyReviewsPage.jsx";
import RequestReviewPage from "./pages/expert-review/RequestReviewPage.jsx";
import "./styles/base.css";
import "./styles/frame.css";
import "./styles/results.css";
import "./styles/lists.css";
import "./styles/medicines.css";
import "./styles/landing.css";
import "./styles/pack.css";

// Only admins need these pages, so only they load them.
const Administration = lazy(() => import("./pages/admin-dashboard/Administration.jsx"));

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
