"use client";

import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { useCopyToClipboard } from "@/hooks/use-copy-to-clipboard";
import { cn } from "@/lib/utils";
import { Check, Copy } from "lucide-react";

interface CopyButtonProps {
  value: string;
  className?: string;
  copied?: boolean;
}

export function CopyButton({ value, className, copied: externalCopied }: CopyButtonProps) {
  const { copied: internalCopied, copy } = useCopyToClipboard();
  const copied = externalCopied ?? internalCopied;

  const handleClick = (e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    copy(value);
  };

  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button
          variant="ghost"
          size="icon-sm"
          onClick={handleClick}
          className={cn(
            "size-7 opacity-0 group-hover:opacity-100 transition-opacity",
            "text-zinc-400 hover:text-indigo-600 hover:bg-indigo-50",
            className
          )}
        >
          {copied ? <Check className="size-3.5 text-green-500" /> : <Copy className="size-3.5" />}
        </Button>
      </TooltipTrigger>
      <TooltipContent side="top">
        {copied ? "Copied!" : "Copy"}
      </TooltipContent>
    </Tooltip>
  );
}
