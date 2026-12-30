--
-- PostgreSQL database dump
--

\restrict DOxDaCxN1jqOiBUKMpHSk5bN0hdQr21BV8ew64hT7eZBp3mQ66lhhXZVGYIBfWw

-- Dumped from database version 19.0
-- Dumped by pg_dump version 19.0

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: apply_citizen_resolution_response(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.apply_citizen_resolution_response() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    IF NEW.citizen_response IS DISTINCT FROM OLD.citizen_response THEN

        UPDATE grievances
        SET status = CASE
            WHEN NEW.citizen_response = 'ACCEPTED' THEN 'CLOSED'
            WHEN NEW.citizen_response = 'DISPUTED' THEN 'DISPUTED'
        END
        WHERE grievance_id = NEW.grievance_id;

    END IF;

    RETURN NEW;
END;
$$;


--
-- Name: record_grievance_status_change(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.record_grievance_status_change() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE
    v_citizen_id UUID;
    v_staff_id UUID;
BEGIN
    IF NEW.status IS DISTINCT FROM OLD.status THEN

        v_citizen_id :=
            NULLIF(current_setting('app.actor_citizen_id', TRUE), '')::UUID;

        v_staff_id :=
            NULLIF(current_setting('app.actor_staff_id', TRUE), '')::UUID;

        IF (v_citizen_id IS NULL AND v_staff_id IS NULL)
           OR (v_citizen_id IS NOT NULL AND v_staff_id IS NOT NULL) THEN
            RAISE EXCEPTION
                'Exactly one actor identity must be set before changing grievance status';
        END IF;

        INSERT INTO grievance_status_history (
            grievance_id,
            previous_status,
            new_status,
            changed_by_citizen,
            changed_by_staff,
            change_reason
        )
        VALUES (
            NEW.grievance_id,
            OLD.status,
            NEW.status,
            v_citizen_id,
            v_staff_id,
            'Automatic status history record'
        );

    END IF;

    RETURN NEW;
END;
$$;


--
-- Name: record_initial_grievance_status(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.record_initial_grievance_status() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    INSERT INTO grievance_status_history (
        grievance_id,
        previous_status,
        new_status,
        changed_by_citizen,
        change_reason
    )
    VALUES (
        NEW.grievance_id,
        NULL,
        NEW.status,
        NEW.citizen_id,
        'Initial grievance submission'
    );

    RETURN NEW;
END;
$$;


--
-- Name: set_updated_at(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.set_updated_at() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$;


--
-- Name: validate_admin_profile(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.validate_admin_profile() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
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
$$;


--
-- Name: validate_citizen_resolution_response(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.validate_citizen_resolution_response() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE
    v_owner_id UUID;
    v_actor_id UUID;
BEGIN
    IF NEW.citizen_response IS DISTINCT FROM OLD.citizen_response THEN

        IF OLD.citizen_response <> 'PENDING'
           OR NEW.citizen_response NOT IN ('ACCEPTED', 'DISPUTED') THEN
            RAISE EXCEPTION
                'Only a pending resolution can be accepted or disputed';
        END IF;

        v_actor_id :=
            NULLIF(current_setting('app.actor_citizen_id', TRUE), '')::UUID;

        SELECT citizen_id
        INTO v_owner_id
        FROM grievances
        WHERE grievance_id = NEW.grievance_id
        FOR UPDATE;

        IF v_actor_id IS NULL OR v_actor_id <> v_owner_id THEN
            RAISE EXCEPTION
                'Only the citizen who submitted the grievance can respond to its resolution';
        END IF;

        NEW.citizen_responded_at = NOW();

    ELSIF NEW.citizen_response_details IS DISTINCT FROM OLD.citizen_response_details THEN

        RAISE EXCEPTION
            'Response details cannot be changed independently of the citizen response';

    END IF;

    RETURN NEW;
END;
$$;


--
-- Name: validate_grievance_assignment_department(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.validate_grievance_assignment_department() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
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
$$;


--
-- Name: validate_grievance_department_category(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.validate_grievance_department_category() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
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
$$;


--
-- Name: validate_grievance_status_transition(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.validate_grievance_status_transition() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    -- No transition is required if the status is unchanged.
    IF NEW.status = OLD.status THEN
        RETURN NEW;
    END IF;

    -- SUBMITTED can move to review or rejection.
    IF OLD.status = 'SUBMITTED'
       AND NEW.status NOT IN ('UNDER_REVIEW', 'REJECTED') THEN
        RAISE EXCEPTION 'Invalid transition from SUBMITTED to %', NEW.status;
    END IF;

    -- UNDER_REVIEW can move to progress or rejection.
    IF OLD.status = 'UNDER_REVIEW'
       AND NEW.status NOT IN ('IN_PROGRESS', 'REJECTED') THEN
        RAISE EXCEPTION 'Invalid transition from UNDER_REVIEW to %', NEW.status;
    END IF;

    -- IN_PROGRESS can move to resolution or rejection.
    IF OLD.status = 'IN_PROGRESS'
       AND NEW.status NOT IN ('RESOLUTION_SUBMITTED', 'REJECTED') THEN
        RAISE EXCEPTION 'Invalid transition from IN_PROGRESS to %', NEW.status;
    END IF;

    -- Citizen can accept or dispute a submitted resolution.
    IF OLD.status = 'RESOLUTION_SUBMITTED'
       AND NEW.status NOT IN ('CLOSED', 'DISPUTED') THEN
        RAISE EXCEPTION 'Invalid transition from RESOLUTION_SUBMITTED to %', NEW.status;
    END IF;

    -- A disputed grievance can return to progress or receive a new resolution.
    IF OLD.status = 'DISPUTED'
       AND NEW.status NOT IN ('IN_PROGRESS', 'RESOLUTION_SUBMITTED') THEN
        RAISE EXCEPTION 'Invalid transition from DISPUTED to %', NEW.status;
    END IF;

    -- CLOSED and REJECTED are terminal states.
    IF OLD.status IN ('CLOSED', 'REJECTED') THEN
        RAISE EXCEPTION 'Cannot change a grievance from terminal status %', OLD.status;
    END IF;

    NEW.updated_at = NOW();

    IF NEW.status = 'CLOSED' THEN
        NEW.closed_at = NOW();
    ELSE
        NEW.closed_at = NULL;
    END IF;

    RETURN NEW;
END;
$$;


--
-- Name: validate_officer_assignment_eligibility(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.validate_officer_assignment_eligibility() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE
    v_account_status VARCHAR(30);
    v_verification_status VARCHAR(20);
    v_role VARCHAR(20);
BEGIN
    SELECT
        sa.account_status,
        sa.role,
        op.verification_status
    INTO
        v_account_status,
        v_role,
        v_verification_status
    FROM officer_profiles op
    JOIN staff_accounts sa
        ON sa.staff_id = op.officer_id
    WHERE op.officer_id = NEW.officer_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Officer profile does not exist';
    END IF;

    IF v_role <> 'OFFICER'
       OR v_account_status <> 'ACTIVE'
       OR v_verification_status <> 'VERIFIED' THEN
        RAISE EXCEPTION
            'Only active, verified officer accounts can receive grievance assignments';
    END IF;

    RETURN NEW;
END;
$$;


--
-- Name: validate_officer_category_department(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.validate_officer_category_department() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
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
$$;


--
-- Name: validate_officer_profile(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.validate_officer_profile() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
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
$$;


--
-- Name: validate_reporting_line(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.validate_reporting_line() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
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
$$;


--
-- Name: validate_reporting_officer_eligibility(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.validate_reporting_officer_eligibility() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE
    v_subordinate_eligible BOOLEAN;
    v_supervisor_eligible BOOLEAN;
BEGIN
    IF NEW.is_active = TRUE THEN

        SELECT
            (
                sa.account_status = 'ACTIVE'
                AND sa.role = 'OFFICER'
                AND op.verification_status = 'VERIFIED'
            )
        INTO v_subordinate_eligible
        FROM officer_profiles op
        JOIN staff_accounts sa
            ON sa.staff_id = op.officer_id
        WHERE op.officer_id = NEW.subordinate_officer_id;

        SELECT
            (
                sa.account_status = 'ACTIVE'
                AND sa.role = 'OFFICER'
                AND op.verification_status = 'VERIFIED'
            )
        INTO v_supervisor_eligible
        FROM officer_profiles op
        JOIN staff_accounts sa
            ON sa.staff_id = op.officer_id
        WHERE op.officer_id = NEW.supervisor_officer_id;

        IF v_subordinate_eligible IS DISTINCT FROM TRUE
           OR v_supervisor_eligible IS DISTINCT FROM TRUE THEN
            RAISE EXCEPTION
                'Both officers must have active accounts and verified officer profiles';
        END IF;

    END IF;

    RETURN NEW;
END;
$$;


--
-- Name: validate_resolution_officer_eligibility(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.validate_resolution_officer_eligibility() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE
    v_account_status VARCHAR(30);
    v_verification_status VARCHAR(20);
BEGIN
    SELECT
        sa.account_status,
        op.verification_status
    INTO
        v_account_status,
        v_verification_status
    FROM officer_profiles op
    JOIN staff_accounts sa
        ON sa.staff_id = op.officer_id
    WHERE op.officer_id = NEW.submitted_by;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Submitting officer profile does not exist';
    END IF;

    IF v_account_status <> 'ACTIVE'
       OR v_verification_status <> 'VERIFIED' THEN
        RAISE EXCEPTION
            'Only active, verified officers can submit grievance resolutions';
    END IF;

    RETURN NEW;
END;
$$;


--
-- Name: validate_resolution_submission(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.validate_resolution_submission() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE
    v_grievance_status VARCHAR(30);
    v_assigned_officer UUID;
BEGIN
    SELECT status
    INTO v_grievance_status
    FROM grievances
    WHERE grievance_id = NEW.grievance_id
    FOR UPDATE;

    IF v_grievance_status NOT IN ('IN_PROGRESS', 'DISPUTED') THEN
        RAISE EXCEPTION
            'Resolution can only be submitted for an IN_PROGRESS or DISPUTED grievance';
    END IF;

    SELECT officer_id
    INTO v_assigned_officer
    FROM grievance_assignments
    WHERE grievance_id = NEW.grievance_id
      AND is_active = TRUE;

    IF v_assigned_officer IS DISTINCT FROM NEW.submitted_by THEN
        RAISE EXCEPTION
            'Only the currently assigned officer can submit this resolution';
    END IF;

    IF NEW.citizen_response <> 'PENDING' THEN
        RAISE EXCEPTION
            'A new resolution must have PENDING citizen response';
    END IF;

    RETURN NEW;
END;
$$;


--
-- Name: validate_staff_role_change(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.validate_staff_role_change() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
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
$$;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: admin_profiles; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.admin_profiles (
    admin_id uuid NOT NULL,
    admin_type character varying(30) NOT NULL,
    department_id uuid,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT admin_profiles_admin_type_check CHECK (((admin_type)::text = ANY ((ARRAY['SUPERIOR_ADMIN'::character varying, 'DEPARTMENT_ADMIN'::character varying])::text[]))),
    CONSTRAINT chk_admin_department CHECK (((((admin_type)::text = 'SUPERIOR_ADMIN'::text) AND (department_id IS NULL)) OR (((admin_type)::text = 'DEPARTMENT_ADMIN'::text) AND (department_id IS NOT NULL))))
);


--
-- Name: audit_logs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.audit_logs (
    audit_id uuid DEFAULT gen_random_uuid() NOT NULL,
    actor_citizen_id uuid,
    actor_staff_id uuid,
    action character varying(100) NOT NULL,
    entity_type character varying(100) NOT NULL,
    entity_id uuid,
    old_values jsonb,
    new_values jsonb,
    ip_address inet,
    user_agent text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT audit_logs_check CHECK ((((actor_citizen_id IS NOT NULL) AND (actor_staff_id IS NULL)) OR ((actor_citizen_id IS NULL) AND (actor_staff_id IS NOT NULL))))
);


--
-- Name: citizen_accounts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.citizen_accounts (
    citizen_id uuid DEFAULT gen_random_uuid() NOT NULL,
    full_name character varying(150) NOT NULL,
    email character varying(255) NOT NULL,
    password_hash text NOT NULL,
    account_status character varying(30) DEFAULT 'ACTIVE'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT citizen_accounts_account_status_check CHECK (((account_status)::text = ANY ((ARRAY['ACTIVE'::character varying, 'SUSPENDED'::character varying, 'DEACTIVATED'::character varying])::text[])))
);


--
-- Name: departments; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.departments (
    department_id uuid DEFAULT gen_random_uuid() NOT NULL,
    district_id uuid NOT NULL,
    department_name character varying(150) NOT NULL,
    department_code character varying(50) NOT NULL,
    description text,
    status character varying(20) DEFAULT 'ACTIVE'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT departments_status_check CHECK (((status)::text = ANY ((ARRAY['ACTIVE'::character varying, 'INACTIVE'::character varying])::text[])))
);


--
-- Name: designations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.designations (
    designation_id uuid DEFAULT gen_random_uuid() NOT NULL,
    department_id uuid NOT NULL,
    designation_name character varying(150) NOT NULL,
    description text,
    hierarchy_level integer DEFAULT 1 NOT NULL,
    status character varying(20) DEFAULT 'ACTIVE'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT designations_hierarchy_level_check CHECK ((hierarchy_level > 0)),
    CONSTRAINT designations_status_check CHECK (((status)::text = ANY ((ARRAY['ACTIVE'::character varying, 'INACTIVE'::character varying])::text[])))
);


--
-- Name: districts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.districts (
    district_id uuid DEFAULT gen_random_uuid() NOT NULL,
    district_name character varying(150) NOT NULL,
    district_code character varying(30) NOT NULL,
    state_name character varying(100) DEFAULT 'Maharashtra'::character varying NOT NULL,
    status character varying(20) DEFAULT 'ACTIVE'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT districts_status_check CHECK (((status)::text = ANY ((ARRAY['ACTIVE'::character varying, 'INACTIVE'::character varying])::text[])))
);


--
-- Name: grievance_assignments; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.grievance_assignments (
    assignment_id uuid DEFAULT gen_random_uuid() NOT NULL,
    grievance_id uuid NOT NULL,
    officer_id uuid NOT NULL,
    assigned_by uuid NOT NULL,
    assignment_reason text,
    assigned_at timestamp with time zone DEFAULT now() NOT NULL,
    unassigned_at timestamp with time zone,
    is_active boolean DEFAULT true NOT NULL,
    CONSTRAINT grievance_assignments_check CHECK ((((is_active = true) AND (unassigned_at IS NULL)) OR ((is_active = false) AND (unassigned_at IS NOT NULL))))
);


--
-- Name: grievance_categories; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.grievance_categories (
    category_id uuid DEFAULT gen_random_uuid() NOT NULL,
    department_id uuid NOT NULL,
    category_name character varying(150) NOT NULL,
    description text,
    default_sla_hours integer,
    status character varying(20) DEFAULT 'ACTIVE'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT grievance_categories_default_sla_hours_check CHECK (((default_sla_hours IS NULL) OR (default_sla_hours > 0))),
    CONSTRAINT grievance_categories_status_check CHECK (((status)::text = ANY ((ARRAY['ACTIVE'::character varying, 'INACTIVE'::character varying])::text[])))
);


--
-- Name: grievance_evidence; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.grievance_evidence (
    evidence_id uuid DEFAULT gen_random_uuid() NOT NULL,
    grievance_id uuid NOT NULL,
    uploaded_by_citizen uuid,
    uploaded_by_staff uuid,
    original_filename character varying(255) NOT NULL,
    storage_key text NOT NULL,
    mime_type character varying(150) NOT NULL,
    file_size_bytes bigint NOT NULL,
    evidence_type character varying(30) DEFAULT 'GENERAL'::character varying NOT NULL,
    scan_status character varying(20) DEFAULT 'PENDING'::character varying NOT NULL,
    uploaded_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT grievance_evidence_check CHECK ((((uploaded_by_citizen IS NOT NULL) AND (uploaded_by_staff IS NULL)) OR ((uploaded_by_citizen IS NULL) AND (uploaded_by_staff IS NOT NULL)))),
    CONSTRAINT grievance_evidence_evidence_type_check CHECK (((evidence_type)::text = ANY ((ARRAY['GENERAL'::character varying, 'PHOTO'::character varying, 'DOCUMENT'::character varying, 'VIDEO'::character varying, 'AUDIO'::character varying, 'OTHER'::character varying])::text[]))),
    CONSTRAINT grievance_evidence_file_size_bytes_check CHECK ((file_size_bytes > 0)),
    CONSTRAINT grievance_evidence_scan_status_check CHECK (((scan_status)::text = ANY ((ARRAY['PENDING'::character varying, 'CLEAN'::character varying, 'REJECTED'::character varying])::text[])))
);


--
-- Name: grievance_resolutions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.grievance_resolutions (
    resolution_id uuid DEFAULT gen_random_uuid() NOT NULL,
    grievance_id uuid NOT NULL,
    submitted_by uuid NOT NULL,
    resolution_details text NOT NULL,
    submitted_at timestamp with time zone DEFAULT now() NOT NULL,
    citizen_response character varying(20) DEFAULT 'PENDING'::character varying NOT NULL,
    citizen_response_details text,
    citizen_responded_at timestamp with time zone,
    CONSTRAINT grievance_resolutions_check CHECK (((((citizen_response)::text = 'PENDING'::text) AND (citizen_responded_at IS NULL)) OR (((citizen_response)::text = ANY ((ARRAY['ACCEPTED'::character varying, 'DISPUTED'::character varying])::text[])) AND (citizen_responded_at IS NOT NULL)))),
    CONSTRAINT grievance_resolutions_citizen_response_check CHECK (((citizen_response)::text = ANY ((ARRAY['PENDING'::character varying, 'ACCEPTED'::character varying, 'DISPUTED'::character varying])::text[]))),
    CONSTRAINT grievance_resolutions_resolution_details_check CHECK ((length(TRIM(BOTH FROM resolution_details)) > 0))
);


--
-- Name: grievance_status_history; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.grievance_status_history (
    history_id uuid DEFAULT gen_random_uuid() NOT NULL,
    grievance_id uuid NOT NULL,
    previous_status character varying(30),
    new_status character varying(30) NOT NULL,
    changed_by_citizen uuid,
    changed_by_staff uuid,
    change_reason text,
    changed_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT grievance_status_history_check CHECK ((((changed_by_citizen IS NOT NULL) AND (changed_by_staff IS NULL)) OR ((changed_by_citizen IS NULL) AND (changed_by_staff IS NOT NULL)))),
    CONSTRAINT grievance_status_history_new_status_check CHECK (((new_status)::text = ANY ((ARRAY['SUBMITTED'::character varying, 'UNDER_REVIEW'::character varying, 'IN_PROGRESS'::character varying, 'RESOLUTION_SUBMITTED'::character varying, 'DISPUTED'::character varying, 'CLOSED'::character varying, 'REJECTED'::character varying])::text[]))),
    CONSTRAINT grievance_status_history_previous_status_check CHECK (((previous_status IS NULL) OR ((previous_status)::text = ANY ((ARRAY['SUBMITTED'::character varying, 'UNDER_REVIEW'::character varying, 'IN_PROGRESS'::character varying, 'RESOLUTION_SUBMITTED'::character varying, 'DISPUTED'::character varying, 'CLOSED'::character varying, 'REJECTED'::character varying])::text[]))))
);


--
-- Name: grievances; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.grievances (
    grievance_id uuid DEFAULT gen_random_uuid() NOT NULL,
    tracking_number bigint NOT NULL,
    citizen_id uuid NOT NULL,
    department_id uuid NOT NULL,
    category_id uuid NOT NULL,
    subject character varying(200) NOT NULL,
    description text NOT NULL,
    district_id uuid NOT NULL,
    location_details text,
    status character varying(30) DEFAULT 'SUBMITTED'::character varying NOT NULL,
    priority character varying(20) DEFAULT 'NORMAL'::character varying NOT NULL,
    submitted_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    closed_at timestamp with time zone,
    CONSTRAINT grievances_description_check CHECK ((length(TRIM(BOTH FROM description)) > 0)),
    CONSTRAINT grievances_priority_check CHECK (((priority)::text = ANY ((ARRAY['LOW'::character varying, 'NORMAL'::character varying, 'HIGH'::character varying, 'URGENT'::character varying])::text[]))),
    CONSTRAINT grievances_status_check CHECK (((status)::text = ANY ((ARRAY['SUBMITTED'::character varying, 'UNDER_REVIEW'::character varying, 'IN_PROGRESS'::character varying, 'RESOLUTION_SUBMITTED'::character varying, 'DISPUTED'::character varying, 'CLOSED'::character varying, 'REJECTED'::character varying])::text[]))),
    CONSTRAINT grievances_subject_check CHECK (((subject)::text = TRIM(BOTH FROM subject))),
    CONSTRAINT grievances_subject_check1 CHECK ((length(TRIM(BOTH FROM subject)) > 0))
);


--
-- Name: grievances_tracking_number_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.grievances ALTER COLUMN tracking_number ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.grievances_tracking_number_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: institutions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.institutions (
    institution_id uuid DEFAULT gen_random_uuid() NOT NULL,
    department_id uuid NOT NULL,
    institution_name character varying(200) NOT NULL,
    institution_code character varying(50) NOT NULL,
    institution_type character varying(100),
    address text,
    status character varying(20) DEFAULT 'ACTIVE'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT institutions_status_check CHECK (((status)::text = ANY ((ARRAY['ACTIVE'::character varying, 'INACTIVE'::character varying])::text[])))
);


--
-- Name: officer_categories; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.officer_categories (
    officer_id uuid NOT NULL,
    category_id uuid NOT NULL,
    assigned_at timestamp with time zone DEFAULT now() NOT NULL,
    assigned_by uuid
);


--
-- Name: officer_profiles; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.officer_profiles (
    officer_id uuid NOT NULL,
    department_id uuid NOT NULL,
    institution_id uuid NOT NULL,
    designation_id uuid NOT NULL,
    verification_status character varying(30) DEFAULT 'PENDING'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT officer_profiles_verification_status_check CHECK (((verification_status)::text = ANY ((ARRAY['PENDING'::character varying, 'VERIFIED'::character varying, 'REJECTED'::character varying])::text[])))
);


--
-- Name: staff_accounts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.staff_accounts (
    staff_id uuid DEFAULT gen_random_uuid() NOT NULL,
    employee_id character varying(50) NOT NULL,
    full_name character varying(150) NOT NULL,
    official_email character varying(255) NOT NULL,
    mobile_number character varying(15) NOT NULL,
    password_hash text NOT NULL,
    role character varying(20) NOT NULL,
    account_status character varying(30) DEFAULT 'PENDING_VERIFICATION'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT staff_accounts_account_status_check CHECK (((account_status)::text = ANY ((ARRAY['PENDING_VERIFICATION'::character varying, 'ACTIVE'::character varying, 'SUSPENDED'::character varying, 'DEACTIVATED'::character varying, 'REJECTED'::character varying])::text[]))),
    CONSTRAINT staff_accounts_role_check CHECK (((role)::text = ANY ((ARRAY['OFFICER'::character varying, 'ADMIN'::character varying])::text[])))
);


--
-- Name: staff_reporting_lines; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.staff_reporting_lines (
    reporting_line_id uuid DEFAULT gen_random_uuid() NOT NULL,
    subordinate_officer_id uuid NOT NULL,
    supervisor_officer_id uuid NOT NULL,
    effective_from date DEFAULT CURRENT_DATE NOT NULL,
    effective_until date,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT chk_no_self_reporting CHECK ((subordinate_officer_id <> supervisor_officer_id)),
    CONSTRAINT chk_reporting_dates CHECK (((effective_until IS NULL) OR (effective_until >= effective_from)))
);


--
-- Name: admin_profiles admin_profiles_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.admin_profiles
    ADD CONSTRAINT admin_profiles_pkey PRIMARY KEY (admin_id);


--
-- Name: audit_logs audit_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT audit_logs_pkey PRIMARY KEY (audit_id);


--
-- Name: citizen_accounts citizen_accounts_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.citizen_accounts
    ADD CONSTRAINT citizen_accounts_pkey PRIMARY KEY (citizen_id);


--
-- Name: departments departments_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT departments_pkey PRIMARY KEY (department_id);


--
-- Name: designations designations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.designations
    ADD CONSTRAINT designations_pkey PRIMARY KEY (designation_id);


--
-- Name: districts districts_district_code_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.districts
    ADD CONSTRAINT districts_district_code_key UNIQUE (district_code);


--
-- Name: districts districts_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.districts
    ADD CONSTRAINT districts_pkey PRIMARY KEY (district_id);


--
-- Name: grievance_assignments grievance_assignments_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievance_assignments
    ADD CONSTRAINT grievance_assignments_pkey PRIMARY KEY (assignment_id);


--
-- Name: grievance_categories grievance_categories_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievance_categories
    ADD CONSTRAINT grievance_categories_pkey PRIMARY KEY (category_id);


--
-- Name: grievance_evidence grievance_evidence_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievance_evidence
    ADD CONSTRAINT grievance_evidence_pkey PRIMARY KEY (evidence_id);


--
-- Name: grievance_evidence grievance_evidence_storage_key_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievance_evidence
    ADD CONSTRAINT grievance_evidence_storage_key_key UNIQUE (storage_key);


--
-- Name: grievance_resolutions grievance_resolutions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievance_resolutions
    ADD CONSTRAINT grievance_resolutions_pkey PRIMARY KEY (resolution_id);


--
-- Name: grievance_status_history grievance_status_history_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievance_status_history
    ADD CONSTRAINT grievance_status_history_pkey PRIMARY KEY (history_id);


--
-- Name: grievances grievances_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievances
    ADD CONSTRAINT grievances_pkey PRIMARY KEY (grievance_id);


--
-- Name: grievances grievances_tracking_number_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievances
    ADD CONSTRAINT grievances_tracking_number_key UNIQUE (tracking_number);


--
-- Name: institutions institutions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.institutions
    ADD CONSTRAINT institutions_pkey PRIMARY KEY (institution_id);


--
-- Name: officer_categories officer_categories_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.officer_categories
    ADD CONSTRAINT officer_categories_pkey PRIMARY KEY (officer_id, category_id);


--
-- Name: officer_profiles officer_profiles_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.officer_profiles
    ADD CONSTRAINT officer_profiles_pkey PRIMARY KEY (officer_id);


--
-- Name: staff_accounts staff_accounts_employee_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.staff_accounts
    ADD CONSTRAINT staff_accounts_employee_id_key UNIQUE (employee_id);


--
-- Name: staff_accounts staff_accounts_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.staff_accounts
    ADD CONSTRAINT staff_accounts_pkey PRIMARY KEY (staff_id);


--
-- Name: staff_reporting_lines staff_reporting_lines_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.staff_reporting_lines
    ADD CONSTRAINT staff_reporting_lines_pkey PRIMARY KEY (reporting_line_id);


--
-- Name: departments uq_department_code_per_district; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT uq_department_code_per_district UNIQUE (district_id, department_code);


--
-- Name: institutions uq_institution_code_per_department; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.institutions
    ADD CONSTRAINT uq_institution_code_per_department UNIQUE (department_id, institution_code);


--
-- Name: idx_admin_profiles_department; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_admin_profiles_department ON public.admin_profiles USING btree (department_id);


--
-- Name: idx_audit_actor_citizen; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_audit_actor_citizen ON public.audit_logs USING btree (actor_citizen_id);


--
-- Name: idx_audit_actor_staff; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_audit_actor_staff ON public.audit_logs USING btree (actor_staff_id);


--
-- Name: idx_audit_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_audit_created_at ON public.audit_logs USING btree (created_at DESC);


--
-- Name: idx_audit_entity; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_audit_entity ON public.audit_logs USING btree (entity_type, entity_id);


--
-- Name: idx_categories_department; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_categories_department ON public.grievance_categories USING btree (department_id);


--
-- Name: idx_departments_district; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_departments_district ON public.departments USING btree (district_id);


--
-- Name: idx_designations_department; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_designations_department ON public.designations USING btree (department_id);


--
-- Name: idx_evidence_grievance; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_evidence_grievance ON public.grievance_evidence USING btree (grievance_id);


--
-- Name: idx_evidence_uploaded_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_evidence_uploaded_at ON public.grievance_evidence USING btree (uploaded_at DESC);


--
-- Name: idx_grievance_assignments_grievance; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_grievance_assignments_grievance ON public.grievance_assignments USING btree (grievance_id);


--
-- Name: idx_grievance_assignments_officer; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_grievance_assignments_officer ON public.grievance_assignments USING btree (officer_id);


--
-- Name: idx_grievances_category; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_grievances_category ON public.grievances USING btree (category_id);


--
-- Name: idx_grievances_citizen; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_grievances_citizen ON public.grievances USING btree (citizen_id);


--
-- Name: idx_grievances_department_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_grievances_department_status ON public.grievances USING btree (department_id, status);


--
-- Name: idx_grievances_district; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_grievances_district ON public.grievances USING btree (district_id);


--
-- Name: idx_grievances_submitted_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_grievances_submitted_at ON public.grievances USING btree (submitted_at DESC);


--
-- Name: idx_institutions_department; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_institutions_department ON public.institutions USING btree (department_id);


--
-- Name: idx_officer_categories_category; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_officer_categories_category ON public.officer_categories USING btree (category_id);


--
-- Name: idx_officer_department; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_officer_department ON public.officer_profiles USING btree (department_id);


--
-- Name: idx_officer_designation; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_officer_designation ON public.officer_profiles USING btree (designation_id);


--
-- Name: idx_officer_institution; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_officer_institution ON public.officer_profiles USING btree (institution_id);


--
-- Name: idx_reporting_supervisor; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_reporting_supervisor ON public.staff_reporting_lines USING btree (supervisor_officer_id);


--
-- Name: idx_resolutions_grievance; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_resolutions_grievance ON public.grievance_resolutions USING btree (grievance_id);


--
-- Name: idx_resolutions_response; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_resolutions_response ON public.grievance_resolutions USING btree (citizen_response);


--
-- Name: idx_status_history_grievance; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_status_history_grievance ON public.grievance_status_history USING btree (grievance_id, changed_at DESC);


--
-- Name: uq_active_reporting_subordinate; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_active_reporting_subordinate ON public.staff_reporting_lines USING btree (subordinate_officer_id) WHERE (is_active = true);


--
-- Name: uq_category_name_per_department; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_category_name_per_department ON public.grievance_categories USING btree (department_id, lower((category_name)::text));


--
-- Name: uq_citizen_email_lower; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_citizen_email_lower ON public.citizen_accounts USING btree (lower((email)::text));


--
-- Name: uq_department_name_per_district; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_department_name_per_district ON public.departments USING btree (district_id, lower((department_name)::text));


--
-- Name: uq_designation_per_department; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_designation_per_department ON public.designations USING btree (department_id, lower((designation_name)::text));


--
-- Name: uq_district_name_state; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_district_name_state ON public.districts USING btree (lower((district_name)::text), lower((state_name)::text));


--
-- Name: uq_institution_name_per_department; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_institution_name_per_department ON public.institutions USING btree (department_id, lower((institution_name)::text));


--
-- Name: uq_one_active_assignment_per_grievance; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_one_active_assignment_per_grievance ON public.grievance_assignments USING btree (grievance_id) WHERE (is_active = true);


--
-- Name: uq_one_pending_resolution_per_grievance; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_one_pending_resolution_per_grievance ON public.grievance_resolutions USING btree (grievance_id) WHERE ((citizen_response)::text = 'PENDING'::text);


--
-- Name: uq_single_active_superior_admin; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_single_active_superior_admin ON public.admin_profiles USING btree (admin_type) WHERE (((admin_type)::text = 'SUPERIOR_ADMIN'::text) AND (is_active = true));


--
-- Name: uq_staff_email_lower; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_staff_email_lower ON public.staff_accounts USING btree (lower((official_email)::text));


--
-- Name: grievance_resolutions trg_apply_citizen_resolution_response; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_apply_citizen_resolution_response AFTER UPDATE OF citizen_response ON public.grievance_resolutions FOR EACH ROW EXECUTE FUNCTION public.apply_citizen_resolution_response();


--
-- Name: citizen_accounts trg_citizen_accounts_updated_at; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_citizen_accounts_updated_at BEFORE UPDATE ON public.citizen_accounts FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();


--
-- Name: departments trg_departments_updated_at; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_departments_updated_at BEFORE UPDATE ON public.departments FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();


--
-- Name: designations trg_designations_updated_at; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_designations_updated_at BEFORE UPDATE ON public.designations FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();


--
-- Name: districts trg_districts_updated_at; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_districts_updated_at BEFORE UPDATE ON public.districts FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();


--
-- Name: grievance_categories trg_grievance_categories_updated_at; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_grievance_categories_updated_at BEFORE UPDATE ON public.grievance_categories FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();


--
-- Name: institutions trg_institutions_updated_at; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_institutions_updated_at BEFORE UPDATE ON public.institutions FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();


--
-- Name: officer_profiles trg_officer_profiles_updated_at; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_officer_profiles_updated_at BEFORE UPDATE ON public.officer_profiles FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();


--
-- Name: grievances trg_record_grievance_status_change; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_record_grievance_status_change AFTER UPDATE OF status ON public.grievances FOR EACH ROW EXECUTE FUNCTION public.record_grievance_status_change();


--
-- Name: grievances trg_record_initial_grievance_status; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_record_initial_grievance_status AFTER INSERT ON public.grievances FOR EACH ROW EXECUTE FUNCTION public.record_initial_grievance_status();


--
-- Name: staff_accounts trg_staff_accounts_updated_at; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_staff_accounts_updated_at BEFORE UPDATE ON public.staff_accounts FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();


--
-- Name: admin_profiles trg_validate_admin_profile; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_validate_admin_profile BEFORE INSERT OR UPDATE ON public.admin_profiles FOR EACH ROW EXECUTE FUNCTION public.validate_admin_profile();


--
-- Name: grievance_resolutions trg_validate_citizen_resolution_response; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_validate_citizen_resolution_response BEFORE UPDATE ON public.grievance_resolutions FOR EACH ROW EXECUTE FUNCTION public.validate_citizen_resolution_response();


--
-- Name: grievance_assignments trg_validate_grievance_assignment_department; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_validate_grievance_assignment_department BEFORE INSERT OR UPDATE OF grievance_id, officer_id ON public.grievance_assignments FOR EACH ROW EXECUTE FUNCTION public.validate_grievance_assignment_department();


--
-- Name: grievances trg_validate_grievance_department_category; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_validate_grievance_department_category BEFORE INSERT OR UPDATE OF department_id, category_id ON public.grievances FOR EACH ROW EXECUTE FUNCTION public.validate_grievance_department_category();


--
-- Name: grievances trg_validate_grievance_status_transition; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_validate_grievance_status_transition BEFORE UPDATE OF status ON public.grievances FOR EACH ROW EXECUTE FUNCTION public.validate_grievance_status_transition();


--
-- Name: grievance_assignments trg_validate_officer_assignment_eligibility; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_validate_officer_assignment_eligibility BEFORE INSERT OR UPDATE OF officer_id, is_active ON public.grievance_assignments FOR EACH ROW WHEN ((new.is_active = true)) EXECUTE FUNCTION public.validate_officer_assignment_eligibility();


--
-- Name: officer_categories trg_validate_officer_category_department; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_validate_officer_category_department BEFORE INSERT OR UPDATE ON public.officer_categories FOR EACH ROW EXECUTE FUNCTION public.validate_officer_category_department();


--
-- Name: officer_profiles trg_validate_officer_profile; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_validate_officer_profile BEFORE INSERT OR UPDATE ON public.officer_profiles FOR EACH ROW EXECUTE FUNCTION public.validate_officer_profile();


--
-- Name: staff_reporting_lines trg_validate_reporting_line; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_validate_reporting_line BEFORE INSERT OR UPDATE ON public.staff_reporting_lines FOR EACH ROW EXECUTE FUNCTION public.validate_reporting_line();


--
-- Name: staff_reporting_lines trg_validate_reporting_officer_eligibility; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_validate_reporting_officer_eligibility BEFORE INSERT OR UPDATE OF subordinate_officer_id, supervisor_officer_id, is_active ON public.staff_reporting_lines FOR EACH ROW EXECUTE FUNCTION public.validate_reporting_officer_eligibility();


--
-- Name: grievance_resolutions trg_validate_resolution_officer_eligibility; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_validate_resolution_officer_eligibility BEFORE INSERT ON public.grievance_resolutions FOR EACH ROW EXECUTE FUNCTION public.validate_resolution_officer_eligibility();


--
-- Name: grievance_resolutions trg_validate_resolution_submission; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_validate_resolution_submission BEFORE INSERT ON public.grievance_resolutions FOR EACH ROW EXECUTE FUNCTION public.validate_resolution_submission();


--
-- Name: staff_accounts trg_validate_staff_role_change; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_validate_staff_role_change BEFORE UPDATE OF role ON public.staff_accounts FOR EACH ROW EXECUTE FUNCTION public.validate_staff_role_change();


--
-- Name: admin_profiles admin_profiles_admin_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.admin_profiles
    ADD CONSTRAINT admin_profiles_admin_id_fkey FOREIGN KEY (admin_id) REFERENCES public.staff_accounts(staff_id) ON DELETE RESTRICT;


--
-- Name: audit_logs audit_logs_actor_citizen_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT audit_logs_actor_citizen_id_fkey FOREIGN KEY (actor_citizen_id) REFERENCES public.citizen_accounts(citizen_id) ON DELETE RESTRICT;


--
-- Name: audit_logs audit_logs_actor_staff_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT audit_logs_actor_staff_id_fkey FOREIGN KEY (actor_staff_id) REFERENCES public.staff_accounts(staff_id) ON DELETE RESTRICT;


--
-- Name: departments departments_district_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT departments_district_id_fkey FOREIGN KEY (district_id) REFERENCES public.districts(district_id) ON DELETE RESTRICT;


--
-- Name: designations designations_department_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.designations
    ADD CONSTRAINT designations_department_id_fkey FOREIGN KEY (department_id) REFERENCES public.departments(department_id) ON DELETE RESTRICT;


--
-- Name: admin_profiles fk_admin_department; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.admin_profiles
    ADD CONSTRAINT fk_admin_department FOREIGN KEY (department_id) REFERENCES public.departments(department_id) ON DELETE RESTRICT;


--
-- Name: grievance_assignments grievance_assignments_assigned_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievance_assignments
    ADD CONSTRAINT grievance_assignments_assigned_by_fkey FOREIGN KEY (assigned_by) REFERENCES public.staff_accounts(staff_id) ON DELETE RESTRICT;


--
-- Name: grievance_assignments grievance_assignments_grievance_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievance_assignments
    ADD CONSTRAINT grievance_assignments_grievance_id_fkey FOREIGN KEY (grievance_id) REFERENCES public.grievances(grievance_id) ON DELETE RESTRICT;


--
-- Name: grievance_assignments grievance_assignments_officer_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievance_assignments
    ADD CONSTRAINT grievance_assignments_officer_id_fkey FOREIGN KEY (officer_id) REFERENCES public.officer_profiles(officer_id) ON DELETE RESTRICT;


--
-- Name: grievance_categories grievance_categories_department_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievance_categories
    ADD CONSTRAINT grievance_categories_department_id_fkey FOREIGN KEY (department_id) REFERENCES public.departments(department_id) ON DELETE RESTRICT;


--
-- Name: grievance_evidence grievance_evidence_grievance_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievance_evidence
    ADD CONSTRAINT grievance_evidence_grievance_id_fkey FOREIGN KEY (grievance_id) REFERENCES public.grievances(grievance_id) ON DELETE RESTRICT;


--
-- Name: grievance_evidence grievance_evidence_uploaded_by_citizen_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievance_evidence
    ADD CONSTRAINT grievance_evidence_uploaded_by_citizen_fkey FOREIGN KEY (uploaded_by_citizen) REFERENCES public.citizen_accounts(citizen_id) ON DELETE RESTRICT;


--
-- Name: grievance_evidence grievance_evidence_uploaded_by_staff_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievance_evidence
    ADD CONSTRAINT grievance_evidence_uploaded_by_staff_fkey FOREIGN KEY (uploaded_by_staff) REFERENCES public.staff_accounts(staff_id) ON DELETE RESTRICT;


--
-- Name: grievance_resolutions grievance_resolutions_grievance_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievance_resolutions
    ADD CONSTRAINT grievance_resolutions_grievance_id_fkey FOREIGN KEY (grievance_id) REFERENCES public.grievances(grievance_id) ON DELETE RESTRICT;


--
-- Name: grievance_resolutions grievance_resolutions_submitted_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievance_resolutions
    ADD CONSTRAINT grievance_resolutions_submitted_by_fkey FOREIGN KEY (submitted_by) REFERENCES public.officer_profiles(officer_id) ON DELETE RESTRICT;


--
-- Name: grievance_status_history grievance_status_history_changed_by_citizen_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievance_status_history
    ADD CONSTRAINT grievance_status_history_changed_by_citizen_fkey FOREIGN KEY (changed_by_citizen) REFERENCES public.citizen_accounts(citizen_id) ON DELETE RESTRICT;


--
-- Name: grievance_status_history grievance_status_history_changed_by_staff_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievance_status_history
    ADD CONSTRAINT grievance_status_history_changed_by_staff_fkey FOREIGN KEY (changed_by_staff) REFERENCES public.staff_accounts(staff_id) ON DELETE RESTRICT;


--
-- Name: grievance_status_history grievance_status_history_grievance_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievance_status_history
    ADD CONSTRAINT grievance_status_history_grievance_id_fkey FOREIGN KEY (grievance_id) REFERENCES public.grievances(grievance_id) ON DELETE RESTRICT;


--
-- Name: grievances grievances_category_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievances
    ADD CONSTRAINT grievances_category_id_fkey FOREIGN KEY (category_id) REFERENCES public.grievance_categories(category_id) ON DELETE RESTRICT;


--
-- Name: grievances grievances_citizen_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievances
    ADD CONSTRAINT grievances_citizen_id_fkey FOREIGN KEY (citizen_id) REFERENCES public.citizen_accounts(citizen_id) ON DELETE RESTRICT;


--
-- Name: grievances grievances_department_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievances
    ADD CONSTRAINT grievances_department_id_fkey FOREIGN KEY (department_id) REFERENCES public.departments(department_id) ON DELETE RESTRICT;


--
-- Name: grievances grievances_district_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.grievances
    ADD CONSTRAINT grievances_district_id_fkey FOREIGN KEY (district_id) REFERENCES public.districts(district_id) ON DELETE RESTRICT;


--
-- Name: institutions institutions_department_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.institutions
    ADD CONSTRAINT institutions_department_id_fkey FOREIGN KEY (department_id) REFERENCES public.departments(department_id) ON DELETE RESTRICT;


--
-- Name: officer_categories officer_categories_assigned_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.officer_categories
    ADD CONSTRAINT officer_categories_assigned_by_fkey FOREIGN KEY (assigned_by) REFERENCES public.staff_accounts(staff_id) ON DELETE RESTRICT;


--
-- Name: officer_categories officer_categories_category_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.officer_categories
    ADD CONSTRAINT officer_categories_category_id_fkey FOREIGN KEY (category_id) REFERENCES public.grievance_categories(category_id) ON DELETE RESTRICT;


--
-- Name: officer_categories officer_categories_officer_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.officer_categories
    ADD CONSTRAINT officer_categories_officer_id_fkey FOREIGN KEY (officer_id) REFERENCES public.officer_profiles(officer_id) ON DELETE RESTRICT;


--
-- Name: officer_profiles officer_profiles_department_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.officer_profiles
    ADD CONSTRAINT officer_profiles_department_id_fkey FOREIGN KEY (department_id) REFERENCES public.departments(department_id) ON DELETE RESTRICT;


--
-- Name: officer_profiles officer_profiles_designation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.officer_profiles
    ADD CONSTRAINT officer_profiles_designation_id_fkey FOREIGN KEY (designation_id) REFERENCES public.designations(designation_id) ON DELETE RESTRICT;


--
-- Name: officer_profiles officer_profiles_institution_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.officer_profiles
    ADD CONSTRAINT officer_profiles_institution_id_fkey FOREIGN KEY (institution_id) REFERENCES public.institutions(institution_id) ON DELETE RESTRICT;


--
-- Name: officer_profiles officer_profiles_officer_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.officer_profiles
    ADD CONSTRAINT officer_profiles_officer_id_fkey FOREIGN KEY (officer_id) REFERENCES public.staff_accounts(staff_id) ON DELETE RESTRICT;


--
-- Name: staff_reporting_lines staff_reporting_lines_subordinate_officer_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.staff_reporting_lines
    ADD CONSTRAINT staff_reporting_lines_subordinate_officer_id_fkey FOREIGN KEY (subordinate_officer_id) REFERENCES public.officer_profiles(officer_id) ON DELETE RESTRICT;


--
-- Name: staff_reporting_lines staff_reporting_lines_supervisor_officer_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.staff_reporting_lines
    ADD CONSTRAINT staff_reporting_lines_supervisor_officer_id_fkey FOREIGN KEY (supervisor_officer_id) REFERENCES public.officer_profiles(officer_id) ON DELETE RESTRICT;


--
-- PostgreSQL database dump complete
--

\unrestrict DOxDaCxN1jqOiBUKMpHSk5bN0hdQr21BV8ew64hT7eZBp3mQ66lhhXZVGYIBfWw

