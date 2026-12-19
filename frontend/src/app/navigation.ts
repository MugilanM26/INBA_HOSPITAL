import {
  LayoutDashboard,
  ReceiptText,
  UserRound,
  Users,
  type LucideIcon,
} from "lucide-react";

export interface NavigationItem {
  label: string;
  path: string;
  description: string;
  icon: LucideIcon;
  adminOnly?: boolean;
}

export const navigationItems: NavigationItem[] = [
  {
    label: "Dashboard",
    path: "/",
    description: "An overview of available hospital records.",
    icon: LayoutDashboard,
  },
  {
    label: "Patients",
    path: "/patients",
    description: "Register and search patient records.",
    icon: UserRound,
  },
  {
    label: "Billing",
    path: "/billing",
    description: "Create invoices and record payments.",
    icon: ReceiptText,
  },
  {
    label: "Users & Staff",
    path: "/staff",
    description: "Manage staff accounts and access.",
    icon: Users,
    adminOnly: true,
  },
];

export const pageDescriptions: Record<string, string> = Object.fromEntries(
  navigationItems.map(({ path, description }) => [path, description]),
);
