package com.example.inventory.fault;

import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.stereotype.Component;

/**
 * Holds which faults are currently switched on.
 *
 * Every request thread reads this while an admin request thread writes it, so the state lives in a
 * {@link ConcurrentHashMap}-backed set: reads are lock-free and a write is visible to other threads
 * straight away. A plain HashSet or a non-volatile boolean could be seen stale or corrupted.
 * Each fault is its own entry, so toggling one never races with another.
 */
@Component
public class FaultState {

	/** Fails POST /api/inventory/{productId}/reserve with a 500. */
	public static final String RESERVE_FAILURE = "reserve-failure";

	/** Makes POST /api/inventory/{productId}/reserve spend extra time inside the database. */
	public static final String SLOW_DB = "slow-db";

	/** Every fault that can be toggled. To add a fault, add a constant here and list it below. */
	private static final Set<String> KNOWN = Set.of(RESERVE_FAILURE, SLOW_DB);

	private final Set<String> enabled = ConcurrentHashMap.newKeySet();

	public boolean isEnabled(String fault) {
		return enabled.contains(fault);
	}

	public void set(String fault, boolean on) {
		if (!KNOWN.contains(fault)) {
			throw new UnknownFaultException(fault, KNOWN);
		}
		if (on) {
			enabled.add(fault);
		}
		else {
			enabled.remove(fault);
		}
	}

	/** Point-in-time view of every known fault and whether it is on. */
	public Map<String, Boolean> snapshot() {
		Map<String, Boolean> view = new TreeMap<>();
		for (String fault : KNOWN) {
			view.put(fault, enabled.contains(fault));
		}
		return view;
	}
}
