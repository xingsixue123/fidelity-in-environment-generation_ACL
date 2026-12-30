`timescale 1ns/1ps
module tb;
    reg        clk   = 1'b0;
    reg        rst_n = 1'b0;
    reg        mode  = 1'b0;
    wire [3:0] num_r, num_d;
    wire       zero_r, zero_d;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .mode(mode), .number(num_r), .zero(zero_r));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .mode(mode), .number(num_d), .zero(zero_d));

    // period 20: posedge at 10,30,...; negedge 20,40,...
    always #10 clk = ~clk;

    integer errors  = 0;
    integer samples = 0;
    reg     cmp_en  = 1'b0;
    integer seed    = 32'h5eed0028;

    task chk;
        begin
            if (cmp_en) begin
                samples = samples + 1;
                if ({num_d, zero_d} !== {num_r, zero_r}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b mode=%b number dut=%0d ref=%0d zero dut=%b ref=%b",
                                 $time, rst_n, mode, num_d, num_r, zero_d, zero_r);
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
    //   rst_n gets rv at offset roff (0 = unchanged); mode gets mv at offset doff (3..17);
    //   gl=1: mode is first set to random junk at +2 (must not influence the outputs)
    task cyc(input rv, input integer roff, input mv, input integer doff, input gl);
        integer prev, k, bp;
        begin
            prev = 0;
            for (k = 0; k < 5; k = k + 1) begin
                case (k) 0: bp = 2; 1: bp = 3; 2: bp = 7; 3: bp = 13; default: bp = 17; endcase
                #(bp - prev);
                prev = bp;
                if (gl && bp == 2) mode = rnd(2);
                if (bp == roff) rst_n = rv;
                if (bp == doff) mode = mv;
            end
            @(posedge clk);
        end
    endtask

    task step(input mv);
        begin cyc(1'b1, 0, mv, 13, 0); end
    endtask

    task rpulse(input integer a, input integer b, input mv);
        begin
            #2; mode = mv;
            #(a - 2); rst_n = 1'b0; #(b - a); rst_n = 1'b1;
            @(posedge clk);
        end
    endtask

    task rst_event(input integer len, input integer aoff, input integer roff, input mv);
        integer n;
        begin
            cyc(1'b0, aoff, mv, 13, 0);
            for (n = 1; n < len; n = n + 1) cyc(1'b0, 0, mv, 13, 0);
            cyc(1'b1, roff, mv, 13, 0);
        end
    endtask

    task rp(input integer q, input mv);
        begin
            case (q % 6) 0: rpulse(3,7,mv); 1: rpulse(3,13,mv); 2: rpulse(3,17,mv); 3: rpulse(7,13,mv); 4: rpulse(7,17,mv); default: rpulse(13,17,mv); endcase
        end
    endtask

    integer i, j, k, r, pr, mode_i;
    reg [9:0] sq;

    initial begin
        @(posedge clk);
        cmp_en = 1'b1;
        cyc(1'b0, 0, 1'b1, 13, 0);   // mode toggling while in reset: ignored
        cyc(1'b0, 0, 1'b0, 13, 0);
        cyc(1'b1, 13, 1'b1, 17, 0);  // release between edges
        for (i = 0; i < 35; i = i + 1) step(1'b1);        // count up, wraps several times
        for (i = 0; i < 35; i = i + 1) step(1'b0);        // count down, wraps several times
        for (i = 0; i < 30; i = i + 1) step(i[0]);
        for (i = 0; i < 30; i = i + 1) step(i[1]);

        // from every value (reached by counting up after a reset), all short mode patterns
        for (k = 0; k <= 10; k = k + 1) begin
            for (j = 0; j < 8; j = j + 1) begin
                rst_event(1, offs(k + j), offs(k + 2 * j), 1'b1);
                for (i = 0; i < k; i = i + 1) step(1'b1);
                step(j[0]); step(j[1]); step(j[2]); step(j[0]); step(1'b0); step(1'b1); step(1'b1);
            end
        end
        // from every value reached by counting down after a reset
        for (k = 0; k <= 10; k = k + 1) begin
            for (j = 0; j < 8; j = j + 1) begin
                rst_event(1, offs(k + j), offs(k + 3 * j), 1'b0);
                for (i = 0; i < k; i = i + 1) step(1'b0);
                step(j[0]); step(j[1]); step(j[2]); step(j[0]); step(1'b1); step(1'b0); step(1'b0);
            end
        end
        // all 10-bit mode sequences after a reset
        for (i = 0; i < 1024; i = i + 1) begin
            sq = i;
            rst_event(1, offs(i), offs(i / 4), sq[0]);
            for (j = 0; j < 10; j = j + 1) step(sq[j]);
        end

        // reset after N edges (up and down), various offsets/lengths
        for (i = 1; i <= 40; i = i + 1) begin
            for (j = 0; j < i; j = j + 1) step(i[0] ^ (j % 13 == 7));
            case (i % 6)
                0: rst_event(1, 3, 13, 1'b0);
                1: rst_event(1, 7, 17, 1'b1);
                2: rst_event(2, 13, 3, 1'b0);
                3: rst_event(1, 17, 7, 1'b1);
                4: rst_event(3, 3, 17, 1'b0);
                default: rst_event(1, 13, 13, 1'b1);
            endcase
        end
        // reset pulses without any clock edge inside
        for (i = 0; i < 80; i = i + 1) begin
            for (j = 0; j < i % 17 + 1; j = j + 1) step(j[0] ^ i[1]);
            rp(i, i[0]);
            for (j = 0; j < i % 5 + 1; j = j + 1) step(i[2]);
        end
        rst_event(20, 3, 13, 1'b1);
        for (i = 0; i < 25; i = i + 1) step(1'b0);

        // random with different mode densities
        for (mode_i = 0; mode_i < 6; mode_i = mode_i + 1) begin
            for (i = 0; i < 2500; i = i + 1) begin
                case (mode_i % 3) 0: pr = 50; 1: pr = 85; default: pr = 15; endcase
                r = rnd(100);
                if (r < 2)      rst_event(1 + rnd(3), offs(rnd(4)), offs(rnd(4)), rnd(2));
                else if (r < 3) rp(rnd(6), rnd(2));
                else            cyc(1'b1, 0, (rnd(100) < pr), offs(rnd(4)), (rnd(100) < 30));
            end
        end
        for (i = 0; i < 10; i = i + 1) step(1'b0);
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
