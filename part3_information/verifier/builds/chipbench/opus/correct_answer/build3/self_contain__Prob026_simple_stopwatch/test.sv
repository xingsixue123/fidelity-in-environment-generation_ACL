`timescale 1 ps/1 ps

// Stopwatch: a full run until the minute counter reaches 60 and stays paused, plus asynchronous resets at
// other points (checked immediately).
module tb();
    logic rst_n;
    wire [5:0] second_ref, second_dut;
    wire [5:0] minute_ref, minute_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .second(second_ref), .minute(minute_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .second(second_dut), .minute(minute_dut));

    int errors = 0, samples = 0;
    int errc[2]; int errt[2];
    bit chk_en = 0;
    bit en_second = 1;
    bit en_minute = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_second && second_ref !== 'x && second_ref !== second_dut) note(0, bad);
            if (en_minute && minute_ref !== 'x && minute_ref !== minute_dut) note(1, bad);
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
        rst_n = 0;
        @(negedge clk); chk_en = 1;
        @(negedge clk); #3 rst_n = 1;
        repeat (130) @(negedge clk);
        async_reset(1);
        repeat (3700) @(negedge clk);
        async_reset(0);
        repeat (200) @(negedge clk);
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "second", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "second");
        if (errc[1]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "minute", errc[1], errt[1]);
        else $display("Hint: Output '%s' has no mismatches.", "minute");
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
