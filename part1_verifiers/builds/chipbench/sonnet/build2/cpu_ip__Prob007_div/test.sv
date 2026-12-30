module tb;
    reg clk = 0;
    always #5 clk = ~clk;                 // posedges at 5, 15, 25, ...

    reg         rst = 1;
    reg         signed_div_i = 0;
    reg  [31:0] opdata1_i = 0;
    reg  [31:0] opdata2_i = 0;
    reg         start_i = 0;
    reg         annul_i = 0;
    wire [63:0] result_ref, result_dut;
    wire        ready_ref, ready_dut;

    RefModule good1 (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i),
                     .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i),
                     .result_o(result_ref), .ready_o(ready_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i),
                     .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i),
                     .result_o(result_dut), .ready_o(ready_dut));

    integer errors = 0, samples = 0, errors_res = 0, errors_rdy = 0;
    integer seed = 32'h0badf00d;
    integer nready = 0;           // number of sampled cycles with ready_ref=1 (coverage sanity)
    reg     rst_prev = 0;

    task automatic check(input integer which);
        begin
            samples = samples + 1;
            if (ready_ref === 1'b1) nready = nready + 1;
            if (ready_ref !== ready_dut) errors_rdy = errors_rdy + 1;
            if (result_ref !== result_dut) errors_res = errors_res + 1;
            if ((ready_ref !== ready_dut) || (result_ref !== result_dut)) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t (sample %s) rst=%b start=%b annul=%b sgn=%b a=%h b=%h : ref ready=%b res=%h  dut ready=%b res=%h",
                             $time, which ? "B" : "A", rst, start_i, annul_i, signed_div_i, opdata1_i, opdata2_i,
                             ready_ref, result_ref, ready_dut, result_dut);
            end
        end
    endtask

    // Called at P+3 (inputs already applied). Samples B at P+8, then the edge, then samples A at P'+2, returns at P'+3.
    task automatic step;
        begin
            #5;
            // a design with an asynchronous reset would react at once when rst rises mid-cycle: not compared then
            if (!(rst && !rst_prev)) check(1);
            @(posedge clk);
            #2 check(0);
            #1;
            rst_prev = rst;
        end
    endtask

    task automatic drive(input r, input st, input an);
        begin rst = r; start_i = st; annul_i = an; end
    endtask

    task automatic rnd_ops;
        begin
            opdata1_i = $random(seed);
            opdata2_i = $random(seed);
            signed_div_i = $random(seed);
        end
    endtask

    task automatic gap(input integer n);
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) begin
                drive(0, 0, 0);
                if (($random(seed) & 3) == 0) rnd_ops;
                // annul with start low while idle must be harmless
                if (($random(seed) & 7) == 0) annul_i = 1;
                step;
            end
            annul_i = 0;
        end
    endtask

    // one complete division transaction.
    //  hold      : extra cycles with start_i=1 after ready_o has risen
    //  midlow_k  : -1 or first cycle index of a start_i=0 window in the middle of the computation (ignored by the module)
    //  midlow_len: length of that window (window must end before the result edge)
    //  drop_early: start_i=0 at the result edge (result discarded)
    //  annul_k   : -1 or cycle index (2..31) where annul_i is pulsed for one cycle (divisor != 0 only)
    //  restart   : after an annul keep start_i=1 in the following cycle (next call starts a new operation at once)
    //  chg_hold  : change operand/sign inputs randomly during the hold phase
    task automatic run_op(input [31:0] a, input [31:0] b, input s, input integer hold,
                          input integer midlow_k, input integer midlow_len, input integer drop_early,
                          input integer annul_k, input integer restart, input integer chg_hold);
        integer k, kr, kend, st, an;
        begin
            kr = (b == 32'd0) ? 2 : 34;
            opdata1_i = a; opdata2_i = b; signed_div_i = s;
            if (annul_k >= 0)       kend = annul_k;
            else if (drop_early)    kend = kr;
            else                    kend = kr + hold;
            for (k = 0; k <= kend; k = k + 1) begin
                st = 1; an = 0;
                if (midlow_k > 0 && k >= midlow_k && k < midlow_k + midlow_len && k < kr) st = 0;
                if (drop_early && k == kr) st = 0;
                if (k == annul_k) an = 1;
                if (k > kr && chg_hold) rnd_ops;
                drive(0, st, an);
                step;
            end
            if (annul_k >= 0) begin
                if (!restart) begin drive(0, 0, 0); step; end
            end else if (!drop_early) begin
                drive(0, 0, 0); step;          // first edge sampling start_i=0: back to idle
            end
        end
    endtask

    // operation interrupted by a (synchronous) reset at cycle index rst_k
    task automatic run_rst(input [31:0] a, input [31:0] b, input s, input integer rst_k, input integer rst_len,
                           input integer start_in_rst);
        integer k, i;
        begin
            opdata1_i = a; opdata2_i = b; signed_div_i = s;
            for (k = 0; k < rst_k; k = k + 1) begin
                drive(0, 1, 0);
                step;
            end
            for (i = 0; i < rst_len; i = i + 1) begin
                drive(1, start_in_rst, 0);
                step;
            end
            drive(0, 0, 0);
            step;
        end
    endtask

    function automatic [31:0] pick_val(input integer dummy);
        integer r;
        begin
            r = $unsigned($random(seed)) % 16;
            case (r)
                0: pick_val = 32'd0;
                1: pick_val = 32'd1;
                2: pick_val = 32'hffffffff;
                3: pick_val = 32'h80000000;
                4: pick_val = 32'h7fffffff;
                5: pick_val = $unsigned($random(seed)) % 16;
                6: pick_val = -($unsigned($random(seed)) % 16);
                7: pick_val = 32'd1 << ($unsigned($random(seed)) % 32);
                8: pick_val = (32'd1 << ($unsigned($random(seed)) % 32)) - 1;
                9: pick_val = $unsigned($random(seed)) % 1000;
                10: pick_val = -($unsigned($random(seed)) % 1000);
                11: pick_val = $random(seed) & 32'h0000ffff;
                12: pick_val = $random(seed) | 32'hffff0000;
                default: pick_val = $random(seed);
            endcase
        end
    endfunction

    integer n, sc, h, mk, ml, ak, rk, rl, g;
    reg [31:0] a, b;
    reg s;

    initial begin
        // reset: two edges with rst high, start low
        drive(1, 0, 0);
        @(posedge clk); #3;          // t = 8 : P+3 of the first edge (rst already sampled once)
        step;                         // second reset edge
        drive(0, 0, 0);
        step; step;

        // ---- directed operations ----
        run_op(32'd100, 32'd7, 0, 0, -1, 0, 0, -1, 0, 0);       // unsigned
        run_op(32'd100, 32'd7, 1, 0, -1, 0, 0, -1, 0, 0);       // signed positive
        run_op(-32'sd100, 32'd7, 1, 3, -1, 0, 0, -1, 0, 0);     // negative / positive
        run_op(32'd100, -32'sd7, 1, 3, -1, 0, 0, -1, 0, 0);
        run_op(-32'sd100, -32'sd7, 1, 3, -1, 0, 0, -1, 0, 0);
        run_op(-32'sd100, -32'sd7, 0, 3, -1, 0, 0, -1, 0, 0);   // same bits, unsigned
        run_op(32'h80000000, 32'hffffffff, 1, 0, -1, 0, 0, -1, 0, 0);
        run_op(32'h80000000, 32'hffffffff, 0, 0, -1, 0, 0, -1, 0, 0);
        run_op(32'h80000000, 32'd1, 1, 0, -1, 0, 0, -1, 0, 0);
        run_op(32'h80000000, 32'h80000000, 1, 0, -1, 0, 0, -1, 0, 0);
        run_op(32'h7fffffff, 32'h80000000, 1, 0, -1, 0, 0, -1, 0, 0);
        run_op(32'hffffffff, 32'hffffffff, 0, 0, -1, 0, 0, -1, 0, 0);
        run_op(32'd5, 32'd9, 0, 0, -1, 0, 0, -1, 0, 0);          // dividend < divisor
        run_op(32'd5, 32'd0, 0, 0, -1, 0, 0, -1, 0, 0);          // divide by zero
        run_op(32'hfffffffb, 32'd0, 1, 4, -1, 0, 0, -1, 0, 0);
        run_op(32'd0, 32'd0, 0, 0, -1, 0, 0, -1, 0, 0);
        run_op(32'd0, 32'd5, 1, 0, -1, 0, 0, -1, 0, 0);
        run_op(32'd1234567, 32'd1, 0, 40, -1, 0, 0, -1, 0, 1);   // long hold with changing operands
        run_op(32'd1234567, 32'd0, 0, 40, -1, 0, 0, -1, 0, 1);
        // result discarded because start_i is 0 at the result edge
        run_op(32'd1000, 32'd10, 0, 0, -1, 0, 1, -1, 0, 0);
        run_op(32'd1000, 32'd0, 0, 0, -1, 0, 1, -1, 0, 0);
        gap(40);
        // start dropped in the middle only: ignored
        run_op(32'd999, 32'd3, 0, 2, 10, 5, 0, -1, 0, 0);
        run_op(32'd999, 32'd3, 1, 2, 1, 1, 0, -1, 0, 0);
        run_op(32'd999, 32'd3, 1, 2, 33, 1, 0, -1, 0, 0);
        run_op(32'd999, 32'd0, 1, 2, 1, 1, 0, -1, 0, 0);
        // annul in the middle
        run_op(32'd999, 32'd3, 0, 0, -1, 0, 0, 2, 0, 0);
        gap(40);
        run_op(32'd999, 32'd3, 0, 0, -1, 0, 0, 31, 0, 0);
        gap(40);
        run_op(32'd999, 32'd3, 0, 0, -1, 0, 0, 16, 1, 0);        // annul, start stays high -> new division starts
        run_op(32'd77, 32'd5, 1, 2, -1, 0, 0, -1, 0, 0);
        // reset in each phase
        for (rk = 0; rk <= 40; rk = rk + 1) begin
            run_rst(32'd123456, (rk % 7 == 3) ? 32'd0 : 32'd77, rk[0], rk, 1 + (rk % 3), rk % 2);
            if (rk % 4 == 0) gap(1);
        end
        // every position of a single-cycle annul pulse (2..31) with start low afterwards / start held
        for (ak = 2; ak <= 31; ak = ak + 1) begin
            run_op(32'hdeadbeef, 32'd12345, ak[0], 0, -1, 0, 0, ak, 0, 0);
            gap(ak % 3);
            run_op(32'h89abcdef, 32'd321, ak[1], 0, -1, 0, 0, ak, 1, 0);   // restart at once
            run_op(32'h12345678, 32'd33, ak[0], 1, -1, 0, 0, -1, 0, 0);
        end
        // every position of a one-cycle low window on start_i in the middle
        for (mk = 1; mk <= 33; mk = mk + 1) begin
            run_op(pick_val(0), pick_val(0) | 32'd1, mk[0], 1, mk, 1, 0, -1, 0, 0);
            run_op(pick_val(0), 32'd0, mk[0], 1, (mk < 2) ? 1 : -1, 1, 0, -1, 0, 0);
        end
        // ---- random mix ----
        for (n = 0; n < 4000; n = n + 1) begin
            a = pick_val(0); b = pick_val(0); s = $random(seed);
            sc = $unsigned($random(seed)) % 100;
            h  = (($random(seed) & 3) == 0) ? ($unsigned($random(seed)) % 6) : 0;
            g  = $unsigned($random(seed)) % 4;
            if (sc < 62) begin
                run_op(a, b, s, h, -1, 0, 0, -1, 0, $random(seed) & 1);
            end else if (sc < 70) begin
                run_op(a, b, s, 0, -1, 0, 1, -1, 0, 0);                       // early drop at the result edge
            end else if (sc < 78) begin
                mk = 1 + $unsigned($random(seed)) % 31; ml = 1 + $unsigned($random(seed)) % 3;
                run_op(a, b, s, h, mk, ml, 0, -1, 0, $random(seed) & 1);        // mid window (b==0 handled by k<kr)
            end else if (sc < 90) begin
                ak = 2 + $unsigned($random(seed)) % 30;
                if (b == 32'd0) b = 32'd3 + n;
                run_op(a, b, s, 0, -1, 0, 0, ak, $random(seed) & 1, 0);
            end else begin
                rk = $unsigned($random(seed)) % 40; rl = 1 + $unsigned($random(seed)) % 3;
                run_rst(a, b, s, rk, rl, $random(seed));
            end
            gap(g);
        end
        gap(5);
        $finish;
    end

    final begin
        $display("Hint: %0d sampled cycles with ready_o=1 in the reference; ready mismatches %0d, result mismatches %0d", nready, errors_rdy, errors_res);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
