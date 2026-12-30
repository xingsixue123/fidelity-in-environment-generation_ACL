`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// Inputs change only right after a negedge (or at explicit off-edge times for async reset).
// mul_out is compared 1 ps before every clock edge (both edges).
// Inputs are 0 in the cycle before every reset assertion and while reset is low, so that designs
// that do not clear their internal pipeline registers converge to the same output after reset.
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic [3:0] mul_a, mul_b;
    wire  [7:0] mul_out_ref, mul_out_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_out = 0, errt_out = 0;

    task automatic check();
        samples++;
        if (mul_out_ref !== mul_out_dut) begin
            if (errors == 0) errortime = $time;
            errors++;
            if (err_out == 0) errt_out = $time;
            err_out++;
        end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    integer seed = 32032;
    function automatic int rnd(input int lo, input int hi);
        return lo + ($unsigned($random(seed)) % (hi - lo + 1));
    endfunction

    task automatic apply(input int a, input int b);
        @(negedge clk);
        mul_a = a; mul_b = b;
    endtask

    task automatic run_random(input int n);
        repeat (n) apply(rnd(0, 15), rnd(0, 15));
    endtask

    // nonzero product in flight, then one cycle of zero inputs (pipeline internals become 0)
    task automatic prep_reset(input int a, input int b);
        apply(a, b);
        apply(0, 0);
    endtask

    int order [256];

    initial begin
        rst_n = 1'b1; mul_a = 4'd0; mul_b = 4'd0;
        #1 rst_n = 1'b0;                       // asynchronous reset from the start
        repeat (2) @(negedge clk);
        rst_n = 1'b1;
        apply(15, 15); apply(0, 0); apply(15, 1); apply(1, 15); apply(8, 8); apply(0, 15); apply(15, 0);
        // exhaustive, one new operand pair every cycle in shuffled order
        for (int i = 0; i < 256; i++) order[i] = i;
        for (int i = 255; i > 0; i--) begin
            int j, t;
            j = rnd(0, i);
            t = order[i]; order[i] = order[j]; order[j] = t;
        end
        for (int i = 0; i < 256; i++) apply(order[i] / 16, order[i] % 16);
        // operands held for several cycles, alternating extremes
        repeat (3) apply(13, 11);
        repeat (4) begin apply(15, 15); apply(0, 0); end
        repeat (4) begin apply(15, 15); apply(1, 1); apply(10, 5); end
        run_random(100);
        // asynchronous reset asserted between clock edges (shortly after a posedge)
        prep_reset(15, 15);
        @(posedge clk); #2 rst_n = 1'b0;
        repeat (2) @(negedge clk);
        rst_n = 1'b1; mul_a = 4'd12; mul_b = 4'd9;
        run_random(40);
        // short reset pulse that does not overlap any clock edge
        prep_reset(14, 13);
        @(posedge clk); #1 rst_n = 1'b0; #2 rst_n = 1'b1;
        run_random(40);
        prep_reset(9, 7);
        @(posedge clk); #3 rst_n = 1'b0; #1 rst_n = 1'b1;
        apply(11, 6);
        run_random(40);
        // reset held across several clock edges, released at a negedge
        prep_reset(15, 7);
        @(posedge clk); #3 rst_n = 1'b0;
        repeat (3) @(negedge clk);
        rst_n = 1'b1; mul_a = 4'd15; mul_b = 4'd15;
        run_random(150);
        #1 $finish;
    end

    final begin
        if (err_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mul_out", err_out, errt_out);
        else $display("Hint: Output '%s' has no mismatches.", "mul_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
