`timescale 1ns/1ps
// Testbench: combinational ALU. All 15 defined operations x corner operands x random operands,
// exhaustive shift amounts. Operation 4'b1011 is undefined in the prompt and is never compared.
module tb;
    reg  [31:0] SrcA, SrcB;
    reg  [3:0]  Operation;
    wire [31:0] r_res, d_res;

    RefModule ref_i (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(r_res));
    TopModule dut_i (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(d_res));

    integer errors = 0, samples = 0;
    reg chk = 0;
    initial begin
        #0.5;
        forever begin
            #1;
            if (chk && Operation != 4'b1011) begin
                samples = samples + 1;
                if (r_res !== d_res) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t op=%b A=%h B=%h exp=%h got=%h", $time, Operation, SrcA, SrcB, r_res, d_res);
                end
            end
        end
    end

    reg [31:0] corner [0:15];
    integer op, i, j, s;
    reg [31:0] rnd;
    function [31:0] rnd_val(input integer kind);
        reg [31:0] x;
        begin
            x = $urandom;
            case (kind % 6)
                0: rnd_val = x;
                1: rnd_val = x & 32'h0000_00FF;
                2: rnd_val = x | 32'hFFFF_FF00;
                3: rnd_val = x & 32'h8000_000F | 32'h7FFF_FFF0 & {32{x[7]}};
                4: rnd_val = {x[31], 31'b0} | (x & 32'h1F);
                default: rnd_val = x;
            endcase
        end
    endfunction

    initial begin
        corner[0]  = 32'h0000_0000; corner[1]  = 32'h0000_0001; corner[2]  = 32'hFFFF_FFFF; corner[3]  = 32'h8000_0000;
        corner[4]  = 32'h7FFF_FFFF; corner[5]  = 32'h8000_0001; corner[6]  = 32'h0000_001F; corner[7]  = 32'h0000_0020;
        corner[8]  = 32'hFFFF_FFFE; corner[9]  = 32'h1234_5678; corner[10] = 32'hDEAD_BEEF; corner[11] = 32'h0000_00FF;
        corner[12] = 32'h0000_FFFF; corner[13] = 32'h5555_5555; corner[14] = 32'hAAAA_AAAA; corner[15] = 32'h0000_0010;
        SrcA = 0; SrcB = 0; Operation = 0;
        #2; chk = 1;
        for (op = 0; op < 16; op = op + 1) begin
            if (op != 11) begin
                Operation = op[3:0];
                // all corner pairs
                for (i = 0; i < 16; i = i + 1)
                    for (j = 0; j < 16; j = j + 1) begin
                        SrcA = corner[i]; SrcB = corner[j]; #2;
                    end
                // shift amounts 0..63 (upper bits of SrcB must be ignored) on several A values
                for (s = 0; s < 64; s = s + 1) begin
                    SrcA = 32'h8000_0001; SrcB = {$urandom} & 32'hFFFF_FFC0 | s; #2;
                    SrcA = 32'hF234_5678; SrcB = s;                          #2;
                    SrcA = 32'h7234_5678; SrcB = {$urandom} & 32'hFFFF_FFC0 | s; #2;
                    SrcA = $urandom;      SrcB = {$urandom} & 32'hFFFF_FF00 | s; #2;
                end
                // equal operands, +/-1 neighbours
                for (i = 0; i < 64; i = i + 1) begin
                    rnd = $urandom; SrcA = rnd; SrcB = rnd; #2;
                    SrcA = rnd; SrcB = rnd + 1; #2;
                    SrcA = rnd + 1; SrcB = rnd; #2;
                    SrcA = rnd; SrcB = ~rnd; #2;
                end
                // random
                for (i = 0; i < 300; i = i + 1) begin
                    SrcA = rnd_val(i); SrcB = rnd_val(i / 2 + $urandom_range(0, 5)); #2;
                end
            end
        end
        // change operation while operands stay fixed (and the undefined opcode in between)
        SrcA = 32'hF0F0_1234; SrcB = 32'h0000_0003;
        for (i = 0; i < 400; i = i + 1) begin Operation = $urandom; #2; end
        #2;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #20000000; $display("TIMEOUT"); $finish; end
endmodule
