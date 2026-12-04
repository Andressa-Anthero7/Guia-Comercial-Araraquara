import { CSSProperties, useEffect, useRef, useState } from "react";
import { Category } from "../types";
import { useCategories } from "../categories";
import { CategoryIcon } from "./CategoryIcon";
import { Grid, Pause, Play } from "lucide-react";

interface CategoryListProps {
  selectedCategory: string | null;
  setSelectedCategory: (category: string | null) => void;
}

export function CategoryList({ selectedCategory, setSelectedCategory }: CategoryListProps) {
  const categories = useCategories();
  const [isPaused, setIsPaused] = useState(false);
  const viewportRef = useRef<HTMLDivElement>(null);
  const firstSetRef = useRef<HTMLDivElement>(null);
  const [loop, setLoop] = useState({ copies: 2, distance: 0 });

  useEffect(() => {
    const viewport = viewportRef.current;
    const firstSet = firstSetRef.current;
    if (!viewport || !firstSet) return;

    const measureLoop = () => {
      const setWidth = firstSet.getBoundingClientRect().width;
      if (!setWidth) return;
      const viewportWidth = viewport.getBoundingClientRect().width;
      const copies = Math.max(2, Math.ceil(viewportWidth / setWidth) + 1);
      const distance = Math.round(setWidth * 100) / 100;
      setLoop(current => current.copies === copies && current.distance === distance ? current : { copies, distance });
    };

    const observer = new ResizeObserver(measureLoop);
    observer.observe(viewport);
    observer.observe(firstSet);
    measureLoop();
    return () => observer.disconnect();
  }, [categories.length]);

  const renderCategorySet = (interactive: boolean, index: number) => (
    <div key={index} ref={index === 0 ? firstSetRef : undefined} className="flex shrink-0 items-center gap-1.5 pr-2" aria-hidden={!interactive}>
      <button
        type="button"
        aria-pressed={interactive ? selectedCategory === null : undefined}
        tabIndex={interactive ? undefined : -1}
        onClick={interactive ? () => setSelectedCategory(null) : undefined}
        className={`inline-flex h-8 shrink-0 items-center gap-1.5 rounded-full border px-2.5 text-xs font-medium transition ${selectedCategory === null ? "border-amber-200 bg-amber-50 text-amber-900" : "border-stone-200 bg-white text-stone-700 hover:border-stone-300"}`}
        id={interactive ? "category-item-all" : undefined}
      >
        <Grid className="h-4 w-4" />
        <span>Todos</span>
      </button>

      {categories.map((category: Category) => {
        const isSelected = selectedCategory === category.slug;
        return (
          <button
            type="button"
            key={category.slug}
            aria-pressed={interactive ? isSelected : undefined}
            tabIndex={interactive ? undefined : -1}
            onClick={interactive ? () => setSelectedCategory(category.slug) : undefined}
            className={`inline-flex h-8 shrink-0 items-center gap-1.5 rounded-full border px-2.5 text-xs font-medium transition ${isSelected ? "border-amber-200 bg-amber-50 text-amber-900" : "border-stone-200 bg-white text-stone-700 hover:border-stone-300"}`}
            id={interactive ? `category-item-${category.slug}` : undefined}
          >
            <CategoryIcon name={category.icon} size={16} />
            <span>{category.name}</span>
          </button>
        );
      })}
    </div>
  );

  return (
    <section aria-label="Filtrar por categoria" className="bg-white">
      <div className="mx-auto flex max-w-7xl items-center gap-2 px-4 py-1 sm:px-6 lg:px-8">
        <div ref={viewportRef} className="min-w-0 flex-1 overflow-hidden" aria-label="Carrossel automático de categorias">
          <div className={`flex w-max animate-category-marquee ${isPaused ? "is-paused" : ""}`} style={{ "--category-loop-offset": `${-loop.distance}px` } as CSSProperties}>
            {Array.from({ length: loop.copies }, (_, index) => renderCategorySet(index === 0, index))}
          </div>
        </div>
        <button
          type="button"
          onClick={() => setIsPaused((paused) => !paused)}
          aria-label={isPaused ? "Continuar carrossel de categorias" : "Pausar carrossel de categorias"}
          title={isPaused ? "Continuar" : "Pausar"}
          className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-stone-200 bg-white text-stone-600 transition hover:border-amber-300 hover:text-amber-800"
        >
          {isPaused ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
        </button>
      </div>
    </section>
  );
}
