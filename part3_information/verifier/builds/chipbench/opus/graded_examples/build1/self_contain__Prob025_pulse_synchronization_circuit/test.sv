`timescale 1 ps/1 ps

// Clock plan (see tb): clk_fast = tb clk, period 10, edges at 5,10,15,...
// clk_slow period 100, posedges at 52+100k, negedges at 102+100k, i.e. never
// coincident with a clk_fast edge. Inputs: data_in changes at clk_fast
// posedges; rst_n changes only at clk_fast posedge+{1,2,3} or negedge+3 so it
// never coincides with a clock edge or a sample point.
module stimulus_gen (
    input  clk,
    output logic rst_n,
    output logic data_in
);
    int k, gap, len;

    // one data_in burst of 'n' clk_fast cycles, then 'g' idle cycles
    task automatic burst(input int n, input int g);
        @(posedge clk) data_in <= 1'b1;
        repeat (n - 1) @(posedge clk);
        @(posedge clk) data_in <= 1'b0;
        repeat (g) @(posedge clk);
    endtask

    // asynchronous reset pulse starting 'a' (1..3) after a clk_fast posedge,
    // held for 'e' further clk_fast negedges (0 = short pulse inside the cycle)
    task automatic rst_pulse(input int a, input int e);
        @(posedge clk);
        #(a) rst_n <= 1'b0;
        if (e == 0) begin
            #1 rst_n <= 1'b1;                      // posedge + a + 1, a in {1,2}: never at a sample point
        end else begin
            repeat (e) @(negedge clk);
            #3 rst_n <= 1'b1;
        end
    endtask

    initial begin
        rst_n <= 1'b0; data_in <= 1'b0;
        repeat (3) @(posedge clk);
        data_in <= 1'b1;                           // ignored during reset
        @(posedge clk) data_in <= 1'b0;
        repeat (17) @(posedge clk);
        #3 rst_n <= 1'b1;                          // release off-edge
        repeat (30) @(posedge clk);

        // Isolated single-cycle pulses; gap of 41 cycles shifts the phase
        // relative to clk_slow by one clk_fast cycle each time (all 10 phases)
        repeat (20) burst(1, 41);

        // Async reset while a pulse is in flight, at several delays
        for (int d = 0; d < 6; d++) begin
            burst(1, 2 + d * 4);
            rst_pulse(1 + (d % 3), 1 + d);
            repeat (60) @(posedge clk);
        end
        // reset during the output pulse itself
        burst(1, 0);
        repeat (25) @(posedge clk);
        rst_pulse(3, 3);
        repeat (60) @(posedge clk);

        // Short reset pulses covering no clock edge (between posedge and negedge)
        for (int d = 0; d < 4; d++) begin
            burst(1, 3 + d * 6);
            rst_pulse(1 + (d % 2), 0);
            repeat (60) @(posedge clk);
        end

        // data_in held high for several consecutive clk_fast cycles: every
        // cycle with data_in=1 toggles the flag (level, not edge-detected)
        for (int n = 2; n <= 13; n++) begin
            burst(n, 45 + n);
            burst(1, 47);
        end

        // Long random section: mostly isolated single-cycle pulses at random
        // phases, sometimes multi-cycle, occasional asynchronous resets
        repeat (250) begin
            k = $urandom % 100;
            len = (k < 80) ? 1 : $urandom_range(2, 6);
            gap = $urandom_range(36, 70);
            burst(len, gap);
            if (($urandom % 15) == 0) begin
                rst_pulse($urandom_range(1, 2), $urandom_range(0, 12));
                repeat ($urandom_range(5, 40)) @(posedge clk);
            end
        end
        repeat (40) @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_data_out;
        int errortime_data_out;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;                       // clk_fast
    initial forever #5 clk = ~clk;

    reg clk_slow = 0;                  // 10x slower, phase-shifted by 2
    initial begin
        #2;
        forever #50 clk_slow = ~clk_slow;
    end

    logic rst_n, data_in;
    logic data_out_ref, data_out_dut;

    stimulus_gen stim1 (.clk, .rst_n, .data_in);
    RefModule good1 (.clk_fast(clk), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in),
                     .data_out(data_out_ref));
    TopModule top_module1 (.clk_fast(clk), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in),
                     .data_out(data_out_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { data_out_ref } === ( { data_out_ref } ^ { data_out_dut } ^ { data_out_ref } ) );

    task automatic tb_sample();
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (data_out_ref !== (data_out_ref ^ data_out_dut ^ data_out_ref)) begin
            if (stats1.errors_data_out == 0) stats1.errortime_data_out = $time;
            stats1.errors_data_out++;
        end
    endtask

    // Sample 1 time unit before every clk_fast edge (times 4,9,14,...) and
    // 1 unit before every clk_slow edge (51,101,151,...): never at an edge.
    always begin
        #4;
        tb_sample();
        #1;
    end
    initial begin
        #51;
        forever begin
            tb_sample();
            #50;
        end
    end

    final begin
        if (stats1.errors_data_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", stats1.errors_data_out, stats1.errortime_data_out);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
