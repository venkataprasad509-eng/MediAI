export type Doctor = {
  id: string;
  name: string;
  specialty: string;
  rating: number;
  reviews: number;
  fee: number;
  location: string;
  nextAvailable: string;
  languages: string[];
  gender: "male" | "female";
  experience: number;
  bio: string;
};

export const doctors: Doctor[] = [
  {
    id: "d1",
    name: "Dr. Aisha Rahman",
    specialty: "Cardiology",
    rating: 4.9,
    reviews: 214,
    fee: 45,
    location: "Hyderabad · 2.1 km",
    nextAvailable: "Today 4:30 PM",
    languages: ["English", "Hindi", "Urdu"],
    gender: "female",
    experience: 12,
    bio: "Interventional cardiologist focused on preventive heart care and hypertension management.",
  },
  {
    id: "d2",
    name: "Dr. Vikram Iyer",
    specialty: "General Medicine",
    rating: 4.7,
    reviews: 512,
    fee: 20,
    location: "Hyderabad · 3.4 km",
    nextAvailable: "Today 6:15 PM",
    languages: ["English", "Telugu", "Tamil"],
    gender: "male",
    experience: 9,
    bio: "Family physician handling everyday illness, chronic care follow-ups and health screenings.",
  },
  {
    id: "d3",
    name: "Dr. Neha Kulkarni",
    specialty: "Dermatology",
    rating: 4.8,
    reviews: 178,
    fee: 32,
    location: "Pune · 1.2 km",
    nextAvailable: "Tomorrow 11:00 AM",
    languages: ["English", "Marathi"],
    gender: "female",
    experience: 7,
    bio: "Clinical dermatologist treating acne, eczema, pigmentation and hair-loss concerns.",
  },
  {
    id: "d4",
    name: "Dr. Samuel Okafor",
    specialty: "Endocrinology",
    rating: 4.6,
    reviews: 96,
    fee: 50,
    location: "Bengaluru · 5.8 km",
    nextAvailable: "Today 8:00 PM",
    languages: ["English"],
    gender: "male",
    experience: 15,
    bio: "Diabetes and thyroid specialist with a focus on insulin optimisation and lifestyle plans.",
  },
  {
    id: "d5",
    name: "Dr. Meera Nair",
    specialty: "Pediatrics",
    rating: 4.9,
    reviews: 340,
    fee: 28,
    location: "Kochi · 0.9 km",
    nextAvailable: "Today 5:45 PM",
    languages: ["English", "Malayalam"],
    gender: "female",
    experience: 11,
    bio: "Paediatrician covering newborn care, vaccinations and childhood nutrition.",
  },
  {
    id: "d6",
    name: "Dr. Arjun Sethi",
    specialty: "Psychiatry",
    rating: 4.8,
    reviews: 143,
    fee: 55,
    location: "Delhi · 4.0 km",
    nextAvailable: "Tomorrow 9:30 AM",
    languages: ["English", "Hindi", "Punjabi"],
    gender: "male",
    experience: 10,
    bio: "Psychiatrist supporting anxiety, sleep disorders and burnout recovery.",
  },
];

export const specialties = [
  "Cardiology",
  "General Medicine",
  "Dermatology",
  "Endocrinology",
  "Pediatrics",
  "Psychiatry",
];

export const upcomingAppointments = [
  {
    id: "a1",
    doctor: "Dr. Aisha Rahman",
    specialty: "Cardiology",
    when: "Today · 4:30 PM",
    type: "Video consult",
    joinable: true,
  },
  {
    id: "a2",
    doctor: "Dr. Vikram Iyer",
    specialty: "General Medicine",
    when: "Fri, 12 Sep · 11:00 AM",
    type: "In-person",
    joinable: false,
  },
];

export const recentPrescriptions = [
  { id: "p1", doctor: "Dr. Samuel Okafor", date: "28 Aug 2026", items: "Metformin 500mg + 2 more" },
  { id: "p2", doctor: "Dr. Neha Kulkarni", date: "14 Aug 2026", items: "Tretinoin 0.025% cream" },
  { id: "p3", doctor: "Dr. Vikram Iyer", date: "02 Aug 2026", items: "Azithromycin 500mg" },
];

export const nearbyHospitals = [
  { id: "h1", name: "Apollo Emergency Centre", distance: "1.4 km", eta: "6 min", beds: 12 },
  { id: "h2", name: "City General Hospital", distance: "2.8 km", eta: "9 min", beds: 4 },
  { id: "h3", name: "Sunrise Trauma Care", distance: "4.1 km", eta: "13 min", beds: 21 },
];
