import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { ChevronRight, Home } from 'lucide-react';

export interface BreadcrumbItem {
  label: string;
  path?: string;
}

export interface BreadcrumbsProps {
  customItems?: BreadcrumbItem[];
}

export const Breadcrumbs: React.FC<BreadcrumbsProps> = ({ customItems }) => {
  const location = useLocation();

  const getItems = (): BreadcrumbItem[] => {
    if (customItems && customItems.length > 0) {
      return customItems;
    }

    const segments = location.pathname.split('/').filter(Boolean);
    const items: BreadcrumbItem[] = [{ label: 'Dashboard', path: '/projects' }];

    let accumulatedPath = '';
    const uuidRegex = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
    segments.forEach((seg, idx) => {
      accumulatedPath += `/${seg}`;
      const isLast = idx === segments.length - 1;
      const prevSegment = idx > 0 ? segments[idx - 1] : '';

      let formatted: string;
      if (uuidRegex.test(seg)) {
        formatted = prevSegment === 'issues' ? 'Issue Details' : 'Project Details';
      } else {
        formatted = seg.charAt(0).toUpperCase() + seg.slice(1).replace(/-/g, ' ');
      }

      let path: string | undefined = isLast ? undefined : accumulatedPath;
      if (!isLast && seg === 'issues' && idx >= 1 && uuidRegex.test(prevSegment)) {
        path = `/projects/${prevSegment}?tab=issues`;
      }

      items.push({
        label: formatted,
        path,
      });
    });

    return items;
  };

  const items = getItems();

  return (
    <nav aria-label="Breadcrumb" className="flex items-center text-xs text-slate-500 font-medium">
      <ol className="flex items-center gap-1.5 flex-wrap">
        <li>
          <Link
            to="/projects"
            className="hover:text-slate-800 transition-colors flex items-center gap-1 text-slate-400"
          >
            <Home className="w-3.5 h-3.5" />
          </Link>
        </li>

        {items.slice(1).map((item, idx) => {
          const isLast = idx === items.length - 2;
          return (
            <li key={idx} className="flex items-center gap-1.5">
              <ChevronRight className="w-3.5 h-3.5 text-slate-300 shrink-0" />
              {item.path && !isLast ? (
                <Link to={item.path} className="hover:text-slate-800 transition-colors">
                  {item.label}
                </Link>
              ) : (
                <span className="text-slate-900 font-semibold">{item.label}</span>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
};
