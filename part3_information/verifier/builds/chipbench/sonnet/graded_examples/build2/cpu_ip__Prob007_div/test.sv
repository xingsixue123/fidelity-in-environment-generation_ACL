`timescale 1ns/1ps
// Testbench for the divider. Inputs change 1 ns after a posedge; outputs of RefModule and TopModule are compared
// 4 ns and 9 ns after every posedge (with !==).
//
// Stimulus restrictions (places where the prompt leaves behaviour open, or the graded examples disagree):
//  * start_i is 0 on the edge before every start edge; after a start edge start_i stays 1 until ready_o (or is 0 from some
//    edge until the discard edge, never re-asserted while busy).
//  * operands/signed_div_i stay stable from the start edge up to (and including) the edge before ready_o rises; they are
//    randomised from the ready edge on (the result must not depend on them any more).
//  * annul_i is only applied during the calculation (edges 1..33, non-zero divisor), never together with start_i in idle,
//    never on the edge ready_o would rise nor while ready_o = 1, nor during a divide by zero.
//  * the assertion of rst is applied 1 ns after an edge; the registered outputs are not compared in that very cycle
//    (so synchronous and asynchronous reset implementations are both accepted).
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg         rst = 1;
    reg         signed_div_i = 0;
    reg  [31:0] opdata1_i = 0, opdata2_i = 0;
    reg         start_i = 0, annul_i = 0;
    wire [63:0] result_ref, result_dut;
    wire        ready_ref, ready_dut;

    RefModule ref_i (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i),
                     .start_i(start_i), .annul_i(annul_i), .result_o(result_ref), .ready_o(ready_ref));
    TopModule dut_i (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i),
                     .start_i(start_i), .annul_i(annul_i), .result_o(result_dut), .ready_o(ready_dut));

    integer errors = 0, samples = 0;
    reg started = 0;
    reg rst_rise = 0;
    always @(posedge clk) begin started <= 1; rst_rise <= 0; end

    task automatic check(input integer tag);
        begin
            if (started && !rst_rise) begin
                samples = samples + 1;
                if (result_ref !== result_dut || ready_ref !== ready_dut) begin
                    errors = errors + 1;
                    if (errors <= 5)
                        $display("MISMATCH t=%0t tag=%0d result ref=%h dut=%h ready ref=%b dut=%b", $time, tag,
                                 result_ref, result_dut, ready_ref, ready_dut);
                end
            end
        end
    endtask

    always @(posedge clk) begin
        #4 check(1);
        #5 check(2);
    end

    // ------------------------------------------------------------------ stimulus helpers
    task automatic step; begin @(posedge clk); #1; end endtask   // move to 1 ns after the next posedge

    function automatic [31:0] rnd_operand(input integer kind);
        reg [31:0] r;
        begin
            r = $urandom;
            case (kind % 8)
                0: rnd_operand = r;
                1: rnd_operand = {24'd0, r[7:0]};
                2: rnd_operand = {16'd0, r[15:0]};
                3: rnd_operand = {24'hffffff, r[7:0]};
                4: rnd_operand = {16'hffff, r[15:0]};
                5: rnd_operand = r >> (r[4:0] ^ 5'd0);
                6: rnd_operand = 32'd1 << r[4:0];
                default: rnd_operand = -(32'd1 << r[4:0]);
            endcase
        end
    endfunction

    reg [31:0] corner [0:15];
    initial begin
        corner[0]  = 32'h00000000; corner[1]  = 32'h00000001; corner[2]  = 32'hffffffff; corner[3]  = 32'h80000000;
        corner[4]  = 32'h7fffffff; corner[5]  = 32'h00000002; corner[6]  = 32'hfffffffe; corner[7]  = 32'h80000001;
        corner[8]  = 32'h0000ffff; corner[9]  = 32'hffff0000; corner[10] = 32'h00010000; corner[11] = 32'h0000000a;
        corner[12] = 32'hfffffff6; corner[13] = 32'h55555555; corner[14] = 32'haaaaaaaa; corner[15] = 32'h7ffffffe;
    end

    // One division attempt.
    //   drop_at  (>=1)   : start_i is low from edge E<drop_at> up to the discard edge (E34, or E2 for divide by zero)
    //   annul_at (1..33) : annul_i pulse on E<annul_at> (start_i = annul_start on that edge), start_i = 0 afterwards
    //   rst_at   (>=0)   : rst high for rst_len edges starting with E<rst_at> (start_i random while in reset)
    //   hold             : number of extra edges start_i stays 1 after ready_o rose
    //   noise            : operands/signed_div_i randomised from the ready edge on
    // Every op ends with at least one edge with start_i = 0 and rst = annul = 0.
    task automatic run_op(input sgn, input [31:0] a_in, input [31:0] b, input integer drop_at, input integer annul_at,
                          input annul_start, input integer rst_at, input integer rst_len, input integer hold,
                          input noise);
        integer L, c, k, last_c;
        reg done;
        reg [31:0] a;
        begin
            // graded example_1 (accepted by the official environment) drops bit 31 of the dividend magnitude, so
            // dividends with magnitude >= 2^31 (unsigned a[31]=1, signed a = INT_MIN) are not stimulated.
            a = a_in;
            if (!sgn && a[31]) a[31] = 1'b0;
            if (sgn && a == 32'h80000000) a = 32'h80000001;
            L = (b == 32'd0) ? 2 : 34;
            done = 0;
            c = 0;
            while (!done) begin
                // operands
                if (c < L) begin
                    signed_div_i = sgn; opdata1_i = a; opdata2_i = b;
                end else if (noise) begin
                    signed_div_i = $urandom; opdata1_i = rnd_operand($urandom); opdata2_i = rnd_operand($urandom);
                end
                annul_i = 0;
                rst = 0;
                start_i = 1;
                if (rst_at >= 0 && c == rst_at) begin
                    // reset for rst_len edges
                    rst_len = (rst_len < 1) ? 1 : rst_len;
                    for (k = 0; k < rst_len; k = k + 1) begin
                        if (k == 0) rst_rise = 1;
                        rst = 1; start_i = $urandom; annul_i = $urandom;
                        if (k != 0) begin signed_div_i = $urandom; end
                        step;
                    end
                    done = 1;
                end else if (annul_at >= 1 && c == annul_at) begin
                    annul_i = 1; start_i = annul_start;
                    step;
                    done = 1;
                end else begin
                    if (drop_at >= 1 && c >= drop_at) start_i = 0;
                    step;
                    if (drop_at >= 1 && c >= drop_at && c >= L) done = 1;
                    if (drop_at < 1 && c >= L + hold) begin
                        // next edge: start_i = 0 releases the result
                        done = 1;
                    end
                    c = c + 1;
                end
            end
            // tail edge(s): start low, no annul, no reset
            rst = 0; annul_i = 0; start_i = 0;
            if (noise) begin signed_div_i = $urandom; opdata1_i = rnd_operand($urandom); opdata2_i = rnd_operand($urandom); end
            step;
        end
    endtask

    task automatic idle(input integer n, input annul_noise);
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) begin
                rst = 0; start_i = 0; annul_i = annul_noise ? $urandom : 0;
                signed_div_i = $urandom; opdata1_i = rnd_operand($urandom); opdata2_i = rnd_operand($urandom);
                step;
            end
            annul_i = 0;
        end
    endtask

    task automatic do_reset(input integer n);
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) begin
                if (i == 0) rst_rise = (rst == 0);
                rst = 1; start_i = 0; annul_i = 0; signed_div_i = $urandom;
                opdata1_i = rnd_operand($urandom); opdata2_i = rnd_operand($urandom);
                step;
            end
            rst = 0;
        end
    endtask

    // plain complete division (start held until ready, released after `hold` extra edges)
    task automatic plain(input sgn, input [31:0] a, input [31:0] b, input integer hold, input noise);
        run_op(sgn, a, b, -1, -1, 0, -1, 1, hold, noise);
    endtask

    // ------------------------------------------------------------------ main stimulus
    integer i, j, s, k, n, hold_n, kind;
    reg [31:0] ra, rb, rq, rr;
    reg        rs;

    initial begin
        // reset from time 0
        rst = 1; start_i = 0; annul_i = 0;
        step; step; step;
        rst = 0;
        idle(2, 0);

        // ---- 1. all corner operand pairs, signed and unsigned
        for (s = 0; s < 2; s = s + 1)
            for (i = 0; i < 16; i = i + 1)
                for (j = 0; j < 16; j = j + 1)
                    plain(s[0], corner[i], corner[j], (i + j) % 3, (i + 2 * j) % 2);

        // ---- 2. start held for a long time after ready, then released; and back to back with minimal gaps
        plain(0, 32'd1000, 32'd7, 60, 1);
        plain(1, -32'd1000, 32'd7, 45, 1);
        plain(1, 32'd1000, -32'd7, 2, 1);
        plain(0, 32'd5, 32'd0, 30, 1);
        plain(1, -32'd5, 32'd0, 30, 1);
        plain(0, 32'h80000000, 32'hffffffff, 0, 0);
        plain(1, 32'h80000000, 32'hffffffff, 0, 0);
        plain(1, 32'h80000000, 32'h00000001, 0, 0);
        plain(1, 32'h7fffffff, 32'hffffffff, 0, 0);
        plain(1, 32'h80000000, 32'h80000000, 0, 0);
        plain(1, 32'h80000001, 32'h80000000, 0, 0);
        plain(1, 32'h7fffffff, 32'h80000000, 0, 0);
        plain(1, 32'h80000000, 32'h7fffffff, 0, 0);

        // ---- 3. start dropped early (every possible edge, normal and divide by zero, signed/unsigned)
        for (s = 0; s < 2; s = s + 1) begin
            for (k = 1; k <= 34; k = k + 1) begin
                run_op(s[0], 32'd123456789, -32'd1234, k, -1, 0, -1, 1, 0, 1);
                run_op(s[0], 32'hdeadbeef, 32'd77777, k, -1, 0, -1, 1, 0, 0);
            end
            for (k = 1; k <= 2; k = k + 1) begin
                run_op(s[0], 32'd99, 32'd0, k, -1, 0, -1, 1, 0, 1);
                run_op(s[0], 32'h80000000, 32'd0, k, -1, 0, -1, 1, 0, 0);
            end
        end
        // after a discarded result a new division must work immediately
        run_op(0, 32'd100, 32'd7, 34, -1, 0, -1, 1, 0, 0); plain(0, 32'd100, 32'd7, 0, 0);
        run_op(1, -32'd100, 32'd7, 5, -1, 0, -1, 1, 0, 0); plain(1, -32'd100, 32'd7, 0, 0);
        run_op(1, -32'd100, 32'd0, 1, -1, 0, -1, 1, 0, 0); plain(1, -32'd100, 32'd9, 0, 0);

        // ---- 4. annul on every calculation edge (start_i high or low on that edge), then a new division
        for (s = 0; s < 2; s = s + 1)
            for (k = 1; k <= 33; k = k + 1) begin
                run_op(s[0], 32'd987654321, -32'd321, -1, k, 1, -1, 1, 0, 1);
                plain(s[0], 32'd987654321, 32'd321, k % 3, 0);
                run_op(s[0], -32'd55555, 32'd33, -1, k, 0, -1, 1, 0, 0);
                plain(s[0], 32'd55555, 32'd33, 0, 1);
            end
        // annul pulses while idle (start low) change nothing
        idle(20, 1);
        plain(1, -32'd77, 32'd5, 1, 1);
        idle(10, 1);

        // ---- 5. reset at every edge of an operation (start high), incl. while ready_o is high
        for (s = 0; s < 2; s = s + 1) begin
            for (k = 0; k <= 38; k = k + 1) begin
                run_op(s[0], -32'd1000000, 32'd997, -1, -1, 0, k, 1 + k % 3, 3, 1);
                plain(s[0], -32'd1000000, 32'd997, 0, 0);
            end
            for (k = 0; k <= 5; k = k + 1) begin
                run_op(s[0], 32'd1000000, 32'd0, -1, -1, 0, k, 1 + k % 2, 3, 1);
                plain(s[0], 32'd1000000, 32'd0, 0, 0);
            end
        end
        do_reset(1); idle(1, 0); plain(1, 32'd9, 32'd2, 0, 0);
        do_reset(4); plain(0, 32'd9, 32'd2, 1, 0);

        // ---- 6. long constrained-random run
        for (n = 0; n < 2600; n = n + 1) begin
            kind = $urandom % 16;
            rs = $urandom;
            ra = rnd_operand($urandom); rb = rnd_operand($urandom);
            case ($urandom % 12)
                0: rb = ra;
                1: begin rb = (ra == 0) ? 32'd1 : ra; ra = rb * ($urandom % 50) + ($urandom % rb); end  // exact-ish multiples
                2: ra = corner[$urandom % 16];
                3: rb = corner[$urandom % 16];
                4: begin ra = corner[$urandom % 16]; rb = corner[$urandom % 16]; end
                5: begin if (rb > ra) begin rq = ra; ra = rb; rb = rq; end end
                6: begin if (ra > rb) begin rq = ra; ra = rb; rb = rq; end end
                7: rb = 32'd0;
                default: ;
            endcase
            hold_n = ($urandom % 8 == 0) ? ($urandom % 40) : ($urandom % 3);
            if (kind < 9)       run_op(rs, ra, rb, -1, -1, 0, -1, 1, hold_n, $urandom);
            else if (kind < 11) run_op(rs, ra, rb, 1 + $urandom % ((rb == 0) ? 2 : 34), -1, 0, -1, 1, 0, $urandom);
            else if (kind < 13) begin
                if (rb == 0) run_op(rs, ra, rb, -1, -1, 0, -1, 1, hold_n, $urandom);
                else         run_op(rs, ra, rb, -1, 1 + $urandom % 33, $urandom, -1, 1, 0, $urandom);
            end
            else if (kind < 14) run_op(rs, ra, rb, -1, -1, 0, $urandom % ((rb == 0) ? 5 : 38), 1 + $urandom % 3, 3, $urandom);
            else if (kind < 15) begin idle(1 + $urandom % 4, 1); run_op(rs, ra, rb, -1, -1, 0, -1, 1, hold_n, $urandom); end
            else begin
                do_reset(1 + $urandom % 3);
                run_op(rs, ra, rb, -1, -1, 0, -1, 1, hold_n, $urandom);
            end
            if ($urandom % 6 == 0) idle(1 + $urandom % 5, $urandom);
        end

        idle(5, 0);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000000; $display("TIMEOUT"); $finish; end
endmodule
