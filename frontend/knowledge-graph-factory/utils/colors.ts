
export const getNodeColor = (type: string): string => {
  const colors: { [key: string]: string } = {
    feature: '#3b82f6',
    tool: '#10b981',
    pattern: '#f59e0b',
    workflow: '#8b5cf6',
    command: '#ef4444',
    primitive: '#6b7280',
    security: '#ec4899',
    use_case: '#14b8a6',
    system: '#f97316',
  };
  return colors[type] || '#6b7280'; // Default color
};
