`timescale 1ns/1ps
// Testbench: iterative divider (timing-exact).
// Timeline relative to E0 (the clock edge that samples start_i=1 while idle):
//   ready_o rises after E34 (E2 for a zero divisor), provided start_i=1 at that edge, else result is discarded;
//   ready_o/result_o hold while start_i=1 and drop at the first edge sampling start_i=0.
// During an operation the stimulus randomly toggles start_i (must be ignored), scrambles the operands
// (the quotient/remainder signs must follow signed_div_i/opdata1_i/opdata2_i at E33), pulses annul_i in the
// calculation phase (E1..E32), and resets in the middle of operations.
// signed_div_i is kept constant from E0 to the end of the operation.
// Not exercised (prompt silent): annul_i together with the start edge, in the zero-divisor path or while the
// result is shown; start_i held 1 after an annul (the stimulus drops it); rst is applied in sync with clk and
// every compare is masked from the rst change until the next edge (neutral to sync/async reset).
module tb;
    reg         clk = 0;
    always #5 clk = ~clk;

    reg         rst, signed_div_i, start_i, annul_i;
    reg  [31:0] opdata1_i, opdata2_i;
    wire [63:0] r_res, d_res;
    wire        r_rdy, d_rdy;

    RefModule ref_i (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i),
                     .start_i(start_i), .annul_i(annul_i), .result_o(r_res), .ready_o(r_rdy));
    TopModule dut_i (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i),
                     .start_i(start_i), .annul_i(annul_i), .result_o(d_res), .ready_o(d_rdy));

    integer errors = 0, samples = 0;
    reg chk = 0, mask = 0;
    integer nready = 0;       // statistics: number of cycles ready_o was high in the reference
    initial begin
        #0.5;
        forever begin
            #1;
            if (chk && !mask) begin
                samples = samples + 1;
                if ({r_res, r_rdy} !== {d_res, d_rdy}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t signed=%b a=%h b=%h start=%b annul=%b rst=%b exp res=%h rdy=%b got res=%h rdy=%b",
                                 $time, signed_div_i, opdata1_i, opdata2_i, start_i, annul_i, rst, r_res, r_rdy, d_res, d_rdy);
                end
            end
        end
    end

    task step;
        begin
            @(posedge clk); #0.2; mask = 0; #1.8;
        end
    endtask

    task set_rst(input v);
        begin
            if (v !== rst) mask = 1;
            rst = v;
        end
    endtask

    // scramble operands; in signed mode the sign bits may be flipped arbitrarily
    task scramble;
        begin
            case ($urandom_range(0, 3))
                0: begin opdata1_i = $urandom; opdata2_i = $urandom; end
                1: begin opdata1_i[31] = $urandom; end
                2: begin opdata2_i[31] = $urandom; end
                default: begin opdata1_i = ~opdata1_i; opdata2_i = ~opdata2_i; end
            endcase
        end
    endtask

    // plain idle cycles (start low)
    task idle(input integer n);
        integer i;
        begin
            start_i = 0; annul_i = 0;
            for (i = 0; i < n; i = i + 1) begin
                if ($urandom_range(0, 3) == 0) begin scramble; signed_div_i = $urandom; end
                step;
            end
        end
    endtask

    // One complete operation.
    //   annul_at : 0 or edge index 1..32 at which annul_i is pulsed (then the op is abandoned; start dropped)
    //   discard  : start_i = 0 at the result edge
    //   hold     : extra cycles with start_i = 1 after the result is shown (only if !discard)
    //   gap      : idle cycles after the operation (0 = back-to-back)
    //   scr      : scramble operands during the operation
    task run_op(input sg, input [31:0] a, input [31:0] b, input integer annul_at, input discard,
                input integer hold, input integer gap, input scr);
        integer k, n;
        begin
            n = (b == 32'd0) ? 2 : 34;
            signed_div_i = sg; opdata1_i = a; opdata2_i = b; start_i = 1; annul_i = 0;
            step;                                    // E0
            begin : calc
                for (k = 1; k < n; k = k + 1) begin
                    start_i = ($urandom_range(0, 4) != 0);
                    if (scr) scramble;
                    annul_i = 0;
                    if (annul_at != 0 && k == annul_at && b != 0) begin
                        annul_i = 1;
                        step;
                        start_i = 0; annul_i = $urandom;   // the module is idle again
                        if (scr) scramble;
                        step;
                        annul_i = 0;
                        disable calc;
                    end else begin
                        step;
                    end
                end
                // edge E_n : result edge
                start_i = discard ? 1'b0 : 1'b1;
                annul_i = 0;
                if (scr) scramble;
                step;
                if (!discard) begin
                    for (k = 0; k < hold; k = k + 1) begin
                        if (scr) scramble;
                        start_i = 1;
                        step;
                    end
                    start_i = 0;                    // first edge sampling start_i = 0 -> idle
                    if (scr) scramble;
                    step;
                end
            end
            start_i = 0; annul_i = 0;
            idle(gap);
        end
    endtask

    // operation interrupted by a synchronous reset `after` edges after E0
    task run_reset(input sg, input [31:0] a, input [31:0] b, input integer after, input integer rlen, input startkeep);
        integer k;
        begin
            signed_div_i = sg; opdata1_i = a; opdata2_i = b; start_i = 1; annul_i = 0;
            step;                                    // E0
            for (k = 0; k < after; k = k + 1) step;  // start stays 1
            set_rst(1); start_i = startkeep;
            for (k = 0; k < rlen; k = k + 1) step;
            set_rst(0); start_i = 0;
            step; step;
        end
    endtask

    task rand_operands(output reg [31:0] a, output reg [31:0] b);
        reg [31:0] x, y;
        begin
            x = $urandom; y = $urandom;
            case ($urandom_range(0, 11))
                0: begin a = x;               b = y; end
                1: begin a = x & 32'hF;       b = y & 32'hF; end
                2: begin a = x;               b = y & 32'hFF; end
                3: begin a = x & 32'hFFFF;    b = y | 32'h8000_0000; end
                4: begin a = x;               b = {1'b0, y[30:0]} >> $urandom_range(0, 31); end
                5: begin a = x >> $urandom_range(0, 31); b = y >> $urandom_range(0, 31); end
                6: begin a = x;               b = x; end
                7: begin a = x;               b = ~x + 1; end
                8: begin a = (y & 32'hFF) * (x & 32'hFFFF) + (x & 32'h7); b = x & 32'hFFFF; end
                9: begin a = 32'h8000_0000;   b = {32{y[0]}} ^ (y & 32'h3); end
                10: begin a = {32{x[0]}} ^ (x & 32'h3); b = 32'h8000_0000 | (y & 32'h1); end
                default: begin a = x;         b = $urandom_range(0, 3); end
            endcase
            if ($urandom_range(0, 24) == 0) b = 0;
            if ($urandom_range(0, 24) == 0) a = 0;
        end
    endtask

    integer i, j, sgi;
    reg [31:0] ra, rb;
    reg [31:0] tab [0:15];
    initial begin
        rst = 1; signed_div_i = 0; start_i = 0; annul_i = 0; opdata1_i = 0; opdata2_i = 0;
        step; step; step;
        chk = 1;
        set_rst(1); step;
        set_rst(0); step; step;
        // ---------------- directed
        run_op(0, 32'd100, 32'd7, 0, 0, 3, 2, 0);
        run_op(0, 32'd7, 32'd100, 0, 0, 0, 0, 0);
        run_op(0, 32'd0, 32'd5, 0, 0, 1, 1, 0);
        run_op(0, 32'd5, 32'd0, 0, 0, 2, 1, 0);        // divide by zero
        run_op(1, 32'd5, 32'd0, 0, 0, 0, 0, 0);
        run_op(0, 32'd0, 32'd0, 0, 0, 1, 0, 0);
        run_op(0, 32'hFFFF_FFFF, 32'd1, 0, 0, 1, 1, 0);
        run_op(0, 32'hFFFF_FFFF, 32'hFFFF_FFFF, 0, 0, 1, 1, 0);
        run_op(0, 32'hFFFF_FFFF, 32'd2, 0, 0, 1, 1, 0);
        run_op(0, 32'h8000_0000, 32'd3, 0, 0, 1, 1, 0);
        run_op(0, 32'd1, 32'hFFFF_FFFF, 0, 0, 1, 1, 0);
        run_op(0, 32'hFFFF_FFFE, 32'hFFFF_FFFF, 0, 0, 1, 1, 0);
        run_op(0, 32'h8000_0000, 32'h8000_0000, 0, 0, 1, 1, 0);
        run_op(0, 32'hFFFF_FFFF, 32'h8000_0000, 0, 0, 1, 1, 0);
        run_op(0, 32'h1234_5678, 32'd1234, 0, 0, 1, 1, 0);
        run_op(1, -32'sd7, 32'd2, 0, 0, 1, 1, 0);
        run_op(1, 32'd7, -32'sd2, 0, 0, 1, 1, 0);
        run_op(1, -32'sd7, -32'sd2, 0, 0, 1, 1, 0);
        run_op(1, 32'd7, 32'd2, 0, 0, 1, 1, 0);
        run_op(1, 32'h8000_0000, 32'hFFFF_FFFF, 0, 0, 1, 1, 0);   // -2^31 / -1
        run_op(1, 32'h8000_0000, 32'd1, 0, 0, 1, 1, 0);
        run_op(1, 32'h8000_0000, 32'h8000_0000, 0, 0, 1, 1, 0);
        run_op(1, 32'd1, 32'h8000_0000, 0, 0, 1, 1, 0);
        run_op(1, 32'h7FFF_FFFF, 32'h8000_0000, 0, 0, 1, 1, 0);
        run_op(1, 32'h8000_0001, 32'hFFFF_FFFF, 0, 0, 1, 1, 0);
        run_op(1, 32'h0, -32'sd5, 0, 0, 1, 1, 0);
        run_op(1, -32'sd5, 32'h0, 0, 0, 1, 1, 0);
        run_op(1, 32'hFFFF_FFFF, 32'hFFFF_FFFF, 0, 0, 1, 1, 0);
        run_op(1, 32'hFFFF_FFFF, 32'd1, 0, 0, 1, 1, 0);
        run_op(1, -32'sd100, 32'd7, 0, 0, 1, 1, 0);
        run_op(1, 32'h8000_0000, 32'd2, 0, 0, 1, 1, 0);
        run_op(1, 32'h8000_0000, 32'h7FFF_FFFF, 0, 0, 1, 1, 0);
        run_op(1, 32'h7FFF_FFFF, 32'hFFFF_FFFF, 0, 0, 1, 1, 0);
        run_op(1, -32'sd2147483647, -32'sd2, 0, 0, 1, 1, 0);
        // small exhaustive in both modes
        for (sgi = 0; sgi < 2; sgi = sgi + 1)
            for (i = -9; i <= 9; i = i + 1)
                for (j = -9; j <= 9; j = j + 1) begin
                    if (sgi == 1 || (i >= 0 && j >= 0))
                        run_op(sgi[0], i, j, 0, 0, 0, 0, 0);
                end
        // discard / hold / annul / start-toggle directed
        run_op(0, 32'd1000, 32'd3, 0, 1, 0, 0, 0);     // discarded
        run_op(0, 32'd1000, 32'd3, 0, 1, 0, 3, 0);
        run_op(0, 32'd1000, 32'd0, 0, 1, 0, 0, 0);     // discarded, zero divisor
        run_op(0, 32'd1000, 32'd0, 0, 1, 0, 2, 0);
        run_op(0, 32'd1000, 32'd3, 0, 0, 5, 0, 0);
        for (i = 1; i <= 32; i = i + 1) begin
            run_op(i % 2, 32'd1000 + i, 32'd7, i, 0, 0, 1, 0);        // annul at each calculation edge
            run_op(i % 2, 32'd1000 + i, 32'd7, 0, 0, 0, 1, 0);        // a normal op afterwards
        end
        // resets at all points of an operation (non-zero divisor) and of a zero-divisor operation
        for (i = 0; i < 40; i = i + 1) begin
            run_reset(i[0], 32'd12345 + i, 32'd37, i, 1 + (i % 3), i[1]);
            run_op(i[0], 32'd999 + i, 32'd13, 0, 0, 0, 1, 0);
        end
        for (i = 0; i < 6; i = i + 1) begin
            run_reset(i[0], 32'd12345 + i, 32'd0, i, 1 + (i % 2), 1);
            run_op(1, -32'sd999, 32'd13, 0, 0, 0, 1, 0);
        end
        // ---------------- random
        for (i = 0; i < 700; i = i + 1) begin
            rand_operands(ra, rb);
            case ($urandom_range(0, 19))
                0, 1: run_op($urandom, ra, rb, 0, 1, 0, $urandom_range(0, 2), $urandom);                // discard
                2:    run_op($urandom, ra, rb, $urandom_range(1, 32), 0, 0, $urandom_range(0, 2), $urandom);
                3:    run_reset($urandom, ra, rb, $urandom_range(0, 38), $urandom_range(1, 3), $urandom);
                4:    idle($urandom_range(1, 5));
                default: run_op($urandom, ra, rb, 0, 0, $urandom_range(0, 4), $urandom_range(0, 3), $urandom_range(0, 1));
            endcase
        end
        idle(3);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #50000000; $display("TIMEOUT"); $finish; end
endmodule
