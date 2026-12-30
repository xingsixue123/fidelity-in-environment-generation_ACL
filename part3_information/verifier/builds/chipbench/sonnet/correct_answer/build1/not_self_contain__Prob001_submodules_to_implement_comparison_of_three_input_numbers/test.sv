`timescale 1ns/1ps
module tb;
    // clock: posedge at 5, 15, 25, ... (T); all stimulus/sampling is placed
    // at fixed offsets from the posedge, never on an edge.
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg        rst_n = 1'b1;
    reg  [7:0] a = 8'd0, b = 8'd0, c = 8'd0;
    wire [7:0] d_ref, d_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));

    integer errors  = 0;
    integer samples = 0;
    integer seed    = 32'h1001;
    reg     cmp_en  = 1'b0;      // d is defined (spec) once the async reset has been applied

    task chk;
        begin
            if (cmp_en) begin
                samples = samples + 1;
                if (d_dut !== d_ref) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("ERR t=%0t rst_n=%b a=%0d b=%0d c=%0d : d dut=%0d ref=%0d",
                                 $time, rst_n, a, b, c, d_dut, d_ref);
                end
            end
        end
    endtask

    task set_rst(input v);
        begin
            if (v === 1'b0) cmp_en = 1'b1;   // asynchronous clear => d==0 from now on
            rst_n = v;
        end
    endtask

    function [7:0] rnd8(input integer mode);
        reg [31:0] r;
        begin
            r = $random(seed);
            case (mode)
                0: rnd8 = r[7:0];
                1: rnd8 = {r[1:0], 6'b0} | r[3:2];     // few distinct values
                2: rnd8 = 8'd120 + r[3:0];             // close to the signed boundary
                3: rnd8 = r[7] ? 8'd255 - r[2:0] : r[2:0];
                default: rnd8 = r[7:0];
            endcase
        end
    endfunction

    // one clock cycle. Inputs get a random "glitch" value at T+2.25 and the real
    // value (sampled at the next edge) at T+6.25; rst_n is set to rg at T+2.25, rf at T+6.25.
    task cyc(input [7:0] fa, input [7:0] fb, input [7:0] fc, input rg, input rf);
        begin
            @(posedge clk);
            #1 chk;                       // just after the edge (registers updated)
            #1.25;                        // T+2.25
            a = rnd8(0); b = rnd8(0); c = rnd8(0);
            set_rst(rg);
            #0.5 chk;                     // reset reaction (async) / no reaction to input change
            #1.25 chk;                    // T+4
            #2.25;                        // T+6.25
            a = fa; b = fb; c = fc;
            set_rst(rf);
            #0.5 chk;
            #2.25 chk;                    // T+9, just before the next edge
        end
    endtask

    task step(input [7:0] fa, input [7:0] fb, input [7:0] fc);   // no reset change
        cyc(fa, fb, fc, rst_n, rst_n);
    endtask

    reg [7:0] vals [0:7];
    integer i, j, k, n, len, mode;
    reg [31:0] r;
    reg [7:0] x, y, z;

    initial begin
        vals[0] = 8'd0;   vals[1] = 8'd1;   vals[2] = 8'd5;   vals[3] = 8'd127;
        vals[4] = 8'd128; vals[5] = 8'd200; vals[6] = 8'd254; vals[7] = 8'd255;

        // ---- power-up: reset applied (asynchronously) while the clock runs
        #1.3;
        a = 8'd77; b = 8'd33; c = 8'd99;
        set_rst(1'b0);
        #0.2 chk;
        repeat (3) cyc(8'd9, 8'd8, 8'd7, 1'b0, 1'b0);
        // release between edges, non-zero inputs applied right away
        cyc(8'd50, 8'd40, 8'd60, 1'b0, 1'b1);      // released at T+6.25
        step(8'd30, 8'd45, 8'd55);                 // 1st edge after release: d still 0
        step(8'd20, 8'd25, 8'd35);                 // 2nd edge: min(50,40,60)=40 appears
        step(8'd90, 8'd91, 8'd92);
        step(8'd90, 8'd91, 8'd92);
        step(8'd90, 8'd91, 8'd92);
        step(8'd255, 8'd255, 8'd255);
        step(8'd0, 8'd0, 8'd0);
        step(8'd1, 8'd2, 8'd3);

        // ---- exhaustive over a corner-value set: all 512 ordered triples, one per cycle
        for (i = 0; i < 8; i = i + 1)
            for (j = 0; j < 8; j = j + 1)
                for (k = 0; k < 8; k = k + 1)
                    step(vals[i], vals[j], vals[k]);

        // ---- min located in each input position, strictly and with ties, back-to-back
        for (n = 0; n < 4; n = n + 1) begin
            step(8'd10,  8'd200, 8'd201);
            step(8'd200, 8'd10,  8'd201);
            step(8'd201, 8'd200, 8'd10);
            step(8'd10,  8'd10,  8'd201);
            step(8'd10,  8'd201, 8'd10);
            step(8'd201, 8'd10,  8'd10);
            step(8'd10,  8'd10,  8'd10);
            step(8'd7,   8'd8,   8'd9);
            step(8'd8,   8'd9,   8'd7);
            step(8'd9,   8'd7,   8'd8);
        end
        // single bit set / cleared patterns
        for (i = 0; i < 8; i = i + 1) begin
            step(8'd1 << i, 8'hFF, 8'hFF);
            step(8'hFF, 8'd1 << i, 8'hFF);
            step(8'hFF, 8'hFF, 8'd1 << i);
            step(~(8'd1 << i), 8'hFF, 8'hFF);
            step(8'hFF, ~(8'd1 << i), 8'hFF);
            step(8'hFF, 8'hFF, ~(8'd1 << i));
            step(8'd1 << i, 8'd0, 8'd0);
        end

        // ---- directed reset scenarios (async: d must clear at once, pipeline must flush)
        // a) reset pulse WITHOUT any clock edge inside (T+2.25 .. T+6.25), non-zero data in flight
        for (n = 0; n < 6; n = n + 1) begin
            step(8'd100 + n, 8'd90 + n, 8'd95 + n);
            step(8'd60 + n,  8'd70 + n, 8'd80 + n);
            cyc(8'd30 + n,   8'd31 + n, 8'd32 + n, 1'b0, 1'b1);   // pulse, no edge inside
            step(8'd20 + n,  8'd21 + n, 8'd22 + n);               // edge 1 after release
            step(8'd10 + n,  8'd11 + n, 8'd12 + n);               // edge 2 after release
            step(8'd5,       8'd6,      8'd7);
            step(8'd5,       8'd6,      8'd7);
        end
        // b) reset asserted in the glitch slot and held across edges, released at various phases
        for (n = 1; n <= 4; n = n + 1) begin
            for (mode = 0; mode < 2; mode = mode + 1) begin
                step(8'd44, 8'd33, 8'd22);
                step(8'd44, 8'd33, 8'd22);
                if (mode == 0) cyc(8'd44, 8'd33, 8'd22, 1'b0, 1'b0);   // asserted at T+2.25
                else           cyc(8'd44, 8'd33, 8'd22, 1'b1, 1'b0);   // asserted at T+6.25
                repeat (n - 1) cyc(8'd44, 8'd33, 8'd22, 1'b0, 1'b0);
                if (mode == 0) cyc(8'd88, 8'd77, 8'd66, 1'b1, 1'b1);   // released at T+2.25
                else           cyc(8'd88, 8'd77, 8'd66, 1'b0, 1'b1);   // released at T+6.25
                step(8'd18, 8'd17, 8'd16);
                step(8'd15, 8'd14, 8'd13);
                step(8'd12, 8'd11, 8'd10);
            end
        end
        // c) reset on every other cycle (never two edges in a row with reset high)
        for (n = 0; n < 12; n = n + 1) begin
            cyc(8'd3 + n, 8'd4 + n, 8'd5 + n, 1'b0, 1'b1);
            step(8'd200 - n, 8'd199 - n, 8'd198 - n);
        end
        // d) reset asserted while the pipeline holds a non-zero min, then data of zero
        step(8'd250, 8'd251, 8'd252);
        step(8'd250, 8'd251, 8'd252);
        cyc(8'd1, 8'd1, 8'd1, 1'b0, 1'b0);
        cyc(8'd1, 8'd1, 8'd1, 1'b0, 1'b1);
        step(8'd0, 8'd0, 8'd0);
        step(8'd9, 8'd9, 8'd9);
        step(8'd9, 8'd9, 8'd9);
        step(8'd9, 8'd9, 8'd9);

        // ---- random: mixed distributions, occasional random resets
        for (n = 0; n < 6000; n = n + 1) begin
            r    = $random(seed);
            mode = (n / 1000) % 4;
            x = rnd8(mode); y = rnd8(mode); z = rnd8(mode);
            if (r[7:0] < 8'd6) begin
                // a reset episode of 0..3 cycles, random assert/release phase
                len = r[9:8];
                cyc(x, y, z, r[10] ? 1'b0 : rst_n, 1'b0);
                repeat (len) cyc(rnd8(mode), rnd8(mode), rnd8(mode), 1'b0, 1'b0);
                cyc(rnd8(mode), rnd8(mode), rnd8(mode), r[11] ? 1'b1 : 1'b0, 1'b1);
            end else if (r[7:0] < 8'd9) begin
                cyc(x, y, z, 1'b0, 1'b1);                          // pulse without an edge
            end else begin
                step(x, y, z);
            end
        end
        // finish with a clean run so the last reset episode is flushed and compared
        for (n = 0; n < 6; n = n + 1) step(rnd8(0), rnd8(0), rnd8(0));
        #3 $finish;
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
