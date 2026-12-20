package com.example.orders.fault;

import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;

/**
 * Simulates a memory leak: while the "memory-leak" fault is on, a background thread allocates another
 * chunk of heap every tick and keeps a reference to it, so the garbage collector can never reclaim it.
 * Switching the fault off drops every reference, so the next GC gives the memory back.
 *
 * The leak stops growing at {@code max-mb}, so a forgotten fault cannot take down your machine. To see a
 * real OutOfMemoryError, start the order service with a heap smaller than the cap (for example -Xmx192m
 * with the default 256 MB cap). Watch jvm.memory.used and GC activity at /actuator/metrics.
 */
@Component
public class MemoryLeakFault {

	private static final Logger log = LoggerFactory.getLogger(MemoryLeakFault.class);

	private static final int LOG_EVERY_MB = 32;

	private final FaultState faultState;

	private final int chunkMb;

	private final int maxMb;

	private final Duration interval;

	private final List<byte[]> hoard = new ArrayList<>();

	private final AtomicLong heldMb = new AtomicLong();

	private ScheduledExecutorService scheduler;

	private boolean capLogged;

	private boolean oomLogged;

	public MemoryLeakFault(FaultState faultState,
			@Value("${orders.faults.memory-leak-chunk-mb:8}") int chunkMb,
			@Value("${orders.faults.memory-leak-max-mb:256}") int maxMb,
			@Value("${orders.faults.memory-leak-interval:1s}") Duration interval) {
		this.faultState = faultState;
		this.chunkMb = chunkMb;
		this.maxMb = maxMb;
		this.interval = interval;
	}

	@PostConstruct
	void start() {
		scheduler = Executors.newSingleThreadScheduledExecutor(runnable -> {
			Thread thread = new Thread(runnable, "memory-leak-fault");
			thread.setDaemon(true);
			return thread;
		});
		scheduler.scheduleWithFixedDelay(this::tick, interval.toMillis(), interval.toMillis(), TimeUnit.MILLISECONDS);
	}

	@PreDestroy
	void stop() {
		scheduler.shutdownNow();
	}

	/** Megabytes currently retained by the fault. */
	public long heldMb() {
		return heldMb.get();
	}

	// Only ever runs on the single scheduler thread, so the hoard needs no further locking.
	private void tick() {
		try {
			if (faultState.isEnabled(FaultState.MEMORY_LEAK)) {
				leakOneChunk();
			}
			else if (!hoard.isEmpty()) {
				release();
			}
		}
		catch (OutOfMemoryError ex) {
			// A real OOM: the heap is smaller than the cap. Keep the scheduler alive and say so once.
			if (!oomLogged) {
				oomLogged = true;
				log.atError()
						.addKeyValue("fault", FaultState.MEMORY_LEAK)
						.addKeyValue("heldMb", heldMb.get())
						.setCause(ex)
						.log("INJECTED FAULT memory-leak: OutOfMemoryError after leaking {} MB", heldMb.get());
			}
		}
	}

	private void leakOneChunk() {
		if (heldMb.get() + chunkMb > maxMb) {
			if (!capLogged) {
				capLogged = true;
				log.atWarn()
						.addKeyValue("fault", FaultState.MEMORY_LEAK)
						.addKeyValue("heldMb", heldMb.get())
						.addKeyValue("maxMb", maxMb)
						.log("INJECTED FAULT memory-leak: cap reached, holding {} MB", heldMb.get());
			}
			return;
		}
		hoard.add(new byte[chunkMb * 1024 * 1024]);
		long held = heldMb.addAndGet(chunkMb);
		if (held % LOG_EVERY_MB == 0) {
			log.atWarn()
					.addKeyValue("fault", FaultState.MEMORY_LEAK)
					.addKeyValue("heldMb", held)
					.log("INJECTED FAULT memory-leak: holding {} MB", held);
		}
	}

	private void release() {
		long released = heldMb.getAndSet(0);
		hoard.clear();
		capLogged = false;
		oomLogged = false;
		log.atWarn()
				.addKeyValue("fault", FaultState.MEMORY_LEAK)
				.addKeyValue("releasedMb", released)
				.log("INJECTED FAULT memory-leak: switched off, released {} MB", released);
	}
}
