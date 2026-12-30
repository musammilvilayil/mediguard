import { useAuth } from "../../context/AuthContext.jsx";
import LandingPage from "./LandingPage.jsx";
import AdminHome from "../admin-dashboard/AdminHome.jsx";
import ConsumerHome from "../consumer-dashboard/ConsumerHome.jsx";
import ProfessionalHome from "../professional-dashboard/ProfessionalHome.jsx";

const HOMES = {
  CONSUMER: ConsumerHome,
  HEALTHCARE_PROFESSIONAL: ProfessionalHome,
  ADMIN: AdminHome,
};

/** Visitors see what MediGuard is. Signed-in people start at their own work. */
export default function HomePage() {
  const { user, role } = useAuth();
  const Home = user ? HOMES[role] : LandingPage;
  return <Home />;
}
