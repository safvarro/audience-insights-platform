import { Card, CardContent } from "@/components/ui/card";
import { Bell } from "lucide-react";

const NotificationsPage = () => {
  return (
    <div className="mx-40 my-5 space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-semibold">Notifications</h1>
        <p className="text-muted-foreground mt-1">
          Stay updated with your latest alerts and messages
        </p>
      </div>

      {/* Empty State */}
      <Card>
        <CardContent className="flex flex-col items-center justify-center py-16">
          <Bell className="h-12 w-12 text-muted-foreground mb-4" />
          <h3 className="text-lg font-medium">No notifications yet</h3>
          <p className="text-muted-foreground text-sm mt-1">
            When you receive notifications, they will appear here
          </p>
        </CardContent>
      </Card>
    </div>
  );
};

export default NotificationsPage;
