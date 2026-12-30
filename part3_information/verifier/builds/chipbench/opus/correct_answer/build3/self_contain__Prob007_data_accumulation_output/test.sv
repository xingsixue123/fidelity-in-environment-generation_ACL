`timescale 1 ps/1 ps

// Accumulator of 4: full-speed phases (valid_a = ready_b = 1, checks the absence of bubbles), random
// valid_a / ready_b phases, long downstream stalls, maximum values (sum 1020).
// The reset is not specified as synchronous or asynchronous: outputs are not compared from the assertion of rst_n
// until one rising edge in reset has passed.
module tb();
    logic rst_n;
    logic [7:0] data_in;
    logic valid_a;
    logic ready_b;
    wire ready_a_ref, ready_a_dut;
    wire valid_b_ref, valid_b_dut;
    wire [9:0] data_out_ref, data_out_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_out(data_out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_out(data_out_dut));

    int errors = 0, samples = 0;
    int errc[3]; int errt[3];
    bit chk_en = 0;
    bit en_ready_a = 1;
    bit en_valid_b = 1;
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
            if (en_ready_a && ready_a_ref !== 'x && ready_a_ref !== ready_a_dut) note(0, bad);
            if (en_valid_b && valid_b_ref !== 'x && valid_b_ref !== valid_b_dut) note(1, bad);
            if (en_data_out && data_out_ref !== 'x && data_out_ref !== data_out_dut) note(2, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    // reset whose synchronous/asynchronous nature is not specified: assert at a falling edge, do not compare
    // until one rising edge in reset has passed, release between edges
    task automatic lenient_reset(input int cycles);
        rst_n = 0; chk_en = 0;
        @(posedge clk); #1 chk_en = 1;
        repeat (cycles) @(negedge clk);
        #3 rst_n = 1;
    endtask
    task automatic phase(input int n, input int pv, input int pr);
        repeat (n) begin
            valid_a = ($urandom_range(0, 99) < pv); ready_b = ($urandom_range(0, 99) < pr);
            data_in = ($urandom_range(0, 7) == 0) ? 8'hFF : 8'($urandom);
            @(negedge clk);
        end
    endtask

    initial begin : stimulus
        rst_n = 0; data_in = 0; valid_a = 0; ready_b = 0;
        @(posedge clk); #1 chk_en = 1;
        @(negedge clk); #3 rst_n = 1;
        @(negedge clk);
        phase(40, 100, 100);
        phase(200, 70, 60);
        phase(100, 100, 30);
        phase(100, 30, 100);
        phase(30, 100, 0);
        phase(60, 100, 100);
        for (int i = 0; i < 20; i++) begin
            phase($urandom_range(20, 120), $urandom_range(0, 100), $urandom_range(0, 100));
            if ($urandom_range(0, 2) == 0) begin @(negedge clk); lenient_reset($urandom_range(1, 2)); end
        end
        phase(50, 100, 100);
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_a", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "ready_a");
        if (errc[1]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_b", errc[1], errt[1]);
        else $display("Hint: Output '%s' has no mismatches.", "valid_b");
        if (errc[2]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", errc[2], errt[2]);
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
