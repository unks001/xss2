
#!/usr/bin/env python3
"""
XSpear Results Analyzer
Parse and analyze scan results
"""

import json
import os
import re
from datetime import datetime
from colorama import init, Fore, Style

init(autoreset=True)

class XSpearAnalyzer:
    def __init__(self, report_file):
        self.report_file = report_file
        self.results = []
        self.stats = {
            'critical': 0,
            'high': 0,
            'medium': 0,
            'low': 0,
            'info': 0,
            'total': 0
        }
        
    def parse_html_report(self):
        """Parse HTML report from XSpear"""
        try:
            with open(self.report_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Extract table rows
            rows = re.findall(r'<tr>.*?</tr>', content, re.DOTALL)
            
            for row in rows:
                # Extract severity
                if 'CRITICAL' in row.upper() or 'HIGH' in row.upper():
                    severity = 'critical'
                    self.stats['critical'] += 1
                elif 'MEDIUM' in row.upper():
                    severity = 'medium'
                    self.stats['medium'] += 1
                elif 'LOW' in row.upper():
                    severity = 'low'
                    self.stats['low'] += 1
                elif 'INFO' in row.upper():
                    severity = 'info'
                    self.stats['info'] += 1
                else:
                    continue
                
                # Extract details
                cols = re.findall(r'<td.*?>(.*?)</td>', row, re.DOTALL)
                if len(cols) >= 5:
                    result = {
                        'severity': severity,
                        'type': self.clean_html(cols[1]),
                        'parameter': self.clean_html(cols[3]),
                        'payload': self.clean_html(cols[4]),
                        'description': self.clean_html(cols[5]) if len(cols) > 5 else ''
                    }
                    self.results.append(result)
            
            self.stats['total'] = len(self.results)
            
        except Exception as e:
            print(f"{Fore.RED}[ERROR] Failed to parse report: {e}{Style.RESET_ALL}")
    
    def clean_html(self, text):
        """Remove HTML tags from text"""
        clean = re.sub(r'<[^>]+>', '', text)
        clean = re.sub(r'\s+', ' ', clean).strip()
        return clean
    
    def print_summary(self):
        """Print formatted summary"""
        print(f"\n{Fore.CYAN}{'='*60}{Style.RESET_ALL}")
        print(f"{Fore.YELLOW}{'XSPEAR SCAN ANALYSIS':^60}{Style.RESET_ALL}")
        print(f"{Fore.CYAN}{'='*60}{Style.RESET_ALL}")
        
        # Statistics
        print(f"\n{Fore.WHITE}Statistics:{Style.RESET_ALL}")
        print(f"{Fore.RED}  Critical/High: {self.stats['critical']}{Style.RESET_ALL}")
        print(f"{Fore.YELLOW}  Medium:       {self.stats['medium']}{Style.RESET_ALL}")
        print(f"{Fore.GREEN}  Low:          {self.stats['low']}{Style.RESET_ALL}")
        print(f"{Fore.BLUE}  Info:         {self.stats['info']}{Style.RESET_ALL}")
        print(f"{Fore.WHITE}  Total:        {self.stats['total']}{Style.RESET_ALL}")
        
        # Vulnerabilities found
        if self.results:
            print(f"\n{Fore.YELLOW}Vulnerabilities Found:{Style.RESET_ALL}")
            for i, result in enumerate(self.results[:10], 1):  # Show first 10
                color = Fore.RED if result['severity'] in ['critical', 'high'] else Fore.YELLOW
                print(f"{color}[{i}] {result['type']} in parameter: {result['parameter']}{Style.RESET_ALL}")
                print(f"    Payload: {result['payload'][:50]}...")
            
            if len(self.results) > 10:
                print(f"{Fore.CYAN}    ... and {len(self.results) - 10} more{Style.RESET_ALL}")
        
        # Recommendations
        self.print_recommendations()
    
    def print_recommendations(self):
        """Print security recommendations"""
        print(f"\n{Fore.GREEN}Recommendations:{Style.RESET_ALL}")
        
        if self.stats['critical'] > 0:
            print(f"{Fore.RED}  ⚠️  IMMEDIATE ACTION REQUIRED!{Style.RESET_ALL}")
            print(f"  • Fix critical vulnerabilities first")
            print(f"  • Implement input validation")
            print(f"  • Enable Content Security Policy (CSP)")
        
        if self.stats['medium'] > 0:
            print(f"{Fore.YELLOW}  • Address medium severity issues within 30 days{Style.RESET_ALL}")
            print(f"  • Review and sanitize all user inputs")
        
        print(f"{Fore.BLUE}  • Consider implementing:{Style.RESET_ALL}")
        print(f"    - Web Application Firewall (WAF)")
        print(f"    - Regular security scanning")
        print(f"    - Security headers (X-XSS-Protection, etc.)")
    
    def export_json(self, output_file):
        """Export results to JSON"""
        export_data = {
            'scan_date': datetime.now().isoformat(),
            'report_file': self.report_file,
            'statistics': self.stats,
            'findings': self.results
        }
        
        with open(output_file, 'w') as f:
            json.dump(export_data, f, indent=2)
        
        print(f"{Fore.GREEN}[✓] Results exported to: {output_file}{Style.RESET_ALL}")

def main():
    import sys
    
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <report_file> [output_json]")
        sys.exit(1)
    
    report_file = sys.argv[1]
    output_json = sys.argv[2] if len(sys.argv) > 2 else None
    
    if not os.path.exists(report_file):
        print(f"{Fore.RED}[ERROR] Report file not found: {report_file}{Style.RESET_ALL}")
        sys.exit(1)
    
    analyzer = XSpearAnalyzer(report_file)
    analyzer.parse_html_report()
    analyzer.print_summary()
    
    if output_json:
        analyzer.export_json(output_json)

if __name__ == "__main__":
    main()
