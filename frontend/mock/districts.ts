import type { District } from "@/types";

const names = [
  "Dhaka", "Gazipur", "Narayanganj", "Narsingdi", "Manikganj", "Munshiganj", "Tangail", "Kishoreganj", "Faridpur", "Rajbari",
  "Madaripur", "Shariatpur", "Gopalganj", "Chattogram", "Cox's Bazar", "Cumilla", "Brahmanbaria", "Chandpur", "Feni", "Noakhali",
  "Lakshmipur", "Khagrachhari", "Rangamati", "Bandarban", "Sylhet", "Moulvibazar", "Habiganj", "Sunamganj", "Rajshahi", "Natore",
  "Naogaon", "Chapainawabganj", "Pabna", "Sirajganj", "Bogura", "Joypurhat", "Khulna", "Jashore", "Satkhira", "Bagerhat",
  "Narail", "Magura", "Jhenaidah", "Chuadanga", "Kushtia", "Meherpur", "Barishal", "Bhola", "Patuakhali", "Pirojpur",
  "Jhalokathi", "Barguna", "Rangpur", "Dinajpur", "Gaibandha", "Kurigram", "Lalmonirhat", "Nilphamari", "Panchagarh", "Thakurgaon",
  "Mymensingh", "Jamalpur", "Netrokona", "Sherpur",
];

const known: Record<string, string[]> = {
  Dhaka: ["Uttara", "Mirpur", "Dhanmondi", "Gulshan", "Banani", "Mohammadpur", "Motijheel", "Badda", "Rampura", "Bashundhara", "Tejgaon", "Old Dhaka", "Khilgaon", "Jatrabari", "Savar"],
  Chattogram: ["Agrabad", "Panchlaish", "Khulshi", "Halishahar", "Pahartali", "Chandgaon"],
  Sylhet: ["Zindabazar", "Ambarkhana", "Upashahar"],
  Rajshahi: ["Boalia", "Motihar", "Shah Makhdum"],
  Khulna: ["Sonadanga", "Khalishpur", "Daulatpur"],
};

/** All 64 districts. Only major cities list real areas; other districts offer "Sadar" and "Other area". */
export const districts: District[] = names.map((name) => ({
  name,
  isDhakaCity: name === "Dhaka",
  areas: known[name] ?? [`${name} Sadar`, "Other area (write it in the address)"],
}));
