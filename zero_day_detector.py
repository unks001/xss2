# zero_day_detector.py - Detect zero-day XSS using ML
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
import re
import json
from datetime import datetime
import pickle

class ZeroDayXSSDetector:
    def __init__(self):
        self.model = None
        self.scaler = StandardScaler()
        self.feature_extractors = [
            self._get_length,
            self._get_entropy,
            self._get_special_chars,
            self._get_encoding_count,
            self._get_javascript_features,
            self._get_html_features,
            self._get_obfuscation_score,
            self._get_pattern_score
        ]
        self.threshold = 0.1
        self.trained = False
        
        # Known XSS patterns (training data)
        self.xss_patterns = self._load_xss_patterns()
    
    def _load_xss_patterns(self):
        """Load known XSS patterns for training"""
        return [
            # Common XSS patterns
            r'<script>.*</script>',
            r'on\w+\s*=\s*',
            r'alert\s*\(',
            r'eval\s*\(',
            r'prompt\s*\(',
            r'confirm\s*\(',
            r'document\.cookie',
            r'fetch\s*\(',
            r'window\.location',
            r'<.*>.*</.*>',
            r'javascript:',
            r'data:',
            r'vbscript:',
            
            # Encoded patterns
            r'%3C.*%3E',
            r'%3Cscript',
            r'&#x?[0-9A-Fa-f]+;',
            r'\\u[0-9A-Fa-f]{4}',
            r'\\x[0-9A-Fa-f]{2}',
            r'atob\s*\(',
            r'btoa\s*\(',
            r'fromCharCode',
            
            # Obfuscation patterns
            r'<.*>.*on\w+=',
            r'<.*>.*=.*<.*>',
            r'/\*.*\*/',
            r'<!--.*-->',
            r'<.*>\s*<',
            
            # Context-specific
            r'";.*//',
            r"'.*//",
            r'}</.*>',
            r'<?php',
            r'<%.*%>'
        ]
    
    def _get_length(self, payload):
        """Extract length features"""
        return len(payload)
    
    def _get_entropy(self, payload):
        """Calculate entropy of payload"""
        if not payload:
            return 0
        
        entropy = 0
        for c in set(payload):
            p = payload.count(c) / len(payload)
            entropy -= p * np.log2(p)
        return entropy
    
    def _get_special_chars(self, payload):
        """Count special characters"""
        special_chars = '<>="\'&%#;{}[]()/\\'
        return sum(1 for c in payload if c in special_chars)
    
    def _get_encoding_count(self, payload):
        """Count encoding patterns"""
        patterns = [
            r'%[0-9A-Fa-f]{2}',  # URL encoding
            r'&#x?[0-9A-Fa-f]+;',  # HTML entities
            r'\\u[0-9A-Fa-f]{4}',  # Unicode
            r'\\x[0-9A-Fa-f]{2}',  # Hex
            r'0x[0-9A-Fa-f]+',  # Hex literal
        ]
        return sum(len(re.findall(p, payload)) for p in patterns)
    
    def _get_javascript_features(self, payload):
        """Count JavaScript features"""
        features = [
            r'alert\s*\(',
            r'eval\s*\(',
            r'prompt\s*\(',
            r'confirm\s*\(',
            r'fetch\s*\(',
            r'XMLHttpRequest',
            r'document\.',
            r'window\.',
            r'location\.',
            r'sessionStorage',
            r'localStorage'
        ]
        return sum(len(re.findall(f, payload, re.I)) for f in features)
    
    def _get_html_features(self, payload):
        """Count HTML features"""
        features = [
            r'<script',
            r'<iframe',
            r'<img',
            r'<svg',
            r'<body',
            r'on\w+\s*=',
            r'javascript:',
            r'data:',
            r'vbscript:'
        ]
        return sum(len(re.findall(f, payload, re.I)) for f in features)
    
    def _get_obfuscation_score(self, payload):
        """Calculate obfuscation score"""
        score = 0
        
        # Check for obfuscation techniques
        if re.search(r'\\[0-9]+', payload):  # Octal
            score += 1
        if re.search(r'%[0-9A-Fa-f]{2}', payload):  # URL
            score += 1
        if re.search(r'&#x?[0-9A-Fa-f]+;', payload):  # HTML
            score += 1
        if re.search(r'\\u[0-9A-Fa-f]{4}', payload):  # Unicode
            score += 1
        if re.search(r'atob\s*\(', payload):  # Base64
            score += 1
        if re.search(r'String\.fromCharCode', payload):  # Character code
            score += 1
        if '/*' in payload or '<!--' in payload:  # Comments
            score += 1
        if re.search(r'\\x[0-9A-Fa-f]{2}', payload):  # Hex
            score += 1
        
        return score
    
    def _get_pattern_score(self, payload):
        """Check against known patterns"""
        matches = 0
        for pattern in self.xss_patterns:
            if re.search(pattern, payload, re.I):
                matches += 1
        return matches
    
    def extract_features(self, payload):
        """Extract all features from payload"""
        features = []
        for extractor in self.feature_extractors:
            features.append(extractor(payload))
        return np.array(features)
    
    def train(self, training_data):
        """Train the anomaly detection model"""
        print('[ZeroDay] Training zero-day XSS detector...')
        
        # Extract features from training data
        features = []
        labels = []
        
        for payload, label in training_data:
            feature_vector = self.extract_features(payload)
            features.append(feature_vector)
            labels.append(label)
        
        features = np.array(features)
        features_scaled = self.scaler.fit_transform(features)
        
        # Train Isolation Forest
        self.model = IsolationForest(
            contamination=0.1,
            random_state=42,
            n_estimators=100
        )
        self.model.fit(features_scaled)
        
        # Calculate threshold
        scores = self.model.score_samples(features_scaled)
        self.threshold = np.percentile(scores, 5)  # 5% false positive rate
        
        self.trained = True
        print(f'[ZeroDay] Training complete. Threshold: {self.threshold:.3f}')
        
        # Save model
        with open('zero_day_model.pkl', 'wb') as f:
            pickle.dump({
                'model': self.model,
                'scaler': self.scaler,
                'threshold': self.threshold
            }, f)
    
    def detect(self, payload):
        """Detect if payload is potentially zero-day XSS"""
        if not self.trained:
            print('[ZeroDay] Model not trained!')
            return {'is_zero_day': False, 'score': 0}
        
        features = self.extract_features(payload).reshape(1, -1)
        features_scaled = self.scaler.transform(features)
        
        # Get anomaly score
        score = self.model.score_samples(features_scaled)[0]
        is_anomaly = score < self.threshold
        
        # Feature importance analysis
        feature_importance = self._get_feature_importance(features[0])
        
        return {
            'is_zero_day': bool(is_anomaly),
            'score': float(score),
            'threshold': float(self.threshold),
            'feature_analysis': feature_importance,
            'anomaly_detected': is_anomaly,
            'confidence': min(1, abs(score - self.threshold) / abs(self.threshold))
        }
    
    def _get_feature_importance(self, features):
        """Analyze which features contributed most"""
        feature_names = [
            'length', 'entropy', 'special_chars', 'encoding_count',
            'javascript_features', 'html_features', 'obfuscation_score',
            'pattern_score'
        ]
        
        importance = {}
        for i, name in enumerate(feature_names):
            importance[name] = float(features[i])
        
        return importance
    
    def analyze_payload(self, payload):
        """Comprehensive payload analysis"""
        result = self.detect(payload)
        
        # Additional analysis
        result.update({
            'payload': payload[:100] + ('...' if len(payload) > 100 else ''),
            'length': len(payload),
            'entropy': self._get_entropy(payload),
            'encoding_count': self._get_encoding_count(payload),
            'obfuscation_score': self._get_obfuscation_score(payload),
            'pattern_matches': self._get_pattern_score(payload),
            'timestamp': datetime.now().isoformat()
        })
        
        return result

# Zero-day detection in the wild
class ZeroDayMonitor:
    def __init__(self):
        self.detector = ZeroDayXSSDetector()
        self.alert_threshold = 0.8
        self.alerts = []
        
    def train_from_logs(self, log_file):
        """Train from historical logs"""
        training_data = []
        
        with open(log_file, 'r') as f:
            for line in f:
                # Extract payloads from logs
                payloads = re.findall(r'[?&][^=]+=([^&]+)', line)
                for payload in payloads:
                    # Label known XSS
                    label = 1 if self._is_xss(payload) else 0
                    training_data.append((payload, label))
        
        self.detector.train(training_data)
    
    def _is_xss(self, payload):
        """Simple XSS detection for labeling"""
        patterns = [
            r'<script',
            r'on\w+=',
            r'alert\s*\(',
            r'eval\s*\(',
            r'document\.cookie',
            r'%3C',
            r'%3E'
        ]
        return any(re.search(p, payload, re.I) for p in patterns)
    
    def monitor_request(self, request_data):
        """Monitor a request for zero-day XSS"""
        results = []
        
        # Check all parameters
        for param, value in request_data.items():
            if isinstance(value, str):
                result = self.detector.detect(value)
                if result['is_zero_day'] and result['confidence'] > self.alert_threshold:
                    alert = {
                        'parameter': param,
                        'value': value[:100],
                        'result': result,
                        'timestamp': datetime.now().isoformat()
                    }
                    self.alerts.append(alert)
                    results.append(alert)
                    
                    # Trigger alert
                    self._trigger_alert(alert)
        
        return results
    
    def _trigger_alert(self, alert):
        """Trigger alert for zero-day detection"""
        print('=' * 60)
        print('🚨 ZERO-DAY XSS ALERT 🚨')
        print(f'Parameter: {alert["parameter"]}')
        print(f'Payload: {alert["value"]}')
        print(f'Confidence: {alert["result"]["confidence"]:.2%}')
        print(f'Score: {alert["result"]["score"]:.3f}')
        print(f'Features: {alert["result"]["feature_analysis"]}')
        print('=' * 60)

# Usage
monitor = ZeroDayMonitor()

# Train from logs
monitor.train_from_logs('access.log')

# Monitor incoming requests
request_data = {
    'q': '<svg/onload=alert(1)>',
    'page': 'home',
    'comment': '<!--<script>--><!--</script>-->'
}

alerts = monitor.monitor_request(request_data)
