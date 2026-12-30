import { Navigate, Route, Routes } from "react-router";

import AdminLayout from "../../layouts/AdminLayout.jsx";
import ChecksPage from "../verification/ChecksPage.jsx";
import CasePage from "../professional-dashboard/CasePage.jsx";
import CasesPage from "../professional-dashboard/CasesPage.jsx";
import ActivityPage from "./ActivityPage.jsx";
import AnalyticsPage from "./AnalyticsPage.jsx";
import ImportsPage from "./ImportsPage.jsx";
import ManufacturersPage from "./ManufacturersPage.jsx";
import AdminMedicinesPage from "./MedicinesPage.jsx";
import ProfessionalsPage from "./ProfessionalsPage.jsx";
import RecordsPage from "./RecordsPage.jsx";
import ReportsPage from "./ReportsPage.jsx";
import ScansPage from "./ScansPage.jsx";
import StatisticsPage from "./StatisticsPage.jsx";
import UsersPage from "./UsersPage.jsx";

/** Every page below /admin. */
export default function Administration() {
  return (
    <Routes>
      <Route element={<AdminLayout />}>
        <Route index element={<Navigate to="/admin/reviews" replace />} />
        <Route path="reviews" element={<CasesPage />} />
        <Route path="reviews/:number" element={<CasePage />} />
        <Route path="professionals" element={<ProfessionalsPage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route path="checks" element={<ChecksPage key="all" scope="all" />} />
        <Route path="users" element={<UsersPage />} />
        <Route path="medicines" element={<AdminMedicinesPage />} />
        <Route path="manufacturers" element={<ManufacturersPage />} />
        <Route path="qr-scans" element={<ScansPage />} />
        <Route path="imports" element={<ImportsPage />} />
        <Route path="analytics" element={<AnalyticsPage />} />
        <Route path="results" element={<StatisticsPage />} />
        <Route path="activity" element={<ActivityPage />} />
        {/* Ingredients, information, prices, codes, rare medicines and sources. */}
        <Route path=":kind" element={<RecordsPage />} />
      </Route>
    </Routes>
  );
}
