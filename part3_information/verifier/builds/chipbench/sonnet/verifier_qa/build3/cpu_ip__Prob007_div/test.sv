`timescale 1ns/1ps

// Testbench for the shift/subtract divider.
//  * clk rising edges at 5,15,25.. ns; stimulus applied 1 ns after a rising edge.
//  * result_o / ready_o compared at +0.5, +2, +5.5, +9.5 ns after every rising edge (reference X bits match anything).
//  * reset is applied only at start-up (rst high from 1 ns for 3 edges).
//  * annul_i is only ever raised while a (non-zero divisor) division is running; operands / signed_div_i /
//    start_i change during computations in the random section.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg         rst;
    reg         signed_div_i;
    reg  [31:0] opdata1_i, opdata2_i;
    reg         start_i, annul_i;
    wire [63:0] result_ref, result_dut;
    wire        ready_ref, ready_dut;

    RefModule ref_i (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i),
                     .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i),
                     .result_o(result_ref), .ready_o(ready_ref));
    TopModule dut_i (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i),
                     .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i),
                     .result_o(result_dut), .ready_o(ready_dut));

    integer errors = 0, samples = 0, err_res = 0, err_rdy = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        logic [255:0] m;
        m = (256'd1 << w) - 256'd1;
        if ((^(r & m)) !== 1'bx) begin
            bad_bits = (((r ^ d) & m) !== 256'd0);         // fast path: no X in the reference
        end else begin
            bad_bits = 1'b0;
            for (int i = 0; i < w; i++)
                if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
        end
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(result_ref, result_dut, 64)) begin e = 1'b1; err_res++; end
        if (bad_bits(ready_ref,  ready_dut,   1)) begin e = 1'b1; err_rdy++; end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    // ---------------------------------------------------------------- stimulus helpers
    task automatic cycle(input s, input sg, input [31:0] a, input [31:0] b, input an);
        start_i = s; signed_div_i = sg; opdata1_i = a; opdata2_i = b; annul_i = an;
        @(posedge clk); #1;
    endtask

    function automatic [31:0] special(input int k);
        case (k % 16)
            0:  special = 32'h00000000;
            1:  special = 32'h00000001;
            2:  special = 32'h00000002;
            3:  special = 32'h00000007;
            4:  special = 32'h7FFFFFFF;
            5:  special = 32'h80000000;
            6:  special = 32'h80000001;
            7:  special = 32'hFFFFFFFF;
            8:  special = 32'hFFFFFFFE;
            9:  special = 32'h00010000;
            10: special = 32'h0000FFFF;
            11: special = 32'hC0000000;
            12: special = 32'hE0000000;
            13: special = 32'h12345678;
            14: special = 32'hDEADBEEF;
            default: special = 32'h0000002A;
        endcase
    endfunction

    // random operand with a mix of distributions
    function automatic [31:0] rnd_op();
        int k;
        k = $urandom % 12;
        case (k)
            0:  rnd_op = 32'd0;
            1:  rnd_op = 32'd1;
            2:  rnd_op = $urandom % 16;
            3:  rnd_op = 32'hFFFFFFFF - ($urandom % 8);
            4:  rnd_op = 32'h80000000 + ($urandom % 4) - 2;
            5:  rnd_op = 32'h1 << ($urandom % 32);
            6:  rnd_op = $urandom & 32'h0000FFFF;
            7:  rnd_op = $urandom | 32'h80000000;
            8:  rnd_op = $urandom & 32'h7FFFFFFF;
            9:  rnd_op = ($urandom & 32'h000000FF) | 32'hFFFFFF00;
            default: rnd_op = $urandom;
        endcase
    endfunction

    task automatic idle(input int n);
        repeat (n) cycle(1'b0, $urandom, rnd_op(), rnd_op(), 1'b0);
    endtask

    // full division: E0 start, E1..E32 steps (operands optionally scrambled), E33 gets (sg33,a33,b33),
    // E34 result edge with start=1, then nhold more edges with start=1, then start low for 2 edges.
    task automatic div_full(input sg, input [31:0] a, input [31:0] b,
                            input sg33, input [31:0] a33, input [31:0] b33,
                            input bit mid_rand, input int nhold);
        cycle(1'b1, sg, a, b, 1'b0);                                   // E0
        repeat (32)                                                     // E1..E32
            if (mid_rand) cycle(1'b1, $urandom, rnd_op(), rnd_op(), 1'b0);
            else          cycle(1'b1, sg, a, b, 1'b0);
        cycle(1'b1, sg33, a33, b33, 1'b0);                              // E33
        cycle(1'b1, $urandom, rnd_op(), rnd_op(), 1'b0);                // E34
        repeat (nhold) cycle(1'b1, $urandom, rnd_op(), rnd_op(), 1'b0);
        cycle(1'b0, sg, a, b, 1'b0);
        cycle(1'b0, sg, a, b, 1'b0);
    endtask

    // simple division with constant operands
    task automatic div_simple(input sg, input [31:0] a, input [31:0] b);
        div_full(sg, a, b, sg, a, b, 1'b0, 2);
    endtask

    // start dropped at edge E<drop_at> (start high at E0..E<drop_at-1>), then idle for a few edges
    task automatic div_drop(input sg, input [31:0] a, input [31:0] b, input int drop_at, input int idle_n);
        cycle(1'b1, sg, a, b, 1'b0);
        for (int k = 1; k < drop_at; k++) cycle(1'b1, sg, a, b, 1'b0);
        repeat (idle_n) cycle(1'b0, sg, a, b, 1'b0);
    endtask

    // annul raised at E<annul_at> (1..33); afterwards either start stays high (immediate restart with new
    // operands) or start drops and the unit idles
    task automatic div_annul(input sg, input [31:0] a, input [31:0] b, input int annul_at, input bit keep_start,
                             input [31:0] a2, input [31:0] b2);
        cycle(1'b1, sg, a, b, 1'b0);
        for (int k = 1; k < annul_at; k++) cycle(1'b1, sg, a, b, 1'b0);
        cycle(keep_start, sg, a, b, 1'b1);                              // annul edge
        if (keep_start) begin
            // next edge restarts (start still high) with new operands
            cycle(1'b1, ~sg, a2, b2, 1'b0);
            repeat (36) cycle(1'b1, ~sg, a2, b2, 1'b0);
            repeat (2) cycle(1'b0, sg, a, b, 1'b0);
        end else begin
            repeat (3) cycle(1'b0, sg, a, b, 1'b0);
        end
    endtask

    // ---------------------------------------------------------------- stimulus
    integer i, j, n;
    reg [1:0] st;

    initial begin
        #1;                                  // inputs first driven at 1 ns (all always-blocks are waiting)
        rst = 1'b1; start_i = 1'b0; annul_i = 1'b0; signed_div_i = 1'b0; opdata1_i = 32'd0; opdata2_i = 32'd0;
        repeat (3) @(posedge clk);
        #1 rst = 1'b0;
        idle(3);

        // ---- basic values, unsigned and signed
        div_simple(1'b0, 32'd100, 32'd7);
        div_simple(1'b0, 32'd7, 32'd100);
        div_simple(1'b1, 32'd100, 32'd7);
        div_simple(1'b1, -32'sd100, 32'd7);
        div_simple(1'b1, 32'd100, -32'sd7);
        div_simple(1'b1, -32'sd100, -32'sd7);
        div_simple(1'b0, 32'hFFFFFFFF, 32'h00000001);
        div_simple(1'b1, 32'h80000000, 32'hFFFFFFFF);
        div_simple(1'b1, 32'h80000000, 32'h00000001);
        div_simple(1'b0, 32'hC0000000, 32'hE0000000);
        div_simple(1'b0, 32'h0, 32'h0);
        div_simple(1'b1, 32'h0, 32'h0);
        div_simple(1'b1, 32'hFFFFFFF9, 32'h0);
        div_simple(1'b0, 32'hFFFFFFF9, 32'h0);

        // ---- all pairs of special values, unsigned and signed
        for (i = 0; i < 16; i = i + 1)
            for (j = 0; j < 16; j = j + 1) begin
                div_full(1'b0, special(i), special(j), 1'b0, special(i), special(j), 1'b0, (i + j) % 3);
                div_full(1'b1, special(i), special(j), 1'b1, special(i), special(j), 1'b0, (i * j) % 3);
            end

        // ---- result signs use the values at the edge before ready_o rises (E33)
        //      (magnitudes / zero check still use the start edge)
        div_full(1'b1, 32'd100, 32'd7, 1'b1, -32'sd100, 32'd7,   1'b0, 2);   // op1 becomes negative at E33
        div_full(1'b1, -32'sd100, 32'd7, 1'b1, 32'd100, 32'd7,   1'b0, 2);
        div_full(1'b1, 32'd100, 32'd7, 1'b1, 32'd100, -32'sd7,   1'b0, 2);   // op2 becomes negative at E33
        div_full(1'b1, 32'd100, -32'sd7, 1'b1, 32'd100, 32'd7,   1'b0, 2);
        div_full(1'b1, -32'sd100, -32'sd7, 1'b1, 32'd100, 32'd7, 1'b0, 2);
        div_full(1'b1, -32'sd100, -32'sd7, 1'b0, -32'sd100, -32'sd7, 1'b0, 2); // signed_div_i drops at E33
        div_full(1'b1, -32'sd100, 32'd7,  1'b0, 32'd100, 32'd7,  1'b0, 2);
        div_full(1'b0, 32'd100, 32'd7, 1'b1, -32'sd100, 32'd7,   1'b0, 2);   // signed_div_i rises at E33
        div_full(1'b0, 32'd100, 32'd7, 1'b1, 32'd100, -32'sd7,   1'b0, 2);
        div_full(1'b0, 32'd100, 32'd7, 1'b1, -32'sd100, -32'sd7, 1'b0, 2);
        div_full(1'b0, 32'd1000, 32'd33, 1'b0, 32'h80000000, 32'h80000000, 1'b0, 2);
        div_full(1'b1, 32'd1000, 32'd33, 1'b1, 32'h80000000, 32'h80000000, 1'b0, 2);
        div_full(1'b1, 32'd1000, 32'd33, 1'b1, 32'h12345678, 32'h0,        1'b0, 2); // divisor zero at E33 only
        div_full(1'b1, 32'd1000, 32'd33, 1'b1, 32'h0, 32'h0,               1'b0, 2);
        // zero divisor at start, operand non-zero later
        div_full(1'b1, 32'd1000, 32'd0,  1'b1, 32'd1000, 32'd5, 1'b0, 2);
        div_full(1'b1, 32'd1000, 32'd0,  1'b1, 32'd1000, 32'd5, 1'b1, 2);
        // unsigned start with remainder bit 31 set, signed_div_i rising at E33: remainder sign is reading
        // dependent, the reference leaves the remainder X there (only quotient / ready_o are graded)
        div_full(1'b0, 32'hC0000000, 32'hE0000000, 1'b1, 32'hC0000000, 32'hE0000000, 1'b0, 2);
        div_full(1'b0, 32'h40000000, 32'hE0000000, 1'b1, 32'h40000000, 32'hE0000000, 1'b0, 2);
        div_full(1'b0, 32'hC0000000, 32'hE0000000, 1'b1, 32'h40000000, 32'h60000000, 1'b0, 2);
        // operands scrambled during the whole computation
        for (i = 0; i < 40; i = i + 1)
            div_full($urandom, rnd_op(), rnd_op(), $urandom, rnd_op(), rnd_op(), 1'b1, $urandom % 4);
        for (i = 0; i < 40; i = i + 1)
            div_full($urandom, rnd_op(), rnd_op(), $urandom, rnd_op(), rnd_op(), 1'b0, $urandom % 4);

        // ---- start_i dropping at every position of a computation, for non-zero and zero divisors
        for (n = 1; n <= 40; n = n + 1) begin
            div_drop(1'b0, 32'd12345, 32'd67, n, 3);
            div_drop(1'b1, -32'sd12345, 32'd67, n, 2);
            div_drop(1'b1, 32'h80000000, 32'hFFFFFFFF, n, 2);
        end
        for (n = 1; n <= 6; n = n + 1) begin
            div_drop(1'b0, 32'd12345, 32'd0, n, 3);
            div_drop(1'b1, -32'sd12345, 32'd0, n, 3);
        end
        // start low for exactly one cycle then high again (back to back)
        for (n = 0; n < 6; n = n + 1) begin
            cycle(1'b1, 1'b0, 32'd50 + n, 32'd5, 1'b0);
            repeat (33 + n) cycle(1'b1, 1'b0, 32'd50 + n, 32'd5, 1'b0);
            cycle(1'b0, 1'b0, 32'd50, 32'd5, 1'b0);
        end
        idle(3);
        // start dropped mid-computation and raised again before the result edge: ignored while dividing
        for (n = 2; n < 36; n = n + 3) begin
            cycle(1'b1, 1'b1, -32'sd9999, 32'd13, 1'b0);
            repeat (n) cycle(1'b1, 1'b1, -32'sd9999, 32'd13, 1'b0);
            cycle(1'b0, 1'b0, 32'd77, 32'd3, 1'b0);
            repeat (40 - n) cycle(1'b1, 1'b0, 32'd77, 32'd3, 1'b0);
            repeat (2) cycle(1'b0, 1'b0, 32'd77, 32'd3, 1'b0);
        end
        // start pulse of a single cycle
        for (n = 0; n < 4; n = n + 1) begin
            cycle(1'b1, 1'b0, 32'd5000, 32'd77, 1'b0);
            idle(40);
        end

        // ---- annul at every position of a computation, restart immediately or after idling
        for (n = 1; n <= 33; n = n + 1) begin
            div_annul(1'b0, 32'd1000003, 32'd17, n, 1'b1, 32'd2024, 32'd11);
            div_annul(1'b1, -32'sd1000003, 32'd17, n, 1'b0, 32'd2024, 32'd11);
            div_annul(1'b1, 32'h80000000, 32'hFFFFFFFF, n, 1'b1, -32'sd2024, 32'd0);
            div_annul(1'b0, 32'd12, 32'd5, n, 1'b0, 32'd2024, 32'd11);
        end
        idle(3);

        // ---- random section: operands, signed_div_i and start_i change during computations,
        //      annul_i only while a division is running
        for (i = 0; i < 40000; i = i + 1) begin
            st = ref_i.state;
            case (st)
                2'd0: begin // idle
                    cycle(($urandom % 100) < 55, $urandom, rnd_op(), rnd_op(), 1'b0);
                end
                2'd2: begin // dividing
                    if (($urandom % 100) < 4)
                        cycle(($urandom % 100) < 70, $urandom, rnd_op(), rnd_op(), 1'b1);
                    else if (($urandom % 100) < 35)
                        cycle(($urandom % 100) < 94, $urandom, rnd_op(), rnd_op(), 1'b0);
                    else
                        cycle(($urandom % 100) < 94, signed_div_i, opdata1_i, opdata2_i, 1'b0);
                end
                default: begin // divide-by-zero wait / result held
                    if (($urandom % 100) < 35)
                        cycle(($urandom % 100) < 88, $urandom, rnd_op(), rnd_op(), 1'b0);
                    else
                        cycle(($urandom % 100) < 88, signed_div_i, opdata1_i, opdata2_i, 1'b0);
                end
            endcase
        end
        // a final clean division
        idle(2);
        div_simple(1'b1, -32'sd1234567, 32'd89);
        idle(3);
        $finish;
    end

    final begin
        if (err_res) $display("Hint: Output 'result_o' has %0d mismatching samples.", err_res);
        else         $display("Hint: Output 'result_o' has no mismatches.");
        if (err_rdy) $display("Hint: Output 'ready_o' has %0d mismatching samples.", err_rdy);
        else         $display("Hint: Output 'ready_o' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #20000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
