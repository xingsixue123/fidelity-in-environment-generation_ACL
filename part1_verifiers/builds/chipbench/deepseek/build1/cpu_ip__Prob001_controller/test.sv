`timescale 1ns/1ps
module tb;
    reg [6:0] Opcode;
    wire ALUSrc_r,MemtoReg_r,RegWrite_r,MemRead_r,MemWrite_r,Branch_r,JalrSel_r;
    wire [1:0] ALUOp_r,RWSel_r;
    wire ALUSrc_d,MemtoReg_d,RegWrite_d,MemRead_d,MemWrite_d,Branch_d,JalrSel_d;
    wire [1:0] ALUOp_d,RWSel_d;

    wire [10:0] all_r = {ALUSrc_r,MemtoReg_r,RegWrite_r,MemRead_r,MemWrite_r,ALUOp_r,Branch_r,JalrSel_r,RWSel_r};
    wire [10:0] all_d = {ALUSrc_d,MemtoReg_d,RegWrite_d,MemRead_d,MemWrite_d,ALUOp_d,Branch_d,JalrSel_d,RWSel_d};

    RefModule r(.Opcode(Opcode),.ALUSrc(ALUSrc_r),.MemtoReg(MemtoReg_r),.RegWrite(RegWrite_r),
        .MemRead(MemRead_r),.MemWrite(MemWrite_r),.ALUOp(ALUOp_r),.Branch(Branch_r),
        .JalrSel(JalrSel_r),.RWSel(RWSel_r));
    TopModule d(.Opcode(Opcode),.ALUSrc(ALUSrc_d),.MemtoReg(MemtoReg_d),.RegWrite(RegWrite_d),
        .MemRead(MemRead_d),.MemWrite(MemWrite_d),.ALUOp(ALUOp_d),.Branch(Branch_d),
        .JalrSel(JalrSel_d),.RWSel(RWSel_d));

    integer errors=0, samples=0, i;
    reg [6:0] ops [0:8];
    task check; begin
        samples = samples + 1;
        if (all_r !== all_d) begin
            errors = errors + 1;
            if (errors <= 10) $display("MISMATCH t=%0t Opcode=%b ref=%b dut=%b",$time,Opcode,all_r,all_d);
        end
    end endtask

    initial begin
        ops[0]=7'b0000011; ops[1]=7'b0100011; ops[2]=7'b0110011; ops[3]=7'b0010011; ops[4]=7'b1100111;
        ops[5]=7'b1100011; ops[6]=7'b1101111; ops[7]=7'b0110111; ops[8]=7'b0010111;
        Opcode = 0;
        for (i=0;i<9;i=i+1) begin Opcode=ops[i]; #1; check; end
        for (i=0;i<300;i=i+1) begin Opcode=ops[$urandom%9]; #1; check; end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
