`timescale 1ns/1ps
// Testbench: combinational branch unit. Cur_PC corners (0, 508..511 so that Cur_PC+4 needs bit 9),
// Imm corners (negative, large), all JalrSel/Branch/AluResult[0] combinations, random stress.
module tb;
    reg  [8:0]  Cur_PC;
    reg  [31:0] Imm, AluResult;
    reg         JalrSel, Branch;
    wire [31:0] r_PC_Imm, r_PC_Four, r_BrPC, d_PC_Imm, d_PC_Four, d_BrPC;
    wire        r_PcSel, d_PcSel;

    RefModule ref_i (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
                     .PC_Imm(r_PC_Imm), .PC_Four(r_PC_Four), .BrPC(r_BrPC), .PcSel(r_PcSel));
    TopModule dut_i (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
                     .PC_Imm(d_PC_Imm), .PC_Four(d_PC_Four), .BrPC(d_BrPC), .PcSel(d_PcSel));

    wire [96:0] rv = {r_PC_Imm, r_PC_Four, r_BrPC, r_PcSel};
    wire [96:0] dv = {d_PC_Imm, d_PC_Four, d_BrPC, d_PcSel};

    integer errors = 0, samples = 0;
    reg chk = 0;
    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if (rv !== dv) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t PC=%0d Imm=%h J=%b B=%b Alu=%h exp(PC_Imm,PC_Four,BrPC,PcSel)=%h,%h,%h,%b got=%h,%h,%h,%b",
                                 $time, Cur_PC, Imm, JalrSel, Branch, AluResult,
                                 r_PC_Imm, r_PC_Four, r_BrPC, r_PcSel, d_PC_Imm, d_PC_Four, d_BrPC, d_PcSel);
                end
            end
        end
    end

    reg [8:0]  pcs  [0:9];
    reg [31:0] imms [0:9];
    integer i, j, k, m;
    initial begin
        pcs[0] = 0; pcs[1] = 4; pcs[2] = 9'h1FF; pcs[3] = 9'h1FC; pcs[4] = 9'h1FD; pcs[5] = 9'h100; pcs[6] = 9'h0FF; pcs[7] = 9'h155; pcs[8] = 9'h0AA; pcs[9] = 9'h1FE;
        imms[0] = 0; imms[1] = 32'd4; imms[2] = 32'hFFFF_FFFC; imms[3] = 32'h8000_0000; imms[4] = 32'h7FFF_FFFF;
        imms[5] = 32'hFFFF_FFFF; imms[6] = 32'h0000_0200; imms[7] = 32'hFFFF_FE00; imms[8] = 32'h0001_0000; imms[9] = 32'hFFFF_FF00;
        Cur_PC = 0; Imm = 0; JalrSel = 0; Branch = 0; AluResult = 0;
        #2; chk = 1;
        // all control combinations x PC/Imm corners x AluResult[0]
        for (i = 0; i < 10; i = i + 1)
            for (j = 0; j < 10; j = j + 1)
                for (k = 0; k < 8; k = k + 1) begin
                    Cur_PC = pcs[i]; Imm = imms[j];
                    JalrSel = k[2]; Branch = k[1];
                    AluResult = ($urandom & 32'hFFFF_FFFE) | k[0]; #2;
                end
        // AluResult special values
        for (i = 0; i < 8; i = i + 1) begin
            JalrSel = i[2]; Branch = i[1]; Cur_PC = $urandom; Imm = $urandom;
            AluResult = 32'hFFFF_FFFF; #2;
            AluResult = 32'h0000_0001; #2;
            AluResult = 32'hFFFF_FFFE; #2;
            AluResult = 32'h0000_0000; #2;
            AluResult = 32'h8000_0000; #2;
            AluResult = 32'h8000_0001; #2;
        end
        // random
        for (m = 0; m < 5000; m = m + 1) begin
            Cur_PC = $urandom; Imm = $urandom; AluResult = $urandom;
            JalrSel = $urandom; Branch = $urandom;
            case ($urandom_range(0, 7))
                0: Imm = {{23{Imm[8]}}, Imm[8:0]};
                1: Imm = {{28{Imm[3]}}, Imm[3:0]};
                2: JalrSel = 0;
                3: begin JalrSel = 0; Branch = 1; end
                default: ;
            endcase
            #2;
        end
        #2;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
