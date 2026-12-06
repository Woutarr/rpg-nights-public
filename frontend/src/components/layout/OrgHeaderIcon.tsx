interface OrgHeaderIconProps {
  src: string;
  alt: string;
}

/** Fixed 40×40 header slot for organisation icons. */
export function OrgHeaderIcon({ src, alt }: OrgHeaderIconProps) {
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={src}
      alt={alt}
      width={40}
      height={40}
      className="h-10 w-10 shrink-0 rounded-md object-contain"
    />
  );
}