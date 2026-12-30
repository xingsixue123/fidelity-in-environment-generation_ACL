`timescale 1ns/1ps
// Testbench for the prepaid gaming machine billing module (async active-low reset).
// Clock period 20 (posedge at 10, 30, ...; negedge at 20, 40, ...). Inputs change at the negedge N; reset also at
// P+3 / P+6 / N+8 (between clock edges). Samples per cycle: N+2, N+9, P+1 (+ after mid-cycle reset events).
// Compared: remain, yellow, red (registered outputs; yellow/red reflect the balance BEFORE the latest edge).
// Not compared (prompt silent): anything before the first edge with rst_n low; `red` from a reset event until the
// first clock edge after reset release (reset value of red, 0 or 1, is left open - "initial state");
// overflow of remain + money beyond 1023 is never provoked.
module tb;
    reg clk = 1'b0;
    always #10 clk = ~clk;

    reg        rst_n, set, boost;
    reg  [9:0] money;
    wire [9:0] r_remain, d_remain;
    wire       r_yellow, r_red, d_yellow, d_red;

    RefModule u_ref (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                     .remain(r_remain), .yellow(r_yellow), .red(r_red));
    TopModule u_dut (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                     .remain(d_remain), .yellow(d_yellow), .red(d_red));

    integer errors  = 0;
    integer samples = 0;
    reg armed = 1'b0;

    // ph: 1 from a reset event until the first clock edge with rst_n high (red not compared), else 0
    reg ph = 1'b1;
    always @(negedge rst_n) ph = 1'b1;
    always @(posedge clk) begin
        if (rst_n === 1'b0) ph = 1'b1;
        else                ph = 1'b0;
    end

    task automatic chk;
        reg bad;
        begin
            if (armed) begin
                samples = samples + 1;
                bad = (r_remain !== d_remain) || (r_yellow !== d_yellow) || (!ph && (r_red !== d_red));
                if (bad) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b set=%b money=%0d boost=%b | exp remain=%0d Y=%b R=%b | got remain=%0d Y=%b R=%b",
                                 $time, rst_n, set, money, boost, r_remain, r_yellow, r_red, d_remain, d_yellow, d_red);
                end
            end
        end
    endtask

    // mid: 0 none; 1 assert rst_n at P+3 (stays low); 2 assert at P+3, release at P+6; 3 release at P+3;
    //      5 release at N+8 (before edge); 6 assert at N+8 (before edge)
    task automatic cyc(input integer mid);
        begin
            #2 chk;
            if (mid == 5)      begin #6 rst_n = 1'b1; #1 chk; end
            else if (mid == 6) begin #6 rst_n = 1'b0; #1 chk; end
            else               begin #7 chk; end
            @(posedge clk);
            #1 chk;
            case (mid)
                1: begin #2 rst_n = 1'b0; #1 chk; end
                2: begin #2 rst_n = 1'b0; #1 chk; #2 rst_n = 1'b1; #1 chk; end
                3: begin #2 rst_n = 1'b1; #1 chk; end
                default: ;
            endcase
            @(negedge clk);
        end
    endtask

    // one cycle; money is capped so that remain + money <= 1023 when charging
    task automatic st(input s, input [9:0] m, input b, input rn, input integer mid);
        reg [9:0] mm;
        begin
            mm = m;
            if (s && rn && ({1'b0, r_remain} + {1'b0, mm}) > 11'd1023) mm = 10'd1023 - r_remain;
            set = s; money = mm; boost = b; rst_n = rn;
            cyc(mid);
        end
    endtask

    task automatic idle(input integer n, input b);
        integer q;
        begin
            for (q = 0; q < n; q = q + 1) st(1'b0, 10'd0, b, 1'b1, 0);
        end
    endtask

    task automatic charge(input [9:0] m, input b);
        begin
            st(1'b1, m, b, 1'b1, 0);
        end
    endtask

    integer i, j, k, v, blk;
    integer seed = 32'h34343434;
    reg [31:0] r;
    reg [9:0] mv;
    integer pset, pboost, pmode;

    initial begin
        rst_n = 1'b1; set = 1'b1; money = 10'd100; boost = 1'b0;
        #3 rst_n = 1'b0;                // real falling edge of rst_n before the first clock edge (t=10)
        @(posedge clk);
        #1 armed = 1'b1;
        @(negedge clk);
        // reset phase: set/money/boost active during reset must not change anything
        st(1'b1, 10'd100, 1'b0, 1'b0, 0);
        st(1'b1, 10'd7,   1'b1, 1'b0, 0);
        st(1'b0, 10'd50,  1'b0, 1'b0, 0);
        // empty machine: stays at 0 for both modes, red after the first edge, no yellow
        idle(3, 1'b0);
        idle(3, 1'b1);
        idle(2, 1'b0);
        // money present while set=0 must be ignored
        for (i = 0; i < 4; i = i + 1) st(1'b0, 10'd999 - i[9:0], i[0], 1'b1, 0);
        // normal-mode countdown from many values (set=1 for one cycle: no deduction that cycle)
        for (v = 0; v <= 24; v = v + 1) begin
            charge(v[9:0], 1'b0);
            idle(v + 3, 1'b0);
        end
        // boost countdown from many values (odd values end at 1 and hold; red uses the 'remain<2' rule)
        for (v = 0; v <= 24; v = v + 1) begin
            charge(v[9:0], 1'b1);
            idle(v / 2 + 3, 1'b1);
            idle(2, 1'b0);
            idle(2, 1'b1);
        end
        // mode switching while counting down
        for (v = 1; v <= 16; v = v + 1) begin
            charge(v[9:0] + 10'd8, 1'b0);
            for (i = 0; i < 14; i = i + 1) st(1'b0, 10'd0, ((i + v) % 3) == 0, 1'b1, 0);
        end
        // set held for several cycles (accumulates, never deducts), with and without boost
        for (v = 0; v < 4; v = v + 1) begin
            for (i = 0; i < 5; i = i + 1) st(1'b1, 10'd3 + v[9:0], v[0], 1'b1, 0);
            idle(20, v[1]);
        end
        // set with money = 0, set at remain = 0 / 1 / 2 / 9 / 10 with boost on and off
        for (v = 0; v < 12; v = v + 1) begin
            idle(30, 1'b0);
            charge(10'd0, v[0]);
            charge(v[9:0], v[1]);
            idle(1, v[0]);
            charge(10'd1, v[0]);
            idle(1, v[1]);
            charge(10'd1, v[0]);
            charge(10'd1, v[1]);
            idle(14, v[0]);
        end
        // large values, top of the range (no overflow): 1000 + 23 = 1023
        idle(30, 1'b0);
        charge(10'd1000, 1'b0);
        charge(10'd23, 1'b0);
        idle(3, 1'b0);
        charge(10'd0, 1'b0);
        for (i = 0; i < 100; i = i + 1) st(1'b0, 10'd0, 1'b1, 1'b1, 0);   // boost: 1023 -> 823
        charge(10'd200, 1'b1);                                            // 823 + 200 = 1023
        charge(10'd1, 1'b1);                                              // capped by the tb (stays <= 1023)
        for (i = 0; i < 10; i = i + 1) st(1'b0, 10'd0, 1'b0, 1'b1, 0);
        charge(10'd512, 1'b1);
        for (i = 0; i < 600; i = i + 1) st(1'b0, 10'd0, 1'b1, 1'b1, 0);   // drain to 0 in boost mode through every value
        idle(4, 1'b0);
        charge(10'd777, 1'b0);
        for (i = 0; i < 40; i = i + 1) st(1'b0, 10'd0, (i % 5) == 0, 1'b1, 0);
        // reset (at the negedge, and asynchronously between edges) at several balances
        for (v = 0; v < 24; v = v + 1) begin
            idle(5, 1'b0);
            charge(10'd5 + v[9:0], v[0]);
            idle(v % 4, v[1]);
            case (v % 6)
                0: begin st(1'b0, 10'd0, v[0], 1'b0, 0); st(1'b0, 10'd0, v[0], 1'b1, 0); end
                1: begin st(1'b0, 10'd0, v[0], 1'b1, 1); st(1'b0, 10'd0, v[0], 1'b0, 0); st(1'b1, 10'd20, v[0], 1'b0, 3); end
                2: begin st(1'b0, 10'd0, v[0], 1'b1, 2); st(1'b0, 10'd0, v[0], 1'b1, 0); end
                3: begin st(1'b1, 10'd30, v[0], 1'b1, 6); st(1'b0, 10'd0, v[0], 1'b0, 5); st(1'b0, 10'd0, v[0], 1'b1, 0); end
                4: begin st(1'b0, 10'd0, v[0], 1'b1, 1); st(1'b1, 10'd9, v[0], 1'b0, 0); st(1'b1, 10'd9, v[0], 1'b0, 5); st(1'b0, 10'd0, v[0], 1'b1, 0); end
                default: begin st(1'b1, 10'd4, v[0], 1'b0, 0); st(1'b1, 10'd4, v[0], 1'b1, 0); st(1'b0, 10'd0, v[0], 1'b1, 0); end
            endcase
            idle(6, v[2]);
        end
        // random blocks: different set probabilities / money ranges / boost behaviour
        for (blk = 0; blk < 48; blk = blk + 1) begin
            pset   = (blk % 4 == 0) ? 2 : (blk % 4 == 1) ? 6 : (blk % 4 == 2) ? 16 : 40;      // 1/pset
            pboost = (blk % 6);          // 0 never, 1 always, 2 half, 3 rarely on, 4 rarely off, 5 slow toggle
            pmode  = (blk / 4) % 3;      // money range
            for (i = 0; i < 400; i = i + 1) begin
                r = $random(seed);
                pset   = (blk % 4 == 0) ? 2 : (blk % 4 == 1) ? 6 : (blk % 4 == 2) ? 16 : 40;
                case (pmode)
                    0: mv = r[19:16] + (r[22:20] == 0 ? 10'd13 : 10'd0);              // 0..28 small
                    1: mv = (r[25:24] == 0) ? r[17:8] : (r[26] ? r[13:8] : {6'b0, r[15:12]});
                    default: mv = (r[27:24] == 0) ? 10'd1023 : r[11:8] * 10'd7;       // occasionally huge (capped)
                endcase
                case (pboost)
                    0: k = 0;
                    1: k = 1;
                    2: k = r[5];
                    3: k = (r[7:4] == 0);
                    4: k = (r[7:4] != 0);
                    default: k = ((i / 5) % 2);
                endcase
                j = 0;
                if (r[31:24] < 8'd2) begin
                    case (r[2:0])
                        3'd0: j = 1; 3'd1: j = 2; 3'd2: j = 3; 3'd3: j = 5; 3'd4: j = 6; default: j = 0;
                    endcase
                end
                // keep the balance in the interesting low range most of the time
                if ((pmode != 2 && r_remain > 10'd60) || (pmode == 2 && r_remain > 10'd300)) pset = 64;
                st((r[15:8] % pset) == 0, mv, k[0], !(r[31:24] == 8'd255 && r[23:21] == 3'd0), j);
            end
        end
        idle(5, 1'b0);
        $finish;
    end

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
