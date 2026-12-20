import { useAuth } from "../auth/AuthContext.jsx";
import LandingPage from "./LandingPage.jsx";
import AdminHome from "./home/AdminHome.jsx";
import ClinicianHome from "./home/ClinicianHome.jsx";
import ConsumerHome from "./home/ConsumerHome.jsx";
import PharmacistHome from "./home/PharmacistHome.jsx";

const HOMES = {
  CONSUMER: ConsumerHome,
  PHARMACIST: PharmacistHome,
  HEALTHCARE_PROFESSIONAL: ClinicianHome,
  ADMIN: AdminHome,
};

/** Visitors see what MediGuard is. Signed-in people start at their own work. */
export default function HomePage() {
  const { user } = useAuth();
  const Home = user ? HOMES[user.role] : LandingPage;
  return <Home />;
}
