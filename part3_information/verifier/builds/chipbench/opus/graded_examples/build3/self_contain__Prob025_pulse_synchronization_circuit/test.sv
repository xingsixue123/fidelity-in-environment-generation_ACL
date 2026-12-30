`timescale 1 ps/1 ps
`default_nettype wire

// clk_fast: period 20, rising edges at 10, 30, 50, ...   (10x the frequency of clk_slow)
// clk_slow: period 200, rising edges at 15, 215, 415, ... (always 5 units after a clk_fast rising edge
//           and 5 units before a clk_fast falling edge: edges of the two clocks never coincide).
// All clock edges are at multiples of 5; outputs are sampled every 5 units at t = 4 mod 5
// (1 unit before every edge of both clocks), inputs (data_in, rst_n) change only at t = 1..3 mod 5.
module tb_stim (
    input            clk_fast,
    input            clk_slow,
    output logic     rst_n,
    output logic     data_in
);
    // allowed offsets: rise r units before the sampling clk_fast edge, fall f units after it
    // R(i): 2,3,4,7,8,9,12,13,14,17,18,19   F(i): 1,2,3,6,7,8,11,12,13,16,17,18   (i = 0..11)
    function automatic int R(input int i); return 5 * (i / 3) + 2 + (i % 3); endfunction
    function automatic int F(input int i); return 5 * (i / 3) + 1 + (i % 3); endfunction

    task automatic wait_safe();
        while (($time % 5) < 1 || ($time % 5) > 3) #1;
    endtask

    // one data_in pulse sampled by exactly one clk_fast rising edge: the edge p (0..9) after the next-but-one
    // clk_slow rising edge S (Tf = S + 15 + 20*p); for p = 0 and r >= 17 data_in rises before S.
    // edges = 2 -> data_in is high for two consecutive clk_fast edges straddling a clk_slow edge
    // (level sampling: two toggles -> two back-to-back output cycles)
    task automatic pulse(input int p, input int ri, input int fi, input int edges = 1);
        longint s, tf;
        @(posedge clk_slow);
        s  = $time + 200;
        tf = s + 15 + 20 * p;
        if (edges == 2) tf = s - 5;           // edges at S-5 and S+15
        #(tf - R(ri) - $time) data_in = 1'b1;
        #(R(ri) + 20 * (edges - 1) + F(fi)) data_in = 1'b0;
    endtask

    task automatic idle_slow(input int n);
        repeat (n) @(posedge clk_slow);
    endtask

    int i, p, k, ri, fi;
    initial begin
        rst_n   = 1'b1;              // output undefined before the first reset
        data_in = 1'b0;
        #42 rst_n = 1'b0;
        #331 rst_n = 1'b1;           // t = 373
        idle_slow(3);

        // every clk_fast position inside the slow period, several rise/fall offsets
        for (p = 0; p < 10; p++)
            for (k = 0; k < 4; k++) begin
                pulse(p, (k * 5 + p) % 12, (k * 7 + p) % 12);
                idle_slow(3 + (k % 3));
            end
        // data_in rising before the slow edge, sampled by the first fast edge after it
        for (k = 0; k < 6; k++) begin
            pulse(0, 9 + (k % 3), k);
            idle_slow(4);
        end
        // pulse sampled by the last fast edge before a slow edge (5 units before it)
        for (k = 0; k < 6; k++) begin
            pulse(9, k * 2, 11 - k);
            idle_slow(4);
        end

        // long idle
        idle_slow(30);

        // asynchronous reset at different stages of an in-flight pulse
        for (k = 0; k < 16; k++) begin
            pulse(k % 10, k % 12, (k * 5) % 12);
            // assert after 0..3 slow edges, at different offsets inside the slow period
            repeat (k % 4) @(posedge clk_slow);
            #(3 + 40 * (k / 4));
            wait_safe(); rst_n = 1'b0;
            #(12 + 37 * (k % 5));
            wait_safe(); rst_n = 1'b1;
            idle_slow(5);
        end
        // reset while the toggle flag is 1 (odd number of pulses before) -> no spurious pulse after release
        pulse(4, 3, 3);
        idle_slow(6);
        #23 rst_n = 1'b0;
        #250 rst_n = 1'b1;
        idle_slow(6);
        // data_in pulse while in reset is ignored
        #33 rst_n = 1'b0;
        pulse(2, 5, 5);
        idle_slow(1);
        #11 rst_n = 1'b1;
        idle_slow(6);
        // pulse right after reset release
        @(posedge clk_slow); #121 rst_n = 1'b0;
        #57 rst_n = 1'b1;              // released 3 units before a clk_fast edge (t = S+178 -> Tf=S+195)
        pulse(0, 2, 2);
        idle_slow(5);

        // level sampling: data_in high for two clk_fast edges straddling a clk_slow edge
        for (k = 0; k < 8; k++) begin
            pulse(0, k % 12, (k * 3) % 12, 2);
            idle_slow(5);
        end

        // random pulses (intervals of >= 4 slow periods) with occasional resets
        for (i = 0; i < 400; i++) begin
            p  = $urandom_range(0, 9);
            ri = $urandom_range(0, 11);
            fi = $urandom_range(0, 11);
            pulse(p, ri, fi, ($urandom_range(0, 15) == 0) ? 2 : 1);
            if ($urandom_range(0, 25) == 0) begin
                #($urandom_range(1, 500)); wait_safe(); rst_n = 1'b0;
                #($urandom_range(1, 300)); wait_safe(); rst_n = 1'b1;
            end
            idle_slow($urandom_range(3, 9));
        end
        idle_slow(4);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, errors_data_out = 0, errortime_data_out = 0, samples = 0;

    reg clk_fast = 0, clk_slow = 0;
    initial forever #10 clk_fast = ~clk_fast;             // rising edges at 10, 30, 50, ...
    initial begin
        #15;
        forever begin clk_slow = 1'b1; #100; clk_slow = 1'b0; #100; end   // rising edges at 15, 215, ...
    end

    logic rst_n, data_in;
    logic data_out_ref, data_out_dut;

    tb_stim stim1 (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in));

    RefModule good1 (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_ref));
    TopModule top_module1 (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_dut));

    // race-free sampling: every 5 units at t = 4 mod 5 (1 unit before every edge of both clocks)
    initial begin
        #4;
        forever begin
            samples++;
            if (data_out_ref !== (data_out_ref ^ data_out_dut ^ data_out_ref)) begin
                if (errors_data_out == 0) errortime_data_out = $time;
                errors_data_out++;
                if (errors == 0) errortime = $time;
                errors++;
            end
            #5;
        end
    end

    final begin
        if (errors_data_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", errors_data_out, errortime_data_out);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
