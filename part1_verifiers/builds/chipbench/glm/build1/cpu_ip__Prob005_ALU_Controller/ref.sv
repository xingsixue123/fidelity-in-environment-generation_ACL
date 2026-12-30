module RefModule(
    input  logic [1:0] ALUOp,
    input  logic [6:0] Funct7,
    input  logic [2:0] Funct3,
    output logic [3:0] Operation
);
    always_comb begin
        case (ALUOp)
            2'b00: Operation = 4'b0010;
            2'b01: case (Funct3)
                3'b000, 3'b010, 3'b011: Operation = 4'b1000;
                3'b001: Operation = 4'b1001;
                3'b100: Operation = 4'b1100;
                3'b101: Operation = 4'b1101;
                3'b110: Operation = 4'b1110;
                3'b111: Operation = 4'b1111;
            endcase
            2'b10: case (Funct3)
                3'b000: Operation = (Funct7 == 7'b0100000) ? 4'b0110 : 4'b0010;
                3'b001: Operation = 4'b0100;
                3'b010: Operation = 4'b1100;
                3'b011: Operation = 4'b1110;
                3'b100: Operation = 4'b0011;
                3'b101: case (Funct7)
                    7'b0000000: Operation = 4'b0101;
                    7'b0100000: Operation = 4'b0111;
                    default: Operation = 4'b0000;
                endcase
                3'b110: Operation = 4'b0001;
                3'b111: Operation = 4'b0000;
            endcase
            2'b11: Operation = 4'b1010;
        endcase
    end
endmodule
