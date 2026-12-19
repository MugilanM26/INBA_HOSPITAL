export interface Appointment {
  time: string;
  patient: string;
  initials: string;
  specialty: string;
  doctor: string;
  status: "Checked in" | "In consultation" | "Upcoming";
  tone: "green" | "blue" | "amber";
}

export interface RecentPatient {
  initials: string;
  name: string;
  id: string;
  registered: string;
  department: string;
  tone: string;
}

export const registrationTrend = [
  { day: "Mon", count: 28 },
  { day: "Tue", count: 36 },
  { day: "Wed", count: 31 },
  { day: "Thu", count: 43 },
  { day: "Fri", count: 35 },
  { day: "Sat", count: 49 },
  { day: "Sun", count: 39 },
];

export const appointments: Appointment[] = [
  {
    time: "09:00 AM",
    patient: "Ananya Iyer",
    initials: "AI",
    specialty: "General Medicine",
    doctor: "Dr. Meera Nair",
    status: "Checked in",
    tone: "green",
  },
  {
    time: "09:30 AM",
    patient: "Kabir Menon",
    initials: "KM",
    specialty: "Cardiology",
    doctor: "Dr. Arjun Rao",
    status: "In consultation",
    tone: "blue",
  },
  {
    time: "10:15 AM",
    patient: "Diya Krishnan",
    initials: "DK",
    specialty: "Paediatrics",
    doctor: "Dr. Priya Das",
    status: "Upcoming",
    tone: "amber",
  },
  {
    time: "11:00 AM",
    patient: "Rohan Pillai",
    initials: "RP",
    specialty: "Orthopaedics",
    doctor: "Dr. Vikram Shah",
    status: "Upcoming",
    tone: "amber",
  },
];

export const recentPatients: RecentPatient[] = [
  {
    initials: "SN",
    name: "Sana Nambiar",
    id: "INB-10482",
    registered: "Today, 08:42 AM",
    department: "General Medicine",
    tone: "lavender",
  },
  {
    initials: "AK",
    name: "Aditya Kulkarni",
    id: "INB-10481",
    registered: "Today, 08:16 AM",
    department: "Cardiology",
    tone: "mint",
  },
  {
    initials: "MT",
    name: "Mira Thomas",
    id: "INB-10480",
    registered: "Yesterday, 04:38 PM",
    department: "Paediatrics",
    tone: "peach",
  },
  {
    initials: "VN",
    name: "Varun Nair",
    id: "INB-10479",
    registered: "Yesterday, 03:12 PM",
    department: "Orthopaedics",
    tone: "sky",
  },
];
