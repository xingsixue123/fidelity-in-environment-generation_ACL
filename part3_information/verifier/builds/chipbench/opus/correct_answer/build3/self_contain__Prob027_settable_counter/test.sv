`timescale 1 ps/1 ps

// Settable counter: free counting through several wraps, set pulses and longer set periods with random
// values (including 0 and F), asynchronous resets (checked immediately).
module tb();
    logic rst_n;
    logic set;
    logic [3:0] set_num;
    wire zero_ref, zero_dut;
    wire [3:0] number_ref, number_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_ref), .number(number_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_dut), .number(number_dut));

    int errors = 0, samples = 0;
    int errc[2]; int errt[2];
    bit chk_en = 0;
    bit en_zero = 1;
    bit en_number = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_zero && zero_ref !== 'x && zero_ref !== zero_dut) note(0, bad);
            if (en_number && number_ref !== 'x && number_ref !== number_dut) note(1, bad);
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
        rst_n = 0; set = 0; set_num = 0;
        @(negedge clk); chk_en = 1;
        @(negedge clk); #3 rst_n = 1;
        repeat (40) @(negedge clk);
        repeat (1500) begin
            set = ($urandom_range(0, 9) == 0);
            set_num = ($urandom_range(0, 3) == 0) ? 4'd0 : ($urandom_range(0, 3) == 0) ? 4'hF : 4'($urandom);
            if ($urandom_range(0, 80) == 0) begin set = $urandom; async_reset($urandom_range(0, 2)); end
            @(negedge clk);
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "zero", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "zero");
        if (errc[1]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "number", errc[1], errt[1]);
        else $display("Hint: Output '%s' has no mismatches.", "number");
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
