`timescale 1ns/1ps
// Testbench for the combinational branch unit.
// Exhaustive over Cur_PC (all 512) x JalrSel x Branch x AluResult[0] for a set of ~40 corner/random Imm values
// (and AluResult upper bits chosen differently from Imm), followed by constrained-random vectors.
// All outputs are fully specified by the prompt, all are compared.
module tb;
    reg clk = 1'b0;
    always #2 clk = ~clk;

    reg  [8:0]  Cur_PC;
    reg  [31:0] Imm;
    reg         JalrSel, Branch;
    reg  [31:0] AluResult;
    wire [31:0] r_PC_Imm, r_PC_Four, r_BrPC, d_PC_Imm, d_PC_Four, d_BrPC;
    wire        r_PcSel, d_PcSel;

    RefModule u_ref (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
                     .PC_Imm(r_PC_Imm), .PC_Four(r_PC_Four), .BrPC(r_BrPC), .PcSel(r_PcSel));
    TopModule u_dut (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
                     .PC_Imm(d_PC_Imm), .PC_Four(d_PC_Four), .BrPC(d_BrPC), .PcSel(d_PcSel));

    integer errors  = 0;
    integer samples = 0;

    task automatic check;
        begin
            samples = samples + 1;
            if ({r_PC_Imm, r_PC_Four, r_BrPC, r_PcSel} !== {d_PC_Imm, d_PC_Four, d_BrPC, d_PcSel}) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t PC=%h Imm=%h J=%b B=%b Alu=%h | exp Imm=%h Four=%h Br=%h Sel=%b | got Imm=%h Four=%h Br=%h Sel=%b",
                             $time, Cur_PC, Imm, JalrSel, Branch, AluResult,
                             r_PC_Imm, r_PC_Four, r_BrPC, r_PcSel, d_PC_Imm, d_PC_Four, d_BrPC, d_PcSel);
            end
        end
    endtask

    task automatic apply(input [8:0] pc, input [31:0] imm, input j, input b, input [31:0] alu);
        begin
            @(negedge clk);
            Cur_PC = pc; Imm = imm; JalrSel = j; Branch = b; AluResult = alu;
            #1 check;
        end
    endtask

    reg [31:0] immv [0:63];
    integer nimm;
    integer seed = 32'h5eed0004;
    integer pc, ii, jb, a0, i;
    reg [31:0] r1, r2;

    initial begin
        Cur_PC = 0; Imm = 0; JalrSel = 0; Branch = 0; AluResult = 0;
        nimm = 0;
        immv[nimm] = 32'h0000_0000; nimm = nimm + 1;
        immv[nimm] = 32'h0000_0001; nimm = nimm + 1;
        immv[nimm] = 32'h0000_0004; nimm = nimm + 1;
        immv[nimm] = 32'h0000_0008; nimm = nimm + 1;
        immv[nimm] = 32'h0000_00ff; nimm = nimm + 1;
        immv[nimm] = 32'h0000_0100; nimm = nimm + 1;
        immv[nimm] = 32'h0000_01ff; nimm = nimm + 1;
        immv[nimm] = 32'h0000_0200; nimm = nimm + 1;
        immv[nimm] = 32'h0000_0fff; nimm = nimm + 1;
        immv[nimm] = 32'h0000_ffff; nimm = nimm + 1;
        immv[nimm] = 32'h7fff_ffff; nimm = nimm + 1;
        immv[nimm] = 32'h8000_0000; nimm = nimm + 1;
        immv[nimm] = 32'h8000_0001; nimm = nimm + 1;
        immv[nimm] = 32'hffff_ffff; nimm = nimm + 1;
        immv[nimm] = 32'hffff_fffe; nimm = nimm + 1;
        immv[nimm] = 32'hffff_fffc; nimm = nimm + 1;
        immv[nimm] = 32'hffff_ff00; nimm = nimm + 1;
        immv[nimm] = 32'hffff_fe00; nimm = nimm + 1;
        immv[nimm] = 32'hffff_fe01; nimm = nimm + 1;
        immv[nimm] = 32'hffff_fdff; nimm = nimm + 1;
        immv[nimm] = 32'hffff_f000; nimm = nimm + 1;
        immv[nimm] = 32'hffff_0000; nimm = nimm + 1;
        immv[nimm] = 32'hfffe_0000; nimm = nimm + 1;
        immv[nimm] = 32'h5555_5555; nimm = nimm + 1;
        immv[nimm] = 32'haaaa_aaaa; nimm = nimm + 1;
        immv[nimm] = 32'h0000_0003; nimm = nimm + 1;
        immv[nimm] = 32'hffff_fffd; nimm = nimm + 1;
        for (i = 0; i < 6; i = i + 1) begin immv[nimm] = $random(seed); nimm = nimm + 1; end
        for (i = 0; i < 6; i = i + 1)  begin immv[nimm] = {{23{1'b1}}, 9'd0} | ($random(seed) & 32'h1ff); nimm = nimm + 1; end

        // exhaustive PC x {Jalr,Branch} x AluResult[0] x Imm list
        for (pc = 0; pc < 512; pc = pc + 1)
            for (ii = 0; ii < nimm; ii = ii + 1)
                for (jb = 0; jb < 4; jb = jb + 1)
                    for (a0 = 0; a0 < 2; a0 = a0 + 1) begin
                        r1 = $random(seed);
                        apply(pc[8:0], immv[ii], jb[1], jb[0], {r1[31:1], a0[0]});
                    end

        // directed AluResult corner values
        for (pc = 0; pc < 512; pc = pc + 37)
            for (jb = 0; jb < 4; jb = jb + 1) begin
                apply(pc[8:0], 32'h0000_0010, jb[1], jb[0], 32'h0000_0000);
                apply(pc[8:0], 32'h0000_0010, jb[1], jb[0], 32'h0000_0001);
                apply(pc[8:0], 32'h0000_0010, jb[1], jb[0], 32'hffff_ffff);
                apply(pc[8:0], 32'h0000_0010, jb[1], jb[0], 32'hffff_fffe);
                apply(pc[8:0], 32'h0000_0010, jb[1], jb[0], 32'h8000_0000);
                apply(pc[8:0], 32'h0000_0010, jb[1], jb[0], 32'h8000_0001);
                apply(pc[8:0], 32'h0000_0010, jb[1], jb[0], {23'd0, pc[8:0]});
                apply(pc[8:0], 32'h0000_0010, jb[1], jb[0], {23'd0, pc[8:0]} + 32'h0000_0010);
            end

        // random
        for (i = 0; i < 40000; i = i + 1) begin
            r1 = $random(seed);
            r2 = $random(seed);
            apply($random(seed), (i % 3 == 0) ? r2 : (i % 3 == 1) ? (r2 | 32'hffff_ff00) : (r2 & 32'h0000_03ff),
                  r1[0], r1[1] | r1[2], (i % 4 == 0) ? 32'h0 : (r1 ^ {r2[15:0], r2[31:16]}));
        end
        @(negedge clk);
        $finish;
    end

    initial begin
        #4000000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
