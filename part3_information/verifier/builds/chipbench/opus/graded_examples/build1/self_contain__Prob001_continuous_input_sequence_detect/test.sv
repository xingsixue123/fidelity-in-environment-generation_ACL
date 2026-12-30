`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst_n,
    output logic a
);
    localparam [7:0] PAT = 8'b0111_0001;

    // drive one bit (valid from this posedge until the next one)
    task send(input bit b);
        @(posedge clk) a <= b;
    endtask

    // drive 8 bits, MSB first (time order of the pattern)
    task send8(input [7:0] v);
        for (int i = 7; i >= 0; i--) send(v[i]);
    endtask

    // drive the n low bits of v, MSB first
    task sendn(input [31:0] v, input int n);
        for (int i = n - 1; i >= 0; i--) send(v[i]);
    endtask

    // drive bit b and apply a short asynchronous reset pulse in the middle of
    // that cycle (no clock edge while rst_n is low)
    task send_pulse(input bit b);
        @(posedge clk) a <= b;
        #2 rst_n <= 1'b0;
        #5 rst_n <= 1'b1;
    endtask

    // synchronous-looking reset held over n rising edges
    task reset_cycles(input int n);
        @(posedge clk) rst_n <= 1'b0; a <= $urandom;
        repeat (n) @(posedge clk) a <= $urandom;
        rst_n <= 1'b1;
    endtask

    initial begin
        rst_n <= 1'b0; a <= 1'b0;
        repeat (2) @(posedge clk) a <= $urandom;
        rst_n <= 1'b1; a <= 1'b0;

        // idle, then a single occurrence of the pattern
        repeat (3) send(0);
        send8(PAT);
        repeat (4) send(0);
        // pattern preceded by ones / followed by the overlapping tail "110001"
        repeat (3) send(1);
        send8(PAT);
        sendn(6'b110001, 6);
        repeat (3) send(1);
        // back-to-back patterns
        send8(PAT); send8(PAT); send8(PAT);
        repeat (3) send(0);
        // all single-bit near misses
        for (int i = 0; i < 8; i++) begin
            send8(PAT ^ (8'd1 << i));
            repeat (2) send(i[0]);
        end
        // all ones / all zeros
        repeat (10) send(1);
        repeat (10) send(0);

        // reset held over clock edges with 7 pattern bits loaded: last bit after
        // reset must not complete the pattern
        sendn(PAT[7:1], 7);
        reset_cycles(2);
        send(1); repeat (4) send(0);
        // reset asserted at the edge where match rises
        send8(PAT); send(0);
        @(posedge clk) rst_n <= 1'b0;
        @(posedge clk) rst_n <= 1'b1; a <= 1'b0;
        repeat (3) send(0);

        // short asynchronous pulse right after the pattern is fully shifted in
        send8(PAT);
        send_pulse(0);
        repeat (4) send(0);
        // short asynchronous pulse in the middle of a pattern
        sendn(PAT[7:4], 4);
        send_pulse(0);
        sendn(PAT[3:0], 4);
        repeat (4) send(0);
        // short pulse with partial pattern, then the rest arrives -> must not match
        sendn(PAT[7:1], 7);
        send_pulse(1);
        repeat (6) send(0);
        // short pulse while match is high: match must be 0 once rst_n is released
        send8(PAT); send(0);
        send_pulse(0);
        repeat (3) send(0);
        // short pulse right after reset release, followed by a full pattern
        send_pulse(0);
        send8(PAT);
        repeat (3) send(0);

        // random: biased so that the pattern occurs often
        for (int n = 0; n < 1500; n++) begin
            case ($urandom % 10)
                0, 1:    send8(PAT);
                2:       send8(PAT ^ (8'd1 << ($urandom % 8)));
                3:       sendn(6'b110001, 6);
                4:       if ($urandom % 8 == 0) send_pulse($urandom); else send($urandom);
                5:       if ($urandom % 10 == 0) reset_cycles(1 + $urandom % 2); else send($urandom);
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
