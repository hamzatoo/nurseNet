import joblib
import numpy as np
import pandas as pd
from app.core.config import settings
import os
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AIService:
    def __init__(self):
        self.model = None
        self.scaler = None
        self.vectorizer = None
        self.providers_df = None
        # Patient need-classification model (SVM trained on patients_dataset.csv)
        self.patient_model = None
        self.patient_scaler = None
        self.patient_vectorizer = None
        self.patient_label_encoder = None
        self.patient_metadata = None
        self._load_models()
        self._load_patient_models()
        self._load_providers_dataset()

    def _ai_dir(self):
        base_path = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        return os.path.join(base_path, "ai_service")

    def _load_models(self):
        try:
            base_path = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
            model_path = os.path.join(base_path, settings.ai_model_path)
            scaler_path = os.path.join(base_path, settings.ai_scaler_path)
            vectorizer_path = os.path.join(base_path, "ai_service", "vectorizer.pkl")

            if os.path.exists(model_path):
                self.model = joblib.load(model_path)
                logger.info("✅ Model loaded successfully")
            else:
                logger.warning(f"⚠️ Model file not found at: {model_path}")

            if os.path.exists(scaler_path):
                self.scaler = joblib.load(scaler_path)
                logger.info("✅ Scaler loaded successfully")
            else:
                logger.warning(f"⚠️ Scaler file not found at: {scaler_path}")

            if os.path.exists(vectorizer_path):
                self.vectorizer = joblib.load(vectorizer_path)
                logger.info("✅ Vectorizer loaded successfully")
            else:
                logger.warning(f"⚠️ Vectorizer file not found at: {vectorizer_path}")
        except Exception as e:
            logger.error(f"❌ Error loading AI models: {e}")

    def _load_patient_models(self):
        """Load the patient SVM + its scaler/vectorizer/encoder/metadata."""
        try:
            d = self._ai_dir()
            paths = {
                "patient_model": "patient_svm_model.pkl",
                "patient_scaler": "patient_scaler.pkl",
                "patient_vectorizer": "patient_vectorizer.pkl",
                "patient_label_encoder": "patient_label_encoder.pkl",
                "patient_metadata": "patient_metadata.pkl",
            }
            loaded = {}
            for attr, fname in paths.items():
                p = os.path.join(d, fname)
                if os.path.exists(p):
                    loaded[attr] = joblib.load(p)
                else:
                    logger.warning(f"⚠️ Patient model file missing: {p}")
            self.patient_model = loaded.get("patient_model")
            self.patient_scaler = loaded.get("patient_scaler")
            self.patient_vectorizer = loaded.get("patient_vectorizer")
            self.patient_label_encoder = loaded.get("patient_label_encoder")
            self.patient_metadata = loaded.get("patient_metadata")
            if self.patient_model is not None:
                logger.info("✅ Patient SVM model loaded successfully")
        except Exception as e:
            logger.error(f"❌ Error loading patient models: {e}")

    def _load_providers_dataset(self):
        """Load the Damascus healthcare providers dataset with dynamic reload support"""
        try:
            dataset_path = os.path.join(self._ai_dir(), "damascus_providers_fixed.csv")

            if os.path.exists(dataset_path):
                self.providers_df = pd.read_csv(dataset_path, encoding='utf-8-sig')
                logger.info(f"✅ Loaded {len(self.providers_df)} providers from dataset")
                logger.info(f"📊 Available specialties: {self.providers_df['specialty'].unique().tolist()}")
                logger.info(f"📍 Available locations: {self.providers_df['location'].unique().tolist()}")
                logger.info(f"🔄 Dataset reloaded dynamically")
            else:
                logger.warning(f"⚠️ Dataset file not found at: {dataset_path}")
                self.providers_df = pd.DataFrame()
        except Exception as e:
            logger.error(f"❌ Error loading providers dataset: {e}")
            self.providers_df = pd.DataFrame()
    
    def reload_dataset(self):
        """Force reload the providers dataset - useful when new nurses are added"""
        logger.info("🔄 Forcing dataset reload...")
        self._load_providers_dataset()
        return len(self.providers_df) if not self.providers_df.empty else 0
    
    def add_provider_to_dataset(self, provider_data: dict):
        """
        Add a new provider to the dataset and sync with CSV file
        
        Args:
            provider_data: Dictionary containing provider information
                         (name, specialty, location, experience_years, verified, available, services)
        
        Returns:
            True if successful, False otherwise
        """
        try:
            if self.providers_df is None or self.providers_df.empty:
                logger.warning("⚠️ Dataset not loaded, initializing new dataset")
                self.providers_df = pd.DataFrame(columns=['name', 'specialty', 'location', 'experience_years', 'verified', 'available', 'services'])
            
            # Create new provider row
            new_provider = pd.DataFrame([{
                'name': provider_data.get('name', ''),
                'specialty': provider_data.get('specialty', ''),
                'location': provider_data.get('location', ''),
                'experience_years': provider_data.get('experience_years', 0),
                'verified': provider_data.get('verified', True),
                'available': provider_data.get('available', True),
                'services': provider_data.get('services', '')
            }])
            
            # Append to dataset
            self.providers_df = pd.concat([self.providers_df, new_provider], ignore_index=True)
            
            # Save to CSV file
            base_path = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
            dataset_path = os.path.join(base_path, "ai_service", "damascus_providers_fixed.csv")
            self.providers_df.to_csv(dataset_path, index=False)
            
            logger.info(f"✅ Added new provider: {provider_data.get('name')} - {provider_data.get('specialty')}")
            logger.info(f"📊 Total providers in dataset: {len(self.providers_df)}")
            
            return True
        except Exception as e:
            logger.error(f"❌ Error adding provider to dataset: {e}")
            return False

    def _normalize_arabic_text(self, text):
        """Normalize Arabic text for better matching"""
        if not isinstance(text, str):
            return ""
        
        # Remove Arabic diacritics (basic)
        arabic_diacritics = ['َ', 'ً', 'ُ', 'ٌ', 'ِ', 'ٍ', 'ْ', 'ّ']
        for diacritic in arabic_diacritics:
            text = text.replace(diacritic, '')
        
        # Normalize alef and variations
        text = text.replace('أ', 'ا').replace('إ', 'ا').replace('آ', 'ا')
        
        # Normalize ha variations
        text = text.replace('ة', 'ه')
        
        # Remove extra spaces
        text = ' '.join(text.split())
        
        return text.lower()

    def _normalize_location(self, location):
        """Normalize location names for better matching"""
        if not isinstance(location, str):
            return ""
        
        # Remove common prefixes/suffixes
        location = location.replace('دمشق-', '').replace('-دمشق', '')
        location = location.replace('ريف دمشق', 'دمشق')
        location = location.replace('الرياض', 'الرياض')
        
        # Normalize the Arabic text
        return self._normalize_arabic_text(location)

    def predict(self, features):
        try:
            if self.model is None:
                raise ValueError("Model not loaded")
            
            logger.info(f"🔍 Received features for prediction: {features}")
            
            # 1. تحويل القائمة لمصفوفة 2D
            features_array = np.asarray(features).reshape(1, -1)
            logger.info(f"📊 Features array shape: {features_array.shape}")
            
            # 2. تطبيق التحويل مع إزالة أسماء الأعمدة لتفادي التضارب
            if self.scaler is not None:
                features_array = self.scaler.transform(features_array)
                logger.info(f"🔄 Applied scaler transformation")
            
            # 3. التنبؤ
            prediction = self.model.predict(features_array)
            logger.info(f"🎯 SVM Prediction: {prediction}")
            
            return {
                "prediction": prediction.tolist(),
                "status": "success"
            }
        except Exception as e:
            logger.error(f"❌ Error in predict: {str(e)}")
            return {
                "status": "error",
                "error": str(e)
            }

    def match_providers(self, patient_data, predicted_specialty=None):
        """
        Match providers based on patient data using both SVM results and rule-based matching

        Args:
            patient_data: Dictionary containing medicalCategory, medicalTags, location
            predicted_specialty: Optional specialty predicted by the patient SVM;
                                 providers matching it get a strong alignment bonus.

        Returns:
            List of matched providers with scores
        """
        try:
            # Candidate pool = static Damascus CSV + REAL nurses registered
            # in Firestore (users where role=nurse, status=active). Real
            # nurses must appear in predictions alongside dataset providers.
            all_providers = (
                list(self.providers_df.to_dict("records"))
                if self.providers_df is not None
                else []
            )
            all_providers.extend(self._get_firestore_nurses())

            if not all_providers:
                logger.warning("⚠️ No providers dataset available")
                return []

            logger.info(f"🏥 Matching providers for patient data: {patient_data}")
            if predicted_specialty:
                logger.info(f"🎯 SVM predicted care specialty: {predicted_specialty}")

            # Extract patient data
            medical_category = patient_data.get('medicalCategory', '')
            medical_tags = patient_data.get('medicalTags', [])
            location = patient_data.get('location', '')

            # Normalize inputs
            normalized_category = self._normalize_arabic_text(medical_category)
            normalized_location = self._normalize_location(location)
            normalized_tags = [self._normalize_arabic_text(tag) for tag in medical_tags]
            normalized_pred_spec = self._normalize_arabic_text(str(predicted_specialty or ''))
            
            logger.info(f"🔤 Normalized category: {normalized_category}")
            logger.info(f"📍 Normalized location: {normalized_location}")
            logger.info(f"🏷️ Normalized tags: {normalized_tags}")
            
            # Calculate match scores for each provider
            scored_providers = []
            
            for provider in all_providers:
                score = 0.0
                match_reasons = []
                
                # Normalize provider data
                provider_specialty = self._normalize_arabic_text(provider['specialty'])
                provider_location = self._normalize_location(provider['location'])
                provider_services = [self._normalize_arabic_text(service) 
                                   for service in str(provider['services']).split(',')]
                
                # 0. SVM-predicted specialty alignment (strongest signal: +50)
                if normalized_pred_spec and provider_specialty:
                    if (normalized_pred_spec in provider_specialty
                            or provider_specialty in normalized_pred_spec
                            or normalized_pred_spec in provider_specialty.replace(' ', '')):
                        score += 50
                        match_reasons.append(f"تخصص مطابق لتنبؤ AI: {provider['specialty']}")

                # 1. Specialty matching (40 points max)
                if self._is_specialty_match(normalized_category, provider_specialty):
                    score += 40
                    match_reasons.append(f"تخصص مطابق: {provider['specialty']}")
                elif self._is_related_specialty(normalized_category, provider_specialty):
                    score += 20
                    match_reasons.append(f"تخصص مرتبط: {provider['specialty']}")
                
                # 2. Location matching (20 points max)
                if normalized_location and provider_location:
                    if (normalized_location in provider_location or 
                        provider_location in normalized_location or
                        normalized_location == provider_location):
                        score += 20
                        match_reasons.append(f"موقع مطابق: {provider['location']}")
                
                # 3. Experience points (20 points max)
                experience_years = provider.get('experience_years', 0)
                experience_score = min(experience_years * 2, 20)
                score += experience_score
                if experience_score > 0:
                    match_reasons.append(f"خبرة: {experience_years} سنة")
                
                # 4. Certification (10 points)
                if provider.get('verified', False):
                    score += 10
                    match_reasons.append("شهادة موثقة")
                
                # 5. Availability (10 points)
                if provider.get('available', False):
                    score += 10
                    match_reasons.append("متاح حالياً")
                
                # 6. Services matching (bonus points)
                for tag in normalized_tags:
                    for service in provider_services:
                        if tag in service or service in tag:
                            score += 5
                            match_reasons.append(f"خدمة مطابقة: {tag}")
                            break
                
                if score > 0:
                    scored_providers.append({
                        'provider': provider,
                        'score': score,
                        'match_reasons': match_reasons
                    })
            
            # Sort by score (highest first)
            scored_providers.sort(key=lambda x: x['score'], reverse=True)
            
            # Log top matches
            logger.info(f"🎯 Found {len(scored_providers)} matching providers")
            for i, match in enumerate(scored_providers[:3]):
                logger.info(f"  {i+1}. {match['provider']['name']} - Score: {match['score']:.1f}")
                logger.info(f"     Reasons: {', '.join(match['match_reasons'])}")
            
            return scored_providers[:5]  # Return top 5 matches
            
        except Exception as e:
            logger.error(f"❌ Error in match_providers: {str(e)}")
            return []

    # Short-lived cache so we don't hit Firestore on every prediction call.
    _nurses_cache = {"ts": 0.0, "rows": []}
    _NURSES_CACHE_TTL = 60.0

    def _get_firestore_nurses(self):
        """Fetch REAL registered nurses from Firestore and shape them like
        providers_df rows so they join the same scoring pipeline.

        Source: users collection where role=nurse and status=active.
        Returns [] silently on any failure (CSV providers still work).
        """
        import time

        now = time.time()
        if now - self._nurses_cache["ts"] < self._NURSES_CACHE_TTL:
            return list(self._nurses_cache["rows"])

        rows = []
        try:
            from app.core.firebase import db as firestore_db
            if firestore_db is None:
                return []

            query = (
                firestore_db.collection("users")
                .where("role", "==", "nurse")
                .where("status", "==", "active")
                .stream()
            )
            for doc in query:
                d = doc.to_dict() or {}
                name = (d.get("name") or "").strip()
                if not name:
                    continue
                specialty = d.get("specialty") or ""
                verification = (d.get("verificationStatus") or "").lower()
                rows.append({
                    "id": doc.id,  # Firestore uid - lets the app link requests
                    "name": name,
                    "specialty": specialty,
                    "location": d.get("location") or "",
                    "experience_years": d.get("experienceYears") or 0,
                    "verified": bool(d.get("isVerified")) or verification == "approved",
                    "available": True,
                    "services": specialty,  # reuse specialty as service keywords
                    "is_resident_nurse": bool(d.get("isResidentNurse")),
                    "average_rating": d.get("averageRating") or 0.0,
                    "license_number": d.get("licenseNumber") or "",
                    "source": "firestore",
                })

            self._nurses_cache["ts"] = now
            self._nurses_cache["rows"] = rows
            logger.info(f"🏥 Loaded {len(rows)} real nurses from Firestore")
        except Exception as e:
            logger.warning(f"⚠️ Firestore nurses lookup failed (CSV only): {e}")
            rows = []

        return rows

    def _is_specialty_match(self, category, specialty):
        """Check if category matches specialty"""
        # Direct match
        if category in specialty or specialty in category:
            return True
        
        # Specific mappings
        specialty_mappings = {
            'أمراض القلب والشرايين': ['قلب', 'قلبية', 'cardio', 'heart'],
            'الأمراض العصبية': ['عصبي', 'neuro', 'brain', 'أعصاب'],
            'أمراض الكلى وغسيل الكلى': ['كلى', 'kidney', 'renal', 'كلوية'],
            'أمراض العظام والحركة': ['عظم', 'ortho', 'bone', 'عظمية'],
            'أمراض الجهاز التنفسي': ['تنفس', 'respiratory', 'lung', 'تنفسية'],
            'أمراض العيون': ['عين', 'eye', 'ophthal', 'عينية'],
            'الأورام والسرطان': ['سرطان', 'cancer', 'oncology', 'أورام'],
            'الحالات الطارئة والإصابات': ['طارئ', 'emergency', 'trauma', 'طوارئ'],
        }
        
        keywords = specialty_mappings.get(category, [])
        return any(keyword in specialty for keyword in keywords)

    def _is_related_specialty(self, category, specialty):
        """Check if specialty is related to category"""
        # General medicine covers many conditions
        if 'داخلي' in specialty:
            return any(keyword in category for keyword in ['قلب', 'عصبي', 'كلى', 'تنفس'])
        
        # Emergency medicine
        if 'طارئ' in category and 'طوارئ' in specialty:
            return True
        
        return False

    # ------------------------------------------------------------------
    # Patient need classification (SVM trained on patients_dataset.csv)
    # ------------------------------------------------------------------
    def predict_patient_need(self, patient_data: dict) -> dict:
        """Predict the required care specialty for a patient case.

        Rebuilds the exact same feature vector used during training
        (10 numerical + TF-IDF text features) and returns the predicted
        specialty + decision confidence via predict_proba.
        """
        if self.patient_model is None:
            return {"status": "error", "error": "patient model not loaded"}

        try:
            meta = self.patient_metadata or {}
            loc_map = meta.get("location_mapping", {})
            cat_map = meta.get("category_mapping", {})
            urg_map = meta.get("urgency_mapping", {"طارئ": 3, "متوسط": 2, "يومي": 1, "روتيني": 1, "مستمر": 1})

            # --- parse + normalize patient fields (same rules as training) ---
            age = float(patient_data.get("age") or 0)
            gender = str(patient_data.get("gender") or "")
            gender_f = 1.0 if "أنثى" in gender or gender.lower() == "female" else 0.0
            location = self._normalize_location(str(patient_data.get("location") or ""))
            category = self._normalize_arabic_text(str(patient_data.get("medicalCategory") or ""))
            tags = patient_data.get("medicalTags") or []
            if isinstance(tags, str):
                tags = [t.strip() for t in tags.split(",") if t.strip()]
            disease_count = float(len(tags))
            # severity heuristic: emergency/resident flags + tag count
            urgency_raw = str(patient_data.get("careUrgency") or "")
            urgency = urg_map.get(urgency_raw, 1) / 3.0
            needs_resident = 1.0 if patient_data.get("needsResidentNurse") else 0.0
            diagnosis = str(patient_data.get("medicalDescription") or "")
            # fold tags into diagnosis text so TF-IDF sees symptom vocabulary
            tags_text = " ".join(str(t) for t in tags)
            full_text = self._normalize_arabic_text(f"{diagnosis} {tags_text} {category}")

            # Guard: with no symptom text and a generic category the SVM can
            # only guess from numeric features - return no specialty so nurse
            # matching stays neutral instead of applying a bogus bonus.
            meaningful_text = bool(diagnosis.strip()) or bool(tags_text.strip())
            generic_category = str(
                patient_data.get("medicalCategory") or "").strip() in (
                "", "غير محدد", "أخرى", "اخرى", "Other", "other")
            if not meaningful_text and generic_category:
                return {
                    "status": "success",
                    "predicted_specialty": None,
                    "confidence": 0.0,
                    "note": "insufficient_symptom_text",
                }

            # recover original (un-normalized) keys for the fixed mappings
            raw_location = str(patient_data.get("location") or "")
            raw_category = str(patient_data.get("medicalCategory") or "")
            loc_enc = loc_map.get(raw_location, loc_map.get(location, 0))
            cat_enc = cat_map.get(raw_category, cat_map.get(category, 0))

            sev = 2.0 if needs_resident or urgency_raw == "طارئ" else (2.0 if disease_count >= 3 else 1.5)
            sev = min(sev, 3.0)

            numerical = np.array([[
                age / 100.0,
                gender_f,
                loc_enc / 16.0,
                cat_enc / 7.0,
                min(disease_count, 10) / 10.0,
                sev / 3.0,
                needs_resident,
                urgency,
                min(disease_count * sev, 30) / 30.0,
                (age / 100.0) * (sev / 3.0),
            ]], dtype=np.float64)

            X_text = self.patient_vectorizer.transform([full_text]).toarray()
            X = np.hstack([numerical, X_text])
            X_scaled = self.patient_scaler.transform(X)

            pred_idx = int(self.patient_model.predict(X_scaled)[0])
            predicted = str(self.patient_label_encoder.inverse_transform([pred_idx])[0])

            confidence = 0.0
            if hasattr(self.patient_model, "predict_proba"):
                proba = self.patient_model.predict_proba(X_scaled)[0]
                confidence = float(proba[pred_idx])
            elif hasattr(self.patient_model, "decision_function"):
                # distance-to-margin proxy normalized to [0,1]
                df = self.patient_model.decision_function(X_scaled)
                confidence = float(1.0 / (1.0 + np.exp(-abs(float(np.max(df))))))

            # map predicted specialty to provider specialty vocabulary:
            # patient classes like 'رعاية مسنين'/'تمريض منزلي' exist in providers too.
            return {
                "status": "success",
                "predicted_specialty": predicted,
                "confidence": round(confidence, 3),
                "features_shape": list(X.shape),
            }
        except Exception as e:
            logger.error(f"❌ predict_patient_need failed: {e}")
            return {"status": "error", "error": str(e)}


ai_service = AIService()