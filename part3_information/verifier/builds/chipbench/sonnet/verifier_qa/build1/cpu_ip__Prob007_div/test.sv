// Testbench for the shift/subtract divider.
// Lockstep comparison of result_o / ready_o against RefModule at three points per clock cycle.
// Reset is applied only at start-up.  Stimulus is open-loop with respect to the design under test;
// it follows the reference model's state only to place annul / operand changes inside a running division.
module tb;
    reg clk = 0;
    always #50 clk = ~clk;                       // period 100, posedge at 50+100k

    reg         rst;
    reg         signed_div_i;
    reg  [31:0] opdata1_i;
    reg  [31:0] opdata2_i;
    reg         start_i;
    reg         annul_i;
    wire [63:0] result_ref, result_dut;
    wire        ready_ref,  ready_dut;

    RefModule ref_i (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i),
                     .start_i(start_i), .annul_i(annul_i), .result_o(result_ref), .ready_o(ready_ref));
    TopModule dut_i (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i),
                     .start_i(start_i), .annul_i(annul_i), .result_o(result_dut), .ready_o(ready_dut));

    // ---------------- comparison ----------------
    localparam W = 65;
    integer errors  = 0;
    integer samples = 0;

    // Compared bit-wise with care mask; X bits of the reference are wildcards (match anything),
    // X/Z bits of the design under test never match a known reference bit.
    function automatic bit differs(input [W-1:0] r, input [W-1:0] d, input [W-1:0] care);
        differs = !(((d | ~care) ==? (r | ~care)) === 1'b1);
    endfunction

    task automatic check;
        begin
            samples = samples + 1;
            if (differs({ready_ref, result_ref}, {ready_dut, result_dut}, {W{1'b1}})) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t ready ref/dut=%b/%b result ref=%h dut=%h (sd=%b a=%h b=%h start=%b annul=%b)",
                             $time, ready_ref, ready_dut, result_ref, result_dut, signed_div_i, opdata1_i, opdata2_i, start_i, annul_i);
            end
        end
    endtask

    initial begin
        #40 check;                       // just before the first posedge
        forever begin
            #30 check;                   // posedge + 20
            #50 check;                   // negedge + 20
            #20 check;                   // next posedge - 10
        end
    end

    // ---------------- stimulus helpers (inputs change 10 after posedge) ----------------
    task automatic tick;
        begin
            @(posedge clk);
            #10;
        end
    endtask

    // reference state encoding (see ref.sv)
    localparam [1:0] S_FREE = 2'd0, S_BYZERO = 2'd1, S_ON = 2'd2, S_END = 2'd3;

    function automatic [31:0] gen_op(input integer dummy);
        integer k;
        begin
            k = $urandom % 12;
            case (k)
                0:  gen_op = 32'd0;
                1:  gen_op = 32'd1;
                2:  gen_op = 32'hFFFFFFFF;
                3:  gen_op = 32'h80000000;
                4:  gen_op = 32'h7FFFFFFF;
                5:  gen_op = $urandom % 16;
                6:  gen_op = $urandom % 256;
                7:  gen_op = 32'd0 - ($urandom % 100);            // small negative
                8:  gen_op = $urandom >> ($urandom % 32);         // random magnitude
                9:  gen_op = ($urandom >> ($urandom % 32)) | 32'h80000000;
                default: gen_op = $urandom;
            endcase
        end
    endfunction

    // operands for a new division (avoid the signed -2^31 / -1 overflow pair, which the spec does not define)
    task automatic new_ops(output [31:0] a, output [31:0] b, output s);
        begin
            a = gen_op(0);
            b = gen_op(0);
            if (($urandom % 4) == 0) b = 32'd1 + ($urandom % 12);   // keep divisor-by-zero rare-ish, small divisors common
            s = $urandom;
            if (s && a == 32'h80000000 && b == 32'hFFFFFFFF) b = 32'hFFFFFFFE;
        end
    endtask

    // release start_i / annul_i and wait (following the reference model's state) until the unit is idle again
    task automatic wait_idle;
        integer guard;
        begin
            start_i = 0; annul_i = 0;
            guard = 0;
            while (ref_i.state != 2'd0 && guard < 100) begin
                tick;
                guard = guard + 1;
            end
            tick; tick;
        end
    endtask

    // directed division with stable operands: start high from the start edge, held `hold` extra cycles, then dropped.
    // drop_k >= 0: start_i is 0 only on the edge k cycles after the start edge (k=34 is the result edge); -1: never.
    task automatic directed_div(input [31:0] a, input [31:0] b, input s, input integer hold, input integer drop_k);
        integer k;
        begin
            tick;
            opdata1_i = a; opdata2_i = b; signed_div_i = s; start_i = 1; annul_i = 0;
            for (k = 1; k <= 35 + hold; k = k + 1) begin
                tick;
                start_i = (k == drop_k) ? 1'b0 : 1'b1;
            end
            wait_idle;
        end
    endtask

    // annul after n further edges (n = 1..32 hits the n-th edge of the iteration), start held high throughout
    task automatic directed_annul(input [31:0] a, input [31:0] b, input s, input integer n, input restart);
        integer k;
        begin
            tick;
            opdata1_i = a; opdata2_i = b; signed_div_i = s; start_i = 1; annul_i = 0;
            for (k = 1; k < n; k = k + 1) tick;
            tick; annul_i = 1;                    // this value is sampled on the n-th edge after the start edge
            tick; annul_i = 0;
            if (!restart) start_i = 0;
            repeat (5) tick;
            wait_idle;
        end
    endtask

    // ---------------- random, state-aware stimulus ----------------
    reg         sd_start;
    reg  [31:0] a_start, b_start;
    integer     ann_at;           // iteration counter value at which annul is pulsed (99 = none)
    reg         first_end;        // next END edge is the one where the result would appear
    reg  [1:0]  s;
    reg  [5:0]  c;
    reg  [31:0] na, nb;
    reg         ns;

    // a mid-computation change of signed_div_i must not turn an unsigned run (divisor >= 2^31) into a signed one
    function automatic bit sd_change_ok(input bit new_sd);
        sd_change_ok = !(new_sd && !sd_start && b_start[31]);
    endfunction

    task automatic random_step;
        begin
            tick;
            s = ref_i.state;
            c = ref_i.cnt;
            annul_i = 0;
            case (s)
                S_FREE: begin
                    first_end = 0;
                    if (($urandom % 100) < 75) begin
                        new_ops(na, nb, ns);
                        opdata1_i = na; opdata2_i = nb; signed_div_i = ns; start_i = 1;
                        a_start = na; b_start = nb; sd_start = ns;
                        ann_at = (($urandom % 100) < 18) ? ($urandom % 32) : 99;
                    end else begin
                        start_i = 0;
                        new_ops(na, nb, ns);
                        opdata1_i = na; opdata2_i = nb; signed_div_i = ns;
                    end
                end
                S_BYZERO: begin
                    first_end = 1;
                    start_i = (($urandom % 100) < 75);
                    if ($urandom % 2) begin new_ops(na, nb, ns); opdata1_i = na; opdata2_i = nb; signed_div_i = ns; end
                end
                S_ON: begin
                    if (c == 6'd32) begin
                        // sign-fix edge: values here decide the result signs
                        first_end = 1;
                        if ($urandom % 2) begin
                            opdata1_i = a_start; opdata2_i = b_start;
                            if (sd_change_ok(sd_start)) signed_div_i = sd_start;
                        end else begin
                            opdata1_i = gen_op(0); opdata2_i = gen_op(0);
                            ns = $urandom;
                            if (sd_change_ok(ns)) signed_div_i = ns;
                        end
                        start_i = (($urandom % 100) < 85);
                    end else begin
                        if (($urandom % 100) < 40) begin opdata1_i = gen_op(0); opdata2_i = gen_op(0); end
                        if (($urandom % 100) < 15) begin
                            ns = $urandom;
                            if (sd_change_ok(ns)) signed_div_i = ns;
                        end
                        start_i = (($urandom % 100) < 80);
                        if (c == ann_at) annul_i = 1;
                    end
                end
                S_END: begin
                    if (first_end) begin
                        start_i = (($urandom % 100) < 75);     // 0 here: result discarded
                        first_end = 0;
                    end else begin
                        start_i = (($urandom % 100) < 70);     // hold for a few cycles, then release
                    end
                    if ($urandom % 2) begin opdata1_i = gen_op(0); opdata2_i = gen_op(0); signed_div_i = $urandom; end
                end
            endcase
        end
    endtask

    // ---------------- main sequence ----------------
    integer i;
    initial begin
        rst = 1; signed_div_i = 0; opdata1_i = 32'h12345678; opdata2_i = 32'h0000abcd; start_i = 0; annul_i = 0;
        ann_at = 99; first_end = 0; sd_start = 0; a_start = 0; b_start = 1;
        tick; tick; tick;
        rst = 0;
        tick; tick;

        // ---- directed, stable operands, start held (result holds) ----
        directed_div(32'd100,        32'd7,          0, 3, -1);
        directed_div(32'd100,        32'd7,          1, 0, -1);
        directed_div(-32'sd100,      32'd7,          1, 2, -1);
        directed_div(32'd100,        -32'sd7,        1, 1, -1);
        directed_div(-32'sd100,      -32'sd7,        1, 4, -1);
        directed_div(-32'sd100,      -32'sd7,        0, 1, -1);
        directed_div(32'd0,          32'd5,          1, 1, -1);
        directed_div(32'd0,          32'd5,          0, 1, -1);
        directed_div(32'd5,          32'd0,          0, 2, -1);   // divide by zero
        directed_div(32'd5,          32'd0,          1, 0, -1);
        directed_div(-32'sd5,        32'd0,          1, 3, -1);
        directed_div(32'd0,          32'd0,          0, 1, -1);
        directed_div(32'd1,          32'd1,          0, 1, -1);
        directed_div(32'hFFFFFFFF,   32'd2,          0, 1, -1);
        directed_div(32'hFFFFFFFF,   32'd2,          1, 1, -1);
        directed_div(32'hFFFFFFFF,   32'hFFFFFFFF,   0, 1, -1);
        directed_div(32'hFFFFFFFF,   32'hFFFFFFFF,   1, 1, -1);
        directed_div(32'h80000000,   32'd1,          1, 1, -1);
        directed_div(32'h80000000,   32'd2,          1, 1, -1);
        directed_div(32'h80000000,   32'd2,          0, 1, -1);
        directed_div(32'h80000000,   32'h80000000,   1, 1, -1);
        directed_div(32'h80000000,   32'h80000000,   0, 1, -1);
        directed_div(32'h7FFFFFFF,   32'hFFFFFFFF,   1, 1, -1);
        directed_div(32'hFFFFFFFF,   32'h80000001,   0, 1, -1);
        directed_div(32'hFFFFFFFE,   32'h80000000,   0, 1, -1);
        directed_div(32'h3B9ACA07,   32'd12345,      1, 1, -1);
        directed_div(32'hC4653601,   32'd12345,      1, 1, -1);
        directed_div(32'hDEADBEEF,   32'h0000BEEF,   0, 1, -1);
        directed_div(32'd13,         32'd4,          1, 1, -1);
        directed_div(-32'sd13,       32'd4,          1, 1, -1);
        directed_div(32'd13,         -32'sd4,        1, 1, -1);
        directed_div(-32'sd13,       -32'sd4,        1, 1, -1);
        // start released exactly at the result edge (result discarded) and one edge before / after
        directed_div(32'd1000,       32'd7,          0, 2, 34);
        directed_div(32'd1000,       32'd7,          1, 2, 33);
        directed_div(32'd1000,       32'd7,          1, 2, 35);
        directed_div(32'd1000,       32'd7,          0, 2, 20);   // start glitches low mid-computation, high again
        directed_div(32'd1000,       32'd7,          0, 2, 1);
        directed_div(32'd1000,       32'd7,          0, 2, 33);
        directed_div(32'd77,         32'd0,          0, 3, 2);    // divide by zero, start low at the result edge
        directed_div(32'd77,         32'd0,          0, 3, 1);
        directed_div(32'd77,         32'd0,          1, 3, 3);
        // annul in the middle of a computation, with and without start staying high
        for (i = 1; i <= 32; i = i + 1) begin
            directed_annul(32'd123456 + i, 32'd77, i[0], i, i[1]);
        end
        directed_annul(32'd1000, 32'd7, 0, 1,  1);
        directed_annul(32'd1000, 32'd7, 1, 32, 1);
        directed_div(32'd1000,       32'd7,          0, 2, -1);   // still works after annuls

        // ---- random, state-aware ----
        repeat (3000 * 36) random_step;

        // ---- finish: let the last computation settle ----
        start_i = 0; annul_i = 0;
        repeat (6) tick;
        $finish;
    end

    final begin
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    // watchdog (never reached in a normal run)
    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
