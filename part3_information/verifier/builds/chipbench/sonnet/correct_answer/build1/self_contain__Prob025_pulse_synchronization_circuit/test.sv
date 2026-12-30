`timescale 1ns/1ps
module tb;
    reg  clk_fast = 1'b0;
    reg  clk_slow = 1'b0;
    reg  rst_n    = 1'b0;
    reg  data_in  = 1'b0;
    wire do_ref, do_dut;

    RefModule ref_i (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(do_ref));
    TopModule dut_i (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(do_dut));

    // fast clock: period 20, posedge at 10,30,...
    always #10 clk_fast = ~clk_fast;

    // slow clock: period 200 (10x slower). Its edges sit `soff` time units after a fast posedge
    // (never on a fast edge). The phase can be shifted while the design is idle.
    integer soff0 = 5;
    integer extra = 0;
    initial begin
        #(10 + soff0) clk_slow = 1'b1;
        forever begin
            #100 clk_slow = 1'b0;
            #(100 + extra) extra = 0;
            clk_slow = 1'b1;
        end
    end

    integer errors  = 0;
    integer samples = 0;
    reg     cmp_en  = 1'b0;
    integer seed    = 32'h5eed0025;
    integer soffa   = 5;      // offsets (mod 20, relative to a fast posedge) at which slow edges may occur
    integer soffb   = 5;

    task chk;
        begin
            if (cmp_en) begin
                samples = samples + 1;
                if (do_dut !== do_ref) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b data_in=%b data_out dut=%b ref=%b", $time, rst_n, data_in, do_dut, do_ref);
                end
            end
        end
    endtask

    // number of fast posedges since the last slow posedge (class of a fast edge)
    integer sph = 0;
    always @(posedge clk_fast) sph = sph + 1;
    always @(posedge clk_slow) sph = 0;

    // sample at every integer offset 1..19 after a fast posedge, except fast edges (0,10), slow edges
    // and the stimulus instants (3,7,13,17); the stimulus is applied only at those instants
    integer mo;
    always @(posedge clk_fast) begin
        for (mo = 1; mo < 20; mo = mo + 1) begin
            #1;
            if (mo != 10 && mo != 3 && mo != 7 && mo != 13 && mo != 17 && mo != soffa && mo != soffb) chk;
        end
    end

    function integer rnd(input integer n);
        reg [31:0] r;
        begin
            r = $random(seed);
            rnd = r % n;
        end
    endfunction

    function integer offs(input integer k);
        begin
            case (k % 4) 0: offs = 3; 1: offs = 7; 2: offs = 13; default: offs = 17; endcase
        end
    endfunction

    // stimulus is anchored at fast posedge + 1.
    // One fast cycle: data_in := dv at offset doff, rst_n := rv at offset roff (0 = no change); the values
    // are those seen by the fast edge at the end of the cycle.
    task fcyc(input dv, input integer doff, input rv, input integer roff);
        begin
            #2;
            if (doff == 3)  data_in = dv;
            if (roff == 3)  rst_n   = rv;
            #4;
            if (doff == 7)  data_in = dv;
            if (roff == 7)  rst_n   = rv;
            #6;
            if (doff == 13) data_in = dv;
            if (roff == 13) rst_n   = rv;
            #4;
            if (doff == 17) data_in = dv;
            if (roff == 17) rst_n   = rv;
            @(posedge clk_fast);
            #1;
        end
    endtask

    task idle(input integer n);
        begin repeat (n) fcyc(1'b0, 13, 1'b1, 0); end
    endtask

    // rst_n low pulse between two fast edges: low at +a, high at +b (rst_n=1 before)
    task fpulse(input integer a, input integer b);
        begin
            #(a - 1); rst_n = 1'b0;
            #(b - a);  rst_n = 1'b1;
            @(posedge clk_fast);
            #1;
        end
    endtask

    // n consecutive fast edges sample data_in=1 (rst_n=1). data_in stays 1 until the next fcyc(0,...).
    task pulse(input integer n);
        begin repeat (n) fcyc(1'b1, 13, 1'b1, 0); end
    endtask

    // return (anchored) such that the next fast edge is the k-th (k=1..10) fast edge after a slow edge
    task align(input integer k);
        integer pre;
        begin
            pre = (k == 1) ? 10 : (k - 1);
            while (sph != pre) begin
                @(posedge clk_fast);
                #1;
            end
        end
    endtask

    // move the slow clock edges to offset t (mod 20) relative to the fast edges (design idle)
    task shift_slow(input integer t);
        integer d;
        begin
            d = (t - soffa + 40) % 20;
            if (d == 0) d = 20;
            @(posedge clk_slow);
            extra = d;
            soffb = soffa;
            soffa = t;
            @(posedge clk_fast);
            #1;
            idle(36);
        end
    endtask

    // reset trial: one isolated pulse of class k, reset d fast cycles after the sampling edge
    //   nlow>0: reset low at offset aoff, kept for nlow fast edges, released at offset roff
    //   nlow=0: reset low pulse (a=aoff, b=bpulse) without any clock edge inside
    task rtrial(input integer k, input integer d, input integer aoff, input integer nlow,
                input integer roff, input integer bpulse, input dvr);
        integer n;
        begin
            align(k);
            pulse(1);
            repeat (d) fcyc(1'b0, 13, 1'b1, 0);
            if (nlow == 0) begin
                fcyc(1'b0, 13, 1'b1, 0);       // data_in back to 0 first
                fpulse(aoff, bpulse);
            end else begin
                fcyc(dvr, 13, 1'b0, aoff);
                for (n = 1; n < nlow; n = n + 1) fcyc(dvr, 13, 1'b0, 0);
                fcyc(1'b0, 13, 1'b1, roff);
            end
            idle(45);
        end
    endtask

    task pp(input integer q, output integer a, output integer b);
        begin
            case (q % 6)
                0: begin a = 3;  b = 7;  end
                1: begin a = 3;  b = 13; end
                2: begin a = 3;  b = 17; end
                3: begin a = 7;  b = 13; end
                4: begin a = 7;  b = 17; end
                default: begin a = 13; b = 17; end
            endcase
        end
    endtask

    integer ep, k, n, d, m, i, r, pa, pb;
    integer nl;

    function integer ep_target(input integer e);
        begin
            case (e) 0: ep_target = 5; 1: ep_target = 15; 2: ep_target = 2; 3: ep_target = 12; 4: ep_target = 8; default: ep_target = 18; endcase
        end
    endfunction

    initial begin
        // power-up: reset low, no comparison until both domains have seen a clock edge with reset low
        @(posedge clk_slow);
        @(posedge clk_slow);
        cmp_en = 1'b1;
        @(posedge clk_fast);
        #1;
        fcyc(1'b1, 13, 1'b0, 0);      // data_in high while in reset: ignored
        fcyc(1'b1, 13, 1'b0, 0);
        fcyc(1'b0, 13, 1'b0, 0);
        fcyc(1'b1, 13, 1'b1, 13);     // reset released at +13, data_in=1 at the first edge with rst_n high
        fcyc(1'b0, 13, 1'b1, 0);
        idle(60);

        for (ep = 0; ep < 6; ep = ep + 1) begin
            if (ep > 0) shift_slow(ep_target(ep));

            // single pulse at every position relative to the slow clock
            for (k = 1; k <= 10; k = k + 1) begin
                align(k); pulse(1); idle(46);
            end
            // data_in high for 2 or 3 consecutive fast edges inside one slow period (toggle at each edge)
            for (n = 2; n <= 3; n = n + 1)
                for (k = 1; k <= 11 - n; k = k + 1) begin
                    align(k); pulse(n); idle(46);
                end
            // reset while data_out is high
            for (m = 0; m < 10; m = m + 1) begin
                align(1 + (m * 3 + ep) % 10);
                pulse(1);
                fcyc(1'b0, 13, 1'b1, 0);
                @(posedge do_ref);
                @(posedge clk_fast);
                #1;
                repeat (m) fcyc(1'b0, 13, 1'b1, 0);
                case (m % 3)
                    0: begin fcyc(1'b0, 13, 1'b0, offs(m + ep)); fcyc(1'b0, 13, 1'b0, 0); fcyc(1'b0, 13, 1'b1, offs(m + 1)); end
                    1: begin fcyc(1'b0, 13, 1'b0, offs(m + ep)); fcyc(1'b0, 13, 1'b1, offs(m + ep + 1)); end
                    default: begin pp(m + ep, pa, pb); fpulse(pa, pb); end
                endcase
                idle(45);
            end
            // reset at every moment of the synchronizer latency (3 slow cycles), several shapes
            if (ep % 2 == 0)
                for (d = 0; d <= 64; d = d + 1) begin
                    pp(d / 2 + ep, pa, pb);
                    case (d % 8)
                        0: rtrial(1 + (d * 7) % 10, d, offs(d),     1, offs(d + 1), 0, 1'b0);
                        1: rtrial(1 + (d * 7) % 10, d, offs(d + 1), 2, offs(d),     0, 1'b1);
                        2: rtrial(1 + (d * 7) % 10, d, offs(d + 2), 3, offs(d + 3), 0, 1'b0);
                        3: rtrial(1 + (d * 7) % 10, d, offs(d),     1, offs(d + 3), 0, 1'b1);
                        4: rtrial(1 + (d * 7) % 10, d, pa,          0, 0,           pb, 1'b0);
                        5: rtrial(1 + (d * 7) % 10, d, pa,          0, 0,           pb, 1'b0);
                        6: rtrial(1 + (d * 7) % 10, d, offs(d),     12, offs(d + 2), 0, 1'b1);
                        default: rtrial(1 + (d * 7) % 10, d, offs(d + 3), 1, offs(d),   0, 1'b0);
                    endcase
                end
            // pure reset events while idle
            fcyc(1'b0, 13, 1'b0, 3);  fcyc(1'b0, 13, 1'b1, 17); idle(40);
            fcyc(1'b0, 13, 1'b0, 17); fcyc(1'b0, 13, 1'b1, 7);  idle(40);
        end

        // random mix on the last phase and two more phases
        for (ep = 0; ep < 3; ep = ep + 1) begin
            shift_slow(ep == 0 ? 6 : (ep == 1 ? 9 : 1));
            for (i = 0; i < 40; i = i + 1) begin
                r = rnd(10);
                if (r < 6) begin
                    align(1 + rnd(10)); pulse(1); idle(41 + rnd(40));
                end else if (r < 8) begin
                    n = 2 + rnd(2); k = 1 + rnd(11 - n);
                    align(k); pulse(n); idle(41 + rnd(30));
                end else begin
                    pp(rnd(6), pa, pb);
                    nl = rnd(4);
                    if (nl == 0) rtrial(1 + rnd(10), rnd(70), pa, 0, 0, pb, 1'b0);
                    else         rtrial(1 + rnd(10), rnd(70), offs(rnd(4)), nl, offs(rnd(4)), 0, rnd(2));
                end
            end
        end
        idle(20);
        #25;
        $finish;
    end

    initial begin
        #400000000;
        $display("TIMEOUT");
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
