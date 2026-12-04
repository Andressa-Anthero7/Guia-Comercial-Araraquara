import { useState } from "react";
import { Menu, X, PlusCircle, Building2 } from "lucide-react";
import { BrandLogo } from "./BrandLogo";
import { HeaderWeather } from "./HeaderWeather";

interface HeaderProps {
  onOpenRegisterModal: () => void;
  activeSection: string;
  setActiveSection: (section: string) => void;
}

export function Header({
  onOpenRegisterModal,
  activeSection,
  setActiveSection
}: HeaderProps) {
  const [isOpen, setIsOpen] = useState(false);

  const navItems = [
    { id: "comercios", label: "Anunciantes" },
    { id: "cupons", label: "Cupons" },
    { id: "eventos", label: "Eventos" },
    { id: "telefones", label: "Telefones" },
    { id: "faq", label: "FAQ" }
  ];

  const handleNavClick = (sectionId: string) => {
    setActiveSection(sectionId);
    setIsOpen(false);

    if (sectionId === "eventos") { window.location.assign("/eventos/"); return; }
    if (/^\/eventos\/?$/.test(window.location.pathname)) { window.location.assign(`/#${sectionId}`); return; }

    const element = document.getElementById(sectionId);
    if (element) {
      element.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  return (
    <header className="relative z-40 w-full border-b border-stone-200 bg-white/90 backdrop-blur-md">
      <div className="mx-auto flex h-14 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
        <button
          type="button"
          aria-label="Guia Comercial Araraquara — página inicial"
          onClick={() => handleNavClick("comercios")}
          className="flex shrink-0 cursor-pointer items-center rounded focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-500"
          id="header-logo"
        >
          <BrandLogo className="w-[112px]" />
        </button>

        <nav aria-label="Navegação principal" className="hidden md:flex md:items-center md:space-x-4">
          {navItems.map((item) => (
            <button
              key={item.id}
              onClick={() => handleNavClick(item.id)}
              className={`text-sm font-medium transition-colors hover:text-amber-600 ${
                activeSection === item.id ? "text-amber-700 font-semibold" : "text-stone-600"
              }`}
              id={`nav-item-${item.id}`}
            >
              {item.label}
            </button>
          ))}
        </nav>

        <div className="hidden md:flex md:items-center md:space-x-3">

          <button
            onClick={onOpenRegisterModal}
            className="flex items-center space-x-2 rounded-lg px-3 py-2 text-sm font-medium text-stone-600 transition-colors hover:bg-stone-100"
            id="register-business-btn-desktop"
          >
            <PlusCircle className="h-4 w-4 text-stone-500" />
            <span>Divulgar empresa</span>
          </button>
        </div>

        <div className="flex items-center space-x-2 md:hidden">
          <button
            onClick={onOpenRegisterModal}
            className="flex h-9 w-9 items-center justify-center rounded-lg bg-stone-100 text-stone-700 hover:bg-stone-200"
            title="Divulgar empresa"
            id="register-business-btn-mobile-icon"
          >
            <Building2 className="h-4 w-4" />
          </button>
          <button
            aria-label={isOpen ? "Fechar menu" : "Abrir menu"}
            aria-expanded={isOpen}
            aria-controls="public-mobile-menu"
            onClick={() => setIsOpen(!isOpen)}
            className="flex h-9 w-9 items-center justify-center rounded-lg border border-stone-200 text-stone-700 hover:bg-stone-50"
            id="mobile-menu-toggle"
          >
            {isOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      <HeaderWeather />

      {isOpen && (
        <div id="public-mobile-menu" className="absolute inset-x-0 top-full border-b border-stone-200 bg-white px-4 pt-2 pb-4 shadow-lg md:hidden">
          <div className="space-y-1">
            {navItems.map((item) => (
              <button
                key={item.id}
                onClick={() => handleNavClick(item.id)}
                className={`block w-full rounded-lg px-3 py-2.5 text-left text-base font-medium ${
                  activeSection === item.id ? "bg-amber-50 text-amber-700" : "text-stone-600 hover:bg-stone-50"
                }`}
                id={`mobile-nav-item-${item.id}`}
              >
                {item.label}
              </button>
            ))}
          </div>
          <div className="mt-4 border-t border-stone-100 pt-4">

            <button
              onClick={() => {
                setIsOpen(false);
                onOpenRegisterModal();
              }}
              className="flex w-full items-center justify-center space-x-2 rounded-lg bg-stone-900 py-3 text-sm font-semibold text-white shadow-sm hover:bg-stone-800"
              id="register-business-btn-mobile"
            >
              <PlusCircle className="h-4 w-4 text-stone-500" />
              <span>Anunciar negocio</span>
            </button>
          </div>
        </div>
      )}
    </header>
  );
}
