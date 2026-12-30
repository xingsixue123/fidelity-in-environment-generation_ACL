`timescale 1ns/1ps
module tb;
    reg [8:0] Cur_PC;
    reg [31:0] Imm, AluResult;
    reg JalrSel, Branch;
    wire [31:0] PC_Imm_r, PC_Four_r, BrPC_r, PC_Imm_d, PC_Four_d, BrPC_d;
    wire PcSel_r, PcSel_d;
    integer errors = 0, samples = 0, i;

    RefModule refmod(.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
        .PC_Imm(PC_Imm_r), .PC_Four(PC_Four_r), .BrPC(BrPC_r), .PcSel(PcSel_r));
    TopModule dut(.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
        .PC_Imm(PC_Imm_d), .PC_Four(PC_Four_d), .BrPC(BrPC_d), .PcSel(PcSel_d));

    task check;
        begin
            samples = samples + 1;
            if ({PC_Imm_d,PC_Four_d,BrPC_d,PcSel_d} !== {PC_Imm_r,PC_Four_r,BrPC_r,PcSel_r}) begin
                if (errors < 5) $display("MISMATCH at %0t: pc=%h imm=%h jalr=%b br=%b alu=%h ref=%h/%h/%h/%b dut=%h/%h/%h/%b",
                    $time, Cur_PC, Imm, JalrSel, Branch, AluResult, PC_Imm_r, PC_Four_r, BrPC_r, PcSel_r,
                    PC_Imm_d, PC_Four_d, BrPC_d, PcSel_d);
                errors = errors + 1;
            end
        end
    endtask

    initial begin
        Cur_PC=0; Imm=0; JalrSel=0; Branch=0; AluResult=0;
        for (i = 0; i < 512; i = i + 1) begin
            Cur_PC = $urandom; Imm = $urandom; JalrSel = $urandom; Branch = $urandom;
            AluResult = {$urandom, 1'b0}; #1; check;
            AluResult[0] = 1'b1; #1; check;
            AluResult = $urandom; #1; check;
        end
        Cur_PC=9'h1ff; Imm=32'hffffffff; JalrSel=0; Branch=1; AluResult=32'd1; #1; check;
        Cur_PC=9'h000; Imm=32'h00000004; JalrSel=0; Branch=0; AluResult=32'd1; #1; check;
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
