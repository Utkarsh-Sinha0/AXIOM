import React from 'react';
import { motion } from 'framer-motion';

interface VRButtonProps {
    children: React.ReactNode;
    onClick?: () => void;
    disabled?: boolean;
    variant?: 'default' | 'primary' | 'success' | 'danger';
    className?: string;
    type?: 'button' | 'submit' | 'reset';
}

export const VRButton: React.FC<VRButtonProps> = ({
    children,
    onClick,
    disabled = false,
    variant = 'default',
    className = '',
    type = 'button',
}) => {
    const variantClasses = {
        default: 'vr-button text-slate-700',
        primary: 'vr-button vr-button-primary',
        success: 'vr-button vr-button-success',
        danger: 'vr-button bg-gradient-to-br from-secondary/95 to-secondary/85 text-white',
    };

    return (
        <motion.button
            type={type}
            onClick={onClick}
            disabled={disabled}
            className={`${variantClasses[variant]} ${className} ${disabled ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'}`}
            whileHover={!disabled ? { y: -2 } : {}}
            whileTap={!disabled ? { y: 0, scale: 0.98 } : {}}
            transition={{ type: 'spring', stiffness: 400, damping: 25 }}
        >
            {children}
        </motion.button>
    );
};
