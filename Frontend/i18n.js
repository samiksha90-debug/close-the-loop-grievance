(function () {
  var keys = {
    en: {
      navHome: 'Home',
      navHowItWorks: 'How it works',
      navAbout: 'About',
      navLogin: 'Login',
      heroHeadline: 'Solved? You decide.',
      heroSubtitle: 'A transparent grievance system for Indian citizens.',
      heroCtaPrimary: 'Register a Grievance',
      heroCtaSecondary: 'Track my complaint',
      catWater: 'Water',
      catRoad: 'Road',
      catGarbage: 'Garbage',
      catStreetlight: 'Streetlight',
      catDrainage: 'Drainage',
      catElectricity: 'Electricity',
      catOther: 'Other',
      trackTitle: 'Track Your Complaint',
      trackSub: 'Enter your tracking ID to check the latest status.',
      trackBtn: 'Check Status',
      howTitle: 'How it works',
      step1Title: '1. Filed',
      step1Desc: 'Submit your complaint.',
      step2Title: '2. Assigned',
      step2Desc: 'It will be sent to the right department.',
      step3Title: '3. Action',
      step3Desc: 'Officials take action on your issue.',
      step4Title: '4. Proof',
      step4Desc: 'Evidence is added for transparency.',
      step5Title: '5. You confirm',
      step5Desc: 'Mark it as fixed only if resolved.',
      sampleBadge: 'Sample',
      sampleTitle: 'Road Repair Request – Ward 12',
      sampleDate: 'Promise Date: 15 Jan 2026',
      beforeLabel: 'Before',
      afterLabel: 'After',
      confirmPrompt: 'Is this fixed?',
      btnFixed: 'Fixed',
      btnNotFixed: 'Not fixed',
      confirmNote: 'If you click "Not fixed", the complaint will go back for further action.',
      helpTitle: 'Need Help?',
      helpSub: 'Find answers to common questions or get in touch with us.',
      faq1: '1. How can I register a grievance?',
      faq2: '2. How do I track my complaint?',
      faq3: '3. What does "Verified Resolution" mean?',
      faq4: '4. Can I upload evidence?',
      contactTitle: 'Contact Us',
      comingSoon: '(Coming Soon)',
      footerAbout: 'About',
      footerPrivacy: 'Privacy',
      footerDisclaimer: 'Student project, not a government website.',
      trackPlaceholder: 'Enter Tracking ID...',
      statCitizens: 'Registered Citizens',
      statSubmitted: 'Grievances Submitted',
      statVerified: 'Verified Resolutions',
      statPending: 'Under Process',
      keyFeaturesTitle: 'Key Features',
      keyFeaturesSub: 'Designed for every citizen',
      kfLangTitle: 'Multi-Language Support',
      kfLangSub: '(English, हिन्दी, मराठी)',
      kfTransparent: 'Transparent Process',
      kfEvidence: 'Evidence-Based Resolution',
      kfTracking: 'Real-Time Tracking',
      kfAccess: 'Easy Access for All',
      navRegister: 'Register Grievance',
      heroBadge: 'Citizen Grievance Accountability',
      heroTitle: 'Close the Loop',
      heroSubPrefix: 'A transparent grievance system for a more',
      heroSubAccent: 'accountable',
      heroSubSuffix: 'government.',
      heroTagline: 'Submit. Track. Verify. — Because your voice matters.',
      heroCtaRegister: 'Register a Grievance',
      heroCtaTrack: 'Track Your Grievance',
      floatTitle: 'Evidence-Based Closure',
      floatText: 'Every claim requires proof before verification.',
      faq1A: 'Click Register Grievance to create your citizen account, verify via OTP, and submit your issue with location details and supporting files.',
      faq2A: 'Enter your Tracking ID in the Track Your Complaint bar above to view its live status without sharing personal information, or log in to see your full timeline.',
      faq3A: 'An officer’s claim alone never closes a complaint. A resolution is marked Resolution Claimed until supporting evidence is verified and confirmed (or reviewed independently when disputed).',
      faq4A: 'Yes. Citizens can attach images, PDF, or Word documents (PNG, JPG, JPEG, PDF, DOC, DOCX up to 16 MB) when submitting a grievance, and officers must attach supporting evidence with every resolution claim.',
      honestyNote: 'Student prototype — not an official government portal. Live counts and Tracking ID lookup read directly from the application database; the Ward 12 card above is a sample preview.',
      sampleFixedFeedback: 'Thank you! In an active complaint, this marks the grievance Verified & Closed and records a permanent hash-chain audit entry.',
      sampleNotFixedFeedback: 'Marked Not Fixed. In an active complaint, the case immediately reopens and notifies the assigned department with your feedback photo.',
      footerTagline: 'Accountability through Evidence.',
      footerCopyright: '© 2026 Close the Loop. All rights reserved.'
    },
    hi: {
      navHome: 'होम',
      navHowItWorks: 'यह कैसे काम करता है',
      navAbout: 'परिचय',
      navLogin: 'लॉगिन',
      heroHeadline: 'समाधान हुआ? आप तय करें।',
      heroSubtitle: 'भारतीय नागरिकों के लिए एक पारदर्शी शिकायत निवारण प्रणाली।',
      heroCtaPrimary: 'शिकायत दर्ज करें',
      heroCtaSecondary: 'मेरी शिकायत ट्रैक करें',
      catWater: 'पानी',
      catRoad: 'सड़क',
      catGarbage: 'कचरा',
      catStreetlight: 'स्ट्रीटलाइट',
      catDrainage: 'नाली',
      catElectricity: 'बिजली',
      catOther: 'अन्य',
      trackTitle: 'अपनी शिकायत ट्रैक करें',
      trackSub: 'नवीनतम स्थिति जानने के लिए अपना ट्रैकिंग आईडी दर्ज करें।',
      trackBtn: 'स्थिति जांचें',
      howTitle: 'यह कैसे काम करता है',
      step1Title: '1. दर्ज की गई',
      step1Desc: 'अपनी शिकायत सबमिट करें।',
      step2Title: '2. सौंपी गई',
      step2Desc: 'यह सही विभाग को भेजी जाएगी।',
      step3Title: '3. कार्रवाई',
      step3Desc: 'अधिकारी आपकी समस्या पर कार्रवाई करते हैं।',
      step4Title: '4. प्रमाण',
      step4Desc: 'पारदर्शिता के लिए सबूत जोड़े जाते हैं।',
      step5Title: '5. आपकी पुष्टि',
      step5Desc: 'केवल समाधान होने पर ही इसे ठीक चिह्नित करें।',
      sampleBadge: 'उदाहरण',
      sampleTitle: 'सड़क मरम्मत अनुरोध – वार्ड 12',
      sampleDate: 'अपेक्षित तिथि: 15 जन 2026',
      beforeLabel: 'पहले',
      afterLabel: 'बाद में',
      confirmPrompt: 'क्या यह ठीक हो गया है?',
      btnFixed: 'ठीक हो गया',
      btnNotFixed: 'ठीक नहीं हुआ',
      confirmNote: 'यदि आप "ठीक नहीं हुआ" पर क्लिक करते हैं, तो शिकायत आगे की कार्रवाई के लिए वापस जाएगी।',
      helpTitle: 'सहायता चाहिए?',
      helpSub: 'सामान्य प्रश्नों के उत्तर पाएं या हमसे संपर्क करें।',
      faq1: '1. मैं शिकायत कैसे दर्ज कर सकता हूँ?',
      faq2: '2. मैं अपनी शिकायत कैसे ट्रैक करूँ?',
      faq3: '3. "सत्यापित समाधान" का क्या अर्थ है?',
      faq4: '4. क्या मैं प्रमाण अपलोड कर सकता हूँ?',
      contactTitle: 'संपर्क करें',
      comingSoon: '(जल्द आ रहा है)',
      footerAbout: 'परिचय',
      footerPrivacy: 'गोपनीयता',
      footerDisclaimer: 'छात्र परियोजना, यह सरकारी वेबसाइट नहीं है।',
      trackPlaceholder: 'ट्रैकिंग आईडी दर्ज करें...',
      statCitizens: 'पंजीकृत नागरिक',
      statSubmitted: 'दर्ज शिकायतें',
      statVerified: 'सत्यापित समाधान',
      statPending: 'प्रक्रियाधीन',
      keyFeaturesTitle: 'प्रमुख विशेषताएं',
      keyFeaturesSub: 'हर नागरिक के लिए डिज़ाइन किया गया',
      kfLangTitle: 'बहु-भाषा समर्थन',
      kfLangSub: '(English, हिन्दी, मराठी)',
      kfTransparent: 'पारदर्शी प्रक्रिया',
      kfEvidence: 'साक्ष्य-आधारित समाधान',
      kfTracking: 'रीयल-टाइम ट्रैकिंग',
      kfAccess: 'सभी के लिए आसान पहुंच',
      navRegister: 'शिकायत दर्ज करें',
      heroBadge: 'नागरिक शिकायत जवाबदेही',
      heroTitle: 'क्लोज़ द लूप',
      heroSubPrefix: 'अधिक',
      heroSubAccent: 'जवाबदेह',
      heroSubSuffix: 'सरकार के लिए एक पारदर्शी शिकायत प्रणाली।',
      heroTagline: 'दर्ज करें। ट्रैक करें। सत्यापित करें। — क्योंकि आपकी आवाज़ मायने रखती है।',
      heroCtaRegister: 'शिकायत दर्ज करें',
      heroCtaTrack: 'अपनी शिकायत ट्रैक करें',
      floatTitle: 'साक्ष्य-आधारित समापन',
      floatText: 'सत्यापन से पहले हर दावे के लिए प्रमाण आवश्यक है।',
      faq1A: 'अपना नागरिक खाता बनाने, OTP से सत्यापन करने और स्थान विवरण व दस्तावेज़ों के साथ समस्या दर्ज करने के लिए शिकायत दर्ज करें पर क्लिक करें।',
      faq2A: 'व्यक्तिगत जानकारी साझा किए बिना लाइव स्थिति देखने के लिए ऊपर अपनी शिकायत ट्रैक करें बार में अपना ट्रैकिंग आईडी दर्ज करें, या पूरा विवरण देखने के लिए लॉगिन करें।',
      faq3A: 'केवल अधिकारी का दावा किसी शिकायत को बंद नहीं करता। सहायक प्रमाण सत्यापित और पुष्ट होने तक इसे समाधान दावा चिह्नित किया जाता है।',
      faq4A: 'हाँ। नागरिक शिकायत दर्ज करते समय चित्र, PDF या Word दस्तावेज़ संलग्न कर सकते हैं, और अधिकारियों को हर समाधान दावे के साथ प्रमाण अपलोड करना अनिवार्य है।',
      honestyNote: 'छात्र प्रोटोटाइप — आधिकारिक सरकारी पोर्टल नहीं। लाइव संख्या और ट्रैकिंग आईडी सीधे एप्लिकेशन डेटाबेस से आते हैं; ऊपर दिया गया वार्ड 12 कार्ड एक नमूना पूर्वावलोकन है।',
      sampleFixedFeedback: 'धन्यवाद! सक्रिय शिकायत में, यह शिकायत को सत्यापित एवं बंद चिह्नित करता है और ऑडिट लेजर में रिकॉर्ड करता है।',
      sampleNotFixedFeedback: 'ठीक नहीं हुआ के रूप में चिह्नित। सक्रिय शिकायत में, मामला तुरंत फिर से खुल जाता है और संबंधित विभाग को सूचित किया जाता है।',
      footerTagline: 'प्रमाण के माध्यम से जवाबदेही।',
      footerCopyright: '© 2026 क्लोज़ द लूप। सर्वाधिकार सुरक्षित।'
    },
    mr: {
      navHome: 'मुख्यपृष्ठ',
      navHowItWorks: 'हे कसे कार्य करते',
      navAbout: 'माहिती',
      navLogin: 'लॉगिन',
      heroHeadline: 'समस्या सुटली का? तुम्ही ठरवा.',
      heroSubtitle: 'भारतीय नागरिकांसाठी एक पारदर्शक तक्रार निवारण प्रणाली.',
      heroCtaPrimary: 'तक्रार नोंदवा',
      heroCtaSecondary: 'माझी तक्रार ट्रॅक करा',
      catWater: 'पाणी',
      catRoad: 'रस्ता',
      catGarbage: 'कचरा',
      catStreetlight: 'पथदिवा',
      catDrainage: 'गटार',
      catElectricity: 'वीज',
      catOther: 'इतर',
      trackTitle: 'तुमची तक्रार ट्रॅक करा',
      trackSub: 'ताजी स्थिती तपासण्यासाठी तुमचा ट्रॅकिंग आयडी प्रविष्ट करा.',
      trackBtn: 'स्थिती तपासा',
      howTitle: 'हे कसे कार्य करते',
      step1Title: '1. नोंदवली',
      step1Desc: 'तुमची तक्रार सबमिट करा.',
      step2Title: '2. नेमली',
      step2Desc: 'ती योग्य विभागाकडे पाठवली जाईल.',
      step3Title: '3. कार्यवाही',
      step3Desc: 'अधिकारी तुमच्या समस्येवर कार्यवाही करतात.',
      step4Title: '4. पुरावा',
      step4Desc: 'पारदर्शकतेसाठी पुरावे जोडले जातात.',
      step5Title: '5. तुमची पुष्टी',
      step5Desc: 'समस्या सुटल्यासच ती दुरुस्त म्हणून चिन्हांकित करा.',
      sampleBadge: 'नमुना',
      sampleTitle: 'रस्ता दुरुस्ती विनंती – प्रभाग 12',
      sampleDate: 'अपेक्षित तारीख: 15 जाने 2026',
      beforeLabel: 'आधी',
      afterLabel: 'नंतर',
      confirmPrompt: 'ही समस्या सुटली का?',
      btnFixed: 'दुरुस्त झाले',
      btnNotFixed: 'दुरुस्त झाले नाही',
      confirmNote: 'तुम्ही "दुरुस्त झाले नाही" वर क्लिक केल्यास, तक्रार पुढील कार्यवाहीसाठी परत पाठवली जाईल.',
      helpTitle: 'मदत हवी आहे का?',
      helpSub: 'सामान्य प्रश्नांची उत्तरे शोधा किंवा आमच्याशी संपर्क साधा.',
      faq1: '1. मी तक्रार कशी नोंदवू शकतो?',
      faq2: '2. मी माझी तक्रार कशी ट्रॅक करू?',
      faq3: '3. "सत्यापित निराकरण" म्हणजे काय?',
      faq4: '4. मी पुरावे अपलोड करू शकतो का?',
      contactTitle: 'संपर्क साधा',
      comingSoon: '(लवकरच येत आहे)',
      footerAbout: 'माहिती',
      footerPrivacy: 'गोपनीयता',
      footerDisclaimer: 'विद्यार्थी प्रकल्प, ही सरकारी वेबसाइट नाही.',
      trackPlaceholder: 'ट्रॅकिंग आयडी टाका...',
      statCitizens: 'नोंदणीकृत नागरिक',
      statSubmitted: 'नोंदवलेल्या तक्रारी',
      statVerified: 'सत्यापित निराकरण',
      statPending: 'प्रक्रियेत',
      keyFeaturesTitle: 'मुख्य वैशिष्ट्ये',
      keyFeaturesSub: 'प्रत्येक नागरिकासाठी डिझाइन केलेले',
      kfLangTitle: 'बहु-भाषिक समर्थन',
      kfLangSub: '(English, हिन्दी, मराठी)',
      kfTransparent: 'पारदर्शक प्रक्रिया',
      kfEvidence: 'पुराव्यावर आधारित निराकरण',
      kfTracking: 'रिअल-टाइम ट्रॅकिंग',
      kfAccess: 'सर्वांसाठी सुलभ प्रवेश',
      navRegister: 'तक्रार नोंदवा',
      heroBadge: 'नागरिक तक्रार उत्तरदायित्व',
      heroTitle: 'क्लोज़ द लूप',
      heroSubPrefix: 'अधिक',
      heroSubAccent: 'जबाबदार',
      heroSubSuffix: 'शासनासाठी एक पारदर्शक तक्रार प्रणाली.',
      heroTagline: 'नोंदवा. ट्रॅक करा. पडताळा. — कारण तुमचा आवाज महत्त्वाचा आहे.',
      heroCtaRegister: 'तक्रार नोंदवा',
      heroCtaTrack: 'तुमची तक्रार ट्रॅक करा',
      floatTitle: 'पुराव्यावर आधारित समापन',
      floatText: 'पडताळणीपूर्वी प्रत्येक दाव्यासाठी पुरावा आवश्यक आहे.',
      faq1A: 'तुमचे नागरिक खाते तयार करण्यासाठी, OTP द्वारे पडताळणी करण्यासाठी आणि ठिकाण व कागदपत्रांसह तक्रार नोंदवण्यासाठी तक्रार नोंदवा वर क्लिक करा.',
      faq2A: 'वैयक्तिक माहिती शेअर न करता थेट स्थिती पाहण्यासाठी वरील तुमची तक्रार ट्रॅक करा बारमध्ये ट्रॅकिंग आयडी टाका, किंवा संपूर्ण तपशील पाहण्यासाठी लॉगिन करा.',
      faq3A: 'केवळ अधिकाऱ्याच्या दाव्याने तक्रार बंद होत नाही. सहाय्यक पुरावा सत्यापित आणि निश्चित होईपर्यंत ती निराकरण दावा म्हणून नोंदवली जाते.',
      faq4A: 'होय. नागरिक तक्रार नोंदवताना फोटो, PDF किंवा Word दस्तऐवज जोडू शकतात आणि अधिकाऱ्यांना प्रत्येक निराकरण दाव्यासोबत पुरावा देणे आवश्यक असते.',
      honestyNote: 'विद्यार्थी प्रोटोटाइप — अधिकृत सरकारी पोर्टल नाही. थेट आकडेवारी आणि ट्रॅकिंग आयडी थेट डेटाबेसमधून येतात; वरील प्रभाग 12 कार्ड हे नमुना पूर्वावलोकन आहे.',
      sampleFixedFeedback: 'धन्यवाद! सक्रिय तक्रारीत यामुळे तक्रार सत्यापित आणि बंद केली जाते आणि ऑडिट लेजरमध्ये नोंद होते.',
      sampleNotFixedFeedback: 'दुरुस्त झाले नाही म्हणून नोंदवले. सक्रिय तक्रारीत प्रकरण त्वरित पुन्हा उघडले जाते आणि संबंधित विभागाला कळवले जाते.',
      footerTagline: 'पुराव्यातून जबाबदारी.',
      footerCopyright: '© 2026 क्लोज़ द लूप. सर्व हक्क राखीव.'
    }
  };

  var phrases = {
    hi: {
      'Close the Loop': 'क्लोज़ द लूप',
      'Civic Portal': 'नागरिक पोर्टल',
      'Citizen Portal': 'नागरिक पोर्टल',
      'Officer Portal': 'अधिकारी पोर्टल',
      'Admin Portal': 'प्रशासक पोर्टल',
      'Home': 'होम',
      'Home Dashboard': 'होम डैशबोर्ड',
      'Citizen Home Dashboard': 'नागरिक होम डैशबोर्ड',
      'New Service Request': 'नया सेवा अनुरोध',
      'Submit New Request': 'नया अनुरोध सबमिट करें',
      'File Grievance': 'शिकायत दर्ज करें',
      'Track Status': 'स्थिति ट्रैक करें',
      'Track Grievance': 'शिकायत ट्रैक करें',
      'Track Complaint': 'शिकायत ट्रैक करें',
      'Service Request Status Tracker': 'सेवा अनुरोध स्थिति ट्रैकर',
      'Notifications': 'सूचनाएं',
      'My Profile': 'मेरी प्रोफ़ाइल',
      'Citizen Profile': 'नागरिक प्रोफ़ाइल',
      'Logout': 'लॉगआउट',
      'Login': 'लॉगिन',
      'Register': 'रजिस्टर करें',
      'Citizen': 'नागरिक',
      'Officer': 'अधिकारी',
      'Admin': 'प्रशासक',
      'Back to Civic Portal': 'नागरिक पोर्टल पर वापस जाएं',
      'Grievance Redressal & Data Integrity Portal': 'शिकायत निवारण एवं डेटा अखंडता पोर्टल',
      'Your Voice. Our Responsibility.': 'आपकी आवाज़। हमारी ज़िम्मेदारी।',
      'Together for a Transparent & Responsive Governance': 'पारदर्शी और उत्तरदायी शासन के लिए एक साथ',
      'Total Complaints': 'कुल शिकायतें',
      'Resolved': 'समाधान हो गया',
      'Pending': 'लंबित',
      'Overdue': 'अतिदेय',
      'Recent Complaints': 'हाल की शिकायतें',
      'View All': 'सभी देखें',
      'Quick Actions': 'त्वरित कार्रवाइयां',
      'Language': 'भाषा',
      'Officer Dashboard': 'अधिकारी डैशबोर्ड',
      'Grievance Management': 'शिकायत प्रबंधन',
      'AI Verification': 'AI सत्यापन',
      'AI Data Verification': 'AI डेटा सत्यापन',
      'Officer Profile': 'अधिकारी प्रोफ़ाइल',
      'Open Grievance Queue': 'शिकायत कतार खोलें',
      'Priority SLA Queue': 'प्राथमिकता SLA कतार',
      'Assigned Cases': 'सौंपे गए मामले',
      'Assigned': 'सौंपे गए',
      'SLA Score': 'SLA स्कोर',
      'Resolved Today': 'आज समाधान हुए',
      'Citizen Verified Resolved': 'नागरिक सत्यापित समाधान',
      'Official Credentials': 'आधिकारिक प्रमाणपत्र',
      'Security & Alerts': 'सुरक्षा और अलर्ट',
      'Admin Dashboard': 'प्रशासक डैशबोर्ड',
      'Blockchain Ledger': 'ब्लॉकचेन लेजर',
      'Reports & Analytics': 'रिपोर्ट और विश्लेषण',
      'Audit Logs & Settings': 'ऑडिट लॉग और सेटिंग्स',
      'Role & Permissions': 'भूमिका और अनुमतियां',
      'System & SLA Settings': 'सिस्टम और SLA सेटिंग्स',
      'Admin Profile': 'प्रशासक प्रोफ़ाइल',
      'Total Cases': 'कुल मामले',
      'Successfully Resolved': 'सफलतापूर्वक हल',
      'Resolution Rate': 'समाधान दर',
      'Active Officers': 'सक्रिय अधिकारी',
      'Authority & Credentials': 'अधिकार और प्रमाणपत्र',
      'Security & Governance': 'सुरक्षा और शासन',
      'Register New Admin': 'नया प्रशासक पंजीकृत करें',
      'Real-time grievance redressal & data integrity overview': 'रीयल-टाइम शिकायत निवारण और डेटा अखंडता अवलोकन',
      'Assigned ward caseload, SLA countdowns, and pending AI verifications': 'आवंटित वार्ड केसलोड, SLA उलटी गिनती और लंबित AI सत्यापन',
      'Review, assign departments, and update complaint resolution status': 'समीक्षा करें, विभाग सौंपें और शिकायत समाधान स्थिति अपडेट करें',
      'Save Changes': 'परिवर्तन सहेजें',
      'Cancel': 'रद्द करें',
      'Submit': 'सबमिट करें',
      'Search': 'खोजें',
      'Filter': 'फ़िल्टर',
      'Status': 'स्थिति',
      'Department': 'विभाग',
      'Case ID': 'केस आईडी',
      'Ward Nodal Desk': 'वार्ड नोडल डेस्क',
      'Central Nodal Desk': 'केंद्रीय नोडल डेस्क',
      'Field Officer': 'फील्ड अधिकारी',
      'Admin Officer': 'प्रशासन अधिकारी',
      'Super Admin': 'सुपर एडमिन',
      'Verified': 'सत्यापित',
      'Shift Active': 'शिफ्ट सक्रिय',
      'How it works': 'यह कैसे काम करता है',
      'About & Help': 'परिचय और सहायता',
      'Text Size: A+': 'फ़ॉन्ट आकार: A+',
      'Is your problem resolved?': 'क्या आपकी समस्या हल हो गई है?',
      'Yes (Resolved)': 'हाँ (हल हो गई)',
      'No (Reopen)': 'नहीं (पुनः खोलें)',
      'Upload photo proof (optional)': 'फोटो प्रमाण अपलोड करें (वैकल्पिक)',
      'Upload photo of resolved problem (Yes)': 'हल हुई समस्या का फोटो अपलोड करें (हाँ)',
      'Upload photo showing issue not resolved (No)': 'समस्या हल न होने का फोटो अपलोड करें (नहीं)',
      'Remove photo': 'फोटो हटाएं',
      'Submit Response': 'प्रतिक्रिया सबमिट करें',
      'Assigned Officer': 'नियुक्त अधिकारी',
      'Assigned Department': 'नियुक्त विभाग'
    },
    mr: {
      'Close the Loop': 'क्लोज़ द लूप',
      'Civic Portal': 'नागरिक पोर्टल',
      'Citizen Portal': 'नागरिक पोर्टल',
      'Officer Portal': 'अधिकारी पोर्टल',
      'Admin Portal': 'प्रशासक पोर्टल',
      'Home': 'मुख्यपृष्ठ',
      'Home Dashboard': 'मुख्य डॅशबोर्ड',
      'Citizen Home Dashboard': 'नागरिक मुख्य डॅशबोर्ड',
      'New Service Request': 'नवीन सेवा विनंती',
      'Submit New Request': 'नवीन विनंती सबमिट करा',
      'File Grievance': 'तक्रार नोंदवा',
      'Track Status': 'स्थिती पहा',
      'Track Grievance': 'तक्रार ट्रॅक करा',
      'Track Complaint': 'तक्रार ट्रॅक करा',
      'Service Request Status Tracker': 'सेवा विनंती स्थिती ट्रॅकर',
      'Notifications': 'सूचना',
      'My Profile': 'माझे प्रोफाइल',
      'Citizen Profile': 'नागरिक प्रोफाइल',
      'Logout': 'लॉगआउट',
      'Login': 'लॉगिन',
      'Register': 'नोंदणी करा',
      'Citizen': 'नागरिक',
      'Officer': 'अधिकारी',
      'Admin': 'प्रशासक',
      'Back to Civic Portal': 'नागरिक पोर्टलवर परत जा',
      'Grievance Redressal & Data Integrity Portal': 'तक्रार निवारण आणि डेटा अखंडता पोर्टल',
      'Your Voice. Our Responsibility.': 'तुमचा आवाज. आमची जबाबदारी.',
      'Together for a Transparent & Responsive Governance': 'पारदर्शक आणि प्रतिसाद देणाऱ्या प्रशासनासाठी एकत्र',
      'Total Complaints': 'एकूण तक्रारी',
      'Resolved': 'सोडवलेले',
      'Pending': 'प्रलंबित',
      'Overdue': 'मुदतबाह्य',
      'Recent Complaints': 'अलीकडील तक्रारी',
      'View All': 'सर्व पहा',
      'Quick Actions': 'त्वरित कृती',
      'Language': 'भाषा',
      'Officer Dashboard': 'अधिकारी डॅशबोर्ड',
      'Grievance Management': 'तक्रार व्यवस्थापन',
      'AI Verification': 'AI पडताळणी',
      'AI Data Verification': 'AI डेटा पडताळणी',
      'Officer Profile': 'अधिकारी प्रोफाइल',
      'Open Grievance Queue': 'तक्रार रांग उघडा',
      'Priority SLA Queue': 'प्राधान्य SLA रांग',
      'Assigned Cases': 'नेमलेली प्रकरणे',
      'Assigned': 'नेमलेले',
      'SLA Score': 'SLA गुण',
      'Resolved Today': 'आज सोडवलेले',
      'Citizen Verified Resolved': 'नागरिक प्रमाणित निराकरण',
      'Official Credentials': 'अधिकृत प्रमाणपत्रे',
      'Security & Alerts': 'सुरक्षा आणि सूचना',
      'Admin Dashboard': 'प्रशासक डॅशबोर्ड',
      'Blockchain Ledger': 'ब्लॉकचेन खातेवही',
      'Reports & Analytics': 'अहवाल आणि विश्लेषण',
      'Audit Logs & Settings': 'ऑडिट नोंदी आणि सेटिंग्ज',
      'Role & Permissions': 'भूमिका आणि परवानग्या',
      'System & SLA Settings': 'सिस्टम आणि SLA सेटिंग्ज',
      'Admin Profile': 'प्रशासक प्रोफाइल',
      'Total Cases': 'एकूण प्रकरणे',
      'Successfully Resolved': 'यशस्वीपणे सोडवलेले',
      'Resolution Rate': 'निराकरण दर',
      'Active Officers': 'सक्रिय अधिकारी',
      'Authority & Credentials': 'अधिकार आणि प्रमाणपत्रे',
      'Security & Governance': 'सुरक्षा आणि प्रशासन',
      'Register New Admin': 'नवीन प्रशासक नोंदणी करा',
      'Real-time grievance redressal & data integrity overview': 'रिअल-टाइम तक्रार निवारण आणि डेटा अखंडता आढावा',
      'Assigned ward caseload, SLA countdowns, and pending AI verifications': 'नेमलेल्या प्रभागातील कामे, SLA मोजणी आणि प्रलंबित AI पडताळणी',
      'Review, assign departments, and update complaint resolution status': 'तपासा, विभाग नेमा आणि तक्रार निवारण स्थिती अद्ययावत करा',
      'Save Changes': 'बदल जतन करा',
      'Cancel': 'रद्द करा',
      'Submit': 'सबमिट करा',
      'Search': 'शोधा',
      'Filter': 'फिल्टर',
      'Status': 'स्थिती',
      'Department': 'विभाग',
      'Case ID': 'प्रकरण आयडी',
      'Ward Nodal Desk': 'प्रभाग नोडल डेस्क',
      'Central Nodal Desk': 'केंद्रीय नोडल डेस्क',
      'Field Officer': 'क्षेत्र अधिकारी',
      'Admin Officer': 'प्रशासन अधिकारी',
      'Super Admin': 'सुपर अ‍ॅडमिन',
      'Verified': 'पडताळलेले',
      'Shift Active': 'शिफ्ट सक्रिय',
      'How it works': 'हे कसे कार्य करते',
      'About & Help': 'माहिती आणि मदत',
      'Text Size: A+': 'मजकूर आकार: A+',
      'Is your problem resolved?': 'तुमची समस्या सुटली का?',
      'Yes (Resolved)': 'होय (सुटली)',
      'No (Reopen)': 'नाही (पुन्हा उघडा)',
      'Upload photo proof (optional)': 'फोटो पुरावा अपलोड करा (ऐच्छिक)',
      'Upload photo of resolved problem (Yes)': 'सुटलेल्या समस्येचा फोटो अपलोड करा (होय)',
      'Upload photo showing issue not resolved (No)': 'समस्या न सुटल्याचा फोटो अपलोड करा (नाही)',
      'Remove photo': 'फोटो काढा',
      'Submit Response': 'प्रतिसाद सबमिट करा',
      'Assigned Officer': 'नेमलेले अधिकारी',
      'Assigned Department': 'नेमलेला विभाग'
    }
  };

  var origTextMap = new WeakMap();
  var origAttrMap = new WeakMap();

  function getScope() {
    var p = (window.location.pathname || '').toLowerCase();
    if (p.indexOf('/citizen/') !== -1) return 'citizen';
    if (p.indexOf('/officer/') !== -1) return 'officer';
    if (p.indexOf('/admin/') !== -1) return 'admin';
    return 'portal';
  }

  function getSavedLanguage() {
    var scope = getScope();
    try {
      var scoped = localStorage.getItem('ctl_lang_' + scope);
      if (scoped && (scoped === 'en' || scoped === 'hi' || scoped === 'mr')) return scoped;
      var globalLang = localStorage.getItem('ctl_lang');
      if (globalLang && (globalLang === 'en' || globalLang === 'hi' || globalLang === 'mr')) return globalLang;
    } catch (e) {}
    return 'en';
  }

  function saveLanguage(lang) {
    var scope = getScope();
    try {
      localStorage.setItem('ctl_lang_' + scope, lang);
      if (scope === 'portal') {
        localStorage.setItem('ctl_lang', lang);
      }
    } catch (e) {}
  }

  function shouldSkipNode(node) {
    var el = node.parentElement;
    if (!el) return true;
    var tag = el.tagName;
    if (tag === 'SCRIPT' || tag === 'STYLE' || tag === 'NOSCRIPT' || tag === 'OPTION') return true;
    if (el.classList && el.classList.contains('material-symbols-outlined')) return true;
    if (el.hasAttribute('data-i18n')) return true;
    return false;
  }

  function applyLanguage(lang) {
    var dict = keys[lang] || keys.en;
    var phraseMap = phrases[lang] || {};
    document.documentElement.lang = lang;

    // 1. Translate [data-i18n] elements
    document.querySelectorAll('[data-i18n]').forEach(function (el) {
      var key = el.getAttribute('data-i18n');
      if (dict[key]) el.textContent = dict[key];
    });

    var trackInput = document.getElementById('quick-track-id');
    if (trackInput && dict.trackPlaceholder) {
      trackInput.placeholder = dict.trackPlaceholder;
    }

    // 2. Translate matching UI text nodes across all portal pages
    var walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null);
    var node;
    while ((node = walker.nextNode())) {
      if (shouldSkipNode(node)) continue;
      var raw = node.nodeValue;
      var trimmed = raw.replace(/\s+/g, ' ').trim();
      if (!trimmed) continue;

      if (!origTextMap.has(node)) {
        origTextMap.set(node, raw);
      }
      var origRaw = origTextMap.get(node);
      var origTrimmed = origRaw.replace(/\s+/g, ' ').trim();

      if (lang === 'en') {
        if (node.nodeValue !== origRaw) node.nodeValue = origRaw;
      } else if (phraseMap[origTrimmed]) {
        var leading = origRaw.match(/^\s*/)[0];
        var trailing = origRaw.match(/\s*$/)[0];
        node.nodeValue = leading + phraseMap[origTrimmed] + trailing;
      }
    }

    // 3. Translate placeholders on inputs
    document.querySelectorAll('input[placeholder], textarea[placeholder]').forEach(function (inp) {
      if (inp.id === 'quick-track-id') return;
      if (!origAttrMap.has(inp)) {
        origAttrMap.set(inp, inp.getAttribute('placeholder'));
      }
      var origPh = origAttrMap.get(inp);
      if (lang === 'en') {
        inp.setAttribute('placeholder', origPh);
      } else if (phraseMap[origPh]) {
        inp.setAttribute('placeholder', phraseMap[origPh]);
      }
    });
  }

  function init() {
    var langSelect = document.getElementById('lang-select');
    var currentLang = getSavedLanguage();

    if (langSelect) {
      langSelect.value = currentLang;
      langSelect.addEventListener('change', function () {
        var next = langSelect.value || 'en';
        saveLanguage(next);
        applyLanguage(next);
      });
    }

    if (currentLang !== 'en') {
      applyLanguage(currentLang);
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
