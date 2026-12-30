`timescale 1 ps/1 ps

// 24->128 width converter: continuous and gapped valid_in streams with random data (invalid cycles carry
// random data too), asynchronous resets in the middle of a 16-input cycle (checked immediately).
module tb();
    logic rst_n;
    logic valid_in;
    logic [23:0] data_in;
    wire valid_out_ref, valid_out_dut;
    wire [127:0] data_out_ref, data_out_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(valid_out_ref), .data_out(data_out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(valid_out_dut), .data_out(data_out_dut));

    int errors = 0, samples = 0;
    int errc[2]; int errt[2];
    bit chk_en = 0;
    bit en_valid_out = 1;
    bit en_data_out = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_valid_out && valid_out_ref !== 'x && valid_out_ref !== valid_out_dut) note(0, bad);
            if (en_data_out && data_out_ref !== 'x && data_out_ref !== data_out_dut) note(1, bad);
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
        rst_n = 0; valid_in = 0; data_in = 0;
        @(negedge clk); chk_en = 1;
        @(negedge clk); #3 rst_n = 1;
        repeat (100) begin valid_in = 1; data_in = $urandom; @(negedge clk); end
        repeat (4000) begin
            valid_in = ($urandom_range(0, 9) < 6); data_in = $urandom;
            if ($urandom_range(0, 200) == 0) begin valid_in = $urandom; async_reset($urandom_range(0, 2)); end
            @(negedge clk);
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_out", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "valid_out");
        if (errc[1]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", errc[1], errt[1]);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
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
