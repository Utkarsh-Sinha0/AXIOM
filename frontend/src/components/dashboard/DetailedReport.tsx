import React from 'react';
import { motion } from 'framer-motion';
import { FileText, Download, CheckCircle, TrendingUp, DollarSign, Calendar } from 'lucide-react';
import { VRButton } from '../shared/VRButton';

interface DetailedReportProps {
    isVisible?: boolean;
    onClose?: () => void;
    pdfUrl?: string;
    reportData?: {
        summary: string;
        complianceScore: number;
        recommendations: Array<{ description: string; severity: string }>;
        costAnalysis?: {
            trialCost: number;
            permanentCost: number;
            bcRatio: number;
            paybackPeriod: number;
        };
        validationPlan?: {
            duration: number;
            milestones: string[];
        };
    };
}

export const DetailedReport: React.FC<DetailedReportProps> = ({
    isVisible = false,
    onClose,
    pdfUrl,
    reportData,
}) => {
    if (!isVisible) return null;

    const handleDownloadPDF = () => {
        if (pdfUrl) {
            window.open(pdfUrl, '_blank');
        }
    };

    return (
        <motion.div
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
        >
            <motion.div
                className="glass-panel-3d max-w-4xl w-full max-h-[90vh] overflow-y-auto m-6 p-6"
                initial={{ scale: 0.9, y: 20 }}
                animate={{ scale: 1, y: 0 }}
                exit={{ scale: 0.9, y: 20 }}
                onClick={(e) => e.stopPropagation()}
            >
                {/* Header */}
                <div className="flex items-start justify-between mb-6">
                    <div>
                        <h2 className="text-2xl font-bold text-slate-800 flex items-center gap-3">
                            <FileText className="text-primary" />
                            Engineering Analysis Report
                        </h2>
                        <p className="text-sm text-slate-500 mt-1">
                            Comprehensive traffic analysis and recommendations
                        </p>
                    </div>
                    <button
                        onClick={onClose}
                        className="text-slate-400 hover:text-slate-600 transition-colors"
                    >
                        ✕
                    </button>
                </div>

                {/* Summary Section */}
                {reportData?.summary && (
                    <div className="glass-tile p-4 mb-4">
                        <h3 className="text-sm font-semibold text-slate-700 mb-2 flex items-center gap-2">
                            <CheckCircle size={16} className="text-green-500" />
                            Executive Summary
                        </h3>
                        <p className="text-sm text-slate-600 leading-relaxed">{reportData.summary}</p>
                        {reportData.complianceScore && (
                            <div className="mt-3 flex items-center gap-3">
                                <span className="text-xs font-semibold text-slate-500">Compliance Score:</span>
                                <div className="flex-1 bg-white/60 rounded-full h-2">
                                    <div
                                        className="bg-gradient-to-r from-primary to-green-500 h-2 rounded-full transition-all"
                                        style={{ width: `${reportData.complianceScore}%` }}
                                    />
                                </div>
                                <span className="text-sm font-bold text-primary">{reportData.complianceScore}%</span>
                            </div>
                        )}
                    </div>
                )}

                {/* Recommendations */}
                {reportData?.recommendations && reportData.recommendations.length > 0 && (
                    <div className="glass-tile p-4 mb-4">
                        <h3 className="text-sm font-semibold text-slate-700 mb-3 flex items-center gap-2">
                            <TrendingUp size={16} className="text-blue-500" />
                            Key Recommendations
                        </h3>
                        <div className="space-y-2">
                            {reportData.recommendations.map((rec, index) => (
                                <div key={index} className="flex items-start gap-3 p-3 bg-white/40 rounded-lg">
                                    <div className={`w-2 h-2 rounded-full mt-1.5 ${rec.severity === 'high' ? 'bg-red-500' :
                                            rec.severity === 'medium' ? 'bg-yellow-500' : 'bg-green-500'
                                        }`} />
                                    <p className="text-sm text-slate-700 flex-1">{rec.description}</p>
                                </div>
                            ))}
                        </div>
                    </div>
                )}

                {/* Cost Analysis */}
                {reportData?.costAnalysis && (
                    <div className="glass-tile p-4 mb-4">
                        <h3 className="text-sm font-semibold text-slate-700 mb-3 flex items-center gap-2">
                            <DollarSign size={16} className="text-green-600" />
                            Cost-Benefit Analysis
                        </h3>
                        <div className="grid grid-cols-2 gap-4">
                            <div className="bg-white/40 rounded-lg p-3">
                                <div className="text-xs text-slate-500 mb-1">30-Day Trial Cost</div>
                                <div className="text-lg font-bold text-slate-800">
                                    ₹{(reportData.costAnalysis.trialCost / 100000).toFixed(1)}L
                                </div>
                            </div>
                            <div className="bg-white/40 rounded-lg p-3">
                                <div className="text-xs text-slate-500 mb-1">Permanent Implementation</div>
                                <div className="text-lg font-bold text-slate-800">
                                    ₹{(reportData.costAnalysis.permanentCost / 100000).toFixed(1)}L
                                </div>
                            </div>
                            <div className="bg-white/40 rounded-lg p-3">
                                <div className="text-xs text-slate-500 mb-1">Benefit-Cost Ratio</div>
                                <div className="text-lg font-bold text-green-600">
                                    {reportData.costAnalysis.bcRatio.toFixed(1)}:1
                                </div>
                            </div>
                            <div className="bg-white/40 rounded-lg p-3">
                                <div className="text-xs text-slate-500 mb-1">Payback Period</div>
                                <div className="text-lg font-bold text-blue-600">
                                    {reportData.costAnalysis.paybackPeriod} years
                                </div>
                            </div>
                        </div>
                    </div>
                )}

                {/* 30-Day Validation Plan */}
                {reportData?.validationPlan && (
                    <div className="glass-tile p-4 mb-4">
                        <h3 className="text-sm font-semibold text-slate-700 mb-3 flex items-center gap-2">
                            <Calendar size={16} className="text-purple-500" />
                            30-Day Validation Plan
                        </h3>
                        <div className="space-y-2">
                            {reportData.validationPlan.milestones.map((milestone, index) => (
                                <div key={index} className="flex items-center gap-3">
                                    <div className="w-6 h-6 rounded-full bg-primary/20 text-primary text-xs font-bold flex items-center justify-center">
                                        {index + 1}
                                    </div>
                                    <p className="text-sm text-slate-700">{milestone}</p>
                                </div>
                            ))}
                        </div>
                    </div>
                )}

                {/* Download Button */}
                <div className="flex justify-end gap-3 mt-6">
                    <VRButton variant="default" onClick={onClose}>
                        Close
                    </VRButton>
                    <VRButton
                        variant="primary"
                        onClick={handleDownloadPDF}
                        disabled={!pdfUrl}
                        className="gap-2"
                    >
                        <Download size={16} />
                        Download PDF Report
                    </VRButton>
                </div>
            </motion.div>
        </motion.div>
    );
};
