import { currentUser } from "@clerk/nextjs/server";
import { redirect } from "next/navigation";
import { hasFeatureAccess } from "@/lib/auth";

const DashboardPage = async () => {
  const canAccessAIChat = await hasFeatureAccess("ai-chat");
  if (canAccessAIChat) redirect("/dashboard/ai-chat");

  const canAccessAudiences = await hasFeatureAccess("audiences");
  if (canAccessAudiences) redirect("/dashboard/audiences");

  const user = await currentUser();
  const firstName = user?.firstName || "there";

  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center gap-4 overflow-hidden">
      <div className="flex flex-col items-center justify-center gap-4 text-center">
        <h1 className="text-3xl font-bold animate-in fade-in duration-700">
          Welcome, {firstName}!
        </h1>
        <p className="text-muted-foreground animate-in fade-in duration-700 delay-150">
          Your Audience AI Dashboard is ready.
        </p>
      </div>
    </div>
  );
};

export default DashboardPage;
