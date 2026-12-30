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
    localparam logic [7:0] PAT = 8'b0111_0001;   // time order: MSB first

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

    // one chunk of biased-random traffic (frequent matches / near misses / overlaps)
    task automatic chunk();
        int k, p;
        logic [7:0] v;
        k = $urandom % 100;
        if (k < 35)       bits(PAT, 8);                                              // full pattern
        else if (k < 45)  bits({PAT, PAT[5:0]}, 14);                                 // overlapping repetition
        else if (k < 65)  begin p = $urandom % 8; v = PAT ^ (8'd1 << p); bits(v, 8); end  // near miss
        else if (k < 80)  begin p = 1 + $urandom % 7; bits(PAT >> (8 - p), p); end         // prefix only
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
        bits(7'b1110001, 7); rnd(3);              // a_tem cleared to 0 -> leading 0 already present
        bits(8'hFF, 8);
        bits(PAT, 8); bits(8'hFF, 8);             // exact pattern followed by noise
        bits(5'b10110, 5); bits(PAT, 8); bits(3'b101, 3);   // preceded/followed by noise
        bits(8'hFF, 8);
        bits({PAT, PAT[5:0]}, 14); bits(8'hFF, 8);                 // overlapping repetition
        bits({PAT, PAT[5:0], PAT[5:0], PAT[5:0]}, 26); rnd(4);     // repeated overlap chain
        bits(8'hFF, 8);
        bits(PAT, 8); bits(PAT, 8); bits(PAT, 8); bits(8'hFF, 8);  // back to back
        for (i = 0; i < 8; i++) begin                              // near misses, every bit position
            bits(8'hFF, 8); bits(PAT ^ (8'd1 << i), 8);
        end
        for (i = 0; i < 8; i++) begin                              // near misses inside noise
            bits(8'h00, 8); bits(PAT ^ (8'd1 << i), 8); bits(PAT, 8);
        end
        bits(8'hFF, 8);
        bits(8'b1111_0001, 8); bits(8'b0011_0001, 8); bits(8'b0111_0011, 8); bits(8'b1000_1110, 8);
        bits(8'hFF, 8);
        // pattern split by a short asynchronous reset pulse after i bits -> must not match
        for (i = 1; i < 8; i++) begin
            bits(8'hFF, 8);
            bits(PAT >> (8 - i), i);
            arm_short(1 + (i % 2), 1);
            bits(PAT, 8 - i);   // remaining (low) bits of the pattern
            rnd(3);
        end
        // same with the pulse spanning the falling edge
        for (i = 1; i < 8; i++) begin
            bits(8'hFF, 8);
            bits(PAT >> (8 - i), i);
            arm_short(2, 6);
            bits(PAT, 8 - i);
            rnd(3);
        end
        // pattern split by a long reset (held over edges)
        for (i = 1; i < 8; i++) begin
            bits(8'hFF, 8);
            bits(PAT >> (8 - i), i);
            arm_long(2 + (i % 2), 1 + (i % 3), (i % 2) ? 2 : 7);
            bits(PAT, 8 - i);
            rnd(3);
        end
        // reset after the full pattern: in the cycle a_tem == PAT, and in the cycle match is high
        bits(8'hFF, 8); bits(PAT, 8); arm_short(1, 2); rnd(4);
        bits(8'hFF, 8); bits(PAT, 8); bit1(1); arm_short(1, 2); rnd(4);   // short pulse while match high
        bits(8'hFF, 8); bits(PAT, 8); bit1(0); arm_short(2, 6); rnd(4);   // pulse spanning the falling edge
        bits(8'hFF, 8); bits(PAT, 8); bit1(0); arm_short(6, 2); rnd(4);   // late pulse
        bits(8'hFF, 8); bits(PAT, 8); bit1(1); arm_long(3, 2, 6);         // long reset while match high
        bits(7'b1110001, 7); rnd(4);                                       // restart from cleared a_tem
        bits(8'hFF, 8); arm_short(1, 1); bits(7'b1110001, 7); rnd(4);
        bits(8'hFF, 8); arm_long(1, 3, 7); bits(7'b1110001, 7); rnd(4);
        bits(8'hFF, 8);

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

    // Window between the asynchronous assertion of rst_n and the next clk rising edge (or the
    // release of rst_n, whichever comes first): match is not compared there (the official
    // environment accepts designs whose match register is cleared at the next edge).
    logic dc_match = 1'b0;
    always @(negedge rst_n) dc_match = 1'b1;
    always @(posedge clk or posedge rst_n) dc_match = 1'b0;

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
