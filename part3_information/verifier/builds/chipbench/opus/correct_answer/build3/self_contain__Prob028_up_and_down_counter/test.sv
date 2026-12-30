`timescale 1 ps/1 ps

// Up/down counter: long up and down runs through the wrap points, frequent direction changes (also at 0
// and 9), asynchronous resets (checked immediately).
module tb();
    logic rst_n;
    logic mode;
    wire [3:0] number_ref, number_dut;
    wire zero_ref, zero_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_ref), .zero(zero_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_dut), .zero(zero_dut));

    int errors = 0, samples = 0;
    int errc[2]; int errt[2];
    bit chk_en = 0;
    bit en_number = 1;
    bit en_zero = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_number && number_ref !== 'x && number_ref !== number_dut) note(0, bad);
            if (en_zero && zero_ref !== 'x && zero_ref !== zero_dut) note(1, bad);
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
        rst_n = 0; mode = 1;
        @(negedge clk); chk_en = 1;
        @(negedge clk); #3 rst_n = 1;
        repeat (25) @(negedge clk);
        mode = 0; repeat (25) @(negedge clk);
        repeat (400) begin
            mode = $urandom;
            repeat ($urandom_range(1, 12)) @(negedge clk);
            if ($urandom_range(0, 40) == 0) async_reset($urandom_range(0, 2));
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "number", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "number");
        if (errc[1]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "zero", errc[1], errt[1]);
        else $display("Hint: Output '%s' has no mismatches.", "zero");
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
