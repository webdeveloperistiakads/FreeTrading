/** Sub-categories shown in the "All categories" mega menu: two columns per category. Each link opens a search inside that category. */
export const megaColumns: Record<string, [string, string[]][]> = {
  electronics: [["Audio", ["Earbuds", "Headphones", "Speakers", "Microphones"]], ["Gadgets", ["Power banks", "Cameras", "Laptop stands", "Smart devices"]]],
  mobiles: [["Phones", ["Smartphones", "Feature phones", "Dual SIM", "Refurbished"]], ["Accessories", ["Cases", "Chargers", "Tempered glass", "Cables"]]],
  fashion: [["Men", ["Panjabi", "Polo shirts", "Jeans", "Hoodies"]], ["Women", ["Three-piece", "Kurti", "Scarves", "Frocks"]]],
  "bags-shoes": [["Bags", ["Backpacks", "Handbags", "Duffel bags", "School bags"]], ["Shoes", ["Sneakers", "Loafers", "Sandals", "Running shoes"]]],
  "home-kitchen": [["Kitchen", ["Rice cookers", "Kettles", "Blenders", "Fry pans"]], ["Home", ["Bedsheets", "Towels", "Storage jars", "Dinner sets"]]],
  furniture: [["Living", ["Side tables", "Shoe racks", "Bean bags", "Bookshelves"]], ["Work & sleep", ["Study tables", "Office chairs", "Folding beds", "Wardrobes"]]],
  medicine: [["Everyday care", ["Fever & pain", "Cold & flu", "Gastric & acidity", "Vitamins"]], ["Health", ["Diabetes care", "Heart & BP", "Medical devices", "Baby care"]]],
  beauty: [["Skincare", ["Face serum", "Sunscreen", "Face wash", "Moisturiser"]], ["Grooming", ["Lipstick", "Hair oil", "Perfume", "Hair dryers"]]],
  groceries: [["Pantry", ["Rice", "Mustard oil", "Lentils", "Spices"]], ["Fresh & treats", ["Tea", "Honey", "Dates", "Ghee"]]],
  watches: [["Watches", ["Men's analog", "Women's bracelet", "Digital sports", "Kids' watches"]], ["Smart", ["Smart watches", "Smart bands", "Straps", "Couple sets"]]],
  sports: [["Fitness", ["Yoga mats", "Dumbbells", "Resistance bands", "Skipping ropes"]], ["Games", ["Football", "Badminton", "Cricket bats", "Water bottles"]]],
  books: [["Reading", ["Bangla novels", "Poetry", "Children's books", "Dictionaries"]], ["Study", ["English grammar", "Programming", "Notebooks", "Pen sets"]]],
  "baby-kids": [["Baby care", ["Baby lotion", "Diapers", "Feeding bottles", "Blankets"]], ["Play", ["Soft toys", "Building blocks", "Strollers", "Lunch boxes"]]],
};
