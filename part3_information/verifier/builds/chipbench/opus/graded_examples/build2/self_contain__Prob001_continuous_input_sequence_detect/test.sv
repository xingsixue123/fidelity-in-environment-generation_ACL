`timescale 1 ps/1 ps

// Sequence detector 0111_0001 with registered match (1 extra cycle latency).
// Clock period 10 (posedges at 5,15,...); inputs change right after posedges;
// outputs are compared at every negedge and 1 unit before every posedge (race free).
// Reset tests: initial reset, long resets asserted mid-cycle (between a negedge and
// the next posedge) and short asynchronous rst_n pulses that contain no clock edge.
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, a;
    wire  match_ref, match_dut;

    int errors = 0, errortime = 0, samples = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .a(a), .match(match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .a(a), .match(match_dut));

    // rst_win: between an asynchronous rst_n assertion and the next posedge clk the
    // value of match is not checked (match may be cleared at that clock edge).
    logic rst_win = 0;
    always @(negedge rst_n) rst_win = 1;
    always @(posedge clk) rst_win <= 0;

    task automatic check();
        if (!rst_win) begin
            samples++;
            if (match_ref !== (match_ref ^ match_dut ^ match_ref)) begin
                if (errors == 0) errortime = $time;
                errors++;
            end
        end
    endtask

    // samples at every negedge and 1 time unit before every posedge
    always @(negedge clk) begin
        check();
        #4 check();
    end

    localparam [7:0] PAT = 8'b0111_0001;

    task automatic bitin(input logic v);
        @(posedge clk) a <= v;
    endtask

    task automatic pattern_in(input [7:0] p);
        for (int i = 7; i >= 0; i--) bitin(p[i]);
    endtask

    // long reset asserted between a negedge and the next posedge
    task automatic long_reset(input int cycles);
        @(negedge clk); #2 rst_n = 0;
        repeat (cycles) @(posedge clk);
        a <= $urandom;
        @(negedge clk); #2 rst_n = 1;
    endtask

    // short reset pulse that contains no clock edge
    task automatic pulse_reset();
        @(negedge clk); #1 rst_n = 0; #2 rst_n = 1;
    endtask

    initial begin
        rst_n = 0; a = 0;
        repeat (3) @(posedge clk);
        rst_n <= 1;
        // directed: single pattern, then idle zeros
        pattern_in(PAT);
        repeat (4) bitin(0);
        // back-to-back pattern occurrences and overlap-like sequences
        pattern_in(PAT); pattern_in(PAT); pattern_in(PAT);
        bitin(1); bitin(1);
        pattern_in(PAT); pattern_in(8'b0111_0111); pattern_in(8'b0001_0111); bitin(0); bitin(0); bitin(0); bitin(1);
        repeat (3) bitin(1);
        // near misses (single bit flips of the pattern)
        for (int k = 0; k < 8; k++) begin
            pattern_in(PAT ^ (8'b1 << k));
            bitin(1);
        end
        // reset while match is high
        pattern_in(PAT);
        @(posedge clk) a <= 0;
        long_reset(2);
        repeat (3) bitin(1);
        // partial pattern, short asynchronous reset pulse, then the final bit:
        // a correct (asynchronously cleared) shift register must not match
        for (int i = 7; i >= 1; i--) bitin(PAT[i]);
        pulse_reset();
        bitin(PAT[0]);
        repeat (4) bitin(0);
        // pulse right when the pattern has just been completed
        pattern_in(PAT);
        pulse_reset();
        repeat (4) bitin(0);
        // pulse after the 8th bit was registered (match pending)
        pattern_in(PAT);
        @(posedge clk) a <= 0;
        pulse_reset();
        repeat (4) bitin(1);
        // random traffic with injected patterns and occasional resets
        for (int n = 0; n < 400; n++) begin
            int r;
            r = $urandom_range(0, 99);
            if (r < 30) pattern_in(PAT);
            else if (r < 33) long_reset($urandom_range(1, 3));
            else if (r < 36) begin
                for (int i = 7; i >= 8 - $urandom_range(1, 7); i--) bitin(PAT[i]);
                pulse_reset();
            end
            else repeat ($urandom_range(1, 12)) bitin($urandom);
        end
        repeat (3) bitin(0);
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
