"use client";

import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { useDataSources } from "@/hooks/use-admin-data";
import { useCategories, useCategoryMetadata } from "@/hooks/use-audience-data";
import { useChatSessions } from "@/hooks/use-chat-sessions";
import { deleteChatSession, getSlugFromCategory } from "@/lib/api";
import { ChatSession } from "@/types/ai-chat";
import { cn, sortCategories } from "@/lib/utils";
import { SignedIn, UserButton, useUser } from "@clerk/nextjs";
import { faHubspot, faMeta, faSalesforce } from "@fortawesome/free-brands-svg-icons";
import { faCircleNodes, faCreditCard, faHeadset, faLightbulb, faUserGear, faUsers, faUsersViewfinder } from "@fortawesome/free-solid-svg-icons";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import {
  ChevronUp,
  Ellipsis,
  Loader2,
  Plus,
  Sparkles,
  Trash2,
} from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useMemo } from "react";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuAction,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarMenuSub,
  SidebarMenuSubButton,
  SidebarMenuSubItem,
  SidebarRail,
  SidebarTrigger,
  useSidebar,
} from "../ui/sidebar";

const activeClass =
  "data-[active=true]:bg-[#F6F5FF] data-[active=true]:text-[#08061A]";
const subActiveClass = "data-[active=true]:bg-[#F6F5FF]/20";

function groupSessionsByDate(
  sessions: ChatSession[],
): { label: string; items: ChatSession[] }[] {
  const now = new Date();
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const startOfYesterday = new Date(startOfToday.getTime() - 86_400_000);
  const startOfLastWeek = new Date(startOfToday.getTime() - 7 * 86_400_000);

  const buckets: Record<string, ChatSession[]> = {
    Today: [],
    Yesterday: [],
    "Last week": [],
    Earlier: [],
  };

  for (const session of sessions) {
    const date = session.updated_at ? new Date(session.updated_at) : new Date(0);
    if (date >= startOfToday) buckets["Today"].push(session);
    else if (date >= startOfYesterday) buckets["Yesterday"].push(session);
    else if (date >= startOfLastWeek) buckets["Last week"].push(session);
    else buckets["Earlier"].push(session);
  }

  return Object.entries(buckets)
    .filter(([, items]) => items.length > 0)
    .map(([label, items]) => ({ label, items }));
}

function ChatSessionsSubList({ pathname }: { pathname: string }) {
  const searchParams = useSearchParams();
  const router = useRouter();
  const activeSessionId = pathname.startsWith("/dashboard/ai-chat") ? searchParams.get("session") : null;
  const { sessions: chatSessions, isLoading: isLoadingChatSessions, refreshSessions } = useChatSessions();

  const handleDelete = async (sessionId: string) => {
    try {
      await deleteChatSession(sessionId);
      refreshSessions();
      if (sessionId === activeSessionId) {
        router.push("/dashboard/ai-chat");
      }
    } catch {
      // silently fail
    }
  };

  if (isLoadingChatSessions) {
    return (
      <SidebarMenuSubItem>
        <div className="flex items-center gap-2 px-2 py-1.5 text-sm text-muted-foreground">
          <Loader2 className="h-4 w-4 animate-spin" />
          <span>Loading...</span>
        </div>
      </SidebarMenuSubItem>
    );
  }

  if (chatSessions.length === 0) {
    return (
      <SidebarMenuSubItem>
        <div className="px-2 py-1.5 text-sm text-muted-foreground">
          No conversations yet
        </div>
      </SidebarMenuSubItem>
    );
  }

  return (
    <>
      {groupSessionsByDate(chatSessions).map(({ label, items }) => (
        <div key={label}>
          <div className="px-2 pt-2 pb-1">
            <p className="text-[10px] font-semibold text-muted-foreground/60 uppercase tracking-wide">
              {label}
            </p>
          </div>
          {items.map((session) => (
            <SidebarMenuSubItem key={session.session_id} className="group/session relative">
              <SidebarMenuSubButton
                asChild
                isActive={session.session_id === activeSessionId}
                className={cn(subActiveClass, "group-hover/session:pr-7 group-hover/session:bg-[#F6F5FF]/10")}
              >
                <Link href={`/dashboard/ai-chat?session=${session.session_id}`}>
                  <span className="truncate">{session.title || "New chat"}</span>
                </Link>
              </SidebarMenuSubButton>
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <button
                    className="absolute right-0 top-1/2 -translate-y-1/2 opacity-0 group-hover/session:opacity-100 focus:opacity-100 data-[state=open]:opacity-100 h-6 w-6 flex items-center justify-center rounded-md text-muted-foreground hover:text-white cursor-pointer transition-opacity"
                  >
                    <Ellipsis className="h-4 w-4" />
                  </button>
                </DropdownMenuTrigger>
                <DropdownMenuContent side="right" align="start" className="w-40">
                  <DropdownMenuItem
                    onClick={() => handleDelete(session.session_id)}
                    className="text-red-500 focus:text-red-500 focus:bg-red-500/10"
                  >
                    <Trash2 className="h-4 w-4" />
                    <span>Delete</span>
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            </SidebarMenuSubItem>
          ))}
        </div>
      ))}
    </>
  );
}

export default function AppSidebar() {
  const pathname = usePathname();
  const router = useRouter();
  const { user } = useUser();
  const { state } = useSidebar();
  const isCollapsed = state === "collapsed";
  const isIntegrationsActive = pathname === "/dashboard/integrations";
  const isAudienceActive = pathname.startsWith("/dashboard/audiences");
  const isAdminActive = pathname.startsWith("/dashboard/admin");
  const isAdmin = user?.publicMetadata?.admin === true;
  const { data: categoriesData, isLoading: isLoadingCategories } =
    useCategories();
  const { data: categoryMetadataList } = useCategoryMetadata();
  const { data: dataSources } = useDataSources();

  const audienceItems = useMemo(() => {
    if (!categoriesData?.categories) return [];

    const sourceMap = new Map(
      (categoryMetadataList ?? []).map((m) => [m.category, m.persona_generation_source])
    );

    const all = categoriesData.categories
      .filter((cat) => cat !== "Unknown")
      .map((category) => ({
        title: category,
        url: `/dashboard/audiences/${getSlugFromCategory(category)}`,
        isAiGenerated: sourceMap.get(category) === "ai_generated",
      }));

    const regular = sortCategories(
      all.filter((i) => !i.isAiGenerated).map((i) => i.title)
    ).map((title) => all.find((i) => i.title === title)!);

    const aiGenerated = all.filter((i) => i.isAiGenerated);

    return [...regular, ...aiGenerated];
  }, [categoriesData, categoryMetadataList]);

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader className="ml-1.5 mt-2 mb-4">
        {/* Icon-only logo (visible when collapsed) */}
        <div className="group-data-[collapsible=icon]:block hidden w-fit mx-auto">
          <Image
            src="/logos/Audience Logo - Secondary.png"
            alt="Audience Logo Icon"
            height={24}
            width={24}
            unoptimized
          />
        </div>

        {/* Full logo (hidden when collapsed) */}
        <Image
          src="/logos/Audience AI Logo - Full (W).png"
          alt="Audience AI Logo"
          height={20}
          width={140}
          unoptimized
          className="group-data-[collapsible=icon]:opacity-0 group-data-[collapsible=icon]:h-0 overflow-hidden transition-[opacity] duration-200 ease-linear"
        />

        {/* Title + Bell + Toggle */}
        <div className="flex items-center justify-between pr-2 overflow-hidden whitespace-nowrap">
          <p className="text-sm font-semibold group-data-[collapsible=icon]:opacity-0 transition-[opacity] duration-200 ease-linear whitespace-nowrap min-w-0 overflow-hidden">
            {dataSources?.find((ds) => ds.name === user?.publicMetadata?.dataSource)?.display_name || (user?.publicMetadata?.dataSource as string)}
          </p>
          <div className="flex items-center gap-2 shrink-0">
            {/* <a href="/dashboard/notifications" className="group-data-[collapsible=icon]:hidden">
              <Bell className="h-5 w-5" />
            </a> */}
            <Tooltip>
              <TooltipTrigger asChild>
                <SidebarTrigger />
              </TooltipTrigger>
              <TooltipContent
                side="right"
                align="center"
                hidden={!isCollapsed}
              >
                Toggle Sidebar
              </TooltipContent>
            </Tooltip>
          </div>
        </div>

      </SidebarHeader>

      {/* New Chat Button */}
      <div className="px-3 mb-2">
        <Tooltip>
          <TooltipTrigger asChild>
            <button
              onClick={() => router.push("/dashboard/ai-chat")}
              className="flex items-center gap-2 w-full rounded-md border border-[#F6F5FF]/20 px-3 py-2 text-sm font-medium text-[#F6F5FF] hover:bg-[#F6F5FF]/10 transition-colors cursor-pointer group-data-[collapsible=icon]:justify-center group-data-[collapsible=icon]:px-0"
            >
              <Plus className="h-4 w-4 shrink-0" />
              <span className="group-data-[collapsible=icon]:hidden">New Chat</span>
            </button>
          </TooltipTrigger>
          <TooltipContent
            side="right"
            align="center"
            hidden={!isCollapsed}
          >
            New Chat
          </TooltipContent>
        </Tooltip>
      </div>

      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupContent>
            <SidebarMenu>
              {/* 1. AI Chat (collapsible) */}
              <Collapsible defaultOpen className="group/collapsible-chat">
                <SidebarMenuItem>
                  <SidebarMenuButton
                    asChild
                    isActive={pathname.startsWith("/dashboard/ai-chat")}
                    className={activeClass}
                    tooltip="AI Chat"
                  >
                    <Link href="/dashboard/ai-chat" data-onboarding="ai-chat-sidebar">
                      <Sparkles className="h-4 w-4" />
                      <span className="group-data-[collapsible=icon]:opacity-0 transition-[opacity] duration-200 ease-linear whitespace-nowrap">AI Chat</span>
                    </Link>
                  </SidebarMenuButton>
                  <CollapsibleTrigger asChild>
                    <SidebarMenuAction className="peer-data-[active=true]/menu-button:text-[#08061A]">
                      <ChevronUp className="transition-transform group-data-[state=open]/collapsible-chat:rotate-180" />
                    </SidebarMenuAction>
                  </CollapsibleTrigger>
                  <CollapsibleContent>
                    <SidebarMenuSub>
                      <Suspense fallback={
                        <SidebarMenuSubItem>
                          <div className="flex items-center gap-2 px-2 py-1.5 text-sm text-muted-foreground">
                            <Loader2 className="h-4 w-4 animate-spin" />
                            <span>Loading...</span>
                          </div>
                        </SidebarMenuSubItem>
                      }>
                        <ChatSessionsSubList pathname={pathname} />
                      </Suspense>
                    </SidebarMenuSub>
                  </CollapsibleContent>
                </SidebarMenuItem>
              </Collapsible>

              {/* 2. Audiences (collapsible) */}
              <Collapsible defaultOpen className="group/collapsible">
                <SidebarMenuItem>
                  <SidebarMenuButton
                    asChild
                    isActive={isAudienceActive}
                    className={activeClass}
                    tooltip="Audiences"
                  >
                    <Link href="/dashboard/audiences/">
                      <FontAwesomeIcon icon={faUsersViewfinder} className="h-4 w-4" />
                      <span className="group-data-[collapsible=icon]:opacity-0 transition-[opacity] duration-200 ease-linear whitespace-nowrap">Audiences</span>
                    </Link>
                  </SidebarMenuButton>
                  <CollapsibleTrigger asChild>
                    <SidebarMenuAction className="peer-data-[active=true]/menu-button:text-[#08061A]">
                      <ChevronUp className="transition-transform group-data-[state=open]/collapsible:rotate-180" />
                    </SidebarMenuAction>
                  </CollapsibleTrigger>
                  <CollapsibleContent>
                    <SidebarMenuSub>
                      {isLoadingCategories ? (
                        <SidebarMenuSubItem>
                          <div className="flex items-center gap-2 px-2 py-1.5 text-sm text-muted-foreground">
                            <Loader2 className="h-4 w-4 animate-spin" />
                            <span>Loading...</span>
                          </div>
                        </SidebarMenuSubItem>
                      ) : (
                        audienceItems.map((item) => (
                          <SidebarMenuSubItem key={item.title}>
                            <SidebarMenuSubButton
                              asChild
                              isActive={pathname === item.url}
                              className={subActiveClass}
                            >
                              <Link href={item.url}>
                                {item.isAiGenerated && (
                                  <Sparkles size={5} className="shrink-0 text-[#F6F5FF]/45" />
                                )}
                                <span className="truncate">{item.title}</span>
                              </Link>
                            </SidebarMenuSubButton>
                          </SidebarMenuSubItem>
                        ))
                      )}
                    </SidebarMenuSub>
                  </CollapsibleContent>
                </SidebarMenuItem>
              </Collapsible>

              {/* 3. Leads */}
              <SidebarMenuItem>
                <SidebarMenuButton
                  asChild
                  isActive={pathname === "/dashboard/leads"}
                  className={activeClass}
                  tooltip="Leads"
                >
                  <Link href="/dashboard/leads" data-onboarding="leads-sidebar">
                    <FontAwesomeIcon icon={faUsers} className="h-4 w-4" />
                    <span>Leads</span>
                  </Link>
                </SidebarMenuButton>
              </SidebarMenuItem>

              <div className="bg-[#F6F5FF]/12 w-full h-px rounded-full my-2 group-data-[collapsible=icon]:opacity-0 group-data-[collapsible=icon]:my-0 transition-[opacity,margin] duration-200 ease-linear" />

              {/* 4. Integrations */}
              <SidebarMenuItem>
                <SidebarMenuButton
                  asChild
                  isActive={isIntegrationsActive}
                  className={activeClass}
                  tooltip="Integrations"
                >
                  <Link href="/dashboard/integrations" className="flex items-center justify-between w-full">
                    <span className="flex items-center gap-2">
                      <FontAwesomeIcon icon={faCircleNodes} className="h-4 w-4" />
                      <span className="group-data-[collapsible=icon]:opacity-0 transition-[opacity] duration-200 ease-linear whitespace-nowrap">Integrations</span>
                    </span>
                    <span className={cn("flex items-center gap-0.5 rounded p-1.5 group-data-[collapsible=icon]:opacity-0 transition-[opacity] duration-200 ease-linear", isIntegrationsActive ? "bg-[#08061A]/15" : "bg-[#F6F5FF]/10")}>
                      <FontAwesomeIcon icon={faMeta} className="h-3 w-3 text-[#1877F2]" />
                      <FontAwesomeIcon icon={faHubspot} className="h-3 w-3 text-[rgb(255,122,89)]" />
                      <FontAwesomeIcon icon={faSalesforce} className="h-3 w-3 text-[rgb(23,152,193)]" />
                    </span>
                  </Link>
                </SidebarMenuButton>
              </SidebarMenuItem>

              {/* 5. Support */}
              <SidebarMenuItem>
                <SidebarMenuButton
                  asChild
                  isActive={pathname === "/dashboard/support"}
                  className={activeClass}
                  tooltip="Support"
                >
                  <Link href="/dashboard/support">
                    <FontAwesomeIcon icon={faHeadset} className="h-4 w-4" />
                    <span>Support</span>
                  </Link>
                </SidebarMenuButton>
              </SidebarMenuItem>
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>

        {/* Admin Section */}
        {isAdmin && (
          <SidebarGroup>
            <SidebarGroupLabel>Admin</SidebarGroupLabel>
            <SidebarGroupContent>
              <SidebarMenu>
                <SidebarMenuItem>
                  <SidebarMenuButton
                    asChild
                    isActive={isAdminActive}
                    className={activeClass}
                    tooltip="User Management"
                  >
                    <Link href="/dashboard/admin">
                      <FontAwesomeIcon icon={faUserGear} className="h-4 w-4" />
                      <span>User Management</span>
                    </Link>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              </SidebarMenu>
            </SidebarGroupContent>
          </SidebarGroup>
        )}
      </SidebarContent>

      <SidebarFooter className="items-center">
        <SignedIn>
          <div className={cn("px-2 py-2", isCollapsed ? "self-center" : "self-start")}>
            <UserButton
              showName={!isCollapsed}
              appearance={{
                elements: {
                  avatarBox: "h-5 w-5 order-first",
                  userButtonTrigger: "flex flex-row",
                  userButtonOuterIdentifier: { color: "#F6F5FF" },
                },
              }}
            />
          </div>
        </SignedIn>
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  );
}
