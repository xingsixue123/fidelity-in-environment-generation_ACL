`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst_n,
    output logic a
);
    // drive one bit (valid from this posedge until the next one)
    task send(input bit b);
        @(posedge clk) a <= b;
    endtask

    // drive the n low bits of v, MSB first
    task sendn(input [31:0] v, input int n);
        for (int i = n - 1; i >= 0; i--) send(v[i]);
    endtask

    // pattern 011 mmm 110 with the given middle bits
    task send_pat(input [2:0] mid);
        sendn({3'b011, mid, 3'b110}, 9);
    endtask

    // drive bit b and apply a short asynchronous reset pulse in the middle of
    // that cycle (no clock edge while rst_n is low)
    task send_pulse(input bit b);
        @(posedge clk) a <= b;
        #2 rst_n <= 1'b0;
        #5 rst_n <= 1'b1;
    endtask

    // reset held over n rising edges
    task reset_cycles(input int n);
        @(posedge clk) rst_n <= 1'b0; a <= $urandom;
        repeat (n) @(posedge clk) a <= $urandom;
        rst_n <= 1'b1;
    endtask

    initial begin
        rst_n <= 1'b0; a <= 1'b0;
        repeat (2) @(posedge clk) a <= $urandom;
        rst_n <= 1'b1; a <= 1'b0;

        repeat (3) send(0);
        // every middle value, separated by zeros
        for (int m = 0; m < 8; m++) begin
            send_pat(m[2:0]);
            repeat (3) send(0);
        end
        // back-to-back patterns, and patterns embedded in ones
        send_pat(3'b101); send_pat(3'b010); send_pat(3'b111);
        repeat (4) send(1);
        send_pat(3'b000);
        repeat (4) send(1);
        // overlapping occurrences: 011 011 110 110 (two matches 3 bits apart)
        sendn(12'b011_011_110_110, 12);
        repeat (3) send(0);
        sendn(15'b011_011_011_110_110, 15);
        repeat (3) send(0);
        // all single-bit near misses of the fixed bits (incl. 111xxx110, 001xxx110 ...)
        for (int i = 0; i < 9; i++) begin
            if (i < 3 || i > 5) begin
                for (int m = 0; m < 8; m += 3) begin
                    sendn({3'b011, m[2:0], 3'b110} ^ (9'd1 << i), 9);
                    repeat (2) send(0);
                end
            end
        end
        sendn(9'b111_011_110, 9); repeat (2) send(0);
        sendn(9'b111_111_110, 9); repeat (2) send(0);
        sendn(9'b011_110_111, 9); repeat (2) send(0);
        repeat (12) send(1);
        repeat (12) send(0);

        // reset held over edges with 8 pattern bits loaded
        sendn(8'b011_101_11, 8);
        reset_cycles(2);
        send(0); repeat (4) send(0);
        // reset, then only the tail 110 (reset value of the history must not complete a pattern)
        reset_cycles(1);
        sendn(3'b110, 3); repeat (4) send(0);
        reset_cycles(1);
        sendn(6'b110_110, 6); repeat (4) send(0);
        // reset asserted at the edge where match rises
        send_pat(3'b001); send(0);
        @(posedge clk) rst_n <= 1'b0;
        @(posedge clk) rst_n <= 1'b1; a <= 1'b0;
        repeat (3) send(0);
        // short asynchronous pulse right after the pattern is fully shifted in
        send_pat(3'b110);
        send_pulse(0);
        repeat (4) send(0);
        // short pulse while match is high
        send_pat(3'b011); send(0);
        send_pulse(0);
        repeat (4) send(0);
        // short pulse with 8 pattern bits loaded, last bit after the pulse
        sendn(8'b011_000_11, 8);
        send_pulse(0);
        repeat (4) send(0);
        // short pulse in the middle of a pattern
        sendn(5'b011_10, 5);
        send_pulse(1);
        sendn(3'b110, 3);
        repeat (4) send(0);
        // short pulse just after release of reset, then a pattern
        send_pulse(0);
        send_pat(3'b100);
        repeat (3) send(1);

        // random: biased so that patterns / near misses / overlaps occur often
        for (int n = 0; n < 1500; n++) begin
            case ($urandom % 12)
                0, 1, 2: send_pat($urandom);
                3:       sendn({3'b011, 3'($urandom), 3'b110} ^ (9'd1 << ($urandom % 9)), 9);
                4:       sendn({3'b011, 3'($urandom), 3'b011, 3'($urandom), 3'b110}, 15);
                5:       sendn({3'b011, 3'b011, 3'b110, 3'b110}, 12);
                6:       if ($urandom % 6 == 0) send_pulse($urandom); else send($urandom);
                7:       if ($urandom % 10 == 0) reset_cycles(1 + $urandom % 2); else send($urandom);
                default: send($urandom);
            endcase
        end
        repeat (5) send(0);

        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_match;
        int errortime_match;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, a;
    logic match_ref, match_dut;

    stimulus_gen stim1 (.clk, .rst_n, .a);
    RefModule good1 (.clk(clk), .rst_n(rst_n), .a(a), .match(match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .a(a), .match(match_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { match_ref } === ( { match_ref } ^ { match_dut } ^ { match_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (match_ref !== (match_ref ^ match_dut ^ match_ref)) begin
            if (stats1.errors_match == 0) stats1.errortime_match = $time;
            stats1.errors_match++;
        end
        #1;
    end

    final begin
        if (stats1.errors_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", stats1.errors_match, stats1.errortime_match);
        else $display("Hint: Output '%s' has no mismatches.", "match");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
