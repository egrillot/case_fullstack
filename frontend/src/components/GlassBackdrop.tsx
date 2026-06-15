import wallpaper from "../assets/wallpaper.jpg";

/** Fullscreen wallpaper image behind the frosted-glass panels. */
export default function GlassBackdrop() {
  return (
    <div
      className="wallpaper"
      style={{ backgroundImage: `url(${wallpaper})` }}
      aria-hidden
    />
  );
}
