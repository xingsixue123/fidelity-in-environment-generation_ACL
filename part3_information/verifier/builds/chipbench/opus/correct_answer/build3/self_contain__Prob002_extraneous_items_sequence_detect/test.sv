`timescale 1 ps/1 ps

// 011XXX110 detector, 2-cycle latency: random bits with the pattern (random middle bits) inserted often,
// overlapping/back-to-back occurrences, near misses, asynchronous resets between clock edges (checked immediately).
module tb();
    logic rst_n;
    logic a;
    wire match_ref, match_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .a(a), .match(match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .a(a), .match(match_dut));

    int errors = 0, samples = 0;
    int errc[1]; int errt[1];
    bit chk_en = 0;
    bit en_match = 1;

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
    task automatic send(input logic [8:0] p, input int n);
        for (int i = n - 1; i >= 0; i--) begin a = p[i]; @(negedge clk); end
    endtask

    initial begin : stimulus
        rst_n = 0; a = 0;
        @(negedge clk); chk_en = 1;
        @(negedge clk); #3 rst_n = 1;
        @(negedge clk);
        repeat (2500) begin
            case ($urandom_range(0, 9))
                0, 1, 2: send({3'b011, 3'($urandom), 3'b110}, 9);
                3: send({3'b011, 3'($urandom), 3'b110} ^ (9'h1 << $urandom_range(0, 8)), 9);
                4: send({3'b011, 3'($urandom), 3'b110}, $urandom_range(3, 6));    // overlapping starts
                5: if ($urandom_range(0, 3) == 0) async_reset($urandom_range(0, 2));
                default: send($urandom, 1);
            endcase
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "match");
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
