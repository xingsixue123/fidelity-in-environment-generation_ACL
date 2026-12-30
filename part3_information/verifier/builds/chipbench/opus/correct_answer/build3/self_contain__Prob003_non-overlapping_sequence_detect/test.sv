`timescale 1 ps/1 ps

// Non-overlapping 011100 group detector: aligned groups that match, differ in one bit (every position),
// or are random, plus asynchronous resets in the middle of a group (re-aligns grouping; checked immediately).
module tb();
    logic rst_n;
    logic data;
    wire match_ref, match_dut;
    wire not_match_ref, not_match_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data(data), .match(match_ref), .not_match(not_match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data(data), .match(match_dut), .not_match(not_match_dut));

    int errors = 0, samples = 0;
    int errc[2]; int errt[2];
    bit chk_en = 0;
    bit en_match = 1;
    bit en_not_match = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_match && match_ref !== 'x && match_ref !== match_dut) note(0, bad);
            if (en_not_match && not_match_ref !== 'x && not_match_ref !== not_match_dut) note(1, bad);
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
    task automatic send(input logic [5:0] p);
        for (int i = 5; i >= 0; i--) begin data = p[i]; @(negedge clk); end
    endtask

    initial begin : stimulus
        rst_n = 0; data = 0;
        @(negedge clk); chk_en = 1;
        @(negedge clk); #3 rst_n = 1;
        @(negedge clk);
        send(6'b011100); send(6'b011100); send(6'b111100); send(6'b011101);
        repeat (1200) begin
            case ($urandom_range(0, 9))
                0, 1, 2, 3: send(6'b011100);
                4, 5: send(6'b011100 ^ (6'h1 << $urandom_range(0, 5)));
                6: begin
                    repeat ($urandom_range(1, 5)) begin data = $urandom; @(negedge clk); end
                    async_reset($urandom_range(0, 2)); @(negedge clk);
                end
                default: send($urandom);
            endcase
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "match");
        if (errc[1]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "not_match", errc[1], errt[1]);
        else $display("Hint: Output '%s' has no mismatches.", "not_match");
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
