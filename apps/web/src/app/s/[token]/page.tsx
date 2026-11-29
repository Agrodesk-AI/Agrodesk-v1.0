import type { Metadata } from "next";
import PublicListingPage from "./_listing";

const API = process.env.API_URL || "http://localhost:8000";

interface Props {
  params: Promise<{ token: string }>;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { token } = await params;
  try {
    const res = await fetch(`${API}/v1/public/listings/${encodeURIComponent(token)}`, {
      cache: "no-store",
    });
    if (!res.ok) return { title: "Agrodesk" };
    const d = await res.json();
    const title = `${d.brand} ${d.model}`;
    const price = d.asking_price
      ? `₹${Number(d.asking_price).toLocaleString("en-IN")}`
      : null;
    const desc = [
      price,
      d.year ? `${d.year}` : null,
      d.hp ? `${d.hp} HP` : null,
      d.hours != null ? `${d.hours.toLocaleString("en-IN")} hrs` : null,
      d.dealer_name ? `at ${d.dealer_name}` : null,
      d.dealer_city,
    ]
      .filter(Boolean)
      .join(" · ");
    const images =
      d.photos?.length > 0
        ? [{ url: `${API}${d.photos[0]}`, width: 1200, height: 630, alt: title }]
        : [];
    return {
      title: price ? `${title} — ${price}` : title,
      description: desc,
      openGraph: {
        title: price ? `${title} — ${price}` : title,
        description: desc,
        type: "website",
        images,
      },
    };
  } catch {
    return { title: "Agrodesk" };
  }
}

export default function Page() {
  return <PublicListingPage />;
}
