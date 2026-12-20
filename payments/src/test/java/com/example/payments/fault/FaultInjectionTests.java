package com.example.payments.fault;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertTimeoutPreemptively;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.math.BigDecimal;
import java.time.Duration;
import java.util.Arrays;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import com.example.payments.consumer.OrderConsumer;
import com.example.payments.dto.OrderEvent;

// Listener container off: no broker in tests, and a local broker must not feed this test's consumer.
@SpringBootTest(properties = {
		"spring.kafka.listener.auto-startup=false",
		"payments.faults.slow-processing-delay=1h" })
@AutoConfigureMockMvc
class FaultInjectionTests {

	@Autowired
	private MockMvc mockMvc;

	@Autowired
	private FaultState faultState;

	@Autowired
	private OrderConsumer consumer;

	@AfterEach
	void reset() {
		faultState.set(FaultState.SLOW_PROCESSING, false);
	}

	private static final OrderEvent EVENT = new OrderEvent("1", "p-1", 1, new BigDecimal("10.00"));

	// The configured stall is 1 hour, so these tests never depend on how fast the machine is:
	// a stall that wrongly happens hangs far past any bound, and one that doesn't happen takes
	// milliseconds against a 30 second ceiling.

	@Test
	void consumerStallsWhileFaultIsOn() throws Exception {
		faultState.set(FaultState.SLOW_PROCESSING, true);

		Thread listener = new Thread(() -> consumer.onOrderCreated(EVENT), "test-listener");
		listener.start();
		try {
			awaitStalled(listener);
		}
		finally {
			listener.interrupt(); // cut the hour-long sleep short; the message is then still processed
			listener.join(10_000);
		}
		assertThat(listener.isAlive()).isFalse();
	}

	@Test
	void consumerDoesNotStallWhileFaultIsOff() {
		assertTimeoutPreemptively(Duration.ofSeconds(30), () -> consumer.onOrderCreated(EVENT));
	}

	/** Waits until the thread is inside OrderConsumer.stall(), i.e. actually sleeping. */
	private void awaitStalled(Thread thread) throws InterruptedException {
		long deadline = System.nanoTime() + Duration.ofSeconds(10).toNanos();
		while (System.nanoTime() < deadline) {
			boolean inStall = Arrays.stream(thread.getStackTrace())
					.anyMatch(f -> f.getClassName().equals(OrderConsumer.class.getName())
							&& f.getMethodName().equals("stall"));
			if (inStall) {
				return;
			}
			Thread.sleep(10);
		}
		throw new AssertionError("listener never entered the stall");
	}

	@Test
	void faultCanBeToggledAndListedOverHttp() throws Exception {
		mockMvc.perform(post("/api/admin/faults")
				.contentType(MediaType.APPLICATION_JSON)
				.content("{\"name\":\"slow-processing\",\"enabled\":true}"))
				.andExpect(status().isOk())
				.andExpect(jsonPath("$.['slow-processing']").value(true));

		mockMvc.perform(get("/api/admin/faults"))
				.andExpect(jsonPath("$.['slow-processing']").value(true));
	}

	@Test
	void unknownFaultIsRejected() throws Exception {
		mockMvc.perform(post("/api/admin/faults")
				.contentType(MediaType.APPLICATION_JSON)
				.content("{\"name\":\"nope\",\"enabled\":true}"))
				.andExpect(status().isBadRequest());
	}
}
