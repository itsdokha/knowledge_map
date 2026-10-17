import "./globals.css";
import Header from "@/components/Header";
import { UserProvider } from "@/lib/user";

export const metadata = {
  title: "Knowledge Map",
  description: "Карта знаний по курсу «Теория вероятностей»",
};

export default function RootLayout({ children }) {
  return (
    <html lang="ru">
      <body>
        <UserProvider>
          <Header />
          <main>{children}</main>
        </UserProvider>
      </body>
    </html>
  );
}
