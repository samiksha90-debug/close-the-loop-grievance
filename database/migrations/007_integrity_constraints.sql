BEGIN;

-- 1. Validate officer profile against staff account,
-- institution and designation departments.
CREATE OR REPLACE FUNCTION validate_officer_profile()
RETURNS TRIGGER AS $$
DECLARE
    v_role VARCHAR(20);
    v_institution_department UUID;
    v_designation_department UUID;
BEGIN
    SELECT role INTO v_role
    FROM staff_accounts
    WHERE staff_id = NEW.officer_id;

    IF v_role IS DISTINCT FROM 'OFFICER' THEN
        RAISE EXCEPTION 'Officer profile requires staff role OFFICER';
    END IF;

    SELECT department_id INTO v_institution_department
    FROM institutions
    WHERE institution_id = NEW.institution_id;

    SELECT department_id INTO v_designation_department
    FROM designations
    WHERE designation_id = NEW.designation_id;

    IF v_institution_department IS DISTINCT FROM NEW.department_id THEN
        RAISE EXCEPTION 'Institution must belong to the officer department';
    END IF;

    IF v_designation_department IS DISTINCT FROM NEW.department_id THEN
        RAISE EXCEPTION 'Designation must belong to the officer department';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validate_officer_profile
BEFORE INSERT OR UPDATE ON officer_profiles
FOR EACH ROW EXECUTE FUNCTION validate_officer_profile();


-- 2. Validate admin profile against staff account.
CREATE OR REPLACE FUNCTION validate_admin_profile()
RETURNS TRIGGER AS $$
DECLARE
    v_role VARCHAR(20);
BEGIN
    SELECT role INTO v_role
    FROM staff_accounts
    WHERE staff_id = NEW.admin_id;

    IF v_role IS DISTINCT FROM 'ADMIN' THEN
        RAISE EXCEPTION 'Admin profile requires staff role ADMIN';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validate_admin_profile
BEFORE INSERT OR UPDATE ON admin_profiles
FOR EACH ROW EXECUTE FUNCTION validate_admin_profile();


-- 3. Prevent changing staff role when an incompatible profile exists.
CREATE OR REPLACE FUNCTION validate_staff_role_change()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.role IS DISTINCT FROM OLD.role THEN

        IF NEW.role = 'OFFICER'
           AND EXISTS (
               SELECT 1 FROM admin_profiles
               WHERE admin_id = NEW.staff_id
           ) THEN
            RAISE EXCEPTION 'Staff account with admin profile cannot become OFFICER';
        END IF;

        IF NEW.role = 'ADMIN'
           AND EXISTS (
               SELECT 1 FROM officer_profiles
               WHERE officer_id = NEW.staff_id
           ) THEN
            RAISE EXCEPTION 'Staff account with officer profile cannot become ADMIN';
        END IF;

    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validate_staff_role_change
BEFORE UPDATE OF role ON staff_accounts
FOR EACH ROW EXECUTE FUNCTION validate_staff_role_change();


-- 4. Validate grievance category belongs to selected department.
CREATE OR REPLACE FUNCTION validate_grievance_department_category()
RETURNS TRIGGER AS $$
DECLARE
    v_category_department UUID;
BEGIN
    SELECT department_id INTO v_category_department
    FROM grievance_categories
    WHERE category_id = NEW.category_id;

    IF v_category_department IS DISTINCT FROM NEW.department_id THEN
        RAISE EXCEPTION 'Grievance category must belong to selected department';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validate_grievance_department_category
BEFORE INSERT OR UPDATE OF department_id, category_id ON grievances
FOR EACH ROW EXECUTE FUNCTION validate_grievance_department_category();


-- 5. Validate officer assignment belongs to grievance department.
CREATE OR REPLACE FUNCTION validate_grievance_assignment_department()
RETURNS TRIGGER AS $$
DECLARE
    v_grievance_department UUID;
    v_officer_department UUID;
BEGIN
    SELECT department_id INTO v_grievance_department
    FROM grievances
    WHERE grievance_id = NEW.grievance_id;

    SELECT department_id INTO v_officer_department
    FROM officer_profiles
    WHERE officer_id = NEW.officer_id;

    IF v_grievance_department IS DISTINCT FROM v_officer_department THEN
        RAISE EXCEPTION 'Assigned officer must belong to grievance department';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validate_grievance_assignment_department
BEFORE INSERT OR UPDATE OF grievance_id, officer_id ON grievance_assignments
FOR EACH ROW EXECUTE FUNCTION validate_grievance_assignment_department();


-- 6. Validate officer-category mapping.
CREATE OR REPLACE FUNCTION validate_officer_category_department()
RETURNS TRIGGER AS $$
DECLARE
    v_officer_department UUID;
    v_category_department UUID;
BEGIN
    SELECT department_id INTO v_officer_department
    FROM officer_profiles
    WHERE officer_id = NEW.officer_id;

    SELECT department_id INTO v_category_department
    FROM grievance_categories
    WHERE category_id = NEW.category_id;

    IF v_officer_department IS DISTINCT FROM v_category_department THEN
        RAISE EXCEPTION 'Officer and category must belong to the same department';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validate_officer_category_department
BEFORE INSERT OR UPDATE ON officer_categories
FOR EACH ROW EXECUTE FUNCTION validate_officer_category_department();


-- 7. Validate reporting hierarchy and prevent circular reporting.
CREATE OR REPLACE FUNCTION validate_reporting_line()
RETURNS TRIGGER AS $$
DECLARE
    v_subordinate_department UUID;
    v_supervisor_department UUID;
BEGIN
    IF NEW.is_active = TRUE THEN

        SELECT department_id INTO v_subordinate_department
        FROM officer_profiles
        WHERE officer_id = NEW.subordinate_officer_id;

        SELECT department_id INTO v_supervisor_department
        FROM officer_profiles
        WHERE officer_id = NEW.supervisor_officer_id;

        IF v_subordinate_department IS DISTINCT FROM v_supervisor_department THEN
            RAISE EXCEPTION 'Supervisor and subordinate must belong to the same department';
        END IF;

        IF EXISTS (
            WITH RECURSIVE reporting_chain(officer_id) AS (
                SELECT NEW.supervisor_officer_id

                UNION

                SELECT srl.supervisor_officer_id
                FROM staff_reporting_lines srl
                JOIN reporting_chain rc
                    ON srl.subordinate_officer_id = rc.officer_id
                WHERE srl.is_active = TRUE
                  AND srl.reporting_line_id <> NEW.reporting_line_id
            )
            SELECT 1
            FROM reporting_chain
            WHERE officer_id = NEW.subordinate_officer_id
        ) THEN
            RAISE EXCEPTION 'Circular reporting relationship detected';
        END IF;

    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validate_reporting_line
BEFORE INSERT OR UPDATE ON staff_reporting_lines
FOR EACH ROW EXECUTE FUNCTION validate_reporting_line();


COMMIT;