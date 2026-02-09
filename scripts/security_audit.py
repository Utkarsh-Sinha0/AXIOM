#!/usr/bin/env python3
"""
AXIOM Urban Security Audit Script
Sprint 7: DevOps & Quality Assurance - S7-T7

Performs comprehensive security audit including:
- Authentication and authorization review
- SQL injection vulnerability checks
- Data validation verification
- CORS configuration audit
- Security headers validation
"""

import asyncio
import re
import json
import sys
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime
import subprocess
import requests

class SecurityAudit:
    """Comprehensive security audit for AXIOM Urban"""
    
    def __init__(self):
        self.issues = []
        self.warnings = []
        self.passed_checks = []
        self.project_root = Path(__file__).parent.parent
        
    def run_full_audit(self) -> Dict[str, Any]:
        """Run complete security audit"""
        print("🔒 Starting AXIOM Urban Security Audit")
        print("=" * 50)
        
        # Run all security checks
        self.check_authentication()
        self.check_sql_injection()
        self.check_data_validation()
        self.check_cors_configuration()
        self.check_security_headers()
        self.check_dependency_vulnerabilities()
        self.check_file_permissions()
        self.check_environment_variables()
        self.check_api_security()
        
        # Generate report
        return self.generate_report()
    
    def check_authentication(self):
        """Check authentication and authorization implementation"""
        print("\n🔐 Checking Authentication & Authorization...")
        
        # Check for JWT implementation
        jwt_files = list(self.project_root.rglob("*.py"))
        jwt_found = False
        
        for file_path in jwt_files:
            content = file_path.read_text()
            if "jwt" in content.lower() or "jsonwebtoken" in content.lower():
                jwt_found = True
                self.passed_checks.append("JWT implementation found")
                break
        
        if not jwt_found:
            self.issues.append("JWT implementation not found in Python files")
        
        # Check for API key validation
        api_files = list(self.project_root.rglob("api/**/*.py"))
        api_key_validation = False
        
        for file_path in api_files:
            content = file_path.read_text()
            if "api_key" in content.lower() and "validate" in content.lower():
                api_key_validation = True
                self.passed_checks.append("API key validation implemented")
                break
        
        if not api_key_validation:
            self.warnings.append("API key validation not clearly implemented")
        
        # Check for rate limiting
        rate_limit_files = list(self.project_root.rglob("*.py"))
        rate_limit_found = False
        
        for file_path in rate_limit_files:
            content = file_path.read_text()
            if "rate" in content.lower() and "limit" in content.lower():
                rate_limit_found = True
                self.passed_checks.append("Rate limiting implementation found")
                break
        
        if not rate_limit_found:
            self.issues.append("Rate limiting not implemented")
        
        # Check for password hashing
        auth_files = list(self.project_root.rglob("auth/**/*.py"))
        password_hashing = False
        
        for file_path in auth_files:
            content = file_path.read_text()
            if any(hash_method in content.lower() for hash_method in ["bcrypt", "pbkdf2", "scrypt", "argon2"]):
                password_hashing = True
                self.passed_checks.append("Secure password hashing implemented")
                break
        
        if not password_hashing:
            self.warnings.append("Secure password hashing not found")
    
    def check_sql_injection(self):
        """Check for SQL injection vulnerabilities"""
        print("\n💉 Checking SQL Injection Vulnerabilities...")
        
        # Check for raw SQL string formatting
        python_files = list(self.project_root.rglob("*.py"))
        vulnerable_patterns = [
            r'f"SELECT.*\{.*\}"',  # f-string SQL
            r'"SELECT.*\+.*\+"',      # String concatenation
            r'"INSERT.*\{.*\}"',   # f-string INSERT
            r'"UPDATE.*\{.*\}"',   # f-string UPDATE
            r'"DELETE.*\{.*\}"',   # f-string DELETE
        ]
        
        vulnerabilities_found = []
        
        for file_path in python_files:
            content = file_path.read_text()
            for pattern in vulnerable_patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                if matches:
                    vulnerabilities_found.append({
                        "file": str(file_path.relative_to(self.project_root)),
                        "pattern": pattern,
                        "matches": len(matches)
                    })
        
        if vulnerabilities_found:
            self.issues.extend([
                f"Potential SQL injection in {vuln['file']}: {vuln['pattern']} ({vuln['matches']} matches)"
                for vuln in vulnerabilities_found
            ])
        else:
            self.passed_checks.append("No obvious SQL injection patterns found")
        
        # Check for parameterized queries
        param_queries = []
        for file_path in python_files:
            content = file_path.read_text()
            if "text(" in content and ":" in content:
                param_queries.append(str(file_path.relative_to(self.project_root)))
        
        if param_queries:
            self.passed_checks.append(f"Parameterized queries found in {len(param_queries)} files")
        else:
            self.warnings.append("Parameterized queries not clearly implemented")
    
    def check_data_validation(self):
        """Check data validation implementation"""
        print("\n✅ Checking Data Validation...")
        
        # Check for Pydantic models
        pydantic_files = list(self.project_root.rglob("*.py"))
        pydantic_found = False
        
        for file_path in pydantic_files:
            content = file_path.read_text()
            if "BaseModel" in content and "pydantic" in content.lower():
                pydantic_found = True
                self.passed_checks.append("Pydantic models found for validation")
                break
        
        if not pydantic_found:
            self.warnings.append("Pydantic models not found for data validation")
        
        # Check for input validation in API endpoints
        api_files = list(self.project_root.rglob("api/**/*.py"))
        validation_found = False
        
        for file_path in api_files:
            content = file_path.read_text()
            if any(validation_method in content for validation_method in ["validate", "Field", "validator"]):
                validation_found = True
                self.passed_checks.append("Input validation found in API endpoints")
                break
        
        if not validation_found:
            self.issues.append("Input validation not clearly implemented in API endpoints")
        
        # Check for sanitization
        sanitization_found = False
        for file_path in python_files:
            content = file_path.read_text()
            if any(sanitize_method in content.lower() for sanitize_method in ["sanitize", "clean", "strip", "escape"]):
                sanitization_found = True
                self.passed_checks.append("Data sanitization implemented")
                break
        
        if not sanitization_found:
            self.warnings.append("Data sanitization not clearly implemented")
    
    def check_cors_configuration(self):
        """Check CORS configuration"""
        print("\n🌐 Checking CORS Configuration...")
        
        # Check for CORS middleware
        python_files = list(self.project_root.rglob("*.py"))
        cors_configured = False
        
        for file_path in python_files:
            content = file_path.read_text()
            if "cors" in content.lower() or "CORSMiddleware" in content:
                cors_configured = True
                self.passed_checks.append("CORS middleware configured")
                break
        
        if not cors_configured:
            self.issues.append("CORS middleware not configured")
        
        # Check CORS configuration in environment files
        env_files = list(self.project_root.rglob(".env*"))
        cors_env_found = False
        
        for file_path in env_files:
            content = file_path.read_text()
            if "cors" in content.lower():
                cors_env_found = True
                self.passed_checks.append("CORS configuration found in environment files")
                break
        
        if not cors_env_found:
            self.warnings.append("CORS configuration not found in environment files")
    
    def check_security_headers(self):
        """Check security headers implementation"""
        print("\n🛡️ Checking Security Headers...")
        
        # Check for security headers in middleware
        python_files = list(self.project_root.rglob("*.py"))
        security_headers = [
            "X-Content-Type-Options",
            "X-Frame-Options",
            "X-XSS-Protection",
            "Strict-Transport-Security",
            "Content-Security-Policy"
        ]
        
        headers_found = []
        for file_path in python_files:
            content = file_path.read_text()
            for header in security_headers:
                if header in content:
                    headers_found.append(header)
        
        if headers_found:
            self.passed_checks.append(f"Security headers found: {', '.join(headers_found)}")
        else:
            self.warnings.append("Security headers not clearly implemented")
        
        # Check for HTTPS enforcement
        https_enforced = False
        for file_path in python_files:
            content = file_path.read_text()
            if "https" in content.lower() and "redirect" in content.lower():
                https_enforced = True
                self.passed_checks.append("HTTPS enforcement found")
                break
        
        if not https_enforced:
            self.warnings.append("HTTPS enforcement not clearly implemented")
    
    def check_dependency_vulnerabilities(self):
        """Check for known dependency vulnerabilities"""
        print("\n📦 Checking Dependency Vulnerabilities...")
        
        # Check Python dependencies
        requirements_files = [
            self.project_root / "backend" / "requirements.txt",
            self.project_root / "physics" / "requirements.txt"
        ]
        
        vulnerable_packages = []
        known_vulnerable = [
            "django<3.2",  # Known vulnerabilities
            "flask<2.0",   # Known vulnerabilities
            "requests<2.25", # Known vulnerabilities
            "urllib3<1.26",  # Known vulnerabilities
        ]
        
        for req_file in requirements_files:
            if req_file.exists():
                content = req_file.read_text()
                for vulnerable in known_vulnerable:
                    if vulnerable in content:
                        vulnerable_packages.append(f"{req_file.name}: {vulnerable}")
        
        if vulnerable_packages:
            self.issues.extend(vulnerable_packages)
        else:
            self.passed_checks.append("No known vulnerable package versions found")
        
        # Check Node.js dependencies
        package_files = [
            self.project_root / "frontend" / "package.json"
        ]
        
        for pkg_file in package_files:
            if pkg_file.exists():
                try:
                    content = pkg_file.read_text()
                    package_data = json.loads(content)
                    
                    # Check for known vulnerable packages
                    dependencies = package_data.get("dependencies", {})
                    vulnerable_js_packages = []
                    
                    for package, version in dependencies.items():
                        if package in ["axios", "lodash", "moment", "request"]:
                            vulnerable_js_packages.append(f"{package}@{version}")
                    
                    if vulnerable_js_packages:
                        self.warnings.append(f"Review JavaScript packages: {', '.join(vulnerable_js_packages)}")
                    else:
                        self.passed_checks.append("JavaScript dependencies appear secure")
                        
                except json.JSONDecodeError:
                    self.warnings.append(f"Invalid JSON in {pkg_file}")
    
    def check_file_permissions(self):
        """Check file permissions"""
        print("\n📁 Checking File Permissions...")
        
        # Check for sensitive files with incorrect permissions
        sensitive_files = [
            ".env",
            ".env.example",
            "secrets",
            "config/secrets",
            "*.key",
            "*.pem"
        ]
        
        permission_issues = []
        
        for pattern in sensitive_files:
            for file_path in self.project_root.rglob(pattern):
                try:
                    stat = file_path.stat()
                    # Check if file is readable by others
                    if stat.st_mode & 0o004:  # Others read permission
                        permission_issues.append(f"{file_path.relative_to(self.project_root)}: readable by others")
                except OSError:
                    pass
        
        if permission_issues:
            self.issues.extend(permission_issues)
        else:
            self.passed_checks.append("Sensitive file permissions appear secure")
        
        # Check for executable files in source code
        executable_source_files = []
        for file_path in self.project_root.rglob("*.py"):
            try:
                stat = file_path.stat()
                if stat.st_mode & 0o111:  # Execute permission
                    executable_source_files.append(str(file_path.relative_to(self.project_root)))
            except OSError:
                pass
        
        if executable_source_files:
            self.warnings.append(f"Executable source files: {', '.join(executable_source_files[:5])}")
        else:
            self.passed_checks.append("Source files have appropriate permissions")
    
    def check_environment_variables(self):
        """Check environment variable security"""
        print("\n🔧 Checking Environment Variables...")
        
        # Check .env files for sensitive data
        env_files = list(self.project_root.rglob(".env*"))
        
        sensitive_patterns = [
            r'password\s*=\s*[^#\s]+',
            r'secret\s*=\s*[^#\s]+',
            r'key\s*=\s*[^#\s]+',
            r'token\s*=\s*[^#\s]+',
        ]
        
        env_issues = []
        
        for file_path in env_files:
            content = file_path.read_text()
            for pattern in sensitive_patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                if matches:
                    env_issues.append(f"{file_path.name}: Contains sensitive data")
                    break
        
        if env_issues:
            self.warnings.extend(env_issues)
        else:
            self.passed_checks.append("Environment variables appear secure")
        
        # Check for hardcoded secrets in source code
        python_files = list(self.project_root.rglob("*.py"))
        hardcoded_secrets = []
        
        secret_patterns = [
            r'["\']([A-Za-z0-9+/]{20,})["\']',  # Long base64 strings
            r'password\s*=\s*["\'][^"\']+["\']',
            r'secret\s*=\s*["\'][^"\']+["\']',
            r'key\s*=\s*["\'][^"\']+["\']',
        ]
        
        for file_path in python_files:
            content = file_path.read_text()
            for pattern in secret_patterns:
                matches = re.findall(pattern, content)
                if matches:
                    hardcoded_secrets.append(f"{file_path.relative_to(self.project_root)}: Potential hardcoded secret")
                    break
        
        if hardcoded_secrets:
            self.issues.extend(hardcoded_secrets)
        else:
            self.passed_checks.append("No hardcoded secrets found")
    
    def check_api_security(self):
        """Check API security implementation"""
        print("\n🔌 Checking API Security...")
        
        # Check for HTTPS enforcement
        api_files = list(self.project_root.rglob("api/**/*.py"))
        https_enforced = False
        
        for file_path in api_files:
            content = file_path.read_text()
            if "https" in content.lower() or "ssl" in content.lower():
                https_enforced = True
                self.passed_checks.append("HTTPS/SSL enforcement found in API")
                break
        
        if not https_enforced:
            self.warnings.append("HTTPS/SSL enforcement not clearly implemented in API")
        
        # Check for input validation
        validation_found = False
        for file_path in api_files:
            content = file_path.read_text()
            if any(validation in content for validation in ["validate", "Field", "validator"]):
                validation_found = True
                self.passed_checks.append("API input validation found")
                break
        
        if not validation_found:
            self.issues.append("API input validation not clearly implemented")
        
        # Check for rate limiting
        rate_limit_found = False
        for file_path in api_files:
            content = file_path.read_text()
            if "rate" in content.lower() and "limit" in content.lower():
                rate_limit_found = True
                self.passed_checks.append("API rate limiting found")
                break
        
        if not rate_limit_found:
            self.issues.append("API rate limiting not clearly implemented")
        
        # Check for authentication middleware
        auth_middleware = False
        for file_path in api_files:
            content = file_path.read_text()
            if "middleware" in content.lower() and ("auth" in content.lower() or "jwt" in content.lower()):
                auth_middleware = True
                self.passed_checks.append("Authentication middleware found")
                break
        
        if not auth_middleware:
            self.issues.append("Authentication middleware not clearly implemented")
    
    def generate_report(self) -> Dict[str, Any]:
        """Generate security audit report"""
        report = {
            "timestamp": datetime.now().isoformat(),
            "summary": {
                "total_issues": len(self.issues),
                "total_warnings": len(self.warnings),
                "passed_checks": len(self.passed_checks),
                "security_score": self.calculate_security_score()
            },
            "issues": self.issues,
            "warnings": self.warnings,
            "passed_checks": self.passed_checks,
            "recommendations": self.generate_recommendations()
        }
        
        # Print summary
        print("\n" + "=" * 50)
        print("🔒 SECURITY AUDIT SUMMARY")
        print("=" * 50)
        print(f"Issues Found: {len(self.issues)}")
        print(f"Warnings: {len(self.warnings)}")
        print(f"Passed Checks: {len(self.passed_checks)}")
        print(f"Security Score: {report['summary']['security_score']}/100")
        
        if self.issues:
            print("\n🚨 CRITICAL ISSUES:")
            for issue in self.issues:
                print(f"  ❌ {issue}")
        
        if self.warnings:
            print("\n⚠️  WARNINGS:")
            for warning in self.warnings:
                print(f"  ⚠️  {warning}")
        
        if self.passed_checks:
            print("\n✅ PASSED CHECKS:")
            for check in self.passed_checks[:10]:  # Show first 10
                print(f"  ✅ {check}")
            if len(self.passed_checks) > 10:
                print(f"  ✅ ... and {len(self.passed_checks) - 10} more")
        
        print("\n📋 RECOMMENDATIONS:")
        for rec in report["recommendations"]:
            print(f"  💡 {rec}")
        
        return report
    
    def calculate_security_score(self) -> int:
        """Calculate security score (0-100)"""
        base_score = 100
        
        # Deduct points for issues
        base_score -= len(self.issues) * 10  # 10 points per issue
        base_score -= len(self.warnings) * 3   # 3 points per warning
        
        # Bonus points for passed checks
        base_score += len(self.passed_checks) * 2  # 2 points per passed check
        
        return max(0, min(100, base_score))
    
    def generate_recommendations(self) -> List[str]:
        """Generate security recommendations"""
        recommendations = []
        
        if self.issues:
            recommendations.append("Address all critical security issues immediately")
        
        if any("authentication" in issue.lower() for issue in self.issues):
            recommendations.append("Implement proper authentication and authorization")
        
        if any("sql injection" in issue.lower() for issue in self.issues):
            recommendations.append("Use parameterized queries to prevent SQL injection")
        
        if any("validation" in issue.lower() for issue in self.issues):
            recommendations.append("Implement comprehensive input validation")
        
        if any("rate limiting" in issue.lower() for issue in self.issues):
            recommendations.append("Implement rate limiting to prevent abuse")
        
        if any("cors" in issue.lower() for issue in self.issues):
            recommendations.append("Configure CORS properly for API security")
        
        if any("header" in issue.lower() for issue in self.issues):
            recommendations.append("Implement security headers for web applications")
        
        if self.warnings:
            recommendations.append("Review and address security warnings")
        
        recommendations.append("Regular security audits and penetration testing")
        recommendations.append("Keep dependencies updated to latest secure versions")
        recommendations.append("Implement security monitoring and alerting")
        
        return recommendations

def main():
    """Main function to run security audit"""
    auditor = SecurityAudit()
    report = auditor.run_full_audit()
    
    # Save report to file
    report_file = Path("security_audit_report.json")
    with open(report_file, "w") as f:
        json.dump(report, f, indent=2, default=str)
    
    print(f"\n📄 Detailed report saved to: {report_file}")
    
    # Exit with appropriate code
    if report["summary"]["total_issues"] > 0:
        sys.exit(1)  # Exit with error code for issues
    elif report["summary"]["total_warnings"] > 5:
        sys.exit(2)  # Exit with warning code for many warnings
    else:
        sys.exit(0)  # Success

if __name__ == "__main__":
    main()
