`timescale 1 ps/1 ps

// Serial-to-parallel: continuous and gapped valid_a streams with random bits (valid_a also high in the
// first cycle after reset, when ready_a is still 0), asynchronous resets in the middle of a word (checked immediately).
module tb();
    logic rst_n;
    logic valid_a;
    logic data_a;
    wire ready_a_ref, ready_a_dut;
    wire valid_b_ref, valid_b_dut;
    wire [5:0] data_b_ref, data_b_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a), .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_b(data_b_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a), .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_b(data_b_dut));

    int errors = 0, samples = 0;
    int errc[3]; int errt[3];
    bit chk_en = 0;
    bit en_ready_a = 1;
    bit en_valid_b = 1;
    bit en_data_b = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_ready_a && ready_a_ref !== 'x && ready_a_ref !== ready_a_dut) note(0, bad);
            if (en_valid_b && valid_b_ref !== 'x && valid_b_ref !== valid_b_dut) note(1, bad);
            if (en_data_b && data_b_ref !== 'x && data_b_ref !== data_b_dut) note(2, bad);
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
        rst_n = 0; valid_a = 1; data_a = 1;
        @(negedge clk); chk_en = 1;
        @(negedge clk); #3 rst_n = 1;
        repeat (40) begin valid_a = 1; data_a = $urandom; @(negedge clk); end
        repeat (3000) begin
            valid_a = ($urandom_range(0, 9) < 7); data_a = $urandom;
            if ($urandom_range(0, 120) == 0) begin valid_a = $urandom; async_reset($urandom_range(0, 2)); end
            @(negedge clk);
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_a", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "ready_a");
        if (errc[1]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_b", errc[1], errt[1]);
        else $display("Hint: Output '%s' has no mismatches.", "valid_b");
        if (errc[2]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_b", errc[2], errt[2]);
        else $display("Hint: Output '%s' has no mismatches.", "data_b");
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
