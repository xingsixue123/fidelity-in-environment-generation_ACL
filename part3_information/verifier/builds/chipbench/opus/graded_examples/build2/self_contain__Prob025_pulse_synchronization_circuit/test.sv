`timescale 1 ps/1 ps

// Pulse synchronizer, clk_fast (period 10, posedges at 5+10k) is 10x clk_slow
// (period 100, posedges at 52+100k).  No fast edge ever coincides with a slow edge,
// so there is no race between the domains.  data_in is driven right after
// clk_fast posedges; data_out is compared at every clk_fast negedge (t = 10k),
// where data_out is stable (it only changes at slow posedges or on reset).
// Expected: each clk_fast edge sampling data_in=1 toggles a flag; data_out is 1
// from the 2nd to the 3rd clk_slow posedge after that clk_fast edge.
// Stimulus: isolated single-cycle pulses at every phase relative to clk_slow,
// some multi-cycle data_in levels (level sampled, each high cycle toggles),
// asynchronous resets (mid-cycle assertion, short pulses, reset while a
// pulse is in flight, data_in high during reset).
module tb();

    reg clk_fast = 0;
    initial forever #5 clk_fast = ~clk_fast;

    reg clk_slow = 0;
    initial begin
        #2;
        forever #50 clk_slow = ~clk_slow;   // rises at 52, 152, 252, ...
    end

    logic rst_n, data_in;
    wire  data_out_ref, data_out_dut;

    int errors = 0, errortime = 0, samples = 0;

    RefModule good1 (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_ref));
    TopModule top_module1 (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_dut));

    always @(negedge clk_fast) begin
        samples++;
        if (data_out_ref !== (data_out_ref ^ data_out_dut ^ data_out_ref)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
    end

    task automatic idle(input int n);
        repeat (n) @(posedge clk_fast) data_in <= 1'b0;
    endtask

    task automatic level(input int n);
        repeat (n) @(posedge clk_fast) data_in <= 1'b1;
        @(posedge clk_fast) data_in <= 1'b0;
    endtask

    // asynchronous reset asserted 3 time units after a clk_fast negedge
    task automatic async_reset(input int fast_cycles);
        @(negedge clk_fast); #3 rst_n = 1'b0;
        repeat (fast_cycles) @(posedge clk_fast) data_in <= $urandom;
        @(negedge clk_fast); #3 rst_n = 1'b1;
        data_in <= 1'b0;
    endtask

    task automatic short_pulse_reset();
        @(negedge clk_fast); #1 rst_n = 1'b0; #2 rst_n = 1'b1;
    endtask

    initial begin
        rst_n = 1'b0; data_in = 1'b0;
        #237 rst_n = 1'b1;
        idle(25);
        // isolated single-cycle pulses at each of the 10 fast phases of a slow period
        for (int ph = 0; ph < 10; ph++) begin
            @(posedge clk_slow);
            idle(ph);
            level(1);
            idle(45);
        end
        // repeat with longer distance
        for (int ph = 9; ph >= 0; ph--) begin
            @(posedge clk_slow);
            idle(ph);
            level(1);
            idle(70);
        end
        // multi-cycle levels: every high cycle toggles the flag
        for (int len = 2; len <= 13; len++) begin
            @(posedge clk_slow);
            idle($urandom_range(0, 9));
            level(len);
            idle(60);
        end
        // reset while a pulse is in flight (after the toggle, before data_out rises)
        for (int d = 0; d < 6; d++) begin
            @(posedge clk_slow);
            idle($urandom_range(0, 9));
            level(1);
            idle(d * 3);
            async_reset($urandom_range(2, 30));
            idle(50);
        end
        // reset while data_out is high
        @(posedge clk_slow);
        idle(2); level(1);
        @(posedge clk_slow); @(posedge clk_slow);
        idle(3);
        async_reset(5);
        idle(50);
        // short reset pulses (no clock edge inside) while a pulse is in flight
        for (int d = 0; d < 6; d++) begin
            @(posedge clk_slow);
            idle($urandom_range(0, 9));
            level(1);
            idle(d * 4);
            short_pulse_reset();
            idle(50);
        end
        // long reset with data_in high, released while data_in is high
        @(negedge clk_fast); #3 rst_n = 1'b0;
        repeat (40) @(posedge clk_fast) data_in <= 1'b1;
        @(negedge clk_fast); #3 rst_n = 1'b1;
        @(posedge clk_fast) data_in <= 1'b1;
        @(posedge clk_fast) data_in <= 1'b0;
        idle(60);
        // random traffic: mostly isolated pulses with large gaps
        for (int n = 0; n < 250; n++) begin
            int r;
            r = $urandom_range(0, 99);
            if (r < 70) begin level(1); idle($urandom_range(35, 90)); end
            else if (r < 85) begin level($urandom_range(2, 25)); idle($urandom_range(35, 90)); end
            else if (r < 93) begin level(1); idle($urandom_range(0, 30)); async_reset($urandom_range(1, 40)); idle(40); end
            else begin level(1); idle($urandom_range(0, 30)); short_pulse_reset(); idle(40); end
        end
        idle(60);
        #1 $finish;
    end

    final begin
        if (errors) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", errors, errortime);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #100000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
