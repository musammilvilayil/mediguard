import { useAuth } from "../auth/AuthContext.jsx";
import LandingPage from "./LandingPage.jsx";
import AdminHome from "./home/AdminHome.jsx";
import ConsumerHome from "./home/ConsumerHome.jsx";
import ProfessionalHome from "./home/ProfessionalHome.jsx";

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
