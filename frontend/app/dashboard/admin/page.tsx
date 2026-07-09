import { redirect } from "next/navigation";
import { isAdmin } from "@/lib/auth";
import AdminPageClient from "@/components/dashboard/admin/admin-page-client";

export default async function AdminPage() {
  const admin = await isAdmin();

  if (!admin) {
    redirect("/dashboard");
  }

  return <AdminPageClient />;
}
