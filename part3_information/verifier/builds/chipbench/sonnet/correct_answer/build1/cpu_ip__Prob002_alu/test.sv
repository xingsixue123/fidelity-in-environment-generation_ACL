`timescale 1ns/1ps
// Testbench for the combinational ALU.
// All 16 Operation codes are driven; 4'b1011 (undefined in the prompt) is driven but never compared.
// Operand sets: corner x corner cross product, shift-amount sweeps (incl. junk in SrcB[31:5]),
// "near equal" operand pairs (A, A+-1, A^(1<<k), ~A, -A) for compare/sub, and constrained random.
module tb;
    reg clk = 1'b0;
    always #2 clk = ~clk;

    reg  [31:0] SrcA, SrcB;
    reg  [3:0]  Operation;
    wire [31:0] r_res, d_res;

    RefModule u_ref (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(r_res));
    TopModule u_dut (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(d_res));

    integer errors  = 0;
    integer samples = 0;

    task automatic check;
        begin
            if (Operation != 4'b1011) begin
                samples = samples + 1;
                if (r_res !== d_res) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t op=%b A=%h B=%h exp=%h got=%h", $time, Operation, SrcA, SrcB, r_res, d_res);
                end
            end
        end
    endtask

    // drive a vector at negedge, sample after settling
    task automatic apply(input [3:0] op, input [31:0] a, input [31:0] b);
        begin
            @(negedge clk);
            Operation = op; SrcA = a; SrcB = b;
            #1 check;
        end
    endtask

    // apply one operand pair to all 16 operations
    task automatic all_ops(input [31:0] a, input [31:0] b);
        integer o;
        begin
            for (o = 0; o < 16; o = o + 1) apply(o[3:0], a, b);
        end
    endtask

    reg [31:0] corner [0:31];
    integer nc;
    integer seed = 32'h0a1b2c3d;
    integer i, j, k, o;
    reg [31:0] ra, rb, ta, tb_;

    function [31:0] rnd_biased(input integer sel);
        reg [31:0] r;
        begin
            r = $random(seed);
            case (sel % 8)
                0: rnd_biased = r;
                1: rnd_biased = r & 32'h0000_00ff;
                2: rnd_biased = r | 32'hffff_ff00;
                3: rnd_biased = {r[31], 31'd0} | (r & 32'h0000_001f);
                4: rnd_biased = r & $random(seed);
                5: rnd_biased = r | $random(seed);
                6: rnd_biased = 32'd1 << (r[4:0]);
                default: rnd_biased = ~(32'd1 << (r[4:0]));
            endcase
        end
    endfunction

    initial begin
        SrcA = 0; SrcB = 0; Operation = 0;
        nc = 0;
        corner[nc] = 32'h0000_0000; nc = nc + 1;
        corner[nc] = 32'h0000_0001; nc = nc + 1;
        corner[nc] = 32'h0000_0002; nc = nc + 1;
        corner[nc] = 32'h0000_0003; nc = nc + 1;
        corner[nc] = 32'h0000_001f; nc = nc + 1;
        corner[nc] = 32'h0000_0020; nc = nc + 1;
        corner[nc] = 32'h0000_0021; nc = nc + 1;
        corner[nc] = 32'h0000_003f; nc = nc + 1;
        corner[nc] = 32'h0000_00ff; nc = nc + 1;
        corner[nc] = 32'h0000_ffff; nc = nc + 1;
        corner[nc] = 32'h0001_0000; nc = nc + 1;
        corner[nc] = 32'h7fff_ffff; nc = nc + 1;
        corner[nc] = 32'h8000_0000; nc = nc + 1;
        corner[nc] = 32'h8000_0001; nc = nc + 1;
        corner[nc] = 32'hffff_ffff; nc = nc + 1;
        corner[nc] = 32'hffff_fffe; nc = nc + 1;
        corner[nc] = 32'hffff_0000; nc = nc + 1;
        corner[nc] = 32'hffff_ffe0; nc = nc + 1;
        corner[nc] = 32'h5555_5555; nc = nc + 1;
        corner[nc] = 32'haaaa_aaaa; nc = nc + 1;
        corner[nc] = 32'h1234_5678; nc = nc + 1;
        corner[nc] = 32'hdead_beef; nc = nc + 1;
        corner[nc] = 32'h0000_8000; nc = nc + 1;
        corner[nc] = 32'h4000_0000; nc = nc + 1;
        corner[nc] = 32'hc000_0000; nc = nc + 1;
        corner[nc] = 32'h0f0f_0f0f; nc = nc + 1;
        corner[nc] = 32'hf0f0_f0f0; nc = nc + 1;
        corner[nc] = 32'h7fff_fffe; nc = nc + 1;

        // 1. corner x corner x all operations
        for (i = 0; i < nc; i = i + 1)
            for (j = 0; j < nc; j = j + 1)
                all_ops(corner[i], corner[j]);

        // 2. shift-amount sweeps: all low-byte values of SrcB, plus junk above bit 4 (must be ignored)
        for (i = 0; i < 6; i = i + 1) begin
            case (i)
                0: ra = 32'h8000_0001;
                1: ra = 32'hffff_ffff;
                2: ra = 32'h7fff_ffff;
                3: ra = 32'h1234_5678;
                4: ra = 32'h8765_4321;
                default: ra = 32'h0000_0001;
            endcase
            for (k = 0; k < 256; k = k + 1) begin
                for (o = 4; o <= 7; o = o + 1) begin
                    apply(o[3:0], ra, {24'h0, k[7:0]});
                    apply(o[3:0], ra, {24'hffffff, k[7:0]});
                    apply(o[3:0], ra, {k[7:0], k[7:0], k[7:0], k[7:0]});
                end
            end
        end

        // 3. near-equal operands for compare / sub / equality
        for (i = 0; i < 40; i = i + 1) begin
            ra = rnd_biased(i);
            for (k = 0; k < 32; k = k + 1) begin
                rb = ra ^ (32'd1 << k);
                for (o = 8; o < 16; o = o + 1) apply(o[3:0], ra, rb);
                apply(4'd6, ra, rb);
                apply(4'd0, ra, rb);
            end
            for (o = 0; o < 16; o = o + 1) begin
                apply(o[3:0], ra, ra);
                apply(o[3:0], ra, ra + 32'd1);
                apply(o[3:0], ra, ra - 32'd1);
                apply(o[3:0], ra, ~ra);
                apply(o[3:0], ra, -ra);
                apply(o[3:0], ra + 32'd1, ra);
                apply(o[3:0], ra - 32'd1, ra);
            end
        end

        // 4. random operands, all operations, operations interleaved
        for (i = 0; i < 20000; i = i + 1) begin
            ra = rnd_biased(i);
            rb = rnd_biased(i / 8 + i);
            o = $random(seed);
            apply(o[3:0], ra, rb);
            apply((o[3:0] + 4'd5), rb, ra);
        end
        // 5. random operands, every op
        for (i = 0; i < 1500; i = i + 1) begin
            ra = $random(seed); rb = $random(seed);
            all_ops(ra, rb);
        end
        @(negedge clk);
        $finish;
    end

    initial begin
        #2000000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
