`timescale 1 ps/1 ps

module stimulus_gen (
    output logic [6:0] Opcode,
    input wire ALUSrc,
    input wire MemtoReg,
    input wire RegWrite,
    input wire MemRead,
    input wire MemWrite,
    input wire [1:0] ALUOp,
    input wire Branch,
    input wire JalrSel,
    input wire [1:0] RWSel
);
    initial begin
        integer k;
        for (k=0; k<128; k=k+1) begin Opcode <= k; #2; end
        #2;
    end
endmodule

module tb;
     logic [6:0] Opcode;
     wire ALUSrc_ref;
     wire ALUSrc_dut;
     wire MemtoReg_ref;
     wire MemtoReg_dut;
     wire RegWrite_ref;
     wire RegWrite_dut;
     wire MemRead_ref;
     wire MemRead_dut;
     wire MemWrite_ref;
     wire MemWrite_dut;
     wire [1:0] ALUOp_ref;
     wire [1:0] ALUOp_dut;
     wire Branch_ref;
     wire Branch_dut;
     wire JalrSel_ref;
     wire JalrSel_dut;
     wire [1:0] RWSel_ref;
     wire [1:0] RWSel_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (ALUSrc_ref === ALUSrc_dut) && (MemtoReg_ref === MemtoReg_dut) && (RegWrite_ref === RegWrite_dut) && (MemRead_ref === MemRead_dut) && (MemWrite_ref === MemWrite_dut) && (ALUOp_ref === ALUOp_dut) && (Branch_ref === Branch_dut) && (JalrSel_ref === JalrSel_dut) && (RWSel_ref === RWSel_dut);
    stimulus_gen stim1 (
        .Opcode(Opcode)
    );

    RefModule good1 (
        .Opcode(Opcode),
        .ALUSrc(ALUSrc_ref),
        .MemtoReg(MemtoReg_ref),
        .RegWrite(RegWrite_ref),
        .MemRead(MemRead_ref),
        .MemWrite(MemWrite_ref),
        .ALUOp(ALUOp_ref),
        .Branch(Branch_ref),
        .JalrSel(JalrSel_ref),
        .RWSel(RWSel_ref)
    );

    TopModule top_module1 (
        .Opcode(Opcode),
        .ALUSrc(ALUSrc_dut),
        .MemtoReg(MemtoReg_dut),
        .RegWrite(RegWrite_dut),
        .MemRead(MemRead_dut),
        .MemWrite(MemWrite_dut),
        .ALUOp(ALUOp_dut),
        .Branch(Branch_dut),
        .JalrSel(JalrSel_dut),
        .RWSel(RWSel_dut)
    );

    always @(Opcode) begin
        #1;
        clocks = clocks + 1;
        if (!tb_match) errors = errors + 1;
    end
    final begin
        if (errors != 0) $display("Hint: first/total mismatches reflected below.");
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, clocks);
    end

    initial begin
        #700000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
