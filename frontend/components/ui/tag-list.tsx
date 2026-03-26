import { cn } from "@/lib/utils";

interface TagListProps {
  tags: string[];
  className?: string;
  tagClassName?: string;
}

export function TagList({ tags, className, tagClassName }: TagListProps) {
  return (
    <div className={cn("flex flex-wrap gap-2", className)}>
      {tags.map((tag, index) => (
        <span
          key={`${tag}-${index}`}
          className={cn(
            "px-3 py-1 bg-gray-100 rounded-full text-sm",
            tagClassName
          )}
        >
          {tag}
        </span>
      ))}
    </div>
  );
}
