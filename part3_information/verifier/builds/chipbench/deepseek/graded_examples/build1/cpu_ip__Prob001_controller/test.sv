`timescale 1ns/1ps
module tb;
    reg [6:0] Opcode;
    wire ALUSrc_r, MemtoReg_r, RegWrite_r, MemRead_r, MemWrite_r, Branch_r, JalrSel_r;
    wire [1:0] ALUOp_r, RWSel_r;
    wire ALUSrc_d, MemtoReg_d, RegWrite_d, MemRead_d, MemWrite_d, Branch_d, JalrSel_d;
    wire [1:0] ALUOp_d, RWSel_d;
    integer errors = 0, samples = 0, i;

    RefModule refmod(.Opcode(Opcode), .ALUSrc(ALUSrc_r), .MemtoReg(MemtoReg_r), .RegWrite(RegWrite_r),
        .MemRead(MemRead_r), .MemWrite(MemWrite_r), .ALUOp(ALUOp_r), .Branch(Branch_r),
        .JalrSel(JalrSel_r), .RWSel(RWSel_r));
    TopModule dut(.Opcode(Opcode), .ALUSrc(ALUSrc_d), .MemtoReg(MemtoReg_d), .RegWrite(RegWrite_d),
        .MemRead(MemRead_d), .MemWrite(MemWrite_d), .ALUOp(ALUOp_d), .Branch(Branch_d),
        .JalrSel(JalrSel_d), .RWSel(RWSel_d));

    task check;
        begin
            samples = samples + 1;
            if ({ALUSrc_d,MemtoReg_d,RegWrite_d,MemRead_d,MemWrite_d,ALUOp_d,Branch_d,JalrSel_d,RWSel_d} !==
                {ALUSrc_r,MemtoReg_r,RegWrite_r,MemRead_r,MemWrite_r,ALUOp_r,Branch_r,JalrSel_r,RWSel_r}) begin
                if (errors < 5) $display("MISMATCH at %0t: Opcode=%b ref=%b%b%b%b%b%b%b%b%b dut=%b%b%b%b%b%b%b%b%b",
                    $time, Opcode, ALUSrc_r,MemtoReg_r,RegWrite_r,MemRead_r,MemWrite_r,ALUOp_r,Branch_r,JalrSel_r,RWSel_r,
                    ALUSrc_d,MemtoReg_d,RegWrite_d,MemRead_d,MemWrite_d,ALUOp_d,Branch_d,JalrSel_d,RWSel_d);
                errors = errors + 1;
            end
        end
    endtask

    initial begin
        Opcode = 0;
        for (i = 0; i < 128; i = i + 1) begin
            Opcode = i; #1; check;
        end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
