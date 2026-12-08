"use client";

import { Suspense } from "react";
import DashboardInner from "./DashboardInner";

export default function DashboardPage() {
  return (
    <Suspense fallback={<div className="text-[#718079]">Loading dashboard…</div>}>
      <DashboardInner />
    </Suspense>
  );
}
