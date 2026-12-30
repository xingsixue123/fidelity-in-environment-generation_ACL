`timescale 1ns/1ps
module tb;
    reg        clk     = 1'b0;
    reg        rst_n   = 1'b0;
    reg        set     = 1'b0;
    reg  [3:0] set_num = 4'd0;
    wire       zero_r, zero_d;
    wire [3:0] num_r, num_d;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_r), .number(num_r));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_d), .number(num_d));

    // period 20: posedge at 10,30,...; negedge 20,40,...
    always #10 clk = ~clk;

    integer errors  = 0;
    integer samples = 0;
    reg     cmp_en  = 1'b0;
    integer seed    = 32'h5eed0027;

    task chk;
        begin
            if (cmp_en) begin
                samples = samples + 1;
                if ({zero_d, num_d} !== {zero_r, num_r}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b set=%b set_num=%0d zero dut=%b ref=%b number dut=%0d ref=%0d",
                                 $time, rst_n, set, set_num, zero_d, zero_r, num_d, num_r);
                end
            end
        end
    endtask

    // sample at +1,+4,+8,+9,+11,+14,+18,+19 after every rising edge (stimulus only changes at +2(junk),+3,+7,+13,+17)
    always @(posedge clk) begin
        #1 chk; #3 chk; #4 chk; #1 chk; #2 chk; #3 chk; #4 chk; #1 chk;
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

    // one clock period starting at a posedge:
    //   rst_n gets rv at offset roff (0 = unchanged); set/set_num get sv/sn at offset doff (3..17);
    //   gl=1: set/set_num are first set to random junk at +2 (must not influence the outputs)
    task cyc(input rv, input integer roff, input sv, input [3:0] sn, input integer doff, input gl);
        integer prev, k, bp;
        begin
            prev = 0;
            for (k = 0; k < 5; k = k + 1) begin
                case (k) 0: bp = 2; 1: bp = 3; 2: bp = 7; 3: bp = 13; default: bp = 17; endcase
                #(bp - prev);
                prev = bp;
                if (gl && bp == 2) begin set = rnd(2); set_num = rnd(16); end
                if (bp == roff) rst_n = rv;
                if (bp == doff) begin set = sv; set_num = sn; end
            end
            @(posedge clk);
        end
    endtask

    task step(input sv, input [3:0] sn);          // normal cycle, reset inactive
        begin cyc(1'b1, 0, sv, sn, 13, 0); end
    endtask

    task rpulse(input integer a, input integer b, input sv, input [3:0] sn);
        begin
            #2; set = sv; set_num = sn;
            #(a - 2); rst_n = 1'b0; #(b - a); rst_n = 1'b1;
            @(posedge clk);
        end
    endtask

    task rst_event(input integer len, input integer aoff, input integer roff, input sv, input [3:0] sn);
        integer n;
        begin
            cyc(1'b0, aoff, sv, sn, 13, 0);
            for (n = 1; n < len; n = n + 1) cyc(1'b0, 0, sv, sn, 13, 0);
            cyc(1'b1, roff, sv, sn, 13, 0);
        end
    endtask

    task rp(input integer q, input sv, input [3:0] sn);
        begin
            case (q % 6) 0: rpulse(3,7,sv,sn); 1: rpulse(3,13,sv,sn); 2: rpulse(3,17,sv,sn); 3: rpulse(7,13,sv,sn); 4: rpulse(7,17,sv,sn); default: rpulse(13,17,sv,sn); endcase
        end
    endtask

    function [3:0] rn(input integer dummy);       // biased set_num
        integer x;
        begin
            x = rnd(8);
            case (x) 0: rn = 4'd0; 1: rn = 4'd15; 2: rn = 4'd1; 3: rn = 4'd14; default: rn = rnd(16); endcase
        end
    endfunction

    integer i, j, k, r, pr, mode;

    initial begin
        @(posedge clk);
        cmp_en = 1'b1;
        cyc(1'b0, 0, 1'b1, 4'd9, 13, 0);     // set active while in reset: ignored
        cyc(1'b0, 0, 1'b1, 4'd3, 13, 0);
        cyc(1'b1, 13, 1'b0, 4'd0, 17, 0);    // release between edges
        for (i = 0; i < 40; i = i + 1) step(1'b0, 4'd0);     // free counting, wraps twice

        // single set for every value, then count
        for (k = 0; k < 16; k = k + 1) begin
            step(1'b1, k[3:0]);
            for (i = 0; i < 20; i = i + 1) step(1'b0, 4'd5);
        end
        // set held several cycles
        for (k = 0; k < 16; k = k + 1) begin
            for (j = 0; j < 4; j = j + 1) step(1'b1, k[3:0] + j[3:0]);
            for (i = 0; i < 4; i = i + 1)  step(1'b0, 4'd0);
        end
        // alternate set / no set
        for (i = 0; i < 60; i = i + 1) step(i[0], i[3:0] * 4'd3 + 4'd1);
        // set to 0, set to 15, set to current-ish values
        for (i = 0; i < 24; i = i + 1) begin
            step(1'b1, (i % 3 == 0) ? 4'd0 : ((i % 3 == 1) ? 4'd15 : 4'd1));
            step(1'b0, 4'd0); step(1'b0, 4'd0);
        end

        // set at the very first edge(s) after a reset release
        for (k = 0; k < 6; k = k + 1) begin
            rst_event(1 + k % 2, offs(k), offs(k + 1), 1'b1, 4'd7 + k[3:0]);
            step(1'b1, 4'd12 + k[3:0]);
            step(1'b1, k[3:0]);
            for (i = 0; i < 20; i = i + 1) step(1'b0, 4'd0);
        end
        // set=0 in the first edge after reset, count goes on
        for (k = 0; k < 4; k = k + 1) begin
            rst_event(1, offs(k), offs(k + 2), 1'b0, 4'd0);
            for (i = 0; i < 20; i = i + 1) step(1'b0, 4'd0);
        end

        // reset after N edges for N = 1..70 with various offsets, lengths, set values
        for (i = 1; i <= 70; i = i + 1) begin
            for (j = 0; j < i; j = j + 1) step((j % 11 == 5), 4'd8 + j[3:0]);
            case (i % 6)
                0: rst_event(1, 3, 13, 1'b0, 4'd0);
                1: rst_event(1, 7, 17, 1'b1, 4'd5);
                2: rst_event(2, 13, 3, 1'b0, 4'd1);
                3: rst_event(1, 17, 7, 1'b1, 4'd0);
                4: rst_event(3, 3, 17, 1'b0, 4'd9);
                default: rst_event(1, 13, 13, 1'b1, 4'd15);
            endcase
        end
        // reset pulses without any clock edge inside
        for (i = 0; i < 80; i = i + 1) begin
            for (j = 0; j < i % 19 + 1; j = j + 1) step(j[1:0] == 2'd3, j[3:0]);
            rp(i, i[0], i[3:0]);
            for (j = 0; j < i % 5 + 1; j = j + 1) step(1'b0, 4'd0);
        end
        // long reset
        rst_event(20, 3, 13, 1'b1, 4'd6);
        for (i = 0; i < 40; i = i + 1) step(1'b0, 4'd0);

        // random with different set densities
        for (mode = 0; mode < 8; mode = mode + 1) begin
            for (i = 0; i < 2000; i = i + 1) begin
                case (mode % 4) 0: pr = 25; 1: pr = 50; 2: pr = 5; default: pr = 80; endcase
                r = rnd(100);
                if (r < 2)      rst_event(1 + rnd(3), offs(rnd(4)), offs(rnd(4)), rnd(2), rnd(16));
                else if (r < 3) rp(rnd(6), rnd(2), rnd(16));
                else            cyc(1'b1, 0, (rnd(100) < pr), rn(0), offs(rnd(4)), (rnd(100) < 30));
            end
        end
        for (i = 0; i < 10; i = i + 1) step(1'b0, 4'd0);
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
