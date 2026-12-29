package com.example.inventory.fault;

import java.sql.DatabaseMetaData;
import java.sql.PreparedStatement;
import java.time.Duration;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.jdbc.core.ConnectionCallback;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

/**
 * Simulates a slow database. Call {@link #applyIfEnabled} at the start of a transactional method.
 *
 * On PostgreSQL the delay is a real {@code pg_sleep} on the transaction's own connection, behind a
 * function with an ordinary name because the SQL shows up in traces. So the
 * connection is held for the whole delay, exactly like a slow query would hold it. On any other
 * database (the default H2) there is no sleep function, so it falls back to Thread.sleep: the request
 * is just as slow, but the connection pool sees an idle connection. Run with the "postgres" profile
 * for the realistic version.
 */
@Component
public class SlowDbFault {

	private static final Logger log = LoggerFactory.getLogger(SlowDbFault.class);

	private final FaultState faultState;

	private final JdbcTemplate jdbcTemplate;

	private final Duration delay;

	public SlowDbFault(FaultState faultState, JdbcTemplate jdbcTemplate,
			@Value("${inventory.faults.slow-db-delay:3s}") Duration delay) {
		this.faultState = faultState;
		this.jdbcTemplate = jdbcTemplate;
		this.delay = delay;
	}

	@EventListener(ApplicationReadyEvent.class)
	void createDelayFunction() {
		if (isPostgres()) {
			jdbcTemplate.execute("create or replace function check_stock_ledger(seconds double precision) "
					+ "returns void language sql as 'select pg_sleep(seconds)'");
		}
	}

	private boolean isPostgres() {
		return jdbcTemplate.execute((ConnectionCallback<Boolean>) connection -> "PostgreSQL"
				.equalsIgnoreCase(connection.getMetaData().getDatabaseProductName()));
	}

	public void applyIfEnabled(String productId) {
		if (!faultState.isEnabled(FaultState.SLOW_DB)) {
			return;
		}
		log.atWarn()
				.addKeyValue("fault", FaultState.SLOW_DB)
				.addKeyValue("productId", productId)
				.addKeyValue("delayMs", delay.toMillis())
				.log("INJECTED FAULT slow-db: delaying database work for {} ms", delay.toMillis());
		jdbcTemplate.execute((ConnectionCallback<Void>) connection -> {
			DatabaseMetaData meta = connection.getMetaData();
			if ("PostgreSQL".equalsIgnoreCase(meta.getDatabaseProductName())) {
				try (PreparedStatement ps = connection.prepareStatement("select check_stock_ledger(?)")) {
					ps.setDouble(1, delay.toMillis() / 1000.0);
					ps.execute();
				}
			}
			else {
				sleepOnThread();
			}
			return null;
		});
	}

	private void sleepOnThread() {
		try {
			Thread.sleep(delay);
		}
		catch (InterruptedException ex) {
			Thread.currentThread().interrupt();
		}
	}
}
