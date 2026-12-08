import type { Metadata } from "next";
import { MarketingLanding } from "@/components/MarketingLanding";

export const metadata: Metadata = {
  title: "XubeFX — Counter-ready FX for money changers",
  description:
    "Open till, post buy/sell, print deal slips, close with variance — the operating counter for Malaysia money changers. xubefx.com",
  openGraph: {
    title: "XubeFX",
    description: "Counter-ready FX for every branch.",
    url: "https://xubefx.com",
    siteName: "XubeFX",
  },
};

export default function MarketingHomePage() {
  return <MarketingLanding />;
}
