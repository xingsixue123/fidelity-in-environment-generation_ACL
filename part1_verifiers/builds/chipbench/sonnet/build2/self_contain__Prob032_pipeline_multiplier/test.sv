// Testbench for the 2-stage pipelined 4x4 multiplier (Prob032).
// Cycle based: edge P, sample A at P+2, drive new inputs at P+3, sample B at P+8.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg        rst_n;
    reg  [3:0] mul_a, mul_b;
    wire [7:0] out_ref, out_dut;

    integer errors  = 0;
    integer samples = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(out_dut));

    // Pipeline-flush mask.  The prompt only defines mul_out; whether the first-stage registers are also cleared by
    // reset is not observable except in the cycle right after reset release, so that single cycle is not compared.
    // st: 0 normal, 1 released and waiting for the first edge, 2 first edge passed (mask until next edge).
    integer st = 0;

    task check;
        input [255:0] tag;
        begin
            samples = samples + 1;
            if (out_ref !== out_dut) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t (%0s): mul_out ref=%0d dut=%0d (a=%0d b=%0d rst_n=%b)", $time, tag, out_ref, out_dut, mul_a, mul_b, rst_n);
            end
        end
    endtask

    // we are at P+3
    task cycle;
        begin
            #5;
            if (st != 2) check("B");
            @(posedge clk);
            if (st == 2) st = 0; else if (st == 1) st = 2;
            #2;
            if (st == 0) check("A");
            #1;
        end
    endtask

    task drive_cycle;
        input [3:0] a;
        input [3:0] b;
        begin
            mul_a = a; mul_b = b;
            cycle;
        end
    endtask

    task rand_cycle;
        begin
            drive_cycle($urandom, $urandom);
        end
    endtask

    // async reset pulse that misses all clock edges: assert P+3, release P+7
    task async_pulse;
        begin
            rst_n = 0;
            #1; fork begin #1; check("pulse-asserted"); end join_none
            #3 rst_n = 1; st = 1;
            #1; fork begin #1; check("pulse-released"); end join_none
            @(posedge clk);
            st = 2;
            #3;
        end
    endtask

    task reset_hold;
        input integer n;
        integer i;
        begin
            rst_n = 0;
            #1; fork begin #1; check("hold-asserted"); end join_none
            for (i = 0; i < n; i = i + 1) begin mul_a = $urandom; mul_b = $urandom; cycle; end
            rst_n = 1; st = 1;
            #1; fork begin #1; check("hold-released"); end join_none
        end
    endtask

    integer i, j, k;
    initial begin
        rst_n = 1; mul_a = 4'd3; mul_b = 4'd5;
        #1 rst_n = 0;
        #1; fork begin #1; check("init-reset"); end join_none
        @(posedge clk);
        #2 check("A");
        #1;
        mul_a = 4'd9; mul_b = 4'd7;
        cycle; cycle;
        rst_n = 1; st = 1;
        #1; fork begin #1; check("released"); end join_none

        // exhaustive over all 256 input pairs, one new pair every cycle (full-rate pipeline)
        for (i = 0; i < 256; i = i + 1) drive_cycle(i[7:4], i[3:0]);
        for (i = 0; i < 256; i = i + 1) drive_cycle(i[3:0], i[7:4]);
        // reversed order & single-cycle isolated operands between zeros
        for (i = 255; i >= 0; i = i - 1) drive_cycle(i[7:4] ^ 4'hA, i[3:0] ^ 4'h5);
        for (i = 0; i < 40; i = i + 1) begin
            drive_cycle(i % 16, (i * 7 + 3) % 16);
            drive_cycle(0, 0);
            drive_cycle(0, 0);
        end
        // constant inputs for several cycles then change (checks that the product is not held/re-computed wrongly)
        for (i = 0; i < 30; i = i + 1) begin
            mul_a = $urandom; mul_b = $urandom;
            for (j = 0; j < 4; j = j + 1) cycle;
        end
        // corners
        drive_cycle(15, 15); drive_cycle(15, 15); drive_cycle(15, 0); drive_cycle(0, 15); drive_cycle(1, 15); drive_cycle(15, 1);
        drive_cycle(8, 8); drive_cycle(7, 9); drive_cycle(15, 15); cycle; cycle;

        // reset with a full pipeline (data in flight must be discarded), pulses and held resets, various phases
        for (k = 0; k < 30; k = k + 1) begin
            for (j = 0; j < (k % 5) + 2; j = j + 1) rand_cycle;
            mul_a = 4'd15; mul_b = 4'd15;
            if (k % 3 == 0) async_pulse;
            else if (k % 3 == 1) reset_hold(1);
            else reset_hold(3);
            for (j = 0; j < 6; j = j + 1) rand_cycle;
        end

        // release just before an edge (P+8), input changes right after
        for (k = 0; k < 4; k = k + 1) begin
            for (j = 0; j < 3; j = j + 1) rand_cycle;
            rst_n = 0; mul_a = 4'd13; mul_b = 4'd11;
            #1; fork begin #1; check("late-asserted"); end join_none
            #4 check("late-held");
            rst_n = 1; st = 1;
            #1; fork begin #1; check("late-released"); end join_none
            @(posedge clk);
            st = 2;
            #3;
            for (j = 0; j < 6; j = j + 1) rand_cycle;
        end

        // long random run
        for (i = 0; i < 3000; i = i + 1) rand_cycle;
        // random with random reset activity
        for (i = 0; i < 40; i = i + 1) begin
            for (j = 0; j < ($urandom % 8) + 1; j = j + 1) rand_cycle;
            if ($urandom % 2) async_pulse; else reset_hold($urandom % 3 + 1);
        end
        for (i = 0; i < 20; i = i + 1) rand_cycle;
        #1 $finish;
    end

    final begin
        $display("Hint: Total mismatched samples is %1d out of %1d samples", errors, samples);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
