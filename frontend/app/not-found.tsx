import Link from "next/link";
import { FileQuestion } from "lucide-react";
import { cn } from "@/lib/utils";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div
      className={cn(
        "flex min-h-screen flex-col items-center justify-center bg-background p-4",
      )}
    >
      <Card className="w-full max-w-md">
        <CardContent className="space-y-6 pt-6">
          <div className="flex flex-col items-center space-y-4 text-center">
            <div className="flex size-12 items-center justify-center rounded-full bg-muted">
              <FileQuestion className="size-6 text-muted-foreground" />
            </div>
            <div className="space-y-2">
              <h1 className="text-2xl font-bold text-foreground">
                Page Not Found
              </h1>
              <p className="text-muted-foreground">
                The page you are looking for does not exist or has been moved.
              </p>
            </div>
          </div>

          <div className="flex justify-center">
            <Button asChild variant="default">
              <Link href="/">Go to Home</Link>
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
