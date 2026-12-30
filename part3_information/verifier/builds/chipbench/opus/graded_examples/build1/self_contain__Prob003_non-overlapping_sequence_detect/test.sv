`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst_n,
    output logic data
);
    localparam [5:0] PAT = 6'b011100;

    bit rel = 1'b0;   // release reset together with the next driven bit

    // drive one bit (valid from this posedge until the next one); a pending
    // reset release happens at the same edge, so this bit is the first one
    // received after reset
    task send(input bit b);
        @(posedge clk) data <= b;
        if (rel) begin rst_n <= 1'b1; rel = 1'b0; end
    endtask

    // drive the n low bits of v, MSB first
    task sendn(input [31:0] v, input int n);
        for (int i = n - 1; i >= 0; i--) send(v[i]);
    endtask

    // drive bit b and apply a short asynchronous reset pulse in the middle of
    // that cycle (no clock edge while rst_n is low)
    task send_pulse(input bit b);
        @(posedge clk) data <= b;
        if (rel) begin rst_n <= 1'b1; rel = 1'b0; end
        #2 rst_n <= 1'b0;
        #5 rst_n <= 1'b1;
    endtask

    // reset asserted at the next edge and held over n rising edges; released
    // by the next send
    task reset_cycles(input int n);
        @(posedge clk) rst_n <= 1'b0; data <= $urandom;
        repeat (n - 1) @(posedge clk) data <= $urandom;
        rel = 1'b1;
    endtask

    initial begin
        rst_n <= 1'b0; data <= 1'b0;
        @(posedge clk) data <= $urandom;
        rel = 1'b1;

        // groups: match, match (back-to-back), then a mismatch at every position
        sendn(PAT, 6);
        sendn(PAT, 6);
        for (int i = 5; i >= 0; i--) begin
            sendn(PAT ^ (6'd1 << i), 6);
            sendn(PAT, 6);
        end
        // first bit wrong but the rest of the group (and the next group) look like the pattern
        sendn(6'b111100, 6);
        sendn(PAT, 6);
        sendn(6'b101110, 6);
        sendn(6'b011100, 6);
        // pattern straddling group boundaries must not match
        sendn(6'b000011, 6);
        sendn(6'b100000, 6);
        sendn(6'b001110, 6);
        sendn(6'b000000, 6);
        sendn(6'b111111, 6);
        sendn(12'b011100_011100, 12);

        // reset held over edges in the middle of a group: group restarts
        sendn(PAT[5:3], 3);
        reset_cycles(2);
        sendn(PAT, 6);
        sendn(PAT, 6);
        // reset right when a group completes (output pulse must be suppressed)
        sendn(PAT, 6);
        @(posedge clk) rst_n <= 1'b0; data <= 1'b0;
        rel = 1'b1;
        sendn(PAT, 6);
        sendn(PAT, 6);
        // short asynchronous pulses: mid-group (sync-reset designs keep the old alignment)
        sendn(PAT[5:2], 4);
        send_pulse(0);
        sendn(PAT[4:0], 5);
        sendn(PAT, 6);
        sendn(6'b110011, 6);
        // short pulse during the cycle where a group-complete pulse is shown
        sendn(PAT, 6);
        send_pulse(0);
        sendn(PAT[4:0], 5);
        sendn(6'b100011, 6);
        sendn(PAT, 6);

        // random groups biased toward the pattern / near misses, random alignment breaks
        for (int n = 0; n < 1200; n++) begin
            case ($urandom % 10)
                0, 1, 2: sendn(PAT, 6);
                3, 4:    sendn(PAT ^ (6'd1 << ($urandom % 6)), 6);
                5:       sendn($urandom, 6);
                6:       if ($urandom % 4 == 0) send_pulse($urandom); else send($urandom);
                7:       if ($urandom % 6 == 0) reset_cycles(1 + $urandom % 2); else send($urandom);
                default: send($urandom);
            endcase
        end
        sendn(PAT, 6);
        repeat (3) send(0);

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
        int errors_not_match;
        int errortime_not_match;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, data;
    logic match_ref, match_dut, not_match_ref, not_match_dut;

    stimulus_gen stim1 (.clk, .rst_n, .data);
    RefModule good1 (.clk(clk), .rst_n(rst_n), .data(data), .match(match_ref), .not_match(not_match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data(data), .match(match_dut), .not_match(not_match_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { match_ref, not_match_ref } === ( { match_ref, not_match_ref } ^ { match_dut, not_match_dut } ^ { match_ref, not_match_ref } ) );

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
        if (not_match_ref !== (not_match_ref ^ not_match_dut ^ not_match_ref)) begin
            if (stats1.errors_not_match == 0) stats1.errortime_not_match = $time;
            stats1.errors_not_match++;
        end
        #1;
    end

    final begin
        if (stats1.errors_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", stats1.errors_match, stats1.errortime_match);
        else $display("Hint: Output '%s' has no mismatches.", "match");
        if (stats1.errors_not_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "not_match", stats1.errors_not_match, stats1.errortime_not_match);
        else $display("Hint: Output '%s' has no mismatches.", "not_match");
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
