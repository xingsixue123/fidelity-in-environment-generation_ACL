`timescale 1 ps/1 ps
`default_nettype wire

// Stimulus: a is driven with nonblocking assignments right at the rising edge (the DUT
// samples it at the following rising edge). rst_n (async, active low) is only changed in
// the middle of a clock phase, never on a clock edge and never on a sampling instant.
// A reset is "armed" between two bits(): it is then executed together with the next bit, so
// every bit sent before it is sampled before the reset and the next bit is the first one
// sampled after the release.
module tb_stim (
    input            clk,
    output logic     rst_n,
    output logic     a
);
    int pend = 0, pa = 0, pd = 0, pn = 0;        // armed reset: 1 short pulse, 2 long reset, 3 release

    task automatic bit1(input logic b);
        if (pend == 2) begin
            @(posedge clk); a <= $urandom % 2;
            #pa rst_n = 1'b0;                                   // asserted mid-phase
            repeat (pn - 1) begin @(posedge clk); a <= $urandom % 2; end
            @(posedge clk); a <= b;                             // held over pn rising edges
            #pd rst_n = 1'b1;                                   // released mid-phase
        end else begin
            @(posedge clk); a <= b;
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

    // pattern 011 mmm 110 with the given middle bits
    task automatic pat(input logic [2:0] m);
        bits({3'b011, m, 3'b110}, 9);
    endtask

    // one chunk of biased-random traffic
    task automatic chunk();
        int k, p;
        logic [8:0] v;
        k = $urandom % 100;
        if (k < 30)       pat($urandom % 8);                                    // full pattern
        else if (k < 40) begin                                                  // overlapping pair
            p = $urandom % 4;
            case (p)
                0: bits(12'b011011110110, 12);
                1: bits({7'b011_0_011, 1'b1, 1'b0, 1'($urandom), 3'b110}, 13);
                2: bits({3'b011, 2'($urandom), 4'b0110, 2'($urandom), 3'b110}, 14);
                default: bits({3'b011, 3'($urandom), 5'b11011, 3'($urandom), 3'b110}, 17);
            endcase
        end
        else if (k < 60) begin                                                  // near miss (fixed bit flipped)
            p = $urandom % 6; v = {3'b011, 3'($urandom), 3'b110};
            v = v ^ (9'd1 << ((p < 3) ? p : p + 3)); bits(v, 9);
        end
        else if (k < 70)  bits({3'b011, 3'($urandom)}, 6);                      // front half only
        else if (k < 75)  bits({3'b011, 2'($urandom), 3'b110}, 8);              // middle one bit short
        else if (k < 80)  bits({3'b011, 4'($urandom), 3'b110}, 10);             // middle one bit long
        else              rnd(1 + $urandom % 6);
    endtask

    int i, j, k;
    initial begin
        rst_n = 1'b1;           // before the first reset the output is don't care
        a     = 1'b0;
        #2 rst_n = 1'b0;        // asynchronous assertion between edges
        @(posedge clk); a <= $urandom % 2;
        pend = 3; pd = 3;       // released mid-phase after the next edge

        // ---------------- directed ----------------
        pat(3'b101); rnd(2);                                                     // right after reset
        bits(9'h1FF, 9);
        for (i = 0; i < 8; i++) begin pat(i); bits(3'b111, 3); end              // every middle value
        for (i = 0; i < 8; i++) pat(7 - i);                                      // back to back
        bits(9'h1FF, 9);
        bits(5'b10101, 5); pat(3'b101); bits(4'b1011, 4);                        // noise around
        bits(9'h000, 9);
        bits(12'b011011110110, 12); bits(9'h1FF, 9);                             // overlap at distance 3
        bits(13'b0110011101110, 13); bits(9'h1FF, 9);                            // overlap at distance 4
        bits(14'b01110011010110, 14); bits(9'h1FF, 9);                           // overlap at distance 5
        bits(17'b01110111011011110, 17); bits(9'h1FF, 9);                        // overlap at distance 8
        for (i = 0; i < 9; i++) begin                                            // near misses, every bit
            bits(9'h1FF, 9); bits({3'b011, 3'(i), 3'b110} ^ (9'd1 << i), 9);
            bits(9'h000, 9); bits({3'b011, 3'(7 - i), 3'b110} ^ (9'd1 << i), 9);
        end
        bits(9'h1FF, 9);
        bits({3'b111, 3'b010, 3'b110}, 9); bits({3'b001, 3'b010, 3'b110}, 9);  // front-half variants
        bits({3'b010, 3'b010, 3'b110}, 9); bits({3'b011, 3'b010, 3'b111}, 9);
        bits({3'b011, 3'b010, 3'b100}, 9); bits({3'b011, 3'b010, 3'b010}, 9);
        bits(9'h1FF, 9);
        bits({3'b011, 2'b10, 3'b110}, 8); bits({3'b011, 4'b1001, 3'b110}, 10);  // wrong lengths
        bits(9'h1FF, 9);
        // pattern split by a short asynchronous reset pulse after i bits -> must not match
        for (i = 1; i < 9; i++) begin
            bits(9'h1FF, 9);
            bits({3'b011, 3'(i), 3'b110} >> (9 - i), i);
            arm_short(1 + (i % 2), 1);
            bits({3'b011, 3'(i), 3'b110}, 9 - i);
            rnd(3);
        end
        // same with the pulse spanning the falling edge
        for (i = 1; i < 9; i++) begin
            bits(9'h1FF, 9);
            bits({3'b011, 3'(i), 3'b110} >> (9 - i), i);
            arm_short(2, 6);
            bits({3'b011, 3'(i), 3'b110}, 9 - i);
            rnd(3);
        end
        // pattern split by a long reset (held over edges)
        for (i = 1; i < 9; i++) begin
            bits(9'h1FF, 9);
            bits({3'b011, 3'(i), 3'b110} >> (9 - i), i);
            arm_long(2 + (i % 2), 1 + (i % 3), (i % 2) ? 2 : 7);
            bits({3'b011, 3'(i), 3'b110}, 9 - i);
            rnd(3);
        end
        // reset 0/1/2 cycles after the pattern completed (match is high in the 2nd)
        bits(9'h1FF, 9); pat(3'b000); arm_short(1, 2); rnd(4);
        bits(9'h1FF, 9); pat(3'b011); bit1(0); arm_short(1, 2); rnd(4);
        bits(9'h1FF, 9); pat(3'b111); bit1(1); bit1(0); arm_short(1, 2); rnd(4);  // short pulse while match high
        bits(9'h1FF, 9); pat(3'b110); bit1(0); bit1(0); arm_short(2, 6); rnd(4);  // pulse spanning falling edge
        bits(9'h1FF, 9); pat(3'b100); bit1(1); bit1(1); arm_short(6, 2); rnd(4);  // late pulse
        bits(9'h1FF, 9); pat(3'b010); bit1(1); bit1(0); arm_long(3, 2, 6); rnd(9); // long reset
        // full pattern right after reset; only 8 bits after reset (leading 0 from the cleared register)
        bits(9'h1FF, 9); arm_short(2, 1); pat(3'b001); rnd(3);
        bits(9'h1FF, 9); arm_short(2, 1); bits(8'b11_101_110, 8); rnd(3);
        bits(9'h1FF, 9); arm_long(2, 2, 3); bits(8'b11_000_110, 8); rnd(3);
        bits(9'h1FF, 9);

        // ---------------- biased random ----------------
        for (i = 0; i < 700; i++) begin
            chunk();
            j = $urandom % 100;
            if (j < 7) begin
                k = $urandom % 3;
                if (k == 0)      arm_short(1 + $urandom % 2, 1);
                else if (k == 1) arm_short(6 + $urandom % 2, 1);
                else             arm_long(1 + $urandom % 3, 1 + $urandom % 3, 1 + $urandom % 3);
            end
        end
        // ---------------- pure random ----------------
        for (i = 0; i < 1500; i++) begin
            bit1($urandom % 2);
            if (($urandom % 200) == 0) arm_short(1 + $urandom % 2, 1);
        end
        repeat (10) bit1($urandom % 2);
        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, errors_match = 0, errortime_match = 0, samples = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // rising edges at 5, 15, 25, ...

    logic rst_n, a;
    logic match_ref, match_dut;

    tb_stim stim1 (.clk(clk), .rst_n(rst_n), .a(a));

    RefModule good1 (.clk(clk), .rst_n(rst_n), .a(a), .match(match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .a(a), .match(match_dut));

    // The prompt does not say what the shift register holds after reset. The reference clears
    // it to 0, so "11xxx110" as the first 8 bits after reset completes the pattern with a
    // leading 0 that was never applied to a. That single case is don't care (a design that only
    // counts bits applied after reset is accepted as well); every other output is compared.
    int   nshift = 0;
    logic amb = 1'b0;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin nshift <= 0; amb <= 1'b0; end
        else begin
            amb <= (nshift == 8);
            if (nshift < 9) nshift <= nshift + 1;
        end
    end
    wire dc_match = amb && (match_ref === 1'b1);

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            samples++;
            if (!dc_match && (match_ref !== (match_ref ^ match_dut ^ match_ref))) begin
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
