`timescale 1ns/1ps
// Helper that example-style designs instantiate without defining it (the official environment evidently
// provides it): registered 2-input minimum with asynchronous active-low reset (1 cycle latency).
module slave_mod (
    input            clk,
    input            rst_n,
    input      [7:0] a,
    input      [7:0] b,
    output reg [7:0] c_out
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) c_out <= 8'd0;
        else        c_out <= (a < b) ? a : b;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg rst_n;
    reg [7:0] a, b, c;
    wire [7:0] d_ref, d_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));

    integer errors = 0, samples = 0;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if (d_ref !== d_dut) begin
                errors = errors + 1;
                if (errors <= 5) $display("MISMATCH t=%0t tag=%0d rst_n=%b a=%0d b=%0d c=%0d d ref=%0d dut=%0d",
                                          $time, tag, rst_n, a, b, c, d_ref, d_dut);
            end
        end
    endtask

    // sampling process: twice per clock period (4 ns and 9 ns after each posedge)
    always @(posedge clk) begin
        #4 check(1);
        #5 check(2);
    end

    // ------------------------------------------------------------------------------------------
    // Input driver: new a/b/c 1 ns after every posedge. mode selects the value generator.
    //   0: full-range random   1: tiny range (lots of ties)   2: directed table   3: hold   4: one input moves
    integer mode = 0;
    integer idx = 0;
    reg [7:0] tab [0:7];
    initial begin
        tab[0] = 8'd0;   tab[1] = 8'd1;   tab[2] = 8'd2;   tab[3] = 8'd127;
        tab[4] = 8'd128; tab[5] = 8'd254; tab[6] = 8'd255; tab[7] = 8'd100;
    end
    reg [31:0] r;
    always @(posedge clk) begin
        #1;
        case (mode)
            0: begin a = $urandom; b = $urandom; c = $urandom; end
            1: begin r = $urandom; a = r[1:0]; b = r[3:2]; c = r[5:4]; end
            2: begin a = tab[idx % 8]; b = tab[(idx / 8) % 8]; c = tab[(idx / 64) % 8]; idx = idx + 1; end
            3: begin end
            4: begin
                r = $urandom;
                case (r[1:0])
                    0: a = r[15:8];
                    1: b = r[15:8];
                    default: c = r[15:8];
                endcase
            end
            5: begin   // large values with the minimum switching among the inputs
                r = $urandom;
                a = 8'd128 + r[6:0]; b = 8'd128 + r[13:7]; c = 8'd128 + r[20:14];
                case (r[22:21])
                    0: a = r[31:24] % 8'd100;
                    1: b = r[31:24] % 8'd100;
                    2: c = r[31:24] % 8'd100;
                    default: begin end
                endcase
            end
        endcase
    end

    task automatic cyc(input integer n); repeat (n) @(posedge clk); endtask

    // Asynchronous reset pulse: assert k1 ns after a posedge (waits for the next posedge first), keep it for
    // ncyc further posedges, release k2 ns after a posedge. k1, k2 never coincide with clk edges, the input
    // driver (+1) or the sampling points (+4, +9). If ncyc == 0 the pulse lies between two edges (k2 > k1).
    task automatic rst_pulse(input real k1, input integer ncyc, input real k2);
        real ka, kb;
        begin
            ka = k1; kb = k2;
            if (ncyc == 0) begin                         // keep the pulse inside one clock period
                if (ka > 8.0) ka = 8.0;
                if (kb < ka + 0.5) kb = 9.5;
            end
            @(posedge clk); #(ka);
            rst_n = 0;
            #0.3 check(20);
            if (ncyc == 0) #(kb - ka - 0.3);
            else begin
                repeat (ncyc) @(posedge clk);
                #(kb);
            end
            rst_n = 1;
            #0.3 check(21);
        end
    endtask

    // hold given operand values for n cycles (assigned 2 ns after an edge, never at an edge)
    task automatic hold(input [7:0] x, input [7:0] y, input [7:0] z, input integer n);
        begin
            mode = 3; #2;
            a = x; b = y; c = z;
            cyc(n);
        end
    endtask

    real offs [0:7];
    integer i, j, n;
    initial begin
        offs[0] = 1.5; offs[1] = 2.0; offs[2] = 3.0; offs[3] = 3.5;
        offs[4] = 6.0; offs[5] = 7.0; offs[6] = 8.0; offs[7] = 9.5;
        rst_n = 0; a = 8'd77; b = 8'd33; c = 8'd200;
        mode = 0;
        // ---- initial reset: held for 3 edges, released 1 ns after a posedge
        cyc(3); #1 rst_n = 1;
        cyc(12);
        // ---- directed table: all 512 combinations of {0,1,2,127,128,254,255,100}^3, one per cycle
        mode = 2; idx = 0;
        cyc(520);
        // holding values: each triple held for a few cycles so the pipeline output settles
        hold(8'd10, 8'd20, 8'd30, 4);
        hold(8'd30, 8'd10, 8'd20, 4);
        hold(8'd20, 8'd30, 8'd10, 4);
        hold(8'd255, 8'd255, 8'd255, 4);
        hold(8'd0, 8'd0, 8'd0, 4);
        hold(8'd0, 8'd255, 8'd255, 4);
        hold(8'd255, 8'd0, 8'd255, 4);
        hold(8'd255, 8'd255, 8'd0, 4);
        hold(8'd7, 8'd7, 8'd9, 4);
        hold(8'd9, 8'd7, 8'd7, 4);
        hold(8'd7, 8'd9, 8'd7, 4);
        // ---- random modes
        mode = 0; cyc(2000);
        mode = 1; cyc(2000);
        mode = 4; cyc(1500);
        mode = 5; cyc(1500);
        // ---- directed resets, every assert/release offset combination, various durations
        for (i = 0; i < 8; i = i + 1) begin
            for (j = 0; j < 8; j = j + 1) begin
                mode = (i + j) % 6; if (mode == 3) mode = 0;
                cyc(4);
                rst_pulse(offs[i], 0, (offs[j] > offs[i]) ? offs[j] : 9.5);   // short pulse between edges
                cyc(1);
                rst_pulse(offs[i], 1, offs[j]);      // covers one edge
                cyc(3);
                rst_pulse(offs[i], 2, offs[j]);      // covers two edges
                cyc(2);
                rst_pulse(offs[i], 3, offs[j]);      // covers three edges
                cyc(5);
            end
        end
        // ---- back-to-back resets with 0..4 cycles in between
        for (n = 0; n < 5; n = n + 1) begin
            mode = 0;
            cyc(6);
            for (i = 0; i < 8; i = i + 1) begin
                rst_pulse(offs[i % 8], 0, 9.5);
                cyc(n);
            end
            cyc(5);
            for (i = 0; i < 8; i = i + 1) begin
                rst_pulse(offs[(i * 3) % 8], 1, offs[(i * 5 + 1) % 8]);
                cyc(n);
            end
            cyc(6);
        end
        // ---- reset released shortly before an edge, with inputs held non-zero
        hold(8'd90, 8'd80, 8'd70, 3);
        for (i = 0; i < 10; i = i + 1) begin
            rst_pulse(2.0, 2, 9.5);
            cyc(i % 4 + 1);
            rst_pulse(3.0, 0, 8.0);
            cyc(4);
        end
        // ---- random resets on random input streams
        for (i = 0; i < 3000; i = i + 1) begin
            mode = (i % 5 == 4) ? 5 : (i % 3 == 0 ? 1 : 0);
            n = $urandom % 12;
            if (n == 0)      rst_pulse(offs[$urandom % 8], 0, 9.5);
            else if (n == 1) rst_pulse(offs[$urandom % 8], 1, offs[$urandom % 8]);
            else if (n == 2) rst_pulse(offs[$urandom % 8], 2 + $urandom % 2, offs[$urandom % 8]);
            else cyc(1 + $urandom % 4);
        end
        mode = 0; cyc(20);
        // pulse that ends precisely in the same period it begins, then long quiet run
        rst_pulse(1.5, 0, 3.0); mode = 0; cyc(1000);
        rst_n = 1; cyc(5);
        #2;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #10000000; $display("TIMEOUT"); $finish; end
endmodule
