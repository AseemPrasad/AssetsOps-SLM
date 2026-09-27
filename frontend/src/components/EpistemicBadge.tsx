import React from 'react';
import { ShieldCheck, Cpu, Database, AlertCircle } from 'lucide-react';
import type { EpistemicCategory } from '../types';

interface BadgeProps {
  category: EpistemicCategory;
  label?: string;
}

export const EpistemicBadge: React.FC<BadgeProps> = ({ category, label }) => {
  const getIcon = () => {
    switch (category) {
      case 'OBSERVED':
        return <Database size={12} />;
      case 'DERIVED':
        return <Cpu size={12} />;
      case 'HYPOTHESIS':
        return <AlertCircle size={12} />;
      case 'UNAVAILABLE':
        return <ShieldCheck size={12} />;
    }
  };

  const getClassName = () => {
    switch (category) {
      case 'OBSERVED':
        return 'epistemic-badge epistemic-observed';
      case 'DERIVED':
        return 'epistemic-badge epistemic-derived';
      case 'HYPOTHESIS':
        return 'epistemic-badge epistemic-hypothesis';
      case 'UNAVAILABLE':
        return 'epistemic-badge epistemic-unavailable';
    }
  };

  return (
    <span className={getClassName()} title={`Epistemic Status: ${category}`}>
      {getIcon()}
      {label || category}
    </span>
  );
};
