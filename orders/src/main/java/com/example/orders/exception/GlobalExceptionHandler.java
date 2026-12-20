package com.example.orders.exception;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

import com.example.orders.fault.UnknownFaultException;

@RestControllerAdvice
public class GlobalExceptionHandler {

	private static final Logger log = LoggerFactory.getLogger(GlobalExceptionHandler.class);

	@ExceptionHandler(OrderNotFoundException.class)
	public ProblemDetail handleOrderNotFound(OrderNotFoundException ex) {
		return ProblemDetail.forStatusAndDetail(HttpStatus.NOT_FOUND, ex.getMessage());
	}

	/**
	 * A downstream service failed. The order was not created.
	 * Upstream 5xx -> 502, no response at all -> 503, upstream 4xx (e.g. 404 unknown product,
	 * 409 insufficient stock) -> that same status, since the caller can act on it.
	 */
	@ExceptionHandler(DependencyFailureException.class)
	public ProblemDetail handleDependencyFailure(DependencyFailureException ex) {
		Integer upstream = ex.getUpstreamStatus();
		HttpStatusCode status;
		if (upstream == null) {
			status = HttpStatus.SERVICE_UNAVAILABLE;
		}
		else if (upstream >= 400 && upstream < 500) {
			status = HttpStatusCode.valueOf(upstream);
		}
		else {
			status = HttpStatus.BAD_GATEWAY;
		}

		// Client-side outcomes are expected business results; real outages are errors.
		var builder = status.is4xxClientError() ? log.atWarn() : log.atError();
		builder.addKeyValue("dependency", ex.getDependency())
				.addKeyValue("customerId", ex.getCustomerId())
				.addKeyValue("productId", ex.getProductId())
				.addKeyValue("quantity", ex.getQuantity())
				.addKeyValue("upstreamStatus", upstream)
				.addKeyValue("responseStatus", status.value())
				.setCause(ex.getCause())
				.log("Order not created: {} dependency call failed", ex.getDependency());

		ProblemDetail problem = ProblemDetail.forStatusAndDetail(status, ex.getMessage());
		problem.setProperty("dependency", ex.getDependency());
		return problem;
	}

	@ExceptionHandler(UnknownFaultException.class)
	public ProblemDetail handleUnknownFault(UnknownFaultException ex) {
		return ProblemDetail.forStatusAndDetail(HttpStatus.BAD_REQUEST, ex.getMessage());
	}
}
