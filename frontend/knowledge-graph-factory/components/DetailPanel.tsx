
import React from 'react';
import { XIcon } from './Icons';
import { getNodeColor } from '../utils/colors';
import type { DetailItem, ApiNode, ApiEdge } from '../types';

interface DetailPanelProps {
  item: DetailItem | null;
  onClose: () => void;
}

const DetailPanel: React.FC<DetailPanelProps> = ({ item, onClose }) => {
  if (!item) return null;

  const isNode = item.type === 'node';
  const data = item.data as ApiNode | ApiEdge;
  const color = isNode ? getNodeColor((data as ApiNode).type) : '#6b7280';

  const renderField = (label: string, value: any) => {
    if (!value) return null;
    return (
      <div className="mb-3">
        <h4 className="text-xs text-gray-400 font-semibold uppercase">{label}</h4>
        {Array.isArray(value) ? (
            <div className="flex flex-wrap gap-2 mt-1">
                {value.map((v, i) => (
                    <span key={i} className="text-sm bg-gray-700 px-2 py-1 rounded-md">{v}</span>
                ))}
            </div>
        ) : (
            <p className="text-sm text-gray-200">{value}</p>
        )}
      </div>
    );
  };

  return (
    <div className={`absolute right-0 top-0 h-full w-96 bg-gray-800/80 backdrop-blur-sm border-l border-gray-700 shadow-2xl transition-transform transform ${item ? 'translate-x-0' : 'translate-x-full'} duration-300 ease-in-out z-10 flex flex-col`}>
      <div className="p-4 border-b border-gray-700 flex justify-between items-center" style={{ borderLeft: `4px solid ${color}`}}>
        <h2 className="text-lg font-bold capitalize">{item.type} Details</h2>
        <button onClick={onClose} className="p-1 rounded-full hover:bg-gray-700">
          <XIcon className="w-5 h-5 text-gray-400" />
        </button>
      </div>

      <div className="p-4 overflow-y-auto flex-1">
        {renderField('Name', isNode ? (data as ApiNode).name : (data as ApiEdge).id)}
        {renderField('Type', data.type)}
        {renderField('Description', data.description)}
        {isNode && renderField('Complexity', (data as ApiNode).complexity)}
        {isNode && renderField('Examples', (data as ApiNode).examples)}
        {!isNode && renderField('From Node', (data as ApiEdge).from_node)}
        {!isNode && renderField('To Node', (data as ApiEdge).to_node)}
        {!isNode && renderField('Weight', (data as ApiEdge).weight)}
      </div>
    </div>
  );
};

export default DetailPanel;
