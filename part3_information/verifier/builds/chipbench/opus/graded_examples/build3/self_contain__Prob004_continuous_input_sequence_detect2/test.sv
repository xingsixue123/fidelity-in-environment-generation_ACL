`timescale 1 ps/1 ps
`default_nettype wire

// Stimulus: data/data_valid are driven with nonblocking assignments right at the rising edge
// (the DUT samples them at the following rising edge). rst_n is only changed in the middle of
// a clock phase. The prompt does not say whether the reset is synchronous or asynchronous, so
// every reset is held over at least one rising edge (both styles behave the same); match must
// be 0 whenever rst_n is low (checked also between the assertion and the next edge).
// A reset is "armed" between two cycles and executed together with the next cycle, so every
// input sent before it is sampled before the reset and the next one is the first after release.
module tb_stim (
    input            clk,
    output logic     rst_n,
    output logic     data,
    output logic     data_valid
);
    localparam logic [3:0] PAT = 4'b0110;   // time order: MSB first

    int pend = 0, pa = 0, pd = 0, pn = 0;   // armed reset: 2 = reset over pn edges, 3 = release
    int gap_pct = 0;                        // probability of invalid cycles before a valid bit

    task automatic cyc(input logic d, input logic v);
        if (pend == 2) begin
            @(posedge clk); data <= $urandom % 2; data_valid <= $urandom % 2;
            #pa rst_n = 1'b0;                                   // asserted mid-phase
            repeat (pn - 1) begin @(posedge clk); data <= $urandom % 2; data_valid <= $urandom % 2; end
            @(posedge clk); data <= d; data_valid <= v;         // held over pn rising edges
            #pd rst_n = 1'b1;                                   // released mid-phase
        end else begin
            @(posedge clk); data <= d; data_valid <= v;
            if (pend == 3) begin #pd rst_n = 1'b1; end
        end
        pend = 0;
    endtask

    task automatic arm_long(input int a_, input int n_, input int r_);   // n_ >= 1
        pend = 2; pa = a_; pn = n_; pd = r_;
    endtask

    task automatic gap(input int n);                 // invalid cycles with random data
        repeat (n) cyc($urandom % 2, 1'b0);
    endtask
    task automatic gapd(input int n, input logic d); // invalid cycles with given data
        repeat (n) cyc(d, 1'b0);
    endtask

    task automatic vbit(input logic d);
        if (gap_pct != 0 && ($urandom % 100) < gap_pct) gap(1 + $urandom % 3);
        cyc(d, 1'b1);
    endtask

    task automatic vbits(input logic [31:0] v, input int n);   // v[n-1] first
        for (int i = n - 1; i >= 0; i--) vbit(v[i]);
    endtask

    task automatic vrnd(input int n);
        repeat (n) vbit($urandom % 2);
    endtask

    // one chunk of biased-random traffic
    task automatic chunk();
        int k;
        k = $urandom % 100;
        if (k < 35)      vbits(PAT, 4);
        else if (k < 42) vbits(8'b0110_0110, 8);                       // back-to-back
        else if (k < 50) vbits(7'b0110_110, 7);                        // overlap must not count
        else if (k < 70) vbits(PAT ^ (4'd1 << ($urandom % 4)), 4);     // near miss
        else if (k < 80) vbits(PAT >> (1 + $urandom % 3), 3);          // partial
        else             vrnd(1 + $urandom % 5);
    endtask

    int i, j, g;
    initial begin
        rst_n = 1'b1;           // before the first reset the output is don't care
        data = 1'b0; data_valid = 1'b0;
        #2 rst_n = 1'b0;
        @(posedge clk); data <= $urandom % 2; data_valid <= $urandom % 2;
        pend = 3; pd = 3;       // released mid-phase after the next edge

        // ---------------- directed (all valid) ----------------
        vbits(PAT, 4); vbits(4'b1111, 4);                               // right after reset
        vbits(PAT, 4); vbits(PAT, 4); vbits(PAT, 4); vbits(2'b11, 2);   // back to back
        vbits(7'b0110110, 7); vbits(4'b1111, 4);                        // overlapping: only 1 match
        vbits(10'b0110110110, 10); vbits(4'b1111, 4);
        vbits(5'b00110, 5); vbits(6'b000110, 6); vbits(6'b010110, 6); vbits(7'b0110_111, 7);
        vbits(8'b0111_0110, 8); vbits(6'b011_011, 6); vbits(6'b01_0110, 6); vbits(4'b1111, 4);
        for (i = 0; i < 4; i++) begin                                   // near misses in every bit
            vbits(PAT ^ (4'd1 << i), 4); vbits(4'b1111, 4);
        end
        vbits(8'b0110_0010, 8); vbits(8'b0110_1110, 8); vbits(4'b1111, 4);
        // after a detection: 0 (fresh start), 1 (no overlap reuse)
        vbits(PAT, 4); vbits(4'b0110, 4); vbits(PAT, 4); vbits(3'b110, 3); vbits(4'b1111, 4);

        // ---------------- data_valid gaps in every position ----------------
        for (i = 0; i <= 4; i++) begin
            for (g = 1; g <= 3; g++) begin
                for (j = 0; j < 2; j++) begin
                    vbits(4'b1111, 4);
                    vbits(PAT >> (4 - i), i);        // first i bits
                    gapd(g, j[0]);                   // invalid data (0 or 1) must be ignored
                    vbits(PAT, 4 - i);               // remaining bits
                    vbits(3'b110, 3);                // after a gap in the match cycle: restart
                    vbits(PAT, 4);
                end
            end
        end
        // gap exactly in the match cycle followed by different continuations
        vbits(PAT, 4); gapd(1, 0); vbits(3'b110, 3); vbits(4'b1111, 4);
        vbits(PAT, 4); gapd(1, 1); vbits(3'b110, 3); vbits(4'b1111, 4);
        vbits(PAT, 4); gapd(1, 0); vbits(PAT, 4); vbits(4'b1111, 4);
        vbits(PAT, 4); gapd(2, 0); vbits(4'b1110, 4); vbits(4'b1111, 4);
        vbits(PAT, 4); gapd(1, 0); vbits(1'b0, 1); gapd(1, 0); vbits(3'b110, 3); vbits(4'b1111, 4);
        // every bit separated by gaps
        for (i = 3; i >= 0; i--) begin gapd(1, ~PAT[i]); vbits(PAT[i], 1); end
        gapd(1, 1); gapd(1, 0); vbits(4'b1111, 4);
        // long gap inside the pattern
        vbits(3'b011, 3); gap(20); vbits(1'b0, 1); vbits(4'b1111, 4);

        // ---------------- resets ----------------
        for (i = 0; i <= 4; i++) begin                                   // reset after i bits
            vbits(4'b1111, 4);
            vbits(PAT >> (4 - i), i);
            arm_long(1 + (i % 3), 1 + (i % 2), (i % 2) ? 3 : 7);
            vbits(PAT, 4 - i);                                           // must not complete
            vbits(4'b1111, 4);
            vbits(PAT >> (4 - i), i);
            arm_long(2, 2, 6);
            vbits(PAT, 4);                                               // full pattern after reset
        end
        vbits(PAT, 4); arm_long(2, 1, 3); vbits(4'b0110, 4);           // reset while match is high
        vbits(PAT, 4); arm_long(7, 3, 2); vbits(3'b110, 3); vbits(4'b1111, 4);
        vbits(3'b011, 3); gapd(1, 0); arm_long(3, 1, 6); vbits(1'b0, 1); vbits(4'b1111, 4);

        // ---------------- biased random ----------------
        for (i = 0; i < 900; i++) begin
            gap_pct = (i < 300) ? 0 : (i < 600) ? 25 : 60;
            chunk();
            if (($urandom % 100) < 3) arm_long(1 + $urandom % 3, 1 + $urandom % 3, 1 + $urandom % 3);
            else if (($urandom % 100) < 10) gap(1 + $urandom % 2);
        end
        gap_pct = 0;
        // ---------------- pure random ----------------
        for (i = 0; i < 1500; i++) begin
            cyc($urandom % 2, ($urandom % 4) != 0);
            if (($urandom % 300) == 0) arm_long(1 + $urandom % 3, 1 + $urandom % 2, 6 + $urandom % 3);
        end
        repeat (10) cyc($urandom % 2, 1'b1);
        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, errors_match = 0, errortime_match = 0, samples = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // rising edges at 5, 15, 25, ...

    logic rst_n, data, data_valid;
    logic match_ref, match_dut;

    tb_stim stim1 (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid));

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_dut));

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            samples++;
            if (match_ref !== (match_ref ^ match_dut ^ match_ref)) begin
                if (errors_match == 0) errortime_match = $time;
                errors_match++;
                if (errors == 0) errortime = $time;
                errors++;
            end
            #5;
        end
    end

    final begin
        if (errors_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", errors_match, errortime_match);
        else $display("Hint: Output '%s' has no mismatches.", "match");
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
