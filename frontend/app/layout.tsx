import "@fontsource-variable/manrope";
import "./globals.css";
export const metadata = { title: "VoxDesk · Voice console" };
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
