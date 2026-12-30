`timescale 1 ps/1 ps
`default_nettype wire

// Stimulus: data is driven with nonblocking assignments right at the rising edge (the DUT
// samples it at the following rising edge). rst_n (async, active low) is only changed in
// the middle of a clock phase, never on a clock edge and never on a sampling instant.
// A reset is "armed" between two bits(): it is then executed together with the next bit, so
// every bit sent before it is sampled before the reset and the next bit is the first one
// sampled after the release. Groups of 6 bits are aligned to the release of rst_n.
module tb_stim (
    input            clk,
    output logic     rst_n,
    output logic     data
);
    localparam logic [5:0] PAT = 6'b011100;   // time order: MSB first

    int pend = 0, pa = 0, pd = 0, pn = 0;      // armed reset: 1 short pulse, 2 long reset, 3 release

    task automatic bit1(input logic b);
        if (pend == 2) begin
            @(posedge clk); data <= $urandom % 2;
            #pa rst_n = 1'b0;                                   // asserted mid-phase
            repeat (pn - 1) begin @(posedge clk); data <= $urandom % 2; end
            @(posedge clk); data <= b;                          // held over pn rising edges
            #pd rst_n = 1'b1;                                   // released mid-phase
        end else begin
            @(posedge clk); data <= b;
            if (pend == 1) begin #pa rst_n = 1'b0; #pd rst_n = 1'b1; end   // between two edges
            else if (pend == 3) begin #pd rst_n = 1'b1; end
        end
        pend = 0;
    endtask

    task automatic arm_short(input int a_, input int d_);            // a_ + d_ <= 8, never 4
        pend = 1; pa = a_; pd = d_;
    endtask
    task automatic arm_long(input int a_, input int n_, input int r_);
        pend = 2; pa = a_; pn = n_; pd = r_;
    endtask

    task automatic bits(input logic [31:0] v, input int n);   // v[n-1] first
        for (int i = n - 1; i >= 0; i--) bit1(v[i]);
    endtask

    task automatic rnd(input int n);
        repeat (n) bit1($urandom % 2);
    endtask

    // one biased-random group
    task automatic group_rnd();
        int k;
        k = $urandom % 100;
        if (k < 40)      bits(PAT, 6);                                   // matching group
        else if (k < 70) bits(PAT ^ (6'd1 << ($urandom % 6)), 6);        // one bit off
        else if (k < 80) bits(PAT ^ (6'd3 << ($urandom % 5)), 6);        // two adjacent bits off
        else             bits($urandom, 6);
    endtask

    int i, j, k;
    initial begin
        rst_n = 1'b1;           // before the first reset the outputs are don't care
        data  = 1'b0;
        #2 rst_n = 1'b0;        // asynchronous assertion between edges
        @(posedge clk); data <= $urandom % 2;
        pend = 3; pd = 3;       // released mid-phase after the next edge

        // ---------------- directed ----------------
        bits(PAT, 6);                                   // first group right after reset matches
        bits(PAT, 6); bits(PAT, 6);                     // back-to-back matching groups
        for (i = 0; i < 6; i++) begin                   // divergence in every position -> not_match
            bits(PAT ^ (6'd1 << i), 6);
            bits(PAT, 6);
        end
        bits(6'b111111, 6); bits(6'b000000, 6); bits(6'b100011, 6); bits(6'b011101, 6);
        bits(6'b111100, 6); bits(6'b011100, 6); bits(6'b011110, 6); bits(6'b001100, 6);
        // the pattern misaligned with the groups by 1..5 bits must never match
        for (i = 1; i < 6; i++) begin
            bits(PAT, 6);
            bits({6'b111111, PAT, 6'b111111} >> i, 12);   // {i ones, PAT, 6-i ones}
            bits({6'b000000, PAT, 6'b000000} >> i, 12);
            bits(PAT, 6);
        end
        // 011100011100... streams: only the aligned occurrences count
        bits({PAT, PAT}, 12); bits({4'b0111, PAT, 2'b00}, 12); bits(PAT, 6);
        // reset after k = 0..6 bits of a group (short pulse): groups re-align to the release
        for (i = 0; i < 7; i++) begin
            bits(PAT, i);
            arm_short(1 + (i % 2), 1);
            bits(PAT, 6); bits(PAT ^ 6'b000100, 6); bits(PAT, 6);
        end
        // after k bits of a non-matching group, then the remainder of a matching one
        for (i = 1; i < 6; i++) begin
            bits(PAT ^ 6'b100000, i);
            arm_short(2, 6);                              // spans the falling edge
            bits(PAT, 6 - i); bits(PAT, 6); bits(PAT, 6);
        end
        // reset held over several rising edges after k bits
        for (i = 0; i < 7; i++) begin
            bits(PAT, i);
            arm_long(2 + (i % 2), 1 + (i % 3), (i % 2) ? 2 : 7);
            bits(PAT, 6); bits(6'b010100, 6); bits(PAT, 6);
        end
        // reset while match / not_match is high (outputs must drop at once)
        bits(PAT, 6); arm_short(1, 2); bits(PAT, 6); bits(PAT, 6);
        bits(6'b111111, 6); arm_short(2, 6); bits(PAT, 6);
        bits(PAT, 6); arm_long(3, 2, 6); bits(PAT, 6); bits(PAT, 6);
        bits(6'b000000, 6); arm_long(1, 1, 3); bits(PAT, 6);
        bits(PAT, 6); arm_short(6, 2); bits(PAT, 6); bits(PAT, 6);
        bits(PAT, 6); arm_short(1, 1); bits(PAT, 5); arm_short(2, 1); bits(PAT, 6); // back-to-back resets

        // ---------------- biased random ----------------
        for (i = 0; i < 700; i++) begin
            group_rnd();
            j = $urandom % 100;
            if (j < 6) begin                                  // reset mid-group
                bits($urandom, 1 + $urandom % 5);
                k = $urandom % 3;
                if (k == 0)      arm_short(1 + $urandom % 2, 1);
                else if (k == 1) arm_short(6 + $urandom % 2, 1);
                else             arm_long(1 + $urandom % 3, 1 + $urandom % 3, 1 + $urandom % 3);
            end else if (j < 8) arm_short(1 + $urandom % 2, 1);   // reset at a group boundary
        end
        // ---------------- pure random ----------------
        for (i = 0; i < 1500; i++) begin
            bit1($urandom % 2);
            if (($urandom % 250) == 0) arm_short(1 + $urandom % 2, 1);
        end
        repeat (12) bit1($urandom % 2);
        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_match = 0, errortime_match = 0, errors_not_match = 0, errortime_not_match = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // rising edges at 5, 15, 25, ...

    logic rst_n, data;
    logic match_ref, match_dut, not_match_ref, not_match_dut;

    tb_stim stim1 (.clk(clk), .rst_n(rst_n), .data(data));

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data(data), .match(match_ref), .not_match(not_match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data(data), .match(match_dut), .not_match(not_match_dut));

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            samples++;
            if ({match_ref, not_match_ref} !== ({match_ref, not_match_ref} ^ {match_dut, not_match_dut} ^ {match_ref, not_match_ref})) begin
                if (errors == 0) errortime = $time;
                errors++;
            end
            if (match_ref !== (match_ref ^ match_dut ^ match_ref)) begin
                if (errors_match == 0) errortime_match = $time;
                errors_match++;
            end
            if (not_match_ref !== (not_match_ref ^ not_match_dut ^ not_match_ref)) begin
                if (errors_not_match == 0) errortime_not_match = $time;
                errors_not_match++;
            end
            #5;
        end
    end

    final begin
        if (errors_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", errors_match, errortime_match);
        else $display("Hint: Output '%s' has no mismatches.", "match");
        if (errors_not_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "not_match", errors_not_match, errortime_not_match);
        else $display("Hint: Output '%s' has no mismatches.", "not_match");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
