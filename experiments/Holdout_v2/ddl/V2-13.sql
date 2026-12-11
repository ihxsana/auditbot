CREATE TABLE travel_agents (
    agent_id SERIAL PRIMARY KEY,
    agent_code VARCHAR(20) NOT NULL UNIQUE,
    agent_name VARCHAR(200) NOT NULL,
    license_number VARCHAR(50) NOT NULL UNIQUE,
    contact_person VARCHAR(150) NOT NULL,
    phone VARCHAR(30) NOT NULL,
    email VARCHAR(100) NOT NULL,
    address TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    commission_rate NUMERIC(5,2) DEFAULT 10.00,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE destinations (
    destination_id SERIAL PRIMARY KEY,
    destination_code VARCHAR(10) NOT NULL UNIQUE,
    destination_name VARCHAR(200) NOT NULL,
    country VARCHAR(100) NOT NULL,
    region VARCHAR(100),
    description TEXT,
    timezone VARCHAR(50),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE hotels (
    hotel_id SERIAL PRIMARY KEY,
    hotel_code VARCHAR(20) NOT NULL UNIQUE,
    destination_id INTEGER NOT NULL REFERENCES destinations(destination_id),
    hotel_name VARCHAR(200) NOT NULL,
    star_rating INTEGER,
    address TEXT NOT NULL,
    phone VARCHAR(30),
    email VARCHAR(100),
    total_rooms INTEGER,
    check_in_time TIME,
    check_out_time TIME,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE hotel_rooms (
    room_id SERIAL PRIMARY KEY,
    hotel_id INTEGER NOT NULL REFERENCES hotels(hotel_id),
    room_type VARCHAR(50) NOT NULL,
    room_number VARCHAR(20) NOT NULL,
    max_occupancy INTEGER NOT NULL,
    base_price NUMERIC(12,2) NOT NULL,
    bed_type VARCHAR(50),
    has_wifi BOOLEAN DEFAULT true,
    has_breakfast BOOLEAN DEFAULT false,
    is_available BOOLEAN DEFAULT true,
    UNIQUE(hotel_id, room_number)
);

CREATE TABLE flights (
    flight_id SERIAL PRIMARY KEY,
    flight_number VARCHAR(20) NOT NULL,
    airline_id INTEGER NOT NULL REFERENCES airlines(airline_id),
    departure_airport VARCHAR(10) NOT NULL,
    arrival_airport VARCHAR(10) NOT NULL,
    departure_date DATE NOT NULL,
    departure_time TIME NOT NULL,
    arrival_date DATE NOT NULL,
    arrival_time TIME NOT NULL,
    aircraft_type VARCHAR(50),
    economy_seats INTEGER,
    business_seats INTEGER,
    flight_status VARCHAR(50) NOT NULL
);

CREATE TABLE tour_packages (
    package_id SERIAL PRIMARY KEY,
    package_code VARCHAR(20) NOT NULL UNIQUE,
    package_name VARCHAR(200) NOT NULL,
    destination_id INTEGER NOT NULL REFERENCES destinations(destination_id),
    duration_days INTEGER NOT NULL,
    duration_nights INTEGER NOT NULL,
    description TEXT,
    inclusions TEXT,
    exclusions TEXT,
    base_price NUMERIC(12,2) NOT NULL,
    max_participants INTEGER,
    difficulty_level VARCHAR(20),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE tour_itinerary (
    itinerary_id SERIAL PRIMARY KEY,
    package_id INTEGER NOT NULL REFERENCES tour_packages(package_id),
    day_number INTEGER NOT NULL,
    activity_title VARCHAR(200) NOT NULL,
    activity_description TEXT,
    start_time TIME,
    end_time TIME,
    location VARCHAR(200),
    meal_included VARCHAR(50),
    UNIQUE(package_id, day_number)
);

CREATE TABLE customers (
    customer_id SERIAL PRIMARY KEY,
    customer_number VARCHAR(30) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL,
    id_card_number VARCHAR(30) NOT NULL UNIQUE,
    passport_number VARCHAR(30),
    birth_date DATE NOT NULL,
    gender VARCHAR(10) NOT NULL,
    phone VARCHAR(30) NOT NULL,
    email VARCHAR(100),
    address TEXT NOT NULL,
    nationality VARCHAR(50),
    registration_date DATE NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE bookings (
    booking_id SERIAL PRIMARY KEY,
    booking_number VARCHAR(30) NOT NULL UNIQUE,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    agent_id INTEGER NOT NULL REFERENCES travel_agents(agent_id),
    booking_date DATE NOT NULL,
    travel_start_date DATE NOT NULL,
    travel_end_date DATE NOT NULL,
    total_pax INTEGER NOT NULL,
    total_amount NUMERIC(15,2) NOT NULL,
    discount_amount NUMERIC(12,2) DEFAULT 0,
    tax_amount NUMERIC(12,2) DEFAULT 0,
    final_amount NUMERIC(15,2) NOT NULL,
    booking_status VARCHAR(50) NOT NULL,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE booking_flights (
    booking_flight_id SERIAL PRIMARY KEY,
    booking_id INTEGER NOT NULL REFERENCES bookings(booking_id),
    flight_id INTEGER NOT NULL REFERENCES flights(flight_id),
    passenger_name VARCHAR(150) NOT NULL,
    seat_class VARCHAR(20) NOT NULL,
    seat_number VARCHAR(10),
    ticket_price NUMERIC(12,2) NOT NULL,
    ticket_status VARCHAR(50) NOT NULL
);

CREATE TABLE booking_hotels (
    booking_hotel_id SERIAL PRIMARY KEY,
    booking_id INTEGER NOT NULL REFERENCES bookings(booking_id),
    hotel_id INTEGER NOT NULL REFERENCES hotels(hotel_name),
    room_id INTEGER NOT NULL REFERENCES hotel_rooms(room_id),
    check_in_date DATE NOT NULL,
    check_out_date DATE NOT NULL,
    num_nights INTEGER NOT NULL,
    nightly_rate NUMERIC(12,2) NOT NULL,
    total_cost NUMERIC(12,2) NOT NULL,
    room_status VARCHAR(50) NOT NULL
);

CREATE TABLE booking_tours (
    booking_tour_id SERIAL PRIMARY KEY,
    booking_id INTEGER NOT NULL REFERENCES bookings(booking_id),
    package_id INTEGER NOT NULL REFERENCES tour_packages(package_id),
    tour_date DATE NOT NULL,
    num_participants INTEGER NOT NULL,
    price_per_person NUMERIC(12,2) NOT NULL,
    total_cost NUMERIC(12,2) NOT NULL,
    special_requests TEXT,
    tour_status VARCHAR(50) NOT NULL
);

CREATE TABLE payments (
    payment_id SERIAL PRIMARY KEY,
    payment_number VARCHAR(30) NOT NULL UNIQUE,
    booking_id INTEGER NOT NULL REFERENCES bookings(booking_id),
    payment_date DATE NOT NULL,
    payment_method VARCHAR(50) NOT NULL,
    amount NUMERIC(15,2) NOT NULL,
    currency_code VARCHAR(10) NOT NULL REFERENCES currency_rates(rate_code),
    exchange_rate NUMERIC(10,4) DEFAULT 1.0,
    payment_reference VARCHAR(100),
    payment_status VARCHAR(50) NOT NULL,
    notes TEXT
);

CREATE TABLE travel_insurance (
    insurance_id SERIAL PRIMARY KEY,
    booking_id INTEGER NOT NULL REFERENCES bookings(booking_id),
    policy_number VARCHAR(50) NOT NULL UNIQUE,
    provider_name VARCHAR(200) NOT NULL,
    coverage_type VARCHAR(100) NOT NULL,
    premium_amount NUMERIC(12,2) NOT NULL,
    coverage_amount NUMERIC(15,2) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    status VARCHAR(50) NOT NULL
);

CREATE TABLE visa_applications (
    visa_id SERIAL PRIMARY KEY,
    booking_id INTEGER NOT NULL REFERENCES bookings(booking_id),
    destination_id INTEGER NOT NULL REFERENCES destinations(destination_id),
    passport_number VARCHAR(30) NOT NULL,
    visa_type VARCHAR(50) NOT NULL,
    application_date DATE NOT NULL,
    submission_date DATE,
    approval_date DATE,
    expiry_date DATE,
    visa_fee NUMERIC(12,2),
    service_fee NUMERIC(12,2),
    visa_status VARCHAR(50) NOT NULL,
    agency_reference VARCHAR(50),
    agent_id INTEGER NOT NULL REFERENCES travel_agents(agent_name),
    notes TEXT
);

CREATE TABLE customer_feedback (
    feedback_id INTEGER NOT NULL,
    booking_id INTEGER NOT NULL REFERENCES bookings(booking_id),
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    feedback_date DATE NOT NULL,
    overall_rating NUMERIC(2,1) NOT NULL,
    service_rating NUMERIC(2,1),
    value_rating NUMERIC(2,1),
    comment TEXT,
    feedback_status VARCHAR(50) NOT NULL,
    responded_by VARCHAR(150),
    responded_date DATE
);

CREATE TABLE travel_documents (
    document_id BIGSERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    document_type VARCHAR(50) NOT NULL,
    document_number VARCHAR(50) NOT NULL,
    issuing_country VARCHAR(100) NOT NULL,
    issue_date DATE NOT NULL,
    expiry_date DATE NOT NULL,
    scan_file_path VARCHAR(500),
    verification_status VARCHAR(50) NOT NULL,
    UNIQUE(customer_id, document_type, document_number)
);

CREATE INDEX idx_hotels_destination ON hotels(destination_id);
CREATE INDEX idx_hotel_rooms_hotel ON hotel_rooms(hotel_id);
CREATE INDEX idx_flights_airline ON flights(airline_id);
CREATE INDEX idx_tour_packages_destination ON tour_packages(destination_id);
CREATE INDEX idx_tour_itinerary_package ON tour_itinerary(package_id);
CREATE INDEX idx_bookings_customer ON bookings(customer_id);
CREATE INDEX idx_bookings_agent ON bookings(agent_id);
CREATE INDEX idx_bookings_date ON bookings(booking_date);
CREATE INDEX idx_booking_flights_booking ON booking_flights(booking_id);
CREATE INDEX idx_booking_hotels_booking ON booking_hotels(booking_id);
CREATE INDEX idx_booking_tours_booking ON booking_tours(booking_id);
CREATE INDEX idx_payments_booking ON payments(booking_id);
CREATE INDEX idx_travel_insurance_booking ON travel_insurance(booking_id);
CREATE INDEX idx_visa_applications_booking ON visa_applications(booking_id);
CREATE INDEX idx_customer_feedback_booking ON customer_feedback(booking_id);
CREATE INDEX idx_travel_docs_customer ON travel_documents(customer_id);
CREATE INDEX idx_travel_docs_customer_dup ON travel_documents(customer_id);
