import type { Metadata } from "next";
import { WorkspacePreview } from "@/components/workspace-preview";
export const metadata: Metadata = {
  title: "Learning workspace preview",
  robots: { index: false, follow: false },
};
export default function Preview() {
  return <WorkspacePreview />;
}
