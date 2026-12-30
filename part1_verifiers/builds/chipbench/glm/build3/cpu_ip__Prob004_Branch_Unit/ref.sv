module RefModule (
    input wire clk,
    input logic [8:0] Cur_PC,
    input logic [31:0] Imm,
    input logic JalrSel,
    input logic Branch,
    input logic [31:0] AluResult,
    output logic [31:0] PC_Imm,
    output logic [31:0] PC_Four,
    output logic [31:0] BrPC,
    output logic PcSel
);
    assign PC_Imm = 32'(Cur_PC) + Imm;
    assign PC_Four = 32'(Cur_PC) + 32'd4;
    assign PcSel = JalrSel || (Branch && AluResult[0]);
    always @(*) begin
        if (JalrSel) BrPC = AluResult;
        else if (Branch && AluResult[0]) BrPC = PC_Imm;
        else BrPC = 32'b0;
    end
endmodule

