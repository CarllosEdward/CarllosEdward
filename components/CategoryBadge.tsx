import { getCategoryInfo } from "@/lib/classification";

const COLOR_CLASSES: Record<string, string> = {
  red: "bg-red-100 text-red-800 ring-red-200",
  orange: "bg-orange-100 text-orange-800 ring-orange-200",
  purple: "bg-purple-100 text-purple-800 ring-purple-200",
  yellow: "bg-yellow-100 text-yellow-800 ring-yellow-200",
  gray: "bg-gray-100 text-gray-700 ring-gray-200",
};

export function CategoryBadge({ category }: { category: string }) {
  const info = getCategoryInfo(category);
  const classes = COLOR_CLASSES[info.color] ?? COLOR_CLASSES.gray;
  return (
    <span
      title={info.description}
      className={`inline-flex items-center whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${classes}`}
    >
      {info.label}
    </span>
  );
}

export function NovidadeBadge({ count }: { count: number }) {
  if (count <= 0) return null;
  return (
    <span className="inline-flex items-center gap-1 whitespace-nowrap rounded-full bg-blue-600 px-2 py-0.5 text-xs font-semibold text-white">
      {count} {count === 1 ? "novidade" : "novidades"}
    </span>
  );
}
