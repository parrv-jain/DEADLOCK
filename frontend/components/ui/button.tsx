import { Button as ButtonPrimitive } from "@base-ui/react/button"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "cn"

const variants = cva(
  "group/button inline-flex shrink-0 items-center justify-center rounded-lg border border-transparent bg-clip-padding text-sm font-semibold transition-all select-none text-center cursor-pointer active:not-aria-[haspopup]:translate-y-px disabled:pointer-events-none disabled:opacity-50 aria-invalid:border-destructive aria-invalid:ring-3 aria-invalid:ring-destructive/20 [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4",
  {
    variants: {
      variant: {
        default:
          "bg-primary text-primary-foreground shadow-sm hover:bg-[color-mix(in_oklch,var(--teal),black_14%)]",
        /** The one action to take on a dark surface. */
        mint: "bg-mint text-navy hover:bg-[color-mix(in_oklch,var(--mint),white_25%)]",
        "outline-navy":
          "border-navy-muted/60 bg-transparent text-white hover:bg-navy-raised",
        outline:
          "border-input bg-card hover:bg-muted hover:text-foreground aria-expanded:bg-muted aria-expanded:text-foreground",
        secondary:
          "bg-secondary text-secondary-foreground hover:bg-[color-mix(in_oklch,var(--secondary),var(--foreground)_5%)] aria-expanded:bg-secondary aria-expanded:text-secondary-foreground",
        ghost:
          "hover:bg-muted hover:text-foreground aria-expanded:bg-muted aria-expanded:text-foreground",
        destructive:
          "bg-red-soft text-red border-red/30 hover:bg-red/15 focus-visible:border-destructive/40 focus-visible:ring-destructive/20",
        link: "px-2 text-primary underline underline-offset-4",
      },
      size: {
        default: "min-h-11 gap-2 px-4 py-2",
        sm: "min-h-9 gap-1.5 px-3 py-1.5",
        lg: "min-h-13 gap-2 px-6 py-3 text-base",
        icon: "size-11",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
)

/** The look of a button, for links. Merges classes, so that a variant wins over the base. */
function buttonVariants(options?: Parameters<typeof variants>[0]) {
  return cn(variants(options))
}

function Button({
  className,
  variant = "default",
  size = "default",
  ...props
}: ButtonPrimitive.Props & VariantProps<typeof variants>) {
  return (
    <ButtonPrimitive
      data-slot="button"
      className={cn(buttonVariants({ variant, size, className }))}
      {...props}
    />
  )
}

export { Button, buttonVariants }
