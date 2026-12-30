`timescale 1ns/1ps
module tb;
    reg [8:0] Cur_PC; reg [31:0] Imm, AluResult; reg JalrSel, Branch;
    wire [31:0] PC_Imm_r,PC_Four_r,BrPC_r,PC_Imm_d,PC_Four_r2,BrPC_d;
    wire PcSel_r,PcSel_d;
    wire [128:0] all_r = {PC_Imm_r,PC_Four_r,BrPC_r,PcSel_r};
    wire [128:0] all_d = {PC_Imm_d,PC_Four_r2,BrPC_d,PcSel_d};
    RefModule r(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),
        .PC_Imm(PC_Imm_r),.PC_Four(PC_Four_r),.BrPC(BrPC_r),.PcSel(PcSel_r));
    TopModule d(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),
        .PC_Imm(PC_Imm_d),.PC_Four(PC_Four_r2),.BrPC(BrPC_d),.PcSel(PcSel_d));
    integer errors=0, samples=0, i;
    task check; begin
        samples=samples+1;
        if (all_r !== all_d) begin
            errors=errors+1;
            if (errors<=10) $display("MISMATCH t=%0t PC=%h Imm=%h Jalr=%b Br=%b Alu=%h ref=%b dut=%b",$time,Cur_PC,Imm,JalrSel,Branch,AluResult,all_r,all_d);
        end
    end endtask
    initial begin
        for (i=0;i<2000;i=i+1) begin
            Cur_PC=$urandom; Imm=$urandom; AluResult=$urandom; JalrSel=$urandom; Branch=$urandom;
            #1; check;
        end
        // focused branch selection cases
        Cur_PC=9'h1ff; Imm=32'hfffffff8;
        AluResult=32'h12345678; JalrSel=0; Branch=1; #1; check;
        AluResult=32'h12345679; JalrSel=1; Branch=0; #1; check;
        AluResult=32'h12345670; JalrSel=0; Branch=0; #1; check;
        Imm=32'h80000000; Cur_PC=9'h001; JalrSel=0; Branch=1; AluResult=1; #1; check;
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
