import { Button } from "@/components/ui/button";
import { SignInButton } from "@clerk/nextjs";
import { auth } from "@clerk/nextjs/server";
import { redirect } from "next/navigation";


export default async function HomePage() {
  const { userId } = await auth();

  if (userId) {
    redirect("/dashboard");
  }

  return (
    <main className="relative min-h-screen flex items-center justify-center overflow-hidden animate-gradient-cycle">
      <div className="relative z-10 flex flex-col items-center justify-center gap-6 px-4 text-center">
        <h1 className="text-4xl md:text-5xl lg:text-6xl font-bold tracking-tight max-w-3xl animate-in fade-in duration-700">
          Audience AI
        </h1>
        <p className="text-lg md:text-xl text-muted-foreground max-w-md animate-in fade-in duration-700 delay-150">
          Using AI to Build a Smarter Funnel
        </p>
        <div className="animate-in fade-in duration-700 delay-300">
          <SignInButton mode="modal">
            <Button size="lg">Sign In</Button>
          </SignInButton>
        </div>
      </div>
    </main>
  );
}
