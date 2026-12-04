import type { NextConfig } from "next";

// La app no usa funciones de servidor (sin API ni rutas dinámicas): se exporta
// como sitio estático en `out/`. NEXT_PUBLIC_BASE_PATH la publica bajo un
// subdirectorio (GitHub Pages: /<repositorio>); vacío = raíz del dominio.
const nextConfig: NextConfig = {
  output: "export",
  basePath: process.env.NEXT_PUBLIC_BASE_PATH ?? "",
  images: { unoptimized: true },
  reactStrictMode: false,
};

export default nextConfig;
