`timescale 1 ps/1 ps

// Sequence detector 011XXX110 (9-bit shift register, front/back halves registered
// once and ANDed: match high after the 2nd rising edge following the last pattern bit).
// Clock period 10 (posedges at 5,15,...); input changes right after posedges;
// match is compared at every negedge, 1 time unit before every posedge, and additionally 1 time unit after every
// asynchronous reset assertion (reset is asynchronous per the prompt).
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, a;
    wire  match_ref, match_dut;

    int errors = 0, errortime = 0, samples = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .a(a), .match(match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .a(a), .match(match_dut));

    task automatic sample();
        samples++;
        if (match_ref !== (match_ref ^ match_dut ^ match_ref)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
    endtask

    // compare mid-cycle (negedge) and 1 time unit before every posedge
    always @(negedge clk) begin sample(); #4 sample(); end

    task automatic bitin(input logic v);
        @(posedge clk) a <= v;
    endtask

    task automatic seq_in(input [8:0] p, input int n);   // MSB first, n bits
        for (int i = n - 1; i >= 0; i--) bitin(p[i]);
    endtask

    function automatic [8:0] pat(input [2:0] mid);
        return {3'b011, mid, 3'b110};
    endfunction

    // long reset asserted asynchronously in the middle of a cycle, checked right away
    task automatic long_reset(input int cycles);
        @(posedge clk); #2 rst_n = 0;
        #1 sample();
        repeat (cycles) @(posedge clk);
        a <= $urandom;
        @(negedge clk); #2 rst_n = 1;
    endtask

    // short reset pulse that contains no clock edge
    task automatic pulse_reset();
        @(negedge clk); #1 rst_n = 0; #1 sample(); #1 rst_n = 1;
    endtask

    initial begin
        rst_n = 0; a = 0;
        repeat (3) @(posedge clk);
        rst_n <= 1;
        // every middle value
        for (int m = 0; m < 8; m++) begin
            seq_in(pat(m[2:0]), 9);
            repeat (3) bitin(1);
        end
        // back-to-back / overlapping occurrences
        seq_in(pat(3'b011), 9); seq_in(9'b011_110, 6);          // 011 011 110 011 110 (overlap)
        seq_in(pat(3'b000), 9); seq_in(pat(3'b111), 9);
        seq_in(9'b011011011, 9); seq_in(9'b011110110, 9); seq_in(9'b110110110, 9);
        repeat (4) bitin(0);
        // near misses: flip each of the 6 checked bits
        for (int k = 0; k < 9; k++) begin
            if (k < 3 || k > 5) begin
                seq_in(pat(3'b101) ^ (9'b1 << k), 9);
                repeat (3) bitin(0);
            end
        end
        // reset while match is (about to be) high
        seq_in(pat(3'b010), 9);
        @(posedge clk) a <= 1;
        long_reset(2);
        seq_in(pat(3'b100), 9);
        long_reset(1);
        repeat (2) bitin(1);
        // partial pattern, short asynchronous pulse, rest of pattern -> no match
        for (int c = 1; c < 9; c++) begin
            seq_in(pat(c[2:0]) >> (9 - c), c);
            pulse_reset();
            seq_in(pat(c[2:0]), 9 - c);
            repeat (3) bitin(0);
        end
        // pulse with the full pattern in the register / match pending
        seq_in(pat(3'b001), 9);
        pulse_reset();
        repeat (3) bitin(0);
        seq_in(pat(3'b110), 9);
        bitin(0);
        pulse_reset();
        repeat (3) bitin(1);
        // random traffic with injected patterns and occasional resets
        for (int n = 0; n < 500; n++) begin
            int r;
            r = $urandom_range(0, 99);
            if (r < 35) seq_in(pat($urandom), 9);
            else if (r < 40) seq_in(9'b011_110 << $urandom_range(0, 3), 9);
            else if (r < 42) long_reset($urandom_range(1, 3));
            else if (r < 45) begin
                seq_in(pat($urandom), $urandom_range(1, 8));
                pulse_reset();
            end
            else repeat ($urandom_range(1, 10)) bitin($urandom);
        end
        repeat (4) bitin(0);
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (errors) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", errors, errortime);
        else $display("Hint: Output '%s' has no mismatches.", "match");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
