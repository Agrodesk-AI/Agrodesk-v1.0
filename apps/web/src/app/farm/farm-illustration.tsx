import Image from "next/image";

const illustrations = {
  tileBuy: "find",
  dealerStock: "dealers",
  tileRent: "rent",
  tileCommunity: "community",
} as const;

export function FarmIllustration({ action }: { action: keyof typeof illustrations }) {
  return <Image src={`/stitch/${illustrations[action]}.webp`} width={96} height={84} alt=""
    className="h-16 w-20 rounded-xl object-contain motion-safe:transition-transform motion-safe:group-hover:-translate-y-1" />;
}
