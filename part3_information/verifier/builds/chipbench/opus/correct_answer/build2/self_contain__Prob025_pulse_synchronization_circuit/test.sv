`timescale 1 ps/1 ps

// Clocks (generated here, ratio exactly 10:1, edges never coincide):
//   clk_fast: period 10, posedges at 5,15,25,...   negedges at 10,20,...   (all edges at t%5==0)
//   clk_slow: period 100, posedges at 53,153,...   negedges at 103,203,... (all edges at t%5==3)
// data_in: single clk_fast-cycle pulses (set right after a fast negedge, cleared after the next
// one), spaced >= 4 slow periods, at all 10 phases of the fast edge inside the slow period.
// data_out is compared 1 ps before every fast edge (= 1 ps after every slow edge) and 1 ps
// before every slow edge. Asynchronous reset: asserted at off-edge times (also while
// data_out is high, and as a short pulse), released at off-edge times; after a release the
// next data_in pulse comes >= 4 slow periods later.
module tb();
    reg clk_fast = 0;
    reg clk_slow = 0;
    initial forever #5 clk_fast = ~clk_fast;
    initial begin
        #53;
        forever begin clk_slow = ~clk_slow; #50; end
    end

    logic rst_n, data_in;
    wire data_out_ref, data_out_dut;

    RefModule good1 (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_ref));
    TopModule top_module1 (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_dut));

    int seed = 25025;
    int errors = 0, samples = 0, errortime = 0;
    int err_d = 0, errt_d = 0;

    task automatic check();
        samples++;
        if (data_out_ref !== data_out_dut) begin
            if (errors == 0) errortime = $time;
            errors++;
            if (err_d == 0) errt_d = $time;
            err_d++;
        end
    endtask

    initial begin                 // 1 ps before every fast edge: 4, 9, 14, ...
        #4;
        forever begin check(); #5; end
    end
    initial begin                 // 1 ps before every slow edge: 52, 102, 152, ...
        #52;
        forever begin check(); #50; end
    end

    // one data_in pulse sampled by exactly one clk_fast rising edge
    task automatic pulse();
        @(negedge clk_fast); data_in = 1'b1;
        @(negedge clk_fast); data_in = 1'b0;
    endtask

    // pulse sampled by the fast posedge with index ph (0..9) inside the slow period;
    // ph=0 is the fast posedge 2 ps after a slow posedge, ph=9 the one 8 ps before it
    task automatic pulse_at(input int ph);
        @(posedge clk_slow); #1;               // slow posedge S + 1 (fast posedges at S+2, S+12, ...)
        repeat ((ph == 0) ? 10 : ph) @(posedge clk_fast);
        pulse();                               // sampled at S+2+10*ph (ph=0: S+102 = next S+2)
    endtask

    task automatic idle_slow(input int n);
        repeat (n) @(posedge clk_slow);
    endtask

    initial begin
        void'($urandom(seed));
        rst_n = 1'b1; data_in = 1'b0;
        #1 rst_n = 1'b0;                        // asynchronous reset from the start
        #250 rst_n = 1'b1;                      // released at t=251 (off-edge)
        idle_slow(4);

        // every phase of the sampling fast edge inside the slow period, twice
        for (int r = 0; r < 2; r++)
            for (int ph = 0; ph < 10; ph++) begin
                pulse_at(ph);
                idle_slow(4 + (ph % 3));
            end

        // random positions and spacings
        repeat (40) begin
            repeat ($urandom_range(40, 70)) @(posedge clk_fast);
            pulse();
        end
        idle_slow(5);

        // asynchronous reset while data_out is high (with the flag left at 1 before the pulse)
        pulse_at(3); idle_slow(5);                   // flag now has the opposite level
        pulse_at(6);
        @(posedge clk_slow); #3;
        while (data_out_ref !== 1'b1) begin @(posedge clk_slow); #3; end
        rst_n = 1'b0;                                // slow posedge + 3: data_out must drop at once
        idle_slow(1); #13 rst_n = 1'b1;              // release off-edge
        idle_slow(5);
        for (int ph = 9; ph >= 0; ph -= 3) begin pulse_at(ph); idle_slow(5); end

        // short reset pulse (covers no slow edge) while data_out is high
        pulse_at(8);
        @(posedge clk_slow); #3;
        while (data_out_ref !== 1'b1) begin @(posedge clk_slow); #3; end
        rst_n = 1'b0; #5 rst_n = 1'b1;
        idle_slow(5);
        pulse_at(1); idle_slow(5);

        // reset while idle with the flag at 1 (odd number of pulses since the last reset):
        // no spurious output pulse may appear afterwards
        pulse_at(4); idle_slow(5);
        @(posedge clk_slow); #38 rst_n = 1'b0;
        idle_slow(2); #23 rst_n = 1'b1;
        idle_slow(6);
        pulse_at(0); idle_slow(5);
        pulse_at(9); idle_slow(5);

        // short idle reset pulse covering only fast edges
        pulse_at(5); idle_slow(5);
        @(posedge clk_slow); #23 rst_n = 1'b0; #15 rst_n = 1'b1;
        idle_slow(6);
        repeat (20) begin
            repeat ($urandom_range(40, 70)) @(posedge clk_fast);
            pulse();
        end
        idle_slow(5);
        #7 $finish;
    end

    final begin
        if (err_d) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", err_d, errt_d);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
