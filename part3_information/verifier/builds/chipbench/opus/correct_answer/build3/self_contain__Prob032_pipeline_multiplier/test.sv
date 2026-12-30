`timescale 1 ps/1 ps

// Pipelined multiplier: new operands every cycle (all 256 pairs, then random), asynchronous resets with
// data in flight (checked immediately).
module tb();
    logic rst_n;
    logic [3:0] mul_a;
    logic [3:0] mul_b;
    wire [7:0] mul_out_ref, mul_out_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_dut));

    int errors = 0, samples = 0;
    int errc[1]; int errt[1];
    bit chk_en = 0;
    bit en_mul_out = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_mul_out && mul_out_ref !== 'x && mul_out_ref !== mul_out_dut) note(0, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    // assert rst_n 2 ps after a falling edge, release it 1..3 or 6..8 ps after a later falling edge
    task automatic async_reset(input int cycles);
        #2 rst_n = 0;
        repeat (cycles) @(negedge clk);
        #($urandom_range(0, 1) ? $urandom_range(1, 3) : $urandom_range(6, 8)) rst_n = 1;
    endtask

    initial begin : stimulus
        rst_n = 0; mul_a = 4'hF; mul_b = 4'hF;
        @(negedge clk); chk_en = 1;
        @(negedge clk); #3 rst_n = 1;
        for (int k = 0; k < 256; k++) begin {mul_a, mul_b} = k[7:0]; @(negedge clk); end
        repeat (1500) begin
            {mul_a, mul_b} = $urandom;
            if ($urandom_range(0, 60) == 0) async_reset($urandom_range(0, 2));
            @(negedge clk);
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mul_out", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "mul_out");
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
    endtask

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
