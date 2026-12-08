import Image from "next/image";
import Link from "next/link";
import clsx from "clsx";

type Variant = "lime" | "forest";
type Mode = "full" | "mark";

const ASSETS = {
  lime: {
    full: "/brand/xubefx-logo-lime.png",
    mark: "/brand/xubefx-mark-lime.png",
  },
  forest: {
    full: "/brand/xubefx-logo-forest.png",
    mark: "/brand/xubefx-mark-forest.png",
  },
} as const;

/**
 * Official XubeFX lockup.
 * - `lime` on dark surfaces (hero, sidebar, dark CTAs)
 * - `forest` on light surfaces (paper headers, login card)
 */
export function XubeLogo({
  variant = "lime",
  mode = "full",
  href = "/",
  className,
  priority = false,
  height = 28,
  onNavigate,
}: {
  variant?: Variant;
  mode?: Mode;
  href?: string | null;
  className?: string;
  priority?: boolean;
  /** Visual height in px; width scales from asset aspect. */
  height?: number;
  onNavigate?: () => void;
}) {
  const src = ASSETS[variant][mode];
  const aspect = mode === "mark" ? 1.4 : 3.0;
  const width = Math.round(height * aspect);

  const img = (
    <Image
      src={src}
      alt="XubeFX"
      width={width}
      height={height}
      priority={priority}
      className={clsx("object-contain object-left", className)}
      style={{ height, width: "auto", maxWidth: "100%" }}
    />
  );

  if (href === null) return img;
  return (
    <Link href={href} onClick={onNavigate} className="inline-flex items-center" aria-label="XubeFX home">
      {img}
    </Link>
  );
}
