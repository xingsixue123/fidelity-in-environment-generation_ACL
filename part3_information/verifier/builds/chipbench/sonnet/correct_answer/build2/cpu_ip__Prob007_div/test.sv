`timescale 1ns/1ps
// Testbench for the 32-bit shift/subtract divider.
// Timeline per cycle (relative to posedge clk): +2 sample A, +3 stimulus update, +7 sample B.
// Reset kind is not stated in the prompt: reset is only asserted at stimulus time, held across >= 1 clock
// edge, and sample B of the cycle in which reset is asserted is masked (works for sync and async reset).
// E0 = edge sampling start_i=1 while idle; ready_o rises after E34 (E2 for divisor 0).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg         rst = 1'b0;
    reg         signed_div_i = 1'b0;
    reg  [31:0] opdata1_i = 32'd0;
    reg  [31:0] opdata2_i = 32'd1;
    reg         start_i = 1'b0;
    reg         annul_i = 1'b0;
    wire [63:0] result_ref, result_dut;
    wire        ready_ref, ready_dut;

    RefModule ref_i (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i),
                     .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i),
                     .result_o(result_ref), .ready_o(ready_ref));
    TopModule dut_i (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i),
                     .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i),
                     .result_o(result_dut), .ready_o(ready_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;
    reg     maskB   = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
                samples = samples + 1;
                if ({result_ref, ready_ref} !== {result_dut, ready_dut}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t ready ref=%b dut=%b result ref=%h dut=%h", $time,
                                 ready_ref, ready_dut, result_ref, result_dut);
                end
            end
        end
    endtask

    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; if (maskB) maskB = 1'b0; else check; end

    // ---------------- deterministic PRNG ----------------
    reg [31:0] seed = 32'h2545F491;
    function [31:0] rnd;
        input integer dummy;
        begin
            seed = seed ^ (seed << 13);
            seed = seed ^ (seed >> 17);
            seed = seed ^ (seed << 5);
            rnd  = seed;
        end
    endfunction

    function [31:0] rnd_val;
        input integer dummy;
        reg [31:0] r;
        reg [31:0] v;
        begin
            r = rnd(0);
            case (r[3:0])
                4'd0:  v = 32'd0;
                4'd1:  v = 32'd1;
                4'd2:  v = 32'hFFFFFFFF;
                4'd3:  v = 32'h80000000;
                4'd4:  v = 32'h7FFFFFFF;
                4'd5:  v = rnd(0) & 32'hF;
                4'd6:  v = rnd(0) & 32'hFF;
                4'd7:  v = 32'd1 << (rnd(0) & 32'd31);
                4'd8:  v = 32'd0 - (rnd(0) & 32'hF);
                4'd9:  v = rnd(0) & 32'hFFFF;
                4'd10: v = 32'd0 - (rnd(0) & 32'hFFFF);
                4'd11: v = (rnd(0) & 32'hFFFF) | 32'h80000000;
                default: v = rnd(0);
            endcase
            rnd_val = v;
        end
    endfunction

    task automatic tick;
        begin
            @(posedge clk);
            #3;
        end
    endtask

    // One division transaction. Entry/exit: just after a stimulus update (+3), start_i = 0, annul_i = 0, rst = 0.
    //   hold_n   : extra edges with start_i held high after ready_o rose
    //   discard  : start_i = 0 at the edge where the result would appear
    //   annul_k  : 1..33 -> annul_i=1 (and start_i=0) at edge E_k (only used with divisor != 0); 0 = none
    //   chg_k    : 1..L-1 -> operands/signed flag randomised before edge E_k ; 0 = none
    //   rst_k    : 1..L-1 -> reset asserted before E_k ; 99 -> reset while result is held ; 0 = none
    //   hchg     : change operands while the result is held (first hold edge)
    //   gap      : idle edges (start_i = 0) after the transaction
    task automatic run_op(input [31:0] a, input [31:0] b, input s, input integer hold_n,
                          input integer discard, input integer annul_k, input integer chg_k,
                          input integer rst_k, input integer hchg, input integer gap);
        integer L, k, j;
        reg     aborted;
        reg [31:0] nb;
        begin
            L = (b == 32'd0) ? 2 : 34;
            aborted = 1'b0;
            opdata1_i = a; opdata2_i = b; signed_div_i = s; start_i = 1'b1; annul_i = 1'b0;
            tick;                                            // E0
            for (k = 1; k <= L - 1 && !aborted; k = k + 1) begin
                if (k == chg_k) begin
                    opdata1_i    = rnd_val(0);
                    nb           = rnd_val(0);
                    opdata2_i    = (nb == 32'd0) ? 32'd5 : nb;
                    signed_div_i = rnd(0) & 1;
                end
                if (k == annul_k) begin annul_i = 1'b1; start_i = 1'b0; end
                if (k == rst_k)   begin rst = 1'b1; maskB = 1'b1; end
                tick;                                        // E_k
                if (k == annul_k) begin annul_i = 1'b0; aborted = 1'b1; end
                if (k == rst_k) begin
                    if (rnd(0) & 1) tick;                    // reset held for a second edge
                    rst = 1'b0; start_i = 1'b0; aborted = 1'b1;
                end
            end
            if (!aborted) begin
                if (discard != 0) start_i = 1'b0;
                tick;                                        // E_L : ready_o rises (unless discarded)
                if (discard == 0) begin
                    for (j = 0; j < hold_n; j = j + 1) begin
                        if (j == 0 && hchg != 0) begin
                            opdata1_i = rnd_val(0); opdata2_i = rnd_val(0); signed_div_i = rnd(0) & 1;
                        end
                        tick;
                    end
                    if (rst_k == 99) begin
                        rst = 1'b1; maskB = 1'b1; tick;
                        rst = 1'b0; start_i = 1'b0;
                    end else begin
                        start_i = 1'b0;
                        tick;                                // first edge that samples start_i = 0
                    end
                end
            end
            start_i = 1'b0;
            repeat (gap) tick;
        end
    endtask

    integer i, k, n;
    reg [31:0] ra, rb;
    reg        rs;
    reg [31:0] rr;

    initial begin
        // ---- power-up reset (2 edges) ----
        rst = 1'b1; start_i = 1'b0; annul_i = 1'b0;
        tick;
        chk_en = 1'b1;
        tick;
        rst = 1'b0;
        tick; tick;

        // ---- directed unsigned ----
        run_op(32'd100, 32'd7, 0, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'd7, 32'd100, 0, 1, 0, 0, 0, 0, 0, 1);
        run_op(32'd0, 32'd5, 0, 0, 0, 0, 0, 0, 0, 0);
        run_op(32'd5, 32'd0, 0, 0, 0, 0, 0, 0, 0, 0);
        run_op(32'd0, 32'd0, 0, 2, 0, 0, 0, 0, 0, 1);
        run_op(32'hFFFFFFFF, 32'd1, 0, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'hFFFFFFFF, 32'hFFFFFFFF, 0, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'hFFFFFFFF, 32'd2, 0, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'h80000000, 32'd3, 0, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'd1, 32'hFFFFFFFF, 0, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'h12345678, 32'h9abcdef0, 0, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'h9abcdef0, 32'h12345678, 0, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'h80000000, 32'h80000000, 0, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'hFFFFFFFF, 32'h80000000, 0, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'hFFFFFFFE, 32'h7FFFFFFF, 0, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'd1000000, 32'd1000, 0, 0, 0, 0, 0, 0, 0, 1);
        // ---- directed signed ----
        run_op(-32'sd7, 32'd2, 1, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'd7, -32'sd2, 1, 0, 0, 0, 0, 0, 0, 1);
        run_op(-32'sd7, -32'sd2, 1, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'd7, 32'd2, 1, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'h80000000, 32'hFFFFFFFF, 1, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'h80000000, 32'd1, 1, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'h80000000, 32'h80000000, 1, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'h80000000, 32'd2, 1, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'h80000000, 32'd3, 1, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'h7FFFFFFF, 32'hFFFFFFFF, 1, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'h7FFFFFFF, 32'h80000000, 1, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'hFFFFFFFF, 32'hFFFFFFFF, 1, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'hFFFFFFFF, 32'd1, 1, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'd0, 32'hFFFFFFFB, 1, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'hFFFFFFFB, 32'd0, 1, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'h80000000, 32'd0, 1, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'd5, 32'd0, 1, 0, 0, 0, 0, 0, 0, 1);
        run_op(-32'sd100, 32'd7, 1, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'd100, -32'sd7, 1, 0, 0, 0, 0, 0, 0, 1);
        run_op(-32'sd100, -32'sd7, 1, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'd3, 32'd100, 1, 0, 0, 0, 0, 0, 0, 1);
        run_op(-32'sd3, 32'd100, 1, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'h7FFFFFFF, 32'h7FFFFFFF, 1, 0, 0, 0, 0, 0, 0, 1);
        // same operands with the signed flag the other way round
        run_op(-32'sd7, 32'd2, 0, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'h80000000, 32'hFFFFFFFF, 0, 0, 0, 0, 0, 0, 0, 1);
        run_op(32'hFFFFFFF0, 32'd3, 0, 0, 0, 0, 0, 0, 0, 1);

        // ---- result hold, longer hold, operand changes while the result is held ----
        run_op(32'd1234567, 32'd89, 0, 5, 0, 0, 0, 0, 0, 1);
        run_op(-32'sd1234567, 32'd89, 1, 6, 0, 0, 0, 0, 1, 1);
        run_op(32'd77, 32'd0, 0, 4, 0, 0, 0, 0, 1, 1);
        run_op(32'd99999, 32'd13, 0, 1, 0, 0, 0, 0, 1, 0);
        // back to back (no idle edge between the edge sampling start_i=0 and the next start)
        run_op(32'd50, 32'd4, 0, 0, 0, 0, 0, 0, 0, 0);
        run_op(32'd51, 32'd4, 1, 0, 0, 0, 0, 0, 0, 0);
        run_op(32'd52, 32'd4, 0, 3, 0, 0, 0, 0, 0, 0);
        run_op(32'd53, 32'd0, 0, 0, 0, 0, 0, 0, 0, 0);
        run_op(32'd54, 32'd4, 0, 0, 0, 0, 0, 0, 0, 3);

        // ---- start dropped before the result appears (discarded) ----
        run_op(32'd100, 32'd7, 0, 0, 1, 0, 0, 0, 0, 3);
        run_op(32'd100, 32'd7, 0, 0, 1, 0, 0, 0, 0, 0);       // next start right after the discard edge
        run_op(32'd100, 32'd7, 0, 0, 0, 0, 0, 0, 0, 40);      // discarded op must not leave stale ready
        run_op(32'd100, 32'd0, 0, 0, 1, 0, 0, 0, 0, 3);
        run_op(32'd100, 32'd0, 0, 0, 1, 0, 0, 0, 0, 0);
        run_op(32'd9, 32'd0, 0, 2, 0, 0, 0, 0, 0, 1);
        run_op(-32'sd100, 32'd7, 1, 0, 1, 0, 0, 0, 0, 40);

        // ---- annul at every cycle of the calculation (divisor != 0) ----
        for (k = 1; k <= 33; k = k + 1) begin
            run_op(32'd1000 + k, 32'd7, k & 1, 0, 0, k, 0, 0, 0, ((k % 4) == 0) ? 40 : 1);
        end
        for (k = 1; k <= 33; k = k + 4) begin
            run_op(32'hFFFFF000 + k, 32'd13, 1, 0, 0, k, 0, 0, 0, 0);   // next start immediately after annul
            run_op(32'd4321, 32'd21, 0, 1, 0, 0, 0, 0, 0, 1);          // ... and it completes correctly
        end

        // ---- reset in the middle of calculations / while the result is held ----
        for (k = 1; k <= 33; k = k + 2) begin
            run_op(32'd5000 + k, 32'd9, 0, 0, 0, 0, 0, k, 0, ((k % 6) == 1) ? 40 : 2);
        end
        run_op(32'd5000, 32'd0, 0, 0, 0, 0, 0, 1, 0, 40);
        run_op(32'd6000, 32'd9, 0, 3, 0, 0, 0, 99, 0, 40);
        run_op(32'd6000, 32'd0, 0, 3, 0, 0, 0, 99, 0, 3);
        // start_i high while rst is high: reset wins, the division starts after reset is released
        rst = 1'b1; maskB = 1'b1; opdata1_i = 32'd1000; opdata2_i = 32'd33; signed_div_i = 1'b0; start_i = 1'b1;
        tick; tick;
        rst = 1'b0;
        for (i = 0; i < 38; i = i + 1) tick;
        start_i = 1'b0; tick; tick;
        // annul while idle / ready_o low (no start): nothing happens
        annul_i = 1'b1; tick; tick; annul_i = 1'b0; tick;
        run_op(32'd77, 32'd7, 0, 1, 0, 0, 0, 0, 0, 2);

        // ---- operands / signed flag changing during the calculation (signs follow the live inputs at the edge before ready) ----
        run_op(-32'sd1000, 32'd7, 1, 0, 0, 0, 33, 0, 0, 1);
        run_op(-32'sd1000, 32'd7, 1, 0, 0, 0, 20, 0, 0, 1);
        run_op(32'd1000, -32'sd7, 1, 0, 0, 0, 33, 0, 0, 1);
        run_op(32'd1000, 32'd7, 1, 0, 0, 0, 33, 0, 0, 1);
        run_op(32'd1000, 32'd7, 1, 0, 0, 0, 5, 0, 0, 1);
        run_op(32'd1000, 32'd7, 0, 0, 0, 0, 1, 0, 0, 1);
        for (k = 1; k <= 33; k = k + 3)
            run_op(rnd_val(0), (rnd_val(0) | 32'd1), rnd(0) & 1, 1, 0, 0, k, 0, 0, 1);
        // chg in zero-divisor path is not used (zero-divisor result is 0 independent of the live inputs anyway)

        // ---- random transactions ----
        for (n = 0; n < 400; n = n + 1) begin
            ra = rnd_val(0);
            rb = rnd_val(0);
            rs = rnd(0) & 1;
            rr = rnd(0);
            // rr bits select the scenario
            if (rr[7:0] < 8'd26)
                // annul (needs a non-zero divisor)
                run_op(ra, (rb == 32'd0) ? 32'd3 : rb, rs, 0, 0, 1 + ((rr >> 8) % 33), 0, 0, 0, rr[19:16] % 4);
            else if (rr[7:0] < 8'd52)
                run_op(ra, rb, rs, rr[9:8], 1, 0, 0, 0, 0, rr[19:16] % 4);                          // discarded
            else if (rr[7:0] < 8'd64)
                run_op(ra, (rb == 32'd0) ? 32'd9 : rb, rs, rr[9:8], 0, 0, 1 + ((rr >> 8) % 33), 0, 0, rr[19:16] % 4);
            else if (rr[7:0] < 8'd70)
                run_op(ra, (rb == 32'd0) ? 32'd9 : rb, rs, rr[9:8], 0, 0, 0, 1 + ((rr >> 8) % 33), 0, rr[19:16] % 4);
            else if (rr[7:0] < 8'd74)
                run_op(ra, rb, rs, 1 + rr[9:8], 0, 0, 0, 99, 0, rr[19:16] % 4);
            else
                run_op(ra, rb, rs, rr[9:8] - 1, 0, 0, 0, 0, rr[10], rr[19:16] % 4);
        end

        repeat (5) tick;
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
