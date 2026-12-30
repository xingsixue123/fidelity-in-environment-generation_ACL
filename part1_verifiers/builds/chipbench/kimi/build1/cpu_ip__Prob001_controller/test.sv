module tb;
    logic [6:0] Opcode;
    wire [7:0] ref_pack, dut_pack;
    wire [1:0] ref_aluop, ref_rwsel, dut_aluop, dut_rwsel;
    integer errors = 0, samples = 0, i;
    RefModule r(.Opcode, .ALUSrc(ref_pack[0]), .MemtoReg(ref_pack[1]), .RegWrite(ref_pack[2]),
        .MemRead(ref_pack[3]), .MemWrite(ref_pack[4]), .ALUOp(ref_aluop), .Branch(ref_pack[5]),
        .JalrSel(ref_pack[6]), .RWSel(ref_rwsel));
    TopModule d(.Opcode, .ALUSrc(dut_pack[0]), .MemtoReg(dut_pack[1]), .RegWrite(dut_pack[2]),
        .MemRead(dut_pack[3]), .MemWrite(dut_pack[4]), .ALUOp(dut_aluop), .Branch(dut_pack[5]),
        .JalrSel(dut_pack[6]), .RWSel(dut_rwsel));
    assign ref_pack[7] = 0; assign dut_pack[7] = 0;
    initial begin
        for (i = 0; i < 128; i = i + 1) begin
            Opcode = i[6:0]; #1; samples = samples + 1;
            if ({ref_pack[6:0],ref_aluop,ref_rwsel} !== {dut_pack[6:0],dut_aluop,dut_rwsel}) errors = errors + 1;
        end
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
